#!/usr/bin/env python3
"""Actual inter-module import graph + Study B graph metrics for elastic/elasticsearch.

Source-level parsing, no build: production Java files are those under
src/main/java, src/main/generated, src/main/generated-src inside a mapped
module directory (nested Gradle subprojects fold into the top-level module),
excluding /qa/, /examples/, /build/ paths.

Import resolution (precision order):
  1. exact FQCN match (filename == top-level type);
  2. static/nested import: strip trailing segments, retry FQCN;
  3. wildcard or package import: package -> module (ambiguous split packages
     counted, not guessed).

Outputs module edges (with import-site counts), degrees, instability, SCC
cycles, Newman Q on the file-level undirected import graph, public-surface
counts (public top-level types per module), and the full cross-module site
list for ISI sampling.

Usage:
  python3 scripts/elasticsearch_graph.py --repo workdir/elasticsearch \
      --map data/module-maps/elasticsearch.json \
      --declared data/raw/elasticsearch/declared.json \
      > data/raw/elasticsearch/graph.json
"""
import argparse
import json
import re
import statistics
import sys
from collections import defaultdict
from pathlib import Path

IMPORT_RE = re.compile(r"^\s*import\s+(static\s+)?([\w.]+(?:\.\*)?)\s*;", re.M)
PUBLIC_TYPE_RE = re.compile(
    r"^public\s+(?:final\s+|abstract\s+|sealed\s+|non-sealed\s+|static\s+|strictfp\s+)*"
    r"(?:class|interface|enum|record|@interface)\s+\w+", re.M)
