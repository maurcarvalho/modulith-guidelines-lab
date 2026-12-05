#!/usr/bin/env python3
"""twentyhq/twenty: graph metrics from data/raw/twenty/graph.json.

Repo: https://github.com/twentyhq/twenty.git
Pinned SHA: dcd6683cac80aa3d0c9ec199372cacc8020b5e64
Clone date: 2026-07-17

Operational definitions per MEASUREMENT_PLAYBOOK.md section 4:
- nodes = the 146 named modules + the residual (147), as in prior residual
  repos; named-only variants are reported next to each canonical value
- cycles: SCCs with > 1 module on the actual module digraph; largest SCC size
- fan_in/fan_out max + median, mean Martin instability (unweighted module edges)
- dependency_attraction = max inbound module edges / module count
- newman_q: modularity of the undirected deduped FILE-level reference graph
  under the module partition (standard formula, stdlib)
- god_modules: fan_in or fan_out > 3x median (gate: >= 8 modules, median fan >= 1)
- complexity_concentration: largest module public surface / average, where the
  surface is the path-derived defined-export proxy (count of `export`
  declarations in the module's mapped source files). Adapter delta: the NestJS
  module directories have no entry-point convention.

Usage: python3 scripts/twenty_metrics.py --repo workdir/twenty \
    --map data/module-maps/twenty.json --graph data/raw/twenty/graph.json
"""
import argparse
import fnmatch
import json
import os
import re
import statistics
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from n8n_metrics import EXPORT_RE, tarjan_scc  # noqa: E402  (shared, stdlib-only)

SRC_EXT = re.compile(r"\.(ts|tsx|js|jsx|mjs|cjs)$")
ROOTS = ["packages/twenty-server/src", "packages/twenty-shared/src",
         "packages/twenty-emails/src", "packages/twenty-client-sdk/src"]


def degree_block(nodes, edges):
    adj, radj = defaultdict(set), defaultdict(set)
    keep = set(nodes)
    for a, b in edges:
        if a in keep and b in keep:
            adj[a].add(b)
            radj[b].add(a)
    n = len(nodes)
    fo = {m: len(adj[m]) for m in nodes}
    fi = {m: len(radj[m]) for m in nodes}
    med_in = statistics.median(fi.values())
    med_out = statistics.median(fo.values())
    inst = [fo[m] / (fi[m] + fo[m]) for m in nodes if fi[m] + fo[m] > 0]
    sccs = sorted((sorted(s) for s in tarjan_scc(nodes, adj) if len(s) > 1),
                  key=len, reverse=True)
    god = sorted(m for m in nodes
                 if (med_in > 0 and fi[m] > 3 * med_in)
                 or (med_out > 0 and fo[m] > 3 * med_out))
    return {
        "nodes": n,
        "edges_actual": sum(len(v) for v in adj.values()),
        "cycles": len(sccs),
        "largest_cycle_size": len(sccs[0]) if sccs else 0,
        "cycle_sizes": [len(s) for s in sccs],
        "largest_cycle_members": sccs[0] if sccs else [],
        "fan_in_max": max(fi.values()), "fan_in_median": med_in,
        "fan_out_max": max(fo.values()), "fan_out_median": med_out,
        "instability_mean": round(statistics.mean(inst), 4),
        "instability_n_connected": len(inst),
        "dependency_attraction": round(max(fi.values()) / n, 4),
        "top_fan_in": sorted(fi.items(), key=lambda x: -x[1])[:10],
        "top_fan_out": sorted(fo.items(), key=lambda x: -x[1])[:10],
        "god_modules_gate": {"modules_ge_8": n >= 8,
                             "median_fan_in": med_in, "median_fan_out": med_out},
        "god_modules": god,
        "god_modules_count": len(god),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--map", required=True)
    ap.add_argument("--graph", required=True)
    args = ap.parse_args()

    g = json.load(open(args.graph))
    mm = json.load(open(args.map))
    nodes = list(mm["modules"].keys())
    residual = mm.get("residual")
    edges = [(a, b) for a, b, _n, _t in g["adjacency"]]

    cache = {}

    def module_of(p):
        if p not in cache:
            cache[p] = None
            if not any(fnmatch.fnmatch(p, x) for x in mm["exclude"]):
                for name, globs in mm["modules"].items():
                    if any(fnmatch.fnmatch(p, x) for x in globs):
                        cache[p] = name
                        break
        return cache[p]

    out = degree_block(nodes, edges)
    out["named_only_variant"] = degree_block([m for m in nodes if m != residual], edges)

    # newman_q on the undirected deduped file graph, module partition
    fedges = {(min(a, b), max(a, b)) for a, b in g["file_edges"] if a != b}

    def newman(drop=None):
        deg, intra, m2 = defaultdict(int), defaultdict(int), 0
        for a, b in fedges:
            ma, mb = module_of(a), module_of(b)
            if ma is None or mb is None or drop in (ma, mb):
                continue
            deg[a] += 1
            deg[b] += 1
            m2 += 1
            if ma == mb:
                intra[ma] += 1
        dsum = defaultdict(int)
        for f, d in deg.items():
            dsum[module_of(f)] += d
        q = sum(intra[c] / m2 - (dsum[c] / (2 * m2)) ** 2 for c in dsum)
        return round(q, 4), len(deg), m2, round(sum(intra.values()) / m2, 4)

    q, fn, fe, intra_share = newman()
    out.update({"newman_q": q, "file_graph_nodes": fn, "file_graph_edges": fe,
                "file_graph_intra_module_edge_share": intra_share})
    q2, fn2, fe2, intra2 = newman(drop=residual)
    out["named_only_variant"].update(
        {"newman_q": q2, "file_graph_nodes": fn2, "file_graph_edges": fe2,
         "file_graph_intra_module_edge_share": intra2})

    # complexity concentration: defined-export surface per module
    surface = defaultdict(int)
    for r in ROOTS:
        for root, _dirs, fns in os.walk(os.path.join(args.repo, r)):
            for fn_ in fns:
                if not SRC_EXT.search(fn_):
                    continue
                rel = os.path.relpath(os.path.join(root, fn_), args.repo)
                mod = module_of(rel)
                if mod is None:
                    continue
                surface[mod] += len(EXPORT_RE.findall(
                    open(os.path.join(args.repo, rel), encoding="utf-8",
                         errors="replace").read()))
    for m in nodes:
        surface.setdefault(m, 0)
    avg = sum(surface.values()) / len(nodes)
    named = {k: v for k, v in surface.items() if k != residual}
    out["complexity_concentration"] = round(max(surface.values()) / avg, 4)
    out["surface_largest"] = max(surface.items(), key=lambda x: x[1])
    out["surface_mean"] = round(avg, 2)
    out["named_only_variant"]["complexity_concentration"] = round(
        max(named.values()) / (sum(named.values()) / len(named)), 4)
    out["named_only_variant"]["surface_largest"] = max(named.items(), key=lambda x: x[1])
    out["surface_top10"] = sorted(surface.items(), key=lambda x: -x[1])[:10]
    out["surface_proxy"] = dict(sorted(surface.items(), key=lambda x: -x[1]))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
