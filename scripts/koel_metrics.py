#!/usr/bin/env python3
"""koel/koel graph-health metrics from data/raw/koel/graph.json.

Repo: https://github.com/koel/koel.git
Pinned SHA: 81a3ca88d727bbe51ccb4054b2a2ff3a796e19a4  (clone date 2026-07-17)

Computes (playbook §4, on the 9-node mapped partition incl. residual `core`):
cycles (SCCs > 1), fan-in/out (max/median, unweighted), mean Martin instability,
dependency attraction, newman_q on the file-level undirected reference graph
under the module partition, complexity concentration via the path-derived
defined-symbol proxy (no public-surface convention in vanilla Laravel; adapter
delta logged in the module map), god modules (fan > 3x median rule), and
contract stability via the path-derived symbol proxy between the two latest
repo-global minor tags (v9.10.0 -> v9.11.0; PSR-4 makes app/**/*.php paths a
1:1 class inventory).

Usage: python3 scripts/koel_metrics.py
"""
import json
import statistics
import subprocess
from collections import defaultdict

g = json.load(open('data/raw/koel/graph.json'))
edges = [tuple(e) for e in g['module_edges']]
nodes = list(g['files_by_module'].keys())

# --- SCC (Tarjan) on the module graph ---
adj = defaultdict(list)
for a, b in edges:
    adj[a].append(b)
index, low, onstk, stk, sccs = {}, {}, set(), [], []
counter = [0]

def strongconnect(v):
    index[v] = low[v] = counter[0]; counter[0] += 1
    stk.append(v); onstk.add(v)
    for w in adj[v]:
        if w not in index:
            strongconnect(w); low[v] = min(low[v], low[w])
        elif w in onstk:
            low[v] = min(low[v], index[w])
    if low[v] == index[v]:
        comp = []
        while True:
            w = stk.pop(); onstk.discard(w); comp.append(w)
            if w == v:
                break
        sccs.append(comp)

for v in nodes:
    if v not in index:
        strongconnect(v)
cycles = [c for c in sccs if len(c) > 1]

# --- fans, instability, attraction (unweighted module edges) ---
fan_out = {n: 0 for n in nodes}
fan_in = {n: 0 for n in nodes}
for a, b in edges:
    fan_out[a] += 1
    fan_in[b] += 1
inst = {n: (fan_out[n] / (fan_in[n] + fan_out[n])) if (fan_in[n] + fan_out[n]) else None
        for n in nodes}
inst_vals = [v for v in inst.values() if v is not None]
med_in = statistics.median(fan_in.values())
med_out = statistics.median(fan_out.values())
god = sorted(n for n in nodes
             if fan_in[n] > 3 * med_in or fan_out[n] > 3 * med_out)

# --- newman_q: file-level undirected graph, deduped pairs, module partition ---
und = set()
for a, b in g['file_edges_directed']:
    und.add(tuple(sorted((a, b))))
# file -> module from files_by_module reconstruction: re-derive via graph edges
# (graph.json stores counts only), so rebuild with the same matcher
import fnmatch
mapj = json.load(open('data/module-maps/koel.json'))

def match_module(p):
    for name in mapj['module_precedence']:
        for gl in mapj['modules'][name]:
            if fnmatch.fnmatch(p, gl) or ('**/' in gl and fnmatch.fnmatch(p, gl.replace('**/', ''))):
                return name
    return None

deg = defaultdict(int)
L = len(und)
intra = defaultdict(int)
degsum = defaultdict(int)
for a, b in und:
    ma, mb = match_module(a), match_module(b)
    deg[a] += 1; deg[b] += 1
    degsum[ma] += 1; degsum[mb] += 1
    if ma == mb:
        intra[ma] += 1
newman_q = sum(intra[m] / L - (degsum[m] / (2 * L)) ** 2 for m in nodes)

attraction = max(fan_in.values()) / len(nodes)

# --- complexity concentration (symbol-surface proxy) ---
surf = g['symbol_surface']
cc = max(surf.values()) / (sum(surf.values()) / len(surf))
named = {k: v for k, v in surf.items() if k != 'core'}
cc_named = max(named.values()) / (sum(named.values()) / len(named))

# --- contract stability: path-derived symbols, two latest minors ---
def symbols(tag):
    out = subprocess.run(['git', 'ls-tree', '-r', '--name-only', tag, 'app/'],
                         cwd='workdir/koel', capture_output=True, text=True, check=True).stdout
    return {p for p in out.splitlines()
            if p.endswith('.php') and p != 'app/Helpers.php'}

prev, new = symbols('v9.10.0'), symbols('v9.11.0')
retained = len(prev & new)
cs = retained / len(prev)

print(json.dumps({
    'cycles': len(cycles),
    'largest_cycle_size': max((len(c) for c in cycles), default=0),
    'cycle_members': sorted(cycles, key=len, reverse=True),
    'fan_in': fan_in, 'fan_out': fan_out,
    'fan_in_max': max(fan_in.values()), 'fan_out_max': max(fan_out.values()),
    'median_fan_in': med_in, 'median_fan_out': med_out,
    'instability': {k: (round(v, 4) if v is not None else None) for k, v in inst.items()},
    'instability_mean': round(sum(inst_vals) / len(inst_vals), 4),
    'god_modules': god,
    'newman_q': round(newman_q, 4),
    'file_graph': {'nodes_with_edges': len(deg), 'undirected_edges': L},
    'dependency_attraction': round(attraction, 4),
    'complexity_concentration': round(cc, 4),
    'complexity_concentration_named_only': round(cc_named, 4),
    'contract_stability': round(cs, 4),
    'contract_stability_detail': {'tags': 'v9.10.0 -> v9.11.0',
                                  'prev_symbols': len(prev), 'new_symbols': len(new),
                                  'retained': retained},
}, indent=1))
