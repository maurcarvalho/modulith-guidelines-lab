#!/usr/bin/env python3.13
"""wagtail/wagtail actual-graph extraction + Study B graph metrics.

Repo: https://github.com/wagtail/wagtail.git
Pinned SHA: af68909d2ee1408c1035ac028e7d552d51a605fd (clone 2026-07-17)

Builds the import graph with grimp (tool-resolved), collapses it to the 22-module
map in data/module-maps/wagtail.json, and emits data/raw/wagtail/graph.json.

Map-consumption rule (logged here and in the module-map md): the canonical JSON is
consumed directly; glob matching uses fnmatch (slash-crossing '*'), precedence =
(1) exclude globs first, (2) LONGEST matching module glob wins (so core's
'wagtail/*.py' catch-all never steals files from more specific module globs),
(3) residual globs. Dotted grimp modules are converted to repo-relative paths
(pkg -> pkg/__init__.py) before matching.

Usage: python3.13 scripts/wagtail_graph.py <repo_dir> <map_json> <out_json>
"""
import ast
import fnmatch
import json
import os
import statistics
import sys
from collections import defaultdict

import grimp
import networkx as nx


def load_map(map_path):
    mm = json.load(open(map_path))
    return mm


def dotted_to_path(repo, dotted):
    rel = dotted.replace(".", "/")
    for cand in (rel + ".py", rel + "/__init__.py"):
        if os.path.exists(os.path.join(repo, cand)):
            return cand
    return rel + ".py"  # historical/namespace fallback (should not occur)


def make_classifier(mm):
    exclude = mm["exclude"]
    modules = mm["modules"]
    residual = mm.get("residual")
    residual_globs = mm.get("residual_globs", [])

    def classify(path):
        for g in exclude:
            if fnmatch.fnmatch(path, g):
                return None
        best, best_len = None, -1
        candidates = list(modules.items())
        if residual:
            candidates.append((residual, residual_globs))
        for name, globs in candidates:
            for g in globs:
                if fnmatch.fnmatch(path, g) and len(g) > best_len:
                    best, best_len = name, len(g)
        return best

    return classify