SRC_ROOTS = ("/src/main/java/", "/src/main/generated/", "/src/main/generated-src/")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--map", required=True)
    ap.add_argument("--declared", required=True)
    args = ap.parse_args()
    repo = Path(args.repo)
    mm = json.loads(Path(args.map).read_text())
    declared = json.loads(Path(args.declared).read_text())
    dirs = {name: globs[0][:-3] for name, globs in mm["modules"].items()}

    # ---- collect production files
    files = {}  # rel -> module
    for mod, d in dirs.items():
        base = repo / d
        if not base.exists():
            continue
        for p in base.rglob("*.java"):
            rel = p.relative_to(repo).as_posix()
            if "/qa/" in rel or "/examples/" in rel or "/build/" in rel:
                continue
            if not any(r in rel for r in SRC_ROOTS):
                continue
            files[rel] = mod

    # ---- FQCN and package indexes
    fqcn = {}     # dotted type name -> rel
    pkg_mods = defaultdict(set)   # package -> modules
    pkg_of = {}
    dup_fqcn = 0
    for rel in files:
        for r in SRC_ROOTS:
            i = rel.find(r)
            if i >= 0:
                dotted = rel[i + len(r):-len(".java")].replace("/", ".")
                break
        if dotted.endswith("module-info") or dotted.endswith("package-info"):
            pkg = dotted.rsplit(".", 1)[0] if "." in dotted else dotted
            pkg_of[rel] = pkg
            continue
        if dotted in fqcn:
            dup_fqcn += 1
        else:
            fqcn[dotted] = rel
        pkg = dotted.rsplit(".", 1)[0] if "." in dotted else ""
        pkg_of[rel] = pkg
        pkg_mods[pkg].add(files[rel])

    split_packages = {p: sorted(ms) for p, ms in pkg_mods.items() if len(ms) > 1}

    # ---- parse imports and resolve
    medges = defaultdict(int)         # (src_mod, dst_mod) -> site count
    file_pairs = set()                # undirected file edges for Newman Q
    sites = []                        # cross-module: (src_rel, dst_mod, import, line_hint)
    ambiguous = 0
    public_types = defaultdict(int)
    for rel, mod in files.items():
        try:
            text = (repo / rel).read_text(errors="replace")
        except OSError:
            continue
        public_types[mod] += len(PUBLIC_TYPE_RE.findall(text))
        for is_static, imp in IMPORT_RE.findall(text):
            if not imp.startswith("org.elasticsearch"):
                continue
            dst_rel = None
            dst_mod = None
            if imp.endswith(".*"):
                base = imp[:-2]
                if base in fqcn:            # nested-class wildcard
                    dst_rel = fqcn[base]
                elif base in pkg_mods:
                    ms = pkg_mods[base]
                    if len(ms) == 1:
                        dst_mod = next(iter(ms))
                    else:
                        ambiguous += 1
                        continue
            else:
                cand = imp
                for _ in range(4):
                    if cand in fqcn:
                        dst_rel = fqcn[cand]
                        break
                    if "." not in cand:
                        break
                    cand = cand.rsplit(".", 1)[0]
                if dst_rel is None:
                    pkg = imp.rsplit(".", 1)[0]
                    if pkg in pkg_mods:
                        ms = pkg_mods[pkg]
                        if len(ms) == 1:
                            dst_mod = next(iter(ms))
                        else:
                            ambiguous += 1
                            continue
            if dst_rel is not None:
                dst_mod = files[dst_rel]
                if dst_rel != rel:
                    file_pairs.add(tuple(sorted((rel, dst_rel))))
            if dst_mod is None:
                continue
            if dst_mod != mod:
                medges[(mod, dst_mod)] += 1
                sites.append((rel, dst_mod, ("static " if is_static else "") + imp))

    mods = sorted(dirs)
    fan_out = {m: len({d for (s, d) in medges if s == m}) for m in mods}
    fan_in = {m: len({s for (s, d) in medges if d == m}) for m in mods}

    # SCC (iterative Tarjan)
    adj = defaultdict(set)
    for (s, d) in medges:
        adj[s].add(d)
    index, low, onstk, sccs = {}, {}, set(), []
    counter = [0]
    for root in mods:
        if root in index:
            continue
        stack = [(root, iter(adj[root]))]
        callstk = [root]
        index[root] = low[root] = counter[0]; counter[0] += 1
        onstk.add(root)
        path = [root]
        while stack:
            v, it = stack[-1]
            advanced = False
            for w in it:
                if w not in index:
                    index[w] = low[w] = counter[0]; counter[0] += 1
                    onstk.add(w); path.append(w)
                    stack.append((w, iter(adj[w])))
                    advanced = True
                    break
                elif w in onstk:
                    low[v] = min(low[v], index[w])
            if advanced:
                continue
            stack.pop()
            if stack:
                pv = stack[-1][0]
                low[pv] = min(low[pv], low[v])
            if low[v] == index[v]:
                comp = []
                while True:
                    w = path.pop()
                    onstk.discard(w)
                    comp.append(w)
                    if w == v:
                        break
                sccs.append(comp)
    cycles = [c for c in sccs if len(c) > 1]

    # Newman Q on file-level undirected graph
    deg = defaultdict(int)
    intra = defaultdict(int)
    dsum = defaultdict(int)
    for a, b in file_pairs:
        deg[a] += 1; deg[b] += 1
    M = len(file_pairs)
    for a, b in file_pairs:
        if files[a] == files[b]:
            intra[files[a]] += 1
    for f, dg in deg.items():
        dsum[files[f]] += dg
    q = None
    if M:
        q = round(sum(intra[m] / M - (dsum[m] / (2 * M)) ** 2 for m in mods), 4)

    # declared-vs-actual
    decl_edges = {(e["from"], e["to"]) for e in declared["gradle_edges"]}
    decl_cfg = {(e["from"], e["to"]): e["configs"] for e in declared["gradle_edges"]}
    actual_edges = set(medges)
    violations = sorted(actual_edges - decl_edges)
    unused = sorted(decl_edges - actual_edges)

    # transitive closure of declared (for the guarded/transitive variant)
    tadj = defaultdict(set)
    for (s, d) in decl_edges:
        tadj[s].add(d)
    def reach(s):
        seen, todo = set(), [s]
        while todo:
            v = todo.pop()
            for w in tadj[v]:
                if w not in seen:
                    seen.add(w); todo.append(w)
        return seen
    reach_cache = {m: reach(m) for m in mods}
    viol_in_transitive = [v for v in violations if v[1] in reach_cache[v[0]]]

    inst = {}
    for m in mods:
        ce, ca = fan_out[m], fan_in[m]
        inst[m] = round(ce / (ca + ce), 4) if (ca + ce) else None
    inst_vals = [v for v in inst.values() if v is not None]

    med_fi = statistics.median([fan_in[m] for m in mods])
    med_fo = statistics.median([fan_out[m] for m in mods])
    god = sorted(m for m in mods
                 if (med_fi and fan_in[m] > 3 * med_fi) or (med_fo and fan_out[m] > 3 * med_fo))

    surf = [public_types[m] for m in mods]
    report = {
        "files_parsed": len(files),
        "duplicate_fqcn": dup_fqcn,
        "split_packages": split_packages,
        "ambiguous_import_sites_skipped": ambiguous,
        "module_edges": [{"from": s, "to": d, "sites": n}
                         for (s, d), n in sorted(medges.items())],
        "edges_actual": len(actual_edges),
        "edges_declared": len(decl_edges),
        "violations": violations,
        "violation_count": len(violations),
        "violation_rate": round(len(violations) / len(actual_edges), 4) if actual_edges else None,
        "violations_in_declared_transitive": len(viol_in_transitive),
        "violations_transitive_list": viol_in_transitive,
        "declared_unused_edges": len(unused),
        "declared_unused_list": unused,
        "declared_configs": {f"{s} -> {d}": c for (s, d), c in sorted(decl_cfg.items())},
        "fan_in": fan_in, "fan_out": fan_out,
        "fan_in_median": med_fi, "fan_out_median": med_fo,
        "fan_in_max": max(fan_in.values()), "fan_out_max": max(fan_out.values()),
        "dependency_attraction": round(max(fan_in.values()) / len(mods), 4),
        "instability_mean": round(sum(inst_vals) / len(inst_vals), 4) if inst_vals else None,
        "cycles": len(cycles),
        "largest_cycle_size": max((len(c) for c in cycles), default=0),
        "cycle_members": [sorted(c) for c in cycles],
        "newman_q": q,
        "file_pairs_undirected": M,
        "god_modules": god,
        "public_types_per_module": dict(sorted(public_types.items())),
        "complexity_concentration": round(max(surf) / (sum(surf) / len(surf)), 4) if surf else None,
        "cross_module_sites_count": len(sites),
        "cross_module_sites": [{"file": f, "target": t, "import": i} for f, t, i in sites],
    }
    json.dump(report, sys.stdout, indent=1)


if __name__ == "__main__":
    main()
