#!/usr/bin/env python3.13
"""getsentry/sentry actual-graph extraction + Study B graph metrics.

Repo: https://github.com/getsentry/sentry
Pinned SHA: cd97a3d139ee7bbd1f8c983824435d574fd0d578 (clone 2026-07-17)

Builds the import graph of the `sentry` backend package with grimp
(tool-resolved), collapses it to the frozen partition in
data/module-maps/sentry.json (36 named Django apps + sentry_core residual = 37
nodes), and emits graph.json (metrics) + graph_sites.json (cross-module import
sites, the ISI sampling frame).

Map-consumption rule (same as scripts/wagtail_graph.py): the canonical JSON is
consumed directly; fnmatch globs (slash-crossing '*'); precedence = (1) exclude
globs first, (2) LONGEST matching module/residual glob wins. Dotted grimp
modules are converted to repo-relative paths under src/ before matching.

Residual convention (same as the corpus repos with a dominant residual: zulip,
mastodon, koel, plausible, outline): the residual is a node of the partition;
canonical module-level metrics are over the full 37-node partition and
named-only variants (residual node and its edges removed) are recorded beside
them.

Namespace-package shim (adapter, logged): 542 mapped files sit in directories
without an __init__.py (implicit namespace subpackages, e.g.
src/sentry/seer/endpoints/); grimp does not descend into those and would
silently drop 12% of the mapped files, mostly API endpoint modules of named
apps. The script therefore copies the *.py tree of src/sentry into
<shadow_dir>, adds an empty __init__.py to every directory that holds Python
files and lacks one, and runs grimp on the shadow. Synthetic __init__ nodes
are dropped from the graph (they do not exist at the pinned SHA), so the node
set equals the on-disk mapped file set; the unshimmed build is recorded beside
it for comparison. The clone itself is never modified.

Usage: python3.13 scripts/sentry_graph.py <repo_dir> <map_json> <out_json> <shadow_dir>
"""
import ast
import fnmatch
import json
import os
import shutil
import statistics
import sys
from collections import defaultdict

import grimp
import networkx as nx

SRC = "src"


def dotted_to_path(repo, dotted):
    rel = SRC + "/" + dotted.replace(".", "/")
    for cand in (rel + ".py", rel + "/__init__.py"):
        if os.path.exists(os.path.join(repo, cand)):
            return cand
    return rel + ".py"  # namespace-package directory without __init__.py


def build_shadow(repo, shadow):
    """Copy src/sentry/**/*.py into shadow and add the missing __init__.py files."""
    shutil.rmtree(shadow, ignore_errors=True)
    root = os.path.join(repo, SRC, "sentry")
    synthetic = 0
    for d, _dirs, files in os.walk(root):
        py = [f for f in files if f.endswith(".py")]
        if not py:
            continue
        rel = os.path.relpath(d, os.path.join(repo, SRC))
        # every ancestor up to the package root must be a regular package
        parts = rel.split(os.sep)
        for i in range(1, len(parts) + 1):
            tgt = os.path.join(shadow, *parts[:i])
            os.makedirs(tgt, exist_ok=True)
            init = os.path.join(tgt, "__init__.py")
            if not os.path.exists(os.path.join(repo, SRC, *parts[:i], "__init__.py")) \
                    and not os.path.exists(init):
                open(init, "w").close()
                synthetic += 1
        for f in py:
            shutil.copyfile(os.path.join(d, f), os.path.join(shadow, rel, f))
    return synthetic


def make_classifier(mm):
    exclude = mm["exclude"]
    candidates = list(mm["modules"].items())
    if mm.get("residual"):
        candidates.append((mm["residual"], mm.get("residual_globs", [])))

    def classify(path):
        for g in exclude:
            if fnmatch.fnmatch(path, g):
                return None
        best, best_len = None, -1
        for name, globs in candidates:
            for g in globs:
                if fnmatch.fnmatch(path, g) and len(g) > best_len:
                    best, best_len = name, len(g)
        return best

    return classify


