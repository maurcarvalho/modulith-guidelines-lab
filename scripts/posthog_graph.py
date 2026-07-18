#!/usr/bin/env python3
"""PostHog/posthog actual-vs-declared module graph (Phase 3 full evaluation).

Repo: https://github.com/PostHog/posthog.git
Pinned SHA: 09130e65b6212bc0a8314741c478ca9924358b3b (clone date 2026-07-17)

Builds the Python import graph with grimp 3.15 over the four mapped root
packages (posthog, ee, products, common), applies the canonical exclusion
list of data/module-maps/posthog.json (tests/evals/migrations, expressed on
dotted-path components; rule logged in the module map), collapses to the 74
named tach modules + residual, and computes:
  edges (weighted + unweighted), declared graph from tach.toml,
  violations (tach semantics: depends_on + utility-module rule; raw direct
  variant also reported), declared_unused_edges, cycles/SCCs, fan-in/out,
  Martin instability, dependency attraction, Newman Q on the file-level
  graph under the module partition, and the full cross-module import-site
  list (for ISI sampling).

Usage (from lab root):
  <venv>/bin/python scripts/posthog_graph.py workdir/posthog \
      data/module-maps/posthog.json <outdir>
"""
import json
import sys
from collections import defaultdict

import grimp
import networkx as nx

try:
    import tomllib
except ImportError:  # py<3.11
    import tomli as tomllib

EXCLUDE_COMPONENTS = {
    "tests", "test", "__tests__", "fixtures", "test_fixtures", "testdata",
    "mocks", "__mocks__", "e2e", "evals", "eval_harness", "migrations",
}


def excluded(dotted):
    parts = dotted.split(".")
    for p in parts:
        if p in EXCLUDE_COMPONENTS or p.startswith("test_") or p == "conftest":
            return True
    return False


def main():
    repo, map_path, outdir = sys.argv[1], sys.argv[2], sys.argv[3]
    mm = json.load(open(map_path))
    named = sorted(mm["modules"].keys(), key=len, reverse=True)

    def assign(dotted):
        for m in named:
            if dotted == m or dotted.startswith(m + "."):
                return m
        return "root-residual"

    sys.path.insert(0, repo)
    g = grimp.build_graph("posthog", "ee", "products", "common",
                          include_external_packages=False, cache_dir=None)

    kept = [m for m in g.modules if not excluded(m)]
    keptset = set(kept)
    mod_of = {m: assign(m) for m in kept}

    # file-level edges (deduped importer->imported among kept)
    file_edges = set()
    for importer in kept:
        for imported in g.find_modules_directly_imported_by(importer):
            if imported in keptset:
                file_edges.add((importer, imported))

    # collapse to module level
    edge_w = defaultdict(int)
    sites = []  # cross-named-module import sites for ISI
    for importer, imported in file_edges:
        a, b = mod_of[importer], mod_of[imported]
        if a == b:
            continue
        edge_w[(a, b)] += 1
        if a != "root-residual" and b != "root-residual":
            for d in g.get_import_details(importer=importer, imported=imported):
                sites.append({
                    "pair": [a, b], "importer": importer, "imported": imported,
                    "line_number": d["line_number"],
                    "line_contents": d["line_contents"],
                })

    named_edges = sorted((a, b) for (a, b) in edge_w
                         if a != "root-residual" and b != "root-residual")
    residual_edges = sorted((a, b) for (a, b) in edge_w
                            if a == "root-residual" or b == "root-residual")

    # declared graph from tach.toml
    tach = tomllib.load(open(f"{repo}/tach.toml", "rb"))
    declared = set()
    utility = set()
    for m in tach["modules"]:
        p = m["path"]
        if p == "<root>":
            continue
        if m.get("utility"):
            utility.add(p)
        for d in m.get("depends_on", []):
            if d != "<root>":
                declared.add((p, d))

    actual = set(named_edges)
    # tach semantics: an edge into a utility module is implicitly declared
    violations_tach = sorted(e for e in actual
                             if e not in declared and e[1] not in utility)
    violations_raw = sorted(e for e in actual if e not in declared)
    declared_unused = sorted(e for e in declared if e not in actual)

    # graph health on unweighted named-module digraph
    dg = nx.DiGraph()
    dg.add_nodes_from(mm["modules"].keys())
    dg.add_edges_from(named_edges)
    sccs = [c for c in nx.strongly_connected_components(dg) if len(c) > 1]
    fan_in = {n: dg.in_degree(n) for n in dg}
    fan_out = {n: dg.out_degree(n) for n in dg}
    inst = {}
    for n in dg:
        ca, ce = fan_in[n], fan_out[n]
        if ca + ce:
            inst[n] = ce / (ca + ce)

    def median(xs):
        xs = sorted(xs)
        n = len(xs)
        return (xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2) if n else None

    med_in, med_out = median(fan_in.values()), median(fan_out.values())
    god = sorted(n for n in dg
                 if (med_in and fan_in[n] > 3 * med_in)
                 or (med_out and fan_out[n] > 3 * med_out))

    # Newman Q: undirected deduped file graph, module partition (incl. residual)
    ug = nx.Graph()
    ug.add_nodes_from(kept)
    ug.add_edges_from((a, b) for a, b in file_edges if a != b)
    communities = defaultdict(set)
    for m in kept:
        communities[mod_of[m]].add(m)
    q = nx.algorithms.community.modularity(ug, communities.values())

    out = {
        "grimp_version": grimp.__version__,
        "py_modules_total": len(g.modules),
        "py_modules_kept": len(kept),
        "file_edges": len(file_edges),
        "modules_named": len(mm["modules"]),
        "edges_actual_named": len(named_edges),
        "edges_residual": len(residual_edges),
        "edges_declared": len(declared),
        "utility_modules": sorted(utility),
        "violations_tach_semantics": violations_tach,
        "violations_raw_direct": violations_raw,
        "declared_unused_edges": declared_unused,
        "cycles": len(sccs),
        "largest_cycle_size": max((len(c) for c in sccs), default=0),
        "sccs": [sorted(c) for c in sccs],
        "fan_in": fan_in, "fan_out": fan_out,
        "fan_in_max": max(fan_in.values()), "fan_out_max": max(fan_out.values()),
        "fan_in_median": med_in, "fan_out_median": med_out,
        "instability_mean": round(sum(inst.values()) / len(inst), 4) if inst else None,
        "dependency_attraction": round(max(fan_in.values()) / len(mm["modules"]), 4),
        "newman_q": round(q, 4),
        "god_modules": god,
        "named_edges": named_edges,
        "residual_edges_sample": residual_edges[:40],
    }
    json.dump(out, open(f"{outdir}/graph.json", "w"), indent=1)
    json.dump(sites, open(f"{outdir}/import_sites.json", "w"), indent=1)
    print(json.dumps({k: out[k] for k in
                      ("py_modules_kept", "file_edges", "edges_actual_named",
                       "edges_declared", "cycles", "largest_cycle_size",
                       "fan_in_max", "fan_in_median", "fan_out_median",
                       "instability_mean", "dependency_attraction", "newman_q")},
                     indent=1))
    print("violations_tach:", len(violations_tach),
          "raw:", len(violations_raw),
          "declared_unused:", len(declared_unused),
          "god:", len(god), "sites:", len(sites))


if __name__ == "__main__":
    main()
