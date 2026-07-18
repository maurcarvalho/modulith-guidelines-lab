#!/usr/bin/env python3
"""Graph-health metrics for plausible/analytics from plausible_graph.py outputs.

Operational definitions per MEASUREMENT_PLAYBOOK.md §4: unweighted module-level
edges for fan/instability/attraction; newman_q on the file-level reference graph
(undirected, deduped pairs) under the module partition; god_modules when module
count >= 8 and median fan >= 1; complexity_concentration from the path-derived
public-`def` surface (adapter delta: Elixir has no machine-readable public
surface; Phoenix context entry modules, exactly-two-segment names, proxy the
API for api_boundary_ratio).

Run from the lab root: python3.13 scripts/plausible_metrics.py
"""
import json
import statistics

import networkx as nx

g = json.load(open("data/raw/plausible/graph.json"))
nodes = g["nodes"]
G = nx.DiGraph()
G.add_nodes_from(nodes)
for e in g["edges"]:
    G.add_edge(e["src"], e["tgt"])

fi = {n: G.in_degree(n) for n in nodes}
fo = {n: G.out_degree(n) for n in nodes}
med_fi = statistics.median(fi.values())
med_fo = statistics.median(fo.values())

sccs = [sorted(c) for c in nx.strongly_connected_components(G) if len(c) > 1]
H = G.subgraph([n for n in nodes if n != "core"])
sccs_named = [sorted(c) for c in nx.strongly_connected_components(H) if len(c) > 1]

# Martin instability, mean over nodes with nonzero degree
inst = [fo[n] / (fi[n] + fo[n]) for n in nodes if fi[n] + fo[n] > 0]

dep_attr = max(fi.values()) / len(nodes)

god = sorted([n for n in nodes if fi[n] > 3 * med_fi or fo[n] > 3 * med_fo])

# newman_q on the file-level reference graph under the module partition
owners = dict(l.rstrip("\n").split("\t") for l in open("data/raw/plausible/file_owners.tsv"))
F = nx.Graph()
F.add_nodes_from(owners)
for l in open("data/raw/plausible/file_edges.tsv"):
    a, b = l.rstrip("\n").split("\t")
    F.add_edge(a, b)
part = {}
for f, o in owners.items():
    part.setdefault(o, set()).add(f)
q = nx.community.modularity(F, part.values())

# complexity concentration (public-def surface proxy)
surf = g["public_surface_pubdef_counts"]
cc_all = max(surf.values()) / (sum(surf.values()) / len(surf))
named_surf = {k: v for k, v in surf.items() if k != "core"}
cc_named = max(named_surf.values()) / (sum(named_surf.values()) / len(named_surf))

abr = g["api_boundary"]["contract_sites"] / g["api_boundary"]["total_sites"]

out = {
    "edges_actual": g["edge_count"],
    "site_count": g["site_count"],
    "cycles": len(sccs),
    "largest_cycle_size": max((len(c) for c in sccs), default=0),
    "cycles_named_only": len(sccs_named),
    "largest_cycle_named_only": max((len(c) for c in sccs_named), default=0),
    "scc_members": sccs,
    "scc_members_named_only": sccs_named,
    "fan_in": fi, "fan_out": fo,
    "fan_in_max": max(fi.values()), "fan_in_median": med_fi,
    "fan_out_max": max(fo.values()), "fan_out_median": med_fo,
    "instability_mean": round(sum(inst) / len(inst), 4),
    "instability_nodes": len(inst),
    "dependency_attraction": round(dep_attr, 4),
    "god_modules": god,
    "newman_q": round(q, 4),
    "file_graph": {"nodes": F.number_of_nodes(), "edges": F.number_of_edges()},
    "complexity_concentration_all": round(cc_all, 4),
    "complexity_concentration_named_only": round(cc_named, 4),
    "largest_surface_module": max(surf, key=surf.get),
    "largest_surface_named": max(named_surf, key=named_surf.get),
    "api_boundary_ratio": round(abr, 4),
    "entry_modules": g["entry_modules"],
}
with open("data/raw/plausible/graph_metrics.json", "w") as f:
    json.dump(out, f, indent=1)
print(json.dumps(out, indent=1))
