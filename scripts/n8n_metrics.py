#!/usr/bin/env python3
"""n8n-io/n8n — graph metrics from data/raw/n8n/graph.json.

Repo: https://github.com/n8n-io/n8n.git
Pinned SHA: 26caaa876f2b787cd665631ce9cf656fd4abca01
Clone date: 2026-07-17

Computes (operational definitions per MEASUREMENT_PLAYBOOK.md §4):
- cycles: SCCs with > 1 module on the actual module digraph; largest SCC size
- fan_in/fan_out max+median, mean Martin instability (unweighted module edges)
- dependency_attraction = max inbound module edges / module count
- newman_q: modularity of the undirected deduped FILE-level reference graph
  under the module partition (stdlib implementation of the standard formula)
- god_modules: fan_in or fan_out > 3x median (n=56 >= 8; gate median fan >= 1)
- complexity_concentration: largest module public surface / average, where the
  public surface is the defined-export proxy: count of `export` declarations in
  the module's included source files; each .vue SFC counts as 1 exported
  component (adapter delta, logged in the module map)

Usage: python3 scripts/n8n_metrics.py --repo workdir/n8n \
    --map data/module-maps/n8n.json --graph data/raw/n8n/graph.json
"""
import argparse
import fnmatch
import json
import os
import re
import statistics
from collections import defaultdict

EXPORT_RE = re.compile(
    r"^export\s+(?:abstract\s+|declare\s+|default\s+|async\s+)?"
    r"(?:const|let|var|function|class|interface|type|enum)\b"
    r"|^export\s+default\b|^export\s*\{", re.M)

EXCL_RE = re.compile(
    r"(^|/)(node_modules|dist|\.turbo|coverage|__tests__|__snapshots__|__mocks__"
    r"|test|tests|fixtures|e2e|mocks)(/|$)"
    r"|\.(test|spec|stories|cy)\.[cm]?[jt]sx?$|\.test-d\.ts$|\.d\.ts$"
    r"|(^|/)(vite|vitest|jest|playwright|eslint|gulpfile)\.config\.[cm]?[jt]s$")


def tarjan_scc(nodes, adj):
    index = {}
    low = {}
    stack, on = [], set()
    sccs = []
    counter = [0]

    def strongconnect(v):
        work = [(v, iter(adj.get(v, ())))]
        index[v] = low[v] = counter[0]; counter[0] += 1
        stack.append(v); on.add(v)
        while work:
            node, it = work[-1]
            advanced = False
            for w in it:
                if w not in index:
                    index[w] = low[w] = counter[0]; counter[0] += 1
                    stack.append(w); on.add(w)
                    work.append((w, iter(adj.get(w, ()))))
                    advanced = True
                    break
                elif w in on:
                    low[node] = min(low[node], index[w])
            if advanced:
                continue
            work.pop()
            if work:
                low[work[-1][0]] = min(low[work[-1][0]], low[node])
            if low[node] == index[node]:
                scc = []
                while True:
                    w = stack.pop(); on.discard(w); scc.append(w)
                    if w == node:
                        break
                sccs.append(scc)

    for v in nodes:
        if v not in index:
            strongconnect(v)
    return sccs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--map", required=True)
    ap.add_argument("--graph", required=True)
    args = ap.parse_args()

    g = json.load(open(args.graph))
    mm = json.load(open(args.map))
    modules = list(mm["modules"].keys())
    n = len(modules)
    edges = [tuple(e) for e in g["adjacency"]]

    adj = defaultdict(set)
    radj = defaultdict(set)
    for a, b in edges:
        adj[a].add(b)
        radj[b].add(a)

    sccs = [s for s in tarjan_scc(modules, adj) if len(s) > 1]
    fan_out = {m: len(adj[m]) for m in modules}
    fan_in = {m: len(radj[m]) for m in modules}
    med_in = statistics.median(sorted(fan_in.values()))
    med_out = statistics.median(sorted(fan_out.values()))
    inst = [fan_out[m] / (fan_in[m] + fan_out[m])
            for m in modules if fan_in[m] + fan_out[m] > 0]
    god = sorted(m for m in modules
                 if (med_in > 0 and fan_in[m] > 3 * med_in)
                 or (med_out > 0 and fan_out[m] > 3 * med_out))

    # newman_q on the undirected deduped file graph
    fedges = set()
    for a, b in g["file_edges"]:
        if a != b:
            fedges.add((min(a, b), max(a, b)))
    mod_of = {}
    def module_of(f):
        if f not in mod_of:
            mod_of[f] = next((name for name, globs in mm["modules"].items()
                              if f.startswith(globs[0][:-3] + "/")), None)
        return mod_of[f]
    deg = defaultdict(int)
    m2 = 0
    intra = defaultdict(int)
    for a, b in fedges:
        ma, mb = module_of(a), module_of(b)
        if ma is None or mb is None:
            continue
        deg[a] += 1; deg[b] += 1; m2 += 1
        if ma == mb:
            intra[ma] += 1
    # Q = sum_c (e_c/m - (d_c/2m)^2)
    dsum = defaultdict(int)
    for f, d in deg.items():
        dsum[module_of(f)] += d
    q = sum(intra[c] / m2 - (dsum[c] / (2 * m2)) ** 2 for c in dsum)

    # complexity concentration: export-declaration surface per module
    surface = {}
    for name, globs in mm["modules"].items():
        pkgdir = globs[0][:-3]
        cnt = 0
        for root, dirs, fns in os.walk(os.path.join(args.repo, pkgdir)):
            rel_root = os.path.relpath(root, args.repo)
            if EXCL_RE.search(rel_root + "/"):
                dirs[:] = []
                continue
            for fn in fns:
                rel = os.path.join(rel_root, fn)
                if EXCL_RE.search(rel):
                    continue
                if fn.endswith(".vue"):
                    cnt += 1
                elif re.search(r"\.[cm]?[jt]sx?$", fn):
                    try:
                        cnt += len(EXPORT_RE.findall(
                            open(os.path.join(args.repo, rel),
                                 encoding="utf-8", errors="replace").read()))
                    except OSError:
                        pass
        surface[name] = cnt
    avg_surface = sum(surface.values()) / n

    out = {
        "modules": n,
        "edges_actual": len(edges),
        "cycles": len(sccs),
        "largest_cycle_size": max((len(s) for s in sccs), default=0),
        "cycle_members": sorted(sccs, key=len, reverse=True)[:5],
        "fan_in_max": max(fan_in.values()),
        "fan_in_median": med_in,
        "fan_out_max": max(fan_out.values()),
        "fan_out_median": med_out,
        "instability_mean": round(statistics.mean(inst), 4),
        "instability_n_connected": len(inst),
        "dependency_attraction": round(max(fan_in.values()) / n, 4),
        "top_fan_in": sorted(fan_in.items(), key=lambda x: -x[1])[:6],
        "top_fan_out": sorted(fan_out.items(), key=lambda x: -x[1])[:6],
        "god_modules": god,
        "newman_q": round(q, 4),
        "file_graph_nodes": len(deg),
        "file_graph_edges": m2,
        "surface_proxy": {k: v for k, v in
                          sorted(surface.items(), key=lambda x: -x[1])},
        "complexity_concentration": round(max(surface.values()) / avg_surface, 4),
    }
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
