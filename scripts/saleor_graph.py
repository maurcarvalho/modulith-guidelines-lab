#!/usr/bin/env python3.13
"""Actual import graph, graph-health metrics, and surface proxy for saleor/saleor.

Repo: https://github.com/saleor/saleor.git
SHA: 5656e26e190fd42a022145591e01edec264ae398 (cloned 2026-07-17, group B,
held-out replication set)

Builds the file-level import graph of the `saleor` package with grimp
(tool-resolved), maps every Python file to the frozen module map
(data/module-maps/saleor.json: 27 named Django apps + residual `project`),
applies the map's canonical exclusion list (tests, conftest, test_*), and emits:
  - data/raw/saleor/graph.json   (module nodes, collapsed edges, metrics,
                                  migrations-excluded sensitivity variant)
  - data/raw/saleor/sites.jsonl  (every cross-module import site, ISI frame)
  - data/raw/saleor/contract_stability.json when called with `surface`
    (defined-symbol surface proxy: complexity concentration at HEAD and
    retained share between the worktrees of the two latest minor tags)

Run from the lab root:
    python3.13 scripts/saleor_graph.py            # graph
    python3.13 scripts/saleor_graph.py surface    # surface proxy
"""
import ast
import json
import os
import statistics
import sys
from collections import defaultdict

REPO = "workdir/saleor"
MAP = "data/module-maps/saleor.json"
OUT = "data/raw/saleor/"
HEADER = {"repo": "saleor/saleor", "url": "https://github.com/saleor/saleor.git",
          "sha": "5656e26e190fd42a022145591e01edec264ae398", "clone_date": "2026-07-17"}

mm = json.load(open(MAP))
RESIDUAL = mm["residual"]
NAMED = set(mm["modules"]) - {RESIDUAL}
# Residual globs are saleor/*.py (direct children only), saleor/asgi/**,
# saleor/translations/**; resolved with path semantics, not fnmatch, so that
# `*` does not cross `/`.
RESIDUAL_DIRS = {g.split("/")[1] for g in mm["modules"][RESIDUAL] if g.endswith("/**")}


def owner(relpath):
    """Repo-relative .py path -> frozen-map module, or None (excluded/unmapped)."""
    parts = relpath.split("/")
    if parts[0] != "saleor" or not relpath.endswith(".py"):
        return None
    base = parts[-1]
    # canonical exclusions: **/tests/**, **/conftest.py, **/test_*.py
    if "tests" in parts[:-1] or base == "conftest.py" or base.startswith("test_"):
        return None
    if len(parts) == 2:
        return RESIDUAL
    if parts[1] in NAMED:
        return parts[1]
    if parts[1] in RESIDUAL_DIRS:
        return RESIDUAL
    return None  # saleor/static, saleor/json_schemas (excluded data dirs)


def relpath_of(dotted, root=REPO):
    p = dotted.replace(".", "/")
    return p + "/__init__.py" if os.path.isdir(os.path.join(root, p)) else p + ".py"


def metrics(file_owner, file_edges):
    """Graph-health metrics from {file: module} and a set of directed file edges."""
    import networkx as nx
    mod_edges = defaultdict(int)
    pairs = set()
    for a, b in file_edges:
        pairs.add(tuple(sorted((a, b))))
        if file_owner[a] != file_owner[b]:
            mod_edges[(file_owner[a], file_owner[b])] += 1
    nodes = sorted(set(file_owner.values()))
    fan_in = {n: 0 for n in nodes}
    fan_out = {n: 0 for n in nodes}
    for s, d in mod_edges:
        fan_out[s] += 1
        fan_in[d] += 1
    inst = [fan_out[n] / (fan_in[n] + fan_out[n]) for n in nodes if fan_in[n] + fan_out[n]]
    g = nx.DiGraph(list(mod_edges))
    cycles = sorted((sorted(c) for c in nx.strongly_connected_components(g) if len(c) > 1),
                    key=len, reverse=True)
    m = len(pairs)
    intra, deg = defaultdict(int), defaultdict(int)
    for a, b in pairs:
        ca, cb = file_owner[a], file_owner[b]
        deg[ca] += 1
        deg[cb] += 1
        if ca == cb:
            intra[ca] += 1
    q = sum(intra[c] / m - (deg[c] / (2 * m)) ** 2 for c in nodes)
    med_in, med_out = statistics.median(fan_in.values()), statistics.median(fan_out.values())
    return {
        "python_files_kept": len(file_owner),
        "nodes": len(nodes), "node_list": nodes,
        "edges_unweighted": len(mod_edges),
        "edge_list": [[s, d, w] for (s, d), w in sorted(mod_edges.items())],
        "cross_module_file_edges": sum(mod_edges.values()),
        "fan_in": fan_in, "fan_out": fan_out,
        "median_fan_in": med_in, "median_fan_out": med_out,
        "max_fan_in": max(fan_in.values()), "max_fan_out": max(fan_out.values()),
        "instability_mean": round(sum(inst) / len(inst), 4),
        "dependency_attraction": round(max(fan_in.values()) / len(nodes), 4),
        "cycles": len(cycles),
        "largest_cycle_size": len(cycles[0]) if cycles else 0,
        "cycle_members": cycles,
        "newman_q": round(q, 4),
        "newman_q_file_nodes": len(file_owner), "newman_q_file_edges": m,
        "god_modules": sorted(n for n in nodes
                              if fan_in[n] > 3 * med_in or fan_out[n] > 3 * med_out),
    }


