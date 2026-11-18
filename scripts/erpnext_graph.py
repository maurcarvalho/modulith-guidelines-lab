#!/usr/bin/env python3
"""Actual import graph, graph-health metrics, and defined-symbol surface proxy
for frappe/erpnext (held-out replication, extension E1).

Repo: https://github.com/frappe/erpnext.git
SHA: ca5bec2b77b34c92f48eaa89ab258806c952dd3b (cloned 2026-07-17, group B)

Builds the file-level import graph of the `erpnext` package with grimp
(tool-resolved), maps every Python module to the frozen module map
(data/module-maps/erpnext.json: 21 named modules = erpnext/<dir>/, everything
else in the package = residual `core`), applies the canonical exclusions
(tests/, test_*.py, fixtures/, demo_data/), and emits:
  - data/raw/erpnext/graph.json   (nodes, collapsed edges, metrics)
  - data/raw/erpnext/sites.jsonl  (every cross-module import site, for ISI)
grimp skips directories without __init__.py (mostly erpnext/patches/v*/); the
skipped files are parsed with ast (absolute `erpnext.*` imports only) and
reported as a SUPPLEMENT variant in graph.json, never merged into the canonical
graph.
With `surface <prev_root> <curr_root>` it emits the defined-symbol proxy
(complexity_concentration at HEAD, contract_stability between two tag
worktrees) to data/raw/erpnext/contract_stability.json.

Run from the lab root:
    python3.13 scripts/erpnext_graph.py
    python3.13 scripts/erpnext_graph.py surface workdir/erpnext-v16.27.0 workdir/erpnext-v16.28.0
"""
import ast
import json
import pathlib
import sys
from collections import defaultdict

REPO = "workdir/erpnext"
MAP = "data/module-maps/erpnext.json"
OUT = "data/raw/erpnext/"
HEAD = {"repo": "frappe/erpnext", "url": "https://github.com/frappe/erpnext.git",
        "sha": "ca5bec2b77b34c92f48eaa89ab258806c952dd3b", "clone_date": "2026-07-17"}

mm = json.load(open(MAP))
RESIDUAL = mm["residual"]  # core
NAMED = sorted(mm["modules"])
assert len(NAMED) == 21 and all(mm["modules"][n] == [f"erpnext/{n}/**"] for n in NAMED)


def owner(dotted):
    """Dotted python module -> frozen-map module (None = excluded)."""
    parts = dotted.split(".")
    if ({"tests", "fixtures", "demo_data"} & set(parts[1:])
            or parts[-1].startswith("test_")):
        return None
    return parts[1] if len(parts) > 1 and parts[1] in NAMED else RESIDUAL


