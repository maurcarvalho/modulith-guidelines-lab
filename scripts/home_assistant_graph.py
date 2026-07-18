#!/usr/bin/env python3
"""home-assistant/core actual import graph via grimp (Phase 3, group A).

Repo: https://github.com/home-assistant/core.git
Pinned SHA: 57c3b9fc31a609ae1d4028f412b127fd492d6e49 (clone date 2026-07-17)

Builds the grimp graph of the `homeassistant` package at the pinned SHA, twice
(with and without TYPE_CHECKING imports; hassfest ignores TYPE_CHECKING blocks,
so the diff annotates typechecking-only edges), collapses it through the frozen
module map (data/module-maps/home-assistant.json: 1,355 named integrations,
residual `core`), and writes data/raw/home-assistant/graph.json with:
  - named->named module edges (site counts, per-site import details for ISI,
    typechecking_only flag)
  - residual core in/out edge counts (annotation only, not in the named graph)
  - newman_q on the file-level (python-module-level) undirected deduped
    reference graph under the module partition (named + residual community)

Run from the lab root with python3.13 (grimp 3.15 pin, scripts/ENVIRONMENT.md):
  python3.13 scripts/home_assistant_graph.py
"""
import json
import sys
from collections import defaultdict

sys.path.insert(0, "workdir/home-assistant")
import grimp  # noqa: E402

MAP = "data/module-maps/home-assistant.json"
OUT = "data/raw/home-assistant/graph.json"

mm = json.load(open(MAP))
residual = mm["residual"]
named = set(mm["modules"]) - {residual}


def study_module(pymod):
    """Collapse a python module name to a study module (or None = excluded)."""
    parts = pymod.split(".")
    if parts[0] != "homeassistant":
        return None
    if len(parts) >= 2 and parts[1] == "generated":
        return None  # excluded (generated registries, map exclude list)
    if len(parts) >= 3 and parts[1] == "components":
        d = parts[2]
        if d in named:
            return d
        return None  # virtual integration dirs: excluded from the map
    return residual  # runtime kernel incl. components/__init__.py


def collapse(graph):
    """Return (module_edges sites dict, file_edge_set, node->module)."""
    medges = defaultdict(int)
    fedges = set()
    node_mod = {}
    for m in graph.modules:
        node_mod[m] = study_module(m)
    for importer in graph.modules:
        src = node_mod[importer]
        for imported in graph.find_modules_directly_imported_by(importer):
            if imported not in node_mod:
                continue
            dst = node_mod[imported]
            if src is None or dst is None:
                continue
            fedges.add(frozenset((importer, imported)))
            if src != dst:
                medges[(src, dst)] += 1
    return medges, fedges, node_mod


print("building grimp graph (typechecking imports included)...", file=sys.stderr)
g = grimp.build_graph("homeassistant", include_external_packages=False,
                      cache_dir="workdir/home-assistant/.grimp_cache")
print("building grimp graph (typechecking imports excluded)...", file=sys.stderr)
g_ntc = grimp.build_graph("homeassistant", include_external_packages=False,
                          exclude_type_checking_imports=True,
                          cache_dir="workdir/home-assistant/.grimp_cache_ntc")

medges, fedges, node_mod = collapse(g)
medges_ntc, _, _ = collapse(g_ntc)

# named->named edges with per-site details (for violations + ISI sampling)
edge_records = []
core_in = core_out = 0
site_details = defaultdict(list)
for importer in g.modules:
    src = node_mod.get(importer)
    if src is None:
        continue
    for imported in g.find_modules_directly_imported_by(importer):
        dst = node_mod.get(imported)
        if dst is None or src == dst:
            continue
        if src in named and dst in named:
            for det in g.get_import_details(importer=importer, imported=imported):
                site_details[(src, dst)].append({
                    "importer": det["importer"],
                    "line_number": det["line_number"],
                    "line_contents": det["line_contents"],
                })

for (src, dst), n in medges.items():
    if src == residual and dst in named:
        core_out += 1
        continue
    if dst == residual and src in named:
        core_in += 1
        continue
    if src in named and dst in named:
        edge_records.append({
            "src": src, "dst": dst,
            "py_module_imports": n,
            "sites": len(site_details[(src, dst)]),
            "typechecking_only": (src, dst) not in medges_ntc,
            "details": site_details[(src, dst)],
        })

# newman_q: file-level undirected deduped graph, partition = named + residual
deg = defaultdict(int)
comm_internal = defaultdict(int)  # edges fully inside one community
comm_deg = defaultdict(int)
m_edges = 0
for e in fedges:
    pair = tuple(e)
    if len(pair) == 1:  # self edge (module importing itself) - skip
        continue
    a, b = pair
    ca, cb = node_mod[a], node_mod[b]
    m_edges += 1
    comm_deg[ca] += 1
    comm_deg[cb] += 1
    if ca == cb:
        comm_internal[ca] += 1
q = 0.0
for c in set(comm_deg) | set(comm_internal):
    q += comm_internal[c] / m_edges - (comm_deg[c] / (2 * m_edges)) ** 2

out = {
    "repo": "home-assistant/core",
    "url": "https://github.com/home-assistant/core.git",
    "sha": "57c3b9fc31a609ae1d4028f412b127fd492d6e49",
    "clone_date": "2026-07-17",
    "tool": f"grimp {grimp.__version__}",
    "py_modules_total": len(g.modules),
    "py_modules_mapped": sum(1 for v in node_mod.values() if v is not None),
    "file_level_edges_internal": m_edges,
    "named_module_edges": len(edge_records),
    "residual_core_fan": {"edges_named_to_core": core_in,
                          "edges_core_to_named": core_out},
    "newman_q_file_level": round(q, 4),
    "edges": edge_records,
}
json.dump(out, open(OUT, "w"), indent=1)
print(json.dumps({k: v for k, v in out.items() if k != "edges"}, indent=2))