def module_metrics(nodes, edges):
    dg = nx.DiGraph()
    dg.add_nodes_from(nodes)
    dg.add_edges_from(edges)
    fan_in = {m: dg.in_degree(m) for m in nodes}
    fan_out = {m: dg.out_degree(m) for m in nodes}
    sccs = sorted((sorted(c) for c in nx.strongly_connected_components(dg) if len(c) > 1),
                  key=len, reverse=True)
    inst = {m: (fan_out[m] / (fan_in[m] + fan_out[m]) if fan_in[m] + fan_out[m] else None)
            for m in nodes}
    inst_vals = [v for v in inst.values() if v is not None]
    med_fi = statistics.median(fan_in.values())
    med_fo = statistics.median(fan_out.values())
    # god rule: fan-in > 3x median fan-in OR fan-out > 3x median fan-out
    # (per-direction medians); reported only when nodes >= 8 and median fan >= 1
    if len(nodes) >= 8 and min(med_fi, med_fo) >= 1:
        god = sorted(m for m in nodes if fan_in[m] > 3 * med_fi or fan_out[m] > 3 * med_fo)
    else:
        god = {"nc": "metric-degenerate"}
    top_in = max(nodes, key=lambda m: fan_in[m])
    return {
        "nodes": len(nodes),
        "edges_actual": len(edges),
        "density": round(len(edges) / (len(nodes) * (len(nodes) - 1)), 4),
        "fan_in": fan_in, "fan_out": fan_out,
        "fan_in_max": max(fan_in.values()), "fan_out_max": max(fan_out.values()),
        "fan_in_max_module": top_in,
        "median_fan_in": med_fi, "median_fan_out": med_fo,
        "instability": {m: (round(v, 4) if v is not None else None) for m, v in inst.items()},
        "instability_mean": round(statistics.mean(inst_vals), 4) if inst_vals else None,
        "instability_modules_counted": len(inst_vals),
        "cycles": len(sccs),
        "largest_cycle_size": len(sccs[0]) if sccs else 0,
        "scc_members": sccs,
        "dependency_attraction": round(max(fan_in.values()) / len(nodes), 4),
        "god_modules": god,
    }


