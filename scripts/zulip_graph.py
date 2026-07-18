#!/usr/bin/env python3.13
"""zulip/zulip actual import graph on the frozen module partition.

Repo: https://github.com/zulip/zulip.git
Pinned SHA: 7b3d58146f52c752c5d8cde3bd4e9ed0cd6daed0  (clone date 2026-07-17)
Map: data/module-maps/zulip.json (5 named apps + zerver-core residual).

Builds the grimp fine-grained import graph over the seven top-level packages
(analytics, confirmation, corporate, pgroonga, zerver, zilencer, zproject),
drops test/migration files per the canonical exclusion list, collapses to the
6-node partition (zerver+zproject -> zerver-core residual), and emits:
  - module-level directed edges (unweighted canonical + site weights)
  - per-edge import-site details (for ISI pair weighting)
  - SCC cycles, fan-in/out, Martin instability, dependency attraction
  - newman_q on the file-level undirected deduped reference graph
  - per-module defined-symbol surface (top-level def/class; proxy, logged)

Run from the lab root: python3.13 scripts/zulip_graph.py > data/raw/zulip/graph.json
"""
import ast
import json
import os
import sys
from collections import defaultdict

REPO = "workdir/zulip"
PKGS = ["analytics", "confirmation", "corporate", "pgroonga", "zerver", "zilencer", "zproject"]
PARTITION = {
    "analytics": "analytics", "confirmation": "confirmation", "corporate": "corporate",
    "pgroonga": "pgroonga", "zilencer": "zilencer",
    "zerver": "zerver-core", "zproject": "zerver-core",
}
NAMED = ["analytics", "confirmation", "corporate", "pgroonga", "zilencer"]


def excluded(pymod):
    """Canonical exclusion list (module-map JSON): tests, migrations, fixtures."""
    parts = pymod.split(".")
    if "migrations" in parts or "fixtures" in parts:
        return True
    if "tests" in parts or "transaction_tests" in parts:
        return True
    if parts[-1].startswith("test_") or parts[-1] == "conftest":
        return True
    # zerver/lib/test_* are test helpers (test_classes, test_helpers, test_console_output)
    return False


def mod_of(pymod):
    return PARTITION[pymod.split(".")[0]]


def main():
    sys.path.insert(0, os.path.abspath(REPO))
    import grimp
    g = grimp.build_graph(*PKGS, include_external_packages=False)

    files = [m for m in g.modules if not excluded(m)]
    fileset = set(files)

    edge_sites = defaultdict(list)   # (src_module, dst_module) -> [import detail]
    file_edges = set()               # undirected deduped file pairs (newman_q)
    for imp in files:
        for imported in g.find_modules_directly_imported_by(imp):
            if imported not in fileset:
                continue
            a, b = mod_of(imp), mod_of(imported)
            file_edges.add(tuple(sorted((imp, imported))))
            if a != b:
                for d in g.get_import_details(importer=imp, imported=imported):
                    edge_sites[(a, b)].append(
                        {"importer": imp, "imported": imported,
                         "line": d["line_number"], "stmt": d["line_contents"]})
                if not g.get_import_details(importer=imp, imported=imported):
                    edge_sites[(a, b)].append(
                        {"importer": imp, "imported": imported, "line": None, "stmt": None})

    modules = sorted(set(PARTITION.values()))
    edges = sorted(edge_sites)  # unweighted canonical module edges

    # fan / instability / attraction (unweighted module-level)
    fan_in = {m: 0 for m in modules}
    fan_out = {m: 0 for m in modules}
    for a, b in edges:
        fan_out[a] += 1
        fan_in[b] += 1
    inst = {m: (fan_out[m] / (fan_in[m] + fan_out[m])) if fan_in[m] + fan_out[m] else None
            for m in modules}
    inst_vals = [v for v in inst.values() if v is not None]

    # SCC (Tarjan) on module graph
    adj = defaultdict(set)
    for a, b in edges:
        adj[a].add(b)
    index, low, on, st, sccs = {}, {}, set(), [], []
    counter = [0]

    def strong(v):
        index[v] = low[v] = counter[0]; counter[0] += 1
        st.append(v); on.add(v)
        for w in adj[v]:
            if w not in index:
                strong(w); low[v] = min(low[v], low[w])
            elif w in on:
                low[v] = min(low[v], index[w])
        if low[v] == index[v]:
            comp = []
            while True:
                w = st.pop(); on.discard(w); comp.append(w)
                if w == v:
                    break
            sccs.append(comp)

    for v in modules:
        if v not in index:
            strong(v)
    cycles = [sorted(c) for c in sccs if len(c) > 1]

    # newman_q on file-level undirected deduped graph under the partition
    deg = defaultdict(int)
    m_edges = len(file_edges)
    intra = defaultdict(int)
    for u, v in file_edges:
        deg[u] += 1; deg[v] += 1
        if mod_of(u) == mod_of(v):
            intra[mod_of(u)] += 1
    deg_by_mod = defaultdict(int)
    for f, d in deg.items():
        deg_by_mod[mod_of(f)] += d
    q = sum(intra[m] / m_edges - (deg_by_mod[m] / (2 * m_edges)) ** 2 for m in modules)

    # defined-symbol surface proxy (top-level def/class per module)
    surface = defaultdict(int)
    for pkg in PKGS:
        for root, dirs, fnames in os.walk(os.path.join(REPO, pkg)):
            dirs[:] = [d for d in dirs if d not in
                       ("migrations", "tests", "transaction_tests", "fixtures", "__pycache__")]
            for fn in fnames:
                if not fn.endswith(".py") or fn.startswith("test_") or fn == "conftest.py":
                    continue
                p = os.path.join(root, fn)
                try:
                    tree = ast.parse(open(p, encoding="utf-8").read())
                except SyntaxError:
                    continue
                n = sum(1 for node in tree.body
                        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)))
                surface[PARTITION[pkg]] += n

    out = {
        "modules": modules,
        "named_modules": NAMED,
        "residual": "zerver-core",
        "file_nodes": len(files),
        "file_nodes_by_module": {m: sum(1 for f in files if mod_of(f) == m) for m in modules},
        "file_edges_undirected_deduped": m_edges,
        "module_edges": [[a, b, len(edge_sites[(a, b)])] for a, b in edges],
        "edges_actual_unweighted": len(edges),
        "fan_in": fan_in, "fan_out": fan_out,
        "instability": {m: (round(v, 4) if v is not None else None) for m, v in inst.items()},
        "instability_mean": round(sum(inst_vals) / len(inst_vals), 4) if inst_vals else None,
        "dependency_attraction": round(max(fan_in.values()) / len(modules), 4),
        "cycles": cycles,
        "newman_q": round(q, 4),
        "symbol_surface": dict(surface),
        "edge_sites": {f"{a}->{b}": edge_sites[(a, b)] for a, b in edges},
    }
    json.dump(out, sys.stdout, indent=2)


if __name__ == "__main__":
    main()
