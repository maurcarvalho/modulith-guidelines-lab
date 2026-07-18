#!/usr/bin/env python3
"""Actual import graph + graph-health metrics for ietf-tools/datatracker.

Repo: https://github.com/ietf-tools/datatracker.git
SHA: a828b395dd0c275ae2b1e9ab6ac4e0343f7708d0 (cloned 2026-07-17, group C control)

Builds the file-level import graph of the `ietf` package with grimp (the
import-linter engine, tool-resolved precision), maps every Python module to
the frozen module map (data/module-maps/datatracker.json: 33 named Django
apps + residual ietf-root), excludes test and migration modules per the
canonical exclusion list, and emits:
  - data/raw/datatracker/graph.json   (module nodes, collapsed edges, metrics)
  - data/raw/datatracker/sites.jsonl  (every cross-module import site, for ISI)

Run from the lab root:
    python3 scripts/datatracker_graph.py
"""
import json
import re
import sys
from collections import defaultdict

REPO = "workdir/datatracker"
MAP = "data/module-maps/datatracker.json"
OUT_GRAPH = "data/raw/datatracker/graph.json"
OUT_SITES = "data/raw/datatracker/sites.jsonl"

SECR_APPS = {"announcement", "meetings", "rolodex", "telechat"}
TEST_RE = re.compile(r"^(tests|tests_.*|test_.*|.*_tests|factories)$")

mm = json.load(open(MAP))
NAMED = set(mm["modules"]) - {"ietf-root"}
PLAIN_APPS = {n for n in NAMED if not n.startswith("secr-")}
RESIDUAL = mm["residual"]  # "ietf-root"


def owner(dotted):
    """Map a dotted python module name to a frozen-map module (or None=excluded)."""
    parts = dotted.split(".")
    assert parts[0] == "ietf"
    # canonical exclusions: migrations (generated) and test modules
    if "migrations" in parts[1:]:
        return None
    if any(TEST_RE.match(p) for p in parts[1:]):
        return None
    if len(parts) == 1:
        return RESIDUAL
    if parts[1] == "secr":
        if len(parts) >= 3 and parts[2] in SECR_APPS:
            return "secr-" + parts[2]
        return RESIDUAL
    if parts[1] in PLAIN_APPS:
        return parts[1]
    return RESIDUAL


COOKIES_INIT = REPO + "/ietf/cookies/__init__.py"