def main():
    repo, map_path, out_path, shadow = sys.argv[1:5]
    mm = json.load(open(map_path))
    classify = make_classifier(mm)
    residual = mm["residual"]
    named = list(mm["modules"].keys())
    partition_nodes = named + [residual]

    # unshimmed build, recorded for comparison only
    sys.path.insert(0, os.path.join(repo, SRC))
    g0 = grimp.build_graph("sentry", include_external_packages=False, cache_dir=None)
    unshimmed_files = sum(1 for m in g0.modules if classify(dotted_to_path(repo, m)))
    sys.path.pop(0)

    synthetic_inits = build_shadow(repo, shadow)
    sys.path.insert(0, shadow)
    g = grimp.build_graph("sentry", include_external_packages=False, cache_dir=None)
    # variant graph: imports under `if TYPE_CHECKING:` dropped (annotation only)
    g_rt = grimp.build_graph("sentry", include_external_packages=False, cache_dir=None,
                             exclude_type_checking_imports=True)

    paths = {m: dotted_to_path(repo, m) for m in g.modules}
    file_mod = {m: (classify(paths[m]) if os.path.exists(os.path.join(repo, paths[m])) else None)
                for m in g.modules}
    files_per_module = defaultdict(int)
    for m, mod in file_mod.items():
        if mod is not None:
            files_per_module[mod] += 1
    n_named_files = sum(v for k, v in files_per_module.items() if k != residual)
    n_mapped_files = sum(files_per_module.values())

    src_cache = {}

    def indented(path, line_no):
        if path not in src_cache:
            try:
                src_cache[path] = open(os.path.join(repo, path), encoding="utf8").read().splitlines()
            except OSError:
                src_cache[path] = []
        lines = src_cache[path]
        if 0 < line_no <= len(lines):
            return lines[line_no - 1][:1] in (" ", "\t")
        return False

    pair_sites = defaultdict(list)
    mod_edges = set()
    intra_pairs = cross_pairs = 0
    ug = nx.Graph()
    for m, mod in file_mod.items():
        if mod is not None:
            ug.add_node(paths[m])
    for imp in g.modules:
        mi = file_mod[imp]
        if mi is None:
            continue
        for imported in g.find_modules_directly_imported_by(imp):
            mj = file_mod.get(imported)
            if mj is None:
                continue
            ug.add_edge(paths[imp], paths[imported])
            if mi == mj:
                intra_pairs += 1
                continue
            cross_pairs += 1
            mod_edges.add((mi, mj))
            for d in g.get_import_details(importer=imp, imported=imported):
                pair_sites[(mi, mj)].append({
                    "importer": paths[imp], "imported": paths[imported],
                    "line": d["line_number"], "stmt": d["line_contents"],
                    "nested": indented(paths[imp], d["line_number"])})

    # runtime-only variant (TYPE_CHECKING imports dropped)
    rt_edges = set()
    rt_sites = 0
    for imp in g_rt.modules:
        mi = file_mod.get(imp)
        if mi is None:
            continue
        for imported in g_rt.find_modules_directly_imported_by(imp):
            mj = file_mod.get(imported)
            if mj is None or mi == mj:
                continue
            rt_edges.add((mi, mj))
            rt_sites += len(g_rt.get_import_details(importer=imp, imported=imported))

    full = module_metrics(partition_nodes, mod_edges)
    named_edges = {(a, b) for a, b in mod_edges if residual not in (a, b)}
    named_only = module_metrics(named, named_edges)

    part = defaultdict(set)
    for m, mod in file_mod.items():
        if mod is not None:
            part[mod].add(paths[m])
    newman_q = nx.algorithms.community.modularity(ug, [part[k] for k in sorted(part)])
    named_files = {p for k, v in part.items() if k != residual for p in v}
    ug_named = ug.subgraph(named_files)
    newman_q_named = nx.algorithms.community.modularity(
        ug_named, [part[k] for k in sorted(part) if k != residual])

    # public-surface proxy (adapter delta: Django apps have no export convention):
    # top-level public def/class/assign names per module
    surface = defaultdict(int)
    for m, mod in file_mod.items():
        if mod is None:
            continue
        fp = os.path.join(repo, paths[m])
        if not os.path.exists(fp):
            continue
        try:
            tree = ast.parse(open(fp, encoding="utf8").read())
        except SyntaxError:
            continue
        for node in tree.body:
            names = []
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                names = [node.name]
            elif isinstance(node, ast.Assign):
                names = [t.id for t in node.targets if isinstance(t, ast.Name)]
            surface[mod] += sum(1 for n in names if not n.startswith("_"))
    surf_all = [surface[m] for m in partition_nodes]
    surf_named = [surface[m] for m in named]

    all_sites = [s for v in pair_sites.values() for s in v]
    weights = {f"{a}->{b}": len(v) for (a, b), v in sorted(pair_sites.items())}
    w_named = sum(w for k, w in weights.items() if residual not in k.split("->"))
    w_to_res = sum(w for k, w in weights.items() if k.endswith("->" + residual))
    w_from_res = sum(w for k, w in weights.items() if k.startswith(residual + "->"))

    out = {
        "repo": "getsentry/sentry",
        "url": "https://github.com/getsentry/sentry",
        "sha": "cd97a3d139ee7bbd1f8c983824435d574fd0d578",
        "clone_date": "2026-07-17",
        "tool": f"grimp {grimp.__version__} + networkx {nx.__version__}",
        "scope": "grimp.build_graph('sentry') over src/sentry; frozen map exclusions applied",
        "grimp_modules_total": len(g.modules),
        "namespace_shim": {"synthetic_init_files_added_in_shadow": synthetic_inits,
                           "mapped_files_without_shim": unshimmed_files,
                           "mapped_files_with_shim": n_mapped_files},
        "python_files_in_graph": n_mapped_files,
        "files_per_module": dict(sorted(files_per_module.items(), key=lambda kv: -kv[1])),
        "module_map_coverage_graph_files": round(n_named_files / n_mapped_files, 4),
        "modules_detected": len(named),
        "partition_nodes": len(partition_nodes),
        "full_partition": full,
        "named_only": named_only,
        "module_edges": sorted(mod_edges),
        "file_graph": {"nodes": ug.number_of_nodes(), "edges": ug.number_of_edges(),
                       "intra_module_file_pairs": intra_pairs,
                       "cross_module_file_pairs": cross_pairs},
        "newman_q": round(newman_q, 4),
        "newman_q_named_only": round(newman_q_named, 4),
        "cross_module_import_sites": len(all_sites),
        "site_weight_split": {"named_to_named": w_named, "named_to_residual": w_to_res,
                              "residual_to_named": w_from_res},
        "nested_import_sites": sum(1 for s in all_sites if s["nested"]),
        "runtime_only_variant": {
            "note": "imports under `if TYPE_CHECKING:` dropped (grimp exclude_type_checking_imports)",
            "module_edges": len(rt_edges),
            "cross_module_import_sites": rt_sites,
            "edges_only_type_checking": sorted(mod_edges - rt_edges)},
        "pair_site_weights": weights,
        "public_surface_proxy": dict(sorted(surface.items(), key=lambda kv: -kv[1])),
        "complexity_concentration": round(max(surf_all) / statistics.mean(surf_all), 4),
        "complexity_concentration_named_only": round(max(surf_named) / statistics.mean(surf_named), 4),
    }
    json.dump(out, open(out_path, "w"), indent=1)
    sites_flat = [{"pair": f"{a}->{b}", **s}
                  for (a, b), sites in sorted(pair_sites.items())
                  for s in sorted(sites, key=lambda s: (s["importer"], s["line"], s["imported"]))]
    json.dump(sites_flat, open(out_path.replace(".json", "_sites.json"), "w"),
              separators=(",", ":"))
    f = out["full_partition"]
    print(f"files {n_mapped_files} (named {n_named_files})  edges {f['edges_actual']}  "
          f"cycles {f['cycles']} (largest {f['largest_cycle_size']})  Q={out['newman_q']}  "
          f"attraction={f['dependency_attraction']}  sites={len(all_sites)}")


if __name__ == "__main__":
    main()
