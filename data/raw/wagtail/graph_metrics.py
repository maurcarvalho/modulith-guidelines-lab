#!/usr/bin/env python3
"""Pilot: wagtail module-graph extraction + metrics.

Usage: python3 graph_metrics.py <repo_dir> <out_json>
Builds the grimp import graph for the `wagtail` package, collapses it to the
frozen module map (data/module-maps/wagtail.md), computes graph metrics.
"""

import json
import sys

import grimp
import networkx as nx

REPO = sys.argv[1]
OUT = sys.argv[2]

sys.path.insert(0, REPO)

# Frozen module map: python-package prefix -> module name.
# Longest-prefix match; anything under wagtail.* not matched falls to "core".
PREFIXES = {
    "wagtail.admin": "admin",
    "wagtail.api": "api",
    "wagtail.documents": "documents",
    "wagtail.embeds": "embeds",
    "wagtail.images": "images",
    "wagtail.locales": "locales",
    "wagtail.search": "search",
    "wagtail.sites": "sites",
    "wagtail.snippets": "snippets",
    "wagtail.users": "users",
    "wagtail.utils": "utils",
    "wagtail.contrib.forms": "contrib.forms",
    "wagtail.contrib.frontend_cache": "contrib.frontend_cache",
    "wagtail.contrib.legacy": "contrib.legacy",
    "wagtail.contrib.redirects": "contrib.redirects",
    "wagtail.contrib.routable_page": "contrib.routable_page",
    "wagtail.contrib.search_promotions": "contrib.search_promotions",
    "wagtail.contrib.settings": "contrib.settings",
    "wagtail.contrib.simple_translation": "contrib.simple_translation",
    "wagtail.contrib.sitemaps": "contrib.sitemaps",
    "wagtail.contrib.styleguide": "contrib.styleguide",
    "wagtail.contrib.table_block": "contrib.table_block",
    "wagtail.contrib.typed_table_block": "contrib.typed_table_block",
}
EXCLUDED_PREFIXES = ("wagtail.test", "wagtail.project_template")
ALL_MODULES = sorted(set(PREFIXES.values()) | {"core"})


def module_of(pymod: str):
    if any(pymod == p or pymod.startswith(p + ".") for p in EXCLUDED_PREFIXES):
        return None
    # tests policy: exclude test modules inside apps
    parts = pymod.split(".")
    if any(p in ("tests", "test_utils") or p.startswith("test_") for p in parts[1:]):
        return None
    best = None
    for prefix, name in PREFIXES.items():
        if pymod == prefix or pymod.startswith(prefix + "."):
            if best is None or len(prefix) > len(best[0]):
                best = (prefix, name)
    if best:
        return best[1]
    if pymod == "wagtail" or pymod.startswith("wagtail."):
        return "core"
    return None


graph = grimp.build_graph("wagtail")

file_edges = 0
edge_weights = {}
for importer in graph.modules:
    m_from = module_of(importer)
    if m_from is None:
        continue
    for imported in graph.find_modules_directly_imported_by(importer):
        m_to = module_of(imported)
        if m_to is None or m_to == m_from:
            continue
        file_edges += 1
        edge_weights[(m_from, m_to)] = edge_weights.get((m_from, m_to), 0) + 1

G = nx.DiGraph()
G.add_nodes_from(ALL_MODULES)
for (a, b), w in edge_weights.items():
    G.add_edge(a, b, weight=w)

edges_actual = G.number_of_edges()
n = G.number_of_nodes()

fan_in = {m: G.in_degree(m) for m in G.nodes}
fan_out = {m: G.out_degree(m) for m in G.nodes}


def median(vals):
    s = sorted(vals)
    k = len(s)
    return (s[k // 2] if k % 2 else (s[k // 2 - 1] + s[k // 2]) / 2)


# Martin instability per module: I = Ce / (Ca + Ce); modules with Ca+Ce=0 skipped
inst = {}
for m in G.nodes:
    ca, ce = fan_in[m], fan_out[m]
    if ca + ce:
        inst[m] = ce / (ca + ce)

# cycles: SCCs with > 1 module
sccs = [c for c in nx.strongly_connected_components(G) if len(c) > 1]

# Newman modularity on the module-map partition of the *file-level* graph
# collapsed... partition == nodes themselves would be degenerate at module level;
# use the file-level graph with files grouped into modules (undirected, weighted).
FG = nx.Graph()
for importer in graph.modules:
    m_from = module_of(importer)
    if m_from is None:
        continue
    FG.add_node(importer, mod=m_from)
    for imported in graph.find_modules_directly_imported_by(importer):
        m_to = module_of(imported)
        if m_to is None:
            continue
        FG.add_node(imported, mod=m_to)
        if imported != importer:
            FG.add_edge(importer, imported)
communities = {}
for node, data in FG.nodes(data=True):
    communities.setdefault(data["mod"], set()).add(node)
newman_q = nx.community.modularity(FG, communities.values())

med_in, med_out = median(fan_in.values()), median(fan_out.values())
god = sorted(
    m for m in G.nodes
    if (med_in and fan_in[m] > 3 * med_in) or (med_out and fan_out[m] > 3 * med_out)
)

dependency_attraction = max(fan_in.values()) / n

result = {
    "modules": ALL_MODULES,
    "module_count": n,
    "edges_actual": edges_actual,
    "file_level_cross_module_import_pairs": file_edges,
    "edge_list": sorted([f"{a}->{b} ({w})" for (a, b), w in edge_weights.items()]),
    "fan_in": fan_in,
    "fan_out": fan_out,
    "fan_in_max": max(fan_in.values()),
    "fan_in_median": med_in,
    "fan_out_max": max(fan_out.values()),
    "fan_out_median": med_out,
    "instability": {k: round(v, 3) for k, v in inst.items()},
    "instability_mean": round(sum(inst.values()) / len(inst), 4),
    "cycles": len(sccs),
    "largest_cycle_size": max((len(c) for c in sccs), default=0),
    "scc_members": [sorted(c) for c in sorted(sccs, key=len, reverse=True)],
    "newman_q_file_graph_map_partition": round(newman_q, 4),
    "dependency_attraction": round(dependency_attraction, 4),
    "god_modules": god,
    "grimp_module_count_file_level": len(
        [m for m in graph.modules if module_of(m)]
    ),
}
with open(OUT, "w") as f:
    json.dump(result, f, indent=2)
print(json.dumps({k: result[k] for k in (
    "module_count", "edges_actual", "fan_in_max", "fan_in_median", "fan_out_max",
    "fan_out_median", "instability_mean", "cycles", "largest_cycle_size",
    "newman_q_file_graph_map_partition", "dependency_attraction", "god_modules",
)}, indent=2))