def main():
    sys.path.insert(0, REPO)
    import grimp
    # Tooling workaround (logged in commands.sh + metrics caveats): grimp's rust
    # scanner (3.13/3.15) panics on the PEP 263 "# coding: latin-1" declaration in
    # ietf/cookies/__init__.py (TypeError in the codec call, import_scanning.rs:130).
    # The file contains ONLY two comment lines and zero imports, so removing the
    # coding line for the scan cannot change the graph. Restored afterwards.
    orig = open(COOKIES_INIT, "rb").read()
    try:
        patched = orig.replace(b"# coding: latin-1", b"# coding line removed for grimp scan")
        open(COOKIES_INIT, "wb").write(patched)
        g = grimp.build_graph("ietf", include_external_packages=False)
    finally:
        open(COOKIES_INIT, "wb").write(orig)

    file_owner = {}
    for m in g.modules:
        o = owner(m)
        if o is not None:
            file_owner[m] = o

    # File-level directed edges among kept modules; module collapse w/ site counts
    mod_edges = defaultdict(int)          # (src_mod, dst_mod) -> import count
    file_pairs = set()                    # undirected deduped file pairs (newman_q)
    sites = []
    for imp_er in file_owner:
        for imp_ed in g.find_modules_directly_imported_by(imp_er):
            if imp_ed not in file_owner:
                continue
            mo_er, mo_ed = file_owner[imp_er], file_owner[imp_ed]
            if imp_er != imp_ed:
                file_pairs.add(tuple(sorted((imp_er, imp_ed))))
            if mo_er != mo_ed:
                mod_edges[(mo_er, mo_ed)] += 1
                for d in g.get_import_details(importer=imp_er, imported=imp_ed):
                    sites.append({
                        "importer_module": mo_er, "imported_module": mo_ed,
                        "importer_file": imp_er.replace(".", "/") + ".py",
                        "imported": imp_ed, "line": d["line_number"],
                        "line_contents": d["line_contents"],
                    })

    nodes = sorted(set(file_owner.values()))
    edges = sorted(mod_edges)  # unweighted module edges (canonical)

    # Fan-in / fan-out / instability / attraction on unweighted module edges
    fan_in = {n: 0 for n in nodes}
    fan_out = {n: 0 for n in nodes}
    for s, d in edges:
        fan_out[s] += 1
        fan_in[d] += 1

    def median(xs):
        xs = sorted(xs)
        k = len(xs)
        return (xs[k // 2 - 1] + xs[k // 2]) / 2 if k % 2 == 0 else xs[k // 2]

    inst = {n: fan_out[n] / (fan_in[n] + fan_out[n])
            for n in nodes if fan_in[n] + fan_out[n] > 0}
    attraction = max(fan_in.values()) / len(nodes)

    # SCCs (iterative Tarjan) on the module graph
    adj = defaultdict(list)
    for s, d in edges:
        adj[s].append(d)
    index, low, onstk, stack, sccs = {}, {}, set(), [], []
    counter = [0]
    for root in nodes:
        if root in index:
            continue
        work = [(root, 0)]
        while work:
            v, pi = work.pop()
            if pi == 0:
                index[v] = low[v] = counter[0]; counter[0] += 1
                stack.append(v); onstk.add(v)
            recurse = False
            for i in range(pi, len(adj[v])):
                w = adj[v][i]
                if w not in index:
                    work.append((v, i + 1)); work.append((w, 0)); recurse = True
                    break
                elif w in onstk:
                    low[v] = min(low[v], index[w])
            if not recurse:
                if low[v] == index[v]:
                    scc = []
                    while True:
                        w = stack.pop(); onstk.discard(w); scc.append(w)
                        if w == v:
                            break
                    sccs.append(scc)
                if work:
                    parent = work[-1][0]
                    low[parent] = min(low[parent], low[v])
    cycles = [sorted(s) for s in sccs if len(s) > 1]

    # newman_q on the file-level undirected graph under the module partition
    m_edges = len(file_pairs)
    intra = defaultdict(int)
    deg = defaultdict(int)
    for a, b in file_pairs:
        ca, cb = file_owner[a], file_owner[b]
        deg[ca] += 1; deg[cb] += 1
        if ca == cb:
            intra[ca] += 1
    newman_q = sum(intra[c] / m_edges - (deg[c] / (2 * m_edges)) ** 2
                   for c in nodes)

    med_fan = median(list(fan_in.values()))  # for god-module rule context
    god = sorted(n for n in nodes
                 if fan_in[n] > 3 * median(list(fan_in.values()))
                 or fan_out[n] > 3 * median(list(fan_out.values())))

    out = {
        "repo": "ietf-tools/datatracker",
        "sha": "a828b395dd0c275ae2b1e9ab6ac4e0343f7708d0",
        "tool": "grimp " + grimp.__version__,
        "python_files_kept": len(file_owner),
        "nodes": len(nodes),
        "node_list": nodes,
        "edges_unweighted": len(edges),
        "edge_list": [[s, d, mod_edges[(s, d)]] for s, d in edges],
        "cross_module_import_sites": len(sites),
        "fan_in": fan_in, "fan_out": fan_out,
        "median_fan_in": median(list(fan_in.values())),
        "median_fan_out": median(list(fan_out.values())),
        "max_fan_in": max(fan_in.values()), "max_fan_out": max(fan_out.values()),
        "instability_mean": round(sum(inst.values()) / len(inst), 4),
        "instability_nodes": len(inst),
        "dependency_attraction": round(attraction, 4),
        "cycles": len(cycles),
        "largest_cycle_size": max((len(c) for c in cycles), default=0),
        "cycle_members": cycles,
        "newman_q": round(newman_q, 4),
        "newman_q_file_nodes": len(file_owner),
        "newman_q_file_edges": m_edges,
        "god_modules_raw": god,
        "median_fan_in_for_god_rule": med_fan,
    }
    json.dump(out, open(OUT_GRAPH, "w"), indent=1)
    with open(OUT_SITES, "w") as f:
        for s in sites:
            f.write(json.dumps(s) + "\n")
    print(json.dumps({k: out[k] for k in
                      ["python_files_kept", "nodes", "edges_unweighted",
                       "cross_module_import_sites", "median_fan_in", "median_fan_out",
                       "max_fan_in", "max_fan_out", "instability_mean",
                       "dependency_attraction", "cycles", "largest_cycle_size",
                       "newman_q", "god_modules_raw"]}, indent=1))


if __name__ == "__main__":
    main()