def main():
    repo, map_path, out_path = sys.argv[1], sys.argv[2], sys.argv[3]
    sys.path.insert(0, repo)
    mm = load_map(map_path)
    classify = make_classifier(mm)
    residual = mm.get("residual")
    named = list(mm["modules"].keys())

    g = grimp.build_graph("wagtail", include_external_packages=False)

    # file (=python module) -> map module
    file_mod = {}
    paths = {}
    for m in g.modules:
        p = dotted_to_path(repo, m)
        paths[m] = p
        file_mod[m] = classify(p)

    # file-level cross-module edges + import site details
    file_edges = []           # (importer_file, imported_file, importer_mod, imported_mod)
    pair_sites = defaultdict(list)  # (modA,modB) -> [import detail dicts]
    mod_edges = set()
    intra = 0
    for imp in g.modules:
        mi = file_mod[imp]
        if mi is None:
            continue
        for imported in g.find_modules_directly_imported_by(imp):
            mj = file_mod.get(imported)
            if mj is None:
                continue
            if mi == mj:
                intra += 1
                continue
            file_edges.append((paths[imp], paths[imported], mi, mj))
            details = g.get_import_details(importer=imp, imported=imported)
            for d in details:
                pair_sites[(mi, mj)].append(
                    {"importer": paths[imp], "imported": paths[imported],
                     "line": d["line_number"], "stmt": d["line_contents"]})
            mod_edges.add((mi, mj))

    # ---- module-level metrics on NAMED modules (residual edges reported separately)
    named_edges = {(a, b) for (a, b) in mod_edges if a in named and b in named}
    residual_edges = sorted([(a, b) for (a, b) in mod_edges
                             if residual in (a, b)])

    dg = nx.DiGraph()
    dg.add_nodes_from(named)
    dg.add_edges_from(named_edges)
    fan_in = {m: dg.in_degree(m) for m in named}
    fan_out = {m: dg.out_degree(m) for m in named}
    sccs = [c for c in nx.strongly_connected_components(dg) if len(c) > 1]
    inst = {}
    for m in named:
        ca, ce = fan_in[m], fan_out[m]
        inst[m] = ce / (ca + ce) if (ca + ce) else None
    inst_vals = [v for v in inst.values() if v is not None]

    med_fi = statistics.median(fan_in.values())
    med_fo = statistics.median(fan_out.values())
    med_fan = statistics.median(list(fan_in.values()) + list(fan_out.values()))
    god = sorted({m for m in named
                  if (med_fan > 0) and (fan_in[m] > 3 * med_fan or fan_out[m] > 3 * med_fan)})

    dependency_attraction = max(fan_in.values()) / len(named) if named else None

    # ---- newman_q on the file-level reference graph under the module partition
    ug = nx.Graph()
    part = defaultdict(set)
    for m in g.modules:
        mod = file_mod[m]
        if mod is None:
            continue
        ug.add_node(paths[m])
        part[mod].add(paths[m])
    for imp in g.modules:
        mi = file_mod[imp]
        if mi is None:
            continue
        for imported in g.find_modules_directly_imported_by(imp):
            mj = file_mod.get(imported)
            if mj is None:
                continue
            ug.add_edge(paths[imp], paths[imported])  # dedupes pairs, undirected
    communities = [part[k] for k in sorted(part)]
    newman_q = nx.algorithms.community.modularity(ug, communities)

    # ---- public-surface proxy (adapter delta: no Django export convention;
    #      top-level public defs/classes/assigns per module, non-test mapped files)
    surface = defaultdict(int)
    for m in g.modules:
        mod = file_mod[m]
        if mod is None or mod == residual:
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
    surf_vals = [surface[m] for m in named]
    complexity_concentration = (max(surf_vals) / statistics.mean(surf_vals)
                                if surf_vals and statistics.mean(surf_vals) else None)

    out = {
        "repo": "wagtail/wagtail",
        "sha": "af68909d2ee1408c1035ac028e7d552d51a605fd",
        "tool": f"grimp {grimp.__version__} + networkx {nx.__version__}",
        "python_files_in_graph": sum(1 for v in file_mod.values() if v is not None),
        "modules_detected": len(named),
        "edges_actual_named": len(named_edges),
        "module_edges": sorted(named_edges),
        "residual_edges": residual_edges,
        "intra_module_import_pairs": intra,
        "cross_module_file_edges": len(file_edges),
        "cross_module_import_sites": sum(len(v) for v in pair_sites.values()),
        "pair_site_weights": {f"{a}->{b}": len(v) for (a, b), v in sorted(pair_sites.items())},
        "fan_in": fan_in, "fan_out": fan_out,
        "median_fan_in": med_fi, "median_fan_out": med_fo,
        "median_fan_all": med_fan,
        "instability": inst,
        "instability_mean": round(statistics.mean(inst_vals), 4) if inst_vals else None,
        "cycles": len(sccs),
        "largest_cycle_size": max((len(c) for c in sccs), default=0),
        "scc_members": [sorted(c) for c in sorted(sccs, key=len, reverse=True)],
        "dependency_attraction": round(dependency_attraction, 4),
        "newman_q": round(newman_q, 4),
        "public_surface_proxy": dict(sorted(surface.items())),
        "complexity_concentration": round(complexity_concentration, 4),
        "god_modules": god,
    }
    json.dump(out, open(out_path, "w"), indent=2)
    # site dump for ISI sampling
    sites_flat = []
    for (a, b), sites in sorted(pair_sites.items()):
        if residual in (a, b):
            continue
        for s in sites:
            sites_flat.append({"pair": f"{a}->{b}", **s})
    json.dump(sites_flat, open(out_path.replace(".json", "_sites.json"), "w"), indent=2)
    print(f"named module edges: {len(named_edges)}  cycles: {len(sccs)} "
          f"(largest {out['largest_cycle_size']})  Q={out['newman_q']}  "
          f"attraction={out['dependency_attraction']}  sites={out['cross_module_import_sites']}")


if __name__ == "__main__":
    main()
