#!/usr/bin/env python3
"""Graph-health metrics for opf/openproject from graph.json (Phase 3, group B).

Declared graph = the 6 sibling-gem `add_dependency` edges in modules/*/*.gemspec
(the only machine-readable inter-module dependency declaration in the repo).
Violations = actual module edges absent from the DIRECT declared graph
(playbook §4). Unweighted module edges for fan/instability/attraction; newman_q
on the file-level undirected deduped reference graph under the module partition.

Usage: python3 scripts/openproject_metrics.py data/raw/openproject/graph.json
"""
import json
import statistics
import sys
from collections import defaultdict

g = json.load(open(sys.argv[1]))
mods = g["modules"]
edges = [(e["src"], e["dst"]) for e in g["edges"]]

DECLARED = [
    ("github_integration", "webhooks"),
    ("gitlab_integration", "webhooks"),
    ("openid_connect", "auth_plugins"),
    ("my_page", "grids"),
    ("reporting", "costs"),
    ("overviews", "grids"),
]

actual = set(edges)
declared = set(DECLARED)
violations = sorted(actual - declared)
declared_unused = sorted(declared - actual)

fan_out = defaultdict(int)
fan_in = defaultdict(int)
for s, t in actual:
    fan_out[s] += 1
    fan_in[t] += 1

fi = [fan_in[m] for m in mods]
fo = [fan_out[m] for m in mods]
inst = []
for m in mods:
    ca, ce = fan_in[m], fan_out[m]
    if ca + ce:
        inst.append(ce / (ca + ce))

# SCCs (Tarjan)
adj = defaultdict(list)
for s, t in actual:
    adj[s].append(t)
idx, low, onstk, stk, sccs = {}, {}, set(), [], []
counter = [0]


def strongconnect(v):
    idx[v] = low[v] = counter[0]
    counter[0] += 1
    stk.append(v)
    onstk.add(v)
    for w in adj[v]:
        if w not in idx:
            strongconnect(w)
            low[v] = min(low[v], low[w])
        elif w in onstk:
            low[v] = min(low[v], idx[w])
    if low[v] == idx[v]:
        comp = []
        while True:
            w = stk.pop()
            onstk.discard(w)
            comp.append(w)
            if w == v:
                break
        sccs.append(comp)


sys.setrecursionlimit(10000)
for v in mods:
    if v not in idx:
        strongconnect(v)
cycles = [c for c in sccs if len(c) > 1]

# newman_q on file-level undirected graph under module partition
import fnmatch
mm = json.load(open("data/module-maps/openproject.json"))


def file_module(f):
    for name, globs in mm["modules"].items():
        for gl in globs:
            if fnmatch.fnmatch(f, gl):
                return name
    return None


fe = g["file_edges"]
m2 = len(fe)  # number of undirected edges
deg = defaultdict(int)
intra = defaultdict(int)
mod_deg = defaultdict(int)
for a, b in fe:
    ma, mb = file_module(a), file_module(b)
    mod_deg[ma] += 1
    mod_deg[mb] += 1
    if ma == mb:
        intra[ma] += 1
q = 0.0
for m in set(list(mod_deg) + list(intra)):
    q += intra[m] / m2 - (mod_deg[m] / (2 * m2)) ** 2

dep_attr = max(fi) / len(mods)
med_fi = statistics.median(fi)
med_fo = statistics.median(fo)

# god modules: fan-in or fan-out > 3x median (median over all mapped modules)
god = sorted({m for m in mods
              if (med_fi > 0 and fan_in[m] > 3 * med_fi)
              or (med_fo > 0 and fan_out[m] > 3 * med_fo)})

# complexity concentration proxy: defined constants per module
dc = g["defined_constants"]
vals = [dc[m] for m in mods]
cc_all = max(vals) / (sum(vals) / len(vals))
named = [m for m in mods if m != "core"]
nv = [dc[m] for m in named]
cc_named = max(nv) / (sum(nv) / len(nv))

out = {
    "edges_actual": len(actual),
    "edges_declared": len(declared),
    "violations": len(violations),
    "violation_rate": round(len(violations) / len(actual), 4),
    "violation_edges": violations,
    "declared_unused_edges": len(declared_unused),
    "declared_unused_list": declared_unused,
    "cycles": len(cycles),
    "largest_cycle_size": max((len(c) for c in cycles), default=0),
    "cycle_members": cycles,
    "fan_in_max": max(fi), "fan_in_median": med_fi,
    "fan_out_max": max(fo), "fan_out_median": med_fo,
    "instability_mean": round(sum(inst) / len(inst), 4),
    "newman_q_file_level": round(q, 4),
    "file_graph": {"nodes_est": len({x for e in fe for x in e}), "edges": m2},
    "dependency_attraction": round(dep_attr, 4),
    "god_modules": god,
    "complexity_concentration_all_modules": round(cc_all, 4),
    "complexity_concentration_named_only": round(cc_named, 4),
}
print(json.dumps(out, indent=1))