def median(xs):
    xs = sorted(xs)
    k = len(xs)
    return (xs[k // 2 - 1] + xs[k // 2]) / 2 if k % 2 == 0 else xs[k // 2]


def sccs_of(nodes, edges):
    """Tarjan (recursive; 22 nodes)."""
    adj = defaultdict(list)
    for s, d in edges:
        adj[s].append(d)
    idx, low, stack, on, out, c = {}, {}, [], set(), [], [0]

    def visit(v):
        idx[v] = low[v] = c[0]; c[0] += 1
        stack.append(v); on.add(v)
        for w in adj[v]:
            if w not in idx:
                visit(w); low[v] = min(low[v], low[w])
            elif w in on:
                low[v] = min(low[v], idx[w])
        if low[v] == idx[v]:
            comp = []
            while True:
                w = stack.pop(); on.discard(w); comp.append(w)
                if w == v:
                    break
            out.append(sorted(comp))

    for n in nodes:
        if n not in idx:
            visit(n)
    return out


def py_files():
    """dotted name -> repo-relative path for every .py under erpnext/."""
    out = {}
    base = pathlib.Path(REPO)
    for p in sorted(base.joinpath("erpnext").rglob("*.py")):
        rel = p.relative_to(base)
        d = str(rel)[:-3].replace("/", ".")
        out[d[:-9] if d.endswith(".__init__") else d] = str(rel)
    return out


def health(nodes, edges):
    fan_in = {n: 0 for n in nodes}
    fan_out = {n: 0 for n in nodes}
    for s, d in edges:
        fan_out[s] += 1
        fan_in[d] += 1
    inst = {n: fan_out[n] / (fan_in[n] + fan_out[n])
            for n in nodes if fan_in[n] + fan_out[n]}
    cycles = [s for s in sccs_of(nodes, edges) if len(s) > 1]
    med_in, med_out = median(fan_in.values()), median(fan_out.values())
    return {
        "edges_unweighted": len(edges),
        "fan_in": fan_in, "fan_out": fan_out,
        "median_fan_in": med_in, "median_fan_out": med_out,
        "max_fan_in": max(fan_in.values()), "max_fan_out": max(fan_out.values()),
        "max_fan_in_module": max(fan_in, key=fan_in.get),
        "instability": {n: round(v, 4) for n, v in inst.items()},
        "instability_mean": round(sum(inst.values()) / len(inst), 4),
        "dependency_attraction": round(max(fan_in.values()) / len(nodes), 4),
        "cycles": len(cycles),
        "largest_cycle_size": max((len(c) for c in cycles), default=0),
        "cycle_members": cycles,
        "god_modules_raw": sorted(n for n in nodes
                                  if fan_in[n] > 3 * med_in or fan_out[n] > 3 * med_out),
    }


def graph():
    sys.path.insert(0, REPO)
    import grimp
    g = grimp.build_graph("erpnext", include_external_packages=False)
    paths = py_files()
    file_owner = {m: owner(m) for m in g.modules if owner(m) is not None}

    mod_edges = defaultdict(int)
    file_pairs = set()
    sites = []
    for er in sorted(file_owner):
        for ed in sorted(g.find_modules_directly_imported_by(er)):
            if ed not in file_owner or er == ed:
                continue
            file_pairs.add(tuple(sorted((er, ed))))
            a, b = file_owner[er], file_owner[ed]
            if a == b:
                continue
            mod_edges[(a, b)] += 1
            for d in sorted(g.get_import_details(importer=er, imported=ed),
                            key=lambda d: d["line_number"]):
                sites.append({"importer_module": a, "imported_module": b,
                              "importer_file": paths[er], "imported": ed,
                              "line": d["line_number"],
                              "line_contents": d["line_contents"]})

    nodes = sorted(NAMED + [RESIDUAL])
    edges = sorted(mod_edges)
    m = len(file_pairs)
    intra, deg = defaultdict(int), defaultdict(int)
    for a, b in file_pairs:
        ca, cb = file_owner[a], file_owner[b]
        deg[ca] += 1; deg[cb] += 1
        if ca == cb:
            intra[ca] += 1
    q = sum(intra[c] / m - (deg[c] / (2 * m)) ** 2 for c in nodes)

    # Named-only variant: residual node and its edges dropped.
    named_edges = [(s, d) for s, d in edges if RESIDUAL not in (s, d)]
    nf = {f for f, o in file_owner.items() if o != RESIDUAL}
    npairs = [(a, b) for a, b in file_pairs if a in nf and b in nf]
    nm = len(npairs)
    ni, nd = defaultdict(int), defaultdict(int)
    for a, b in npairs:
        ca, cb = file_owner[a], file_owner[b]
        nd[ca] += 1; nd[cb] += 1
        if ca == cb:
            ni[ca] += 1
    nq = sum(ni[c] / nm - (nd[c] / (2 * nm)) ** 2 for c in NAMED)

    # Supplement: files grimp cannot see (directories without __init__.py).
    known = set(paths)
    skipped = sorted(d for d in paths if d not in g.modules and owner(d) is not None)
    sup_edges = defaultdict(int)
    for d in skipped:
        tree = ast.parse(pathlib.Path(REPO, paths[d]).read_text(encoding="utf-8"))
        targets = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                targets |= {a.name for a in node.names}
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                targets |= {node.module + "." + a.name for a in node.names} | {node.module}
        for t in targets:
            if not t.startswith("erpnext."):
                continue
            while t not in known and "." in t:  # longest known module prefix
                t = t.rsplit(".", 1)[0]
            if t in known and t != "erpnext" and owner(t) and owner(t) != owner(d):
                sup_edges[(owner(d), owner(t))] += 1
    sup_new = sorted(e for e in sup_edges if e not in mod_edges)

    site_w = defaultdict(int)
    for s in sites:
        site_w[(s["importer_module"], s["imported_module"])] += 1
    out = dict(HEAD)
    out.update({
        "tool": "grimp " + grimp.__version__,
        "python_files_kept": len(file_owner),
        "files_per_module": {n: sum(1 for o in file_owner.values() if o == n) for n in nodes},
        "nodes": len(nodes), "node_list": nodes,
        **health(nodes, edges),
        "edges_named_only": len(named_edges),
        "edge_list": [[s, d, mod_edges[(s, d)], site_w[(s, d)]] for s, d in edges],
        "edge_list_columns": ["src", "dst", "file_pair_imports", "import_sites"],
        "cross_module_import_sites": len(sites),
        "newman_q": round(q, 4),
        "newman_q_file_nodes": len(file_owner), "newman_q_file_edges": m,
        "named_only_variant": {**health(NAMED, named_edges), "newman_q": round(nq, 4),
                               "newman_q_file_nodes": len(nf), "newman_q_file_edges": nm},
        "grimp_skipped_supplement": {
            "note": "files in directories without __init__.py are invisible to grimp; "
                    "parsed with ast (absolute erpnext.* imports, longest known module "
                    "prefix); reported only, NOT merged into the canonical graph",
            "files_skipped_by_grimp": len(skipped),
            "files_skipped_per_module": {n: sum(1 for d in skipped if owner(d) == n)
                                         for n in nodes if any(owner(d) == n for d in skipped)},
            "module_edges_seen": {f"{s}->{d}": n for (s, d), n in sorted(sup_edges.items())},
            "module_edges_not_in_canonical": [list(e) for e in sup_new],
        },
    })
    json.dump(out, open(OUT + "graph.json", "w"), indent=1)
    with open(OUT + "sites.jsonl", "w") as f:
        for s in sites:
            f.write(json.dumps(s) + "\n")
    print(json.dumps({k: v for k, v in out.items()
                      if k not in ("edge_list", "instability", "node_list")}, indent=1))


def surface_of(root):
    """{(module, file, symbol)} of top-level def/class in mapped non-test files."""
    syms, per = set(), defaultdict(int)
    base = pathlib.Path(root)
    for p in sorted(base.joinpath("erpnext").rglob("*.py")):
        rel = p.relative_to(base)
        mod = owner(str(rel)[:-3].replace("/", "."))
        if mod is None:
            continue
        tree = ast.parse(p.read_text(encoding="utf-8"))  # fail loudly, no silent skip
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                syms.add((mod, str(rel), node.name))
                per[mod] += 1
    return syms, dict(per)


def surface(prev_root, curr_root):
    head, counts = surface_of(REPO)
    named = {m: c for m, c in counts.items() if m != RESIDUAL}
    prev, _ = surface_of(prev_root)
    curr, _ = surface_of(curr_root)
    retained = len(prev & curr)
    out = dict(HEAD)
    out.update({
        "proxy": "path-derived defined-symbol surface (top-level def/class, ast)",
        "head_symbols_total": len(head),
        "per_module_counts_head": dict(sorted(counts.items())),
        "largest_module_head": max(counts, key=counts.get),
        "complexity_concentration_all_nodes":
            round(max(counts.values()) / (sum(counts.values()) / len(counts)), 4),
        "complexity_concentration_named_only":
            round(max(named.values()) / (sum(named.values()) / len(named)), 4),
        "prev_tag": pathlib.Path(prev_root).name.split("-", 1)[1],
        "curr_tag": pathlib.Path(curr_root).name.split("-", 1)[1],
        "prev_symbols": len(prev), "curr_symbols": len(curr), "retained": retained,
        "contract_stability": round(retained / len(prev), 4),
    })
    json.dump(out, open(OUT + "contract_stability.json", "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "surface":
        surface(sys.argv[2], sys.argv[3])
    else:
        graph()