def graph():
    sys.path.insert(0, REPO)
    import grimp
    g = grimp.build_graph("saleor", include_external_packages=False)
    path = {m: relpath_of(m) for m in g.modules}
    file_owner = {m: owner(p) for m, p in path.items()}
    file_owner = {m: o for m, o in file_owner.items() if o is not None}
    named_files = sum(1 for o in file_owner.values() if o != RESIDUAL)
    # Census under the frozen JSON globs: 2575 mapped / 2560 named. The screening
    # census (2576 / 2561) counted saleor/plugins/webhook/conftest.py, which the
    # frozen exclude list (**/conftest.py) drops. grimp sees 5 fewer: files in two
    # directories without __init__.py (implicit namespace packages are skipped).
    on_disk = sorted(
        rel for dp, _, fns in os.walk(os.path.join(REPO, "saleor")) for fn in fns
        if owner(rel := os.path.relpath(os.path.join(dp, fn), REPO)) is not None)
    invisible = sorted(set(on_disk) - set(path.values()))
    assert (len(on_disk), len(file_owner), named_files) == (2575, 2570, 2555), \
        (len(on_disk), len(file_owner), named_files)

    edges, sites = set(), []
    for a in file_owner:
        for b in g.find_modules_directly_imported_by(a):
            if b not in file_owner or a == b:
                continue
            edges.add((a, b))
            if file_owner[a] != file_owner[b]:
                for d in g.get_import_details(importer=a, imported=b):
                    sites.append({"importer_module": file_owner[a],
                                  "imported_module": file_owner[b],
                                  "importer_file": path[a], "imported": b,
                                  "line": d["line_number"],
                                  "line_contents": d["line_contents"]})
    out = dict(HEADER, tool="grimp " + grimp.__version__, **metrics(file_owner, edges))
    out["cross_module_import_sites"] = len(sites)
    out["mapped_files_on_disk"] = len(on_disk)
    out["module_map_coverage"] = round(
        sum(1 for f in on_disk if owner(f) != RESIDUAL) / len(on_disk), 4)
    # Quantify what the grimp-invisible files hide: their relative imports
    # resolved by ast, reported as module edges absent from the grimp graph.
    # Reported only; never merged into the canonical edge list.
    have = {(s, d) for s, d, _ in out["edge_list"]}
    hidden = set()
    for rel in invisible:
        pkg = rel.split("/")[:-1]
        for node in ast.walk(ast.parse(open(os.path.join(REPO, rel)).read())):
            if isinstance(node, ast.ImportFrom) and node.level:
                base = pkg[:len(pkg) - node.level + 1] + (node.module or "").split(".")
                tgt = base[1] if len(base) > 1 and base[1] in NAMED else RESIDUAL
                if tgt != owner(rel):
                    hidden.add((owner(rel), tgt))
    out["grimp_invisible_files"] = invisible
    out["grimp_invisible_module_edges"] = sorted(map(list, hidden))
    out["grimp_invisible_module_edges_absent_from_graph"] = sorted(
        map(list, hidden - have))
    # sensitivity variant: migrations dropped (the frozen map keeps them; canonical
    # numbers above follow the map)
    fo2 = {m: o for m, o in file_owner.items() if "migrations" not in m.split(".")}
    v = metrics(fo2, {(a, b) for a, b in edges if a in fo2 and b in fo2})
    out["variant_no_migrations"] = {k: v[k] for k in (
        "python_files_kept", "edges_unweighted", "median_fan_in", "median_fan_out",
        "instability_mean", "dependency_attraction", "cycles", "largest_cycle_size",
        "newman_q")}
    json.dump(out, open(OUT + "graph.json", "w"), indent=1)
    with open(OUT + "sites.jsonl", "w") as f:
        for s in sorted(sites, key=lambda s: (s["importer_file"], s["line"], s["imported"])):
            f.write(json.dumps(s) + "\n")
    print(json.dumps({k: x for k, x in out.items()
                      if k not in ("edge_list", "fan_in", "fan_out", "node_list")}, indent=1))


def surface_of(root):
    """{(module, file, symbol)}: top-level def/class names in mapped files."""
    syms = set()
    for dp, dns, fns in os.walk(os.path.join(root, "saleor")):
        for fn in fns:
            rel = os.path.relpath(os.path.join(dp, fn), root)
            mod = owner(rel)
            if mod is None:
                continue
            tree = ast.parse(open(os.path.join(dp, fn), encoding="utf-8").read())
            for node in tree.body:
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    syms.add((mod, rel, node.name))
    return syms


def surface():
    prev_tag, curr_tag = "3.22.0", "3.23.0"

    def counts(syms, skip_migrations=False):
        c = defaultdict(int)
        for mod, rel, _ in syms:
            if not (skip_migrations and "/migrations/" in rel):
                c[mod] += 1
        return c

    def cc(c):
        return round(max(c.values()) / (sum(c.values()) / len(c)), 4)

    head = surface_of(REPO)
    c_all = counts(head)
    c_named = {m: n for m, n in c_all.items() if m != RESIDUAL}
    c_nomig = counts(head, skip_migrations=True)
    prev, curr = surface_of(REPO + "-" + prev_tag), surface_of(REPO + "-" + curr_tag)
    out = dict(HEADER, **{
        "proxy": "path-derived defined-symbol surface (top-level def/class, ast)",
        "head_symbols_total": len(head),
        "per_module_counts_head": dict(sorted(c_all.items())),
        "largest_module_head": max(c_all, key=c_all.get),
        "complexity_concentration_all_nodes": cc(c_all),
        "complexity_concentration_named_only": cc(c_named),
        "complexity_concentration_no_migrations": cc(c_nomig),
        "prev_tag": prev_tag, "curr_tag": curr_tag,
        "prev_symbols": len(prev), "curr_symbols": len(curr),
        "retained": len(prev & curr),
        "contract_stability": round(len(prev & curr) / len(prev), 4),
    })
    json.dump(out, open(OUT + "contract_stability.json", "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    surface() if sys.argv[1:] == ["surface"] else graph()
