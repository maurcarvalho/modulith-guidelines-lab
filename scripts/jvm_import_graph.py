#!/usr/bin/env python3
"""Source-level Java/Kotlin inter-module dependency graph (no build required).

Reads the canonical module-map JSON (data/module-maps/<repo>.json), parses
`import` statements from main source files, resolves imports under the given
base package to files/modules, and additionally detects same-package
references (Java needs no import inside a package) via a word-boundary scan
of sibling top-level type names.

Outputs a JSON report with: module edges (with reference-site counts),
fan-in/fan-out, Martin instability, SCC cycles, and Newman modularity Q of
the undirected file-level reference graph under the module partition.

Usage:
  python3 scripts/jvm_import_graph.py --repo workdir/<name> \
      --map data/module-maps/<name>.json --base-pkg example \
      [--main-glob src/main/java]
"""
import argparse
import fnmatch
import json
import re
import statistics
import sys
from collections import defaultdict
from pathlib import Path

IMPORT_RE = re.compile(r"^\s*import\s+(?:static\s+)?([\w.]+(?:\.\*)?)\s*;", re.M)


def match_module(relpath, modules):
    for name, globs in modules.items():
        for g in globs:
            if fnmatch.fnmatch(relpath, g):
                return name
    return None


def strip_comments(src):
    src = re.sub(r"/\*.*?\*/", " ", src, flags=re.S)
    src = re.sub(r"//[^\n]*", " ", src)
    src = re.sub(r'"(?:\\.|[^"\\])*"', '""', src)
    return src


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--map", required=True)
    ap.add_argument("--base-pkg", required=True)
    ap.add_argument("--main-glob", default="src/main/java")
    args = ap.parse_args()

    repo = Path(args.repo)
    mm = json.loads(Path(args.map).read_text())
    modules = mm["modules"]
    residual = mm.get("residual")

    # collect mapped main-source files
    files = {}  # relpath -> module
    for p in sorted(repo.rglob("*.java")):
        rel = p.relative_to(repo).as_posix()
        if not rel.startswith(args.main_glob):
            continue
        mod = match_module(rel, modules)
        if mod is not None:
            files[rel] = mod

    # fqcn -> relpath for top-level types (filename == type name)
    src_root = args.main_glob.rstrip("/") + "/"
    fqcn = {}
    pkg_of = {}
    for rel in files:
        dotted = rel[len(src_root):-len(".java")].replace("/", ".")
        fqcn[dotted] = rel
        pkg_of[rel] = dotted.rsplit(".", 1)[0]

    def resolve(imp):
        """Resolve an import under base-pkg to a mapped file (longest prefix)."""
        parts = imp.split(".")
        for i in range(len(parts), 1, -1):
            cand = ".".join(parts[:i])
            if cand.endswith(".*"):
                cand = cand[:-2]
            if cand in fqcn:
                return fqcn[cand]
        return None

    file_edges = set()      # directed (src_rel, dst_rel)
    import_sites = []       # (src_rel, dst_rel, import_line)
    for rel in files:
        text = (repo / rel).read_text(errors="replace")
        for imp in IMPORT_RE.findall(text):
            if not imp.startswith(args.base_pkg + "."):
                continue
            dst = resolve(imp)
            if dst and dst != rel:
                file_edges.add((rel, dst))
                import_sites.append((rel, dst, imp))
        # same-package sibling references (no import needed in Java)
        body = strip_comments(text)
        mypkg = pkg_of[rel]
        for other, omod in files.items():
            if other == rel or pkg_of[other] != mypkg:
                continue
            cname = Path(other).stem
            if cname == "package-info":
                continue
            if re.search(r"\b%s\b" % re.escape(cname), body):
                file_edges.add((rel, other))

    # module graph (unweighted edges; site counts kept for ISI sampling weight)
    medges = defaultdict(int)
    for s, d, _ in import_sites:
        ms, md = files[s], files[d]
        if ms != md:
            medges[(ms, md)] += 1
    # same-package scan can only create intra-module edges (packages align
    # with modules here), so module edges come from imports alone.

    mods = sorted(set(files.values()))
    named = [m for m in mods if m != residual]
    fan_out = {m: len({d for (s, d) in medges if s == m}) for m in mods}
    fan_in = {m: len({s for (s, d) in medges if d == m}) for m in mods}

    # SCC (Tarjan) on module graph
    adj = defaultdict(set)
    for (s, d) in medges:
        adj[s].add(d)
    index, low, onstk, stk, sccs = {}, {}, set(), [], []
    counter = [0]

    def tarjan(v):
        index[v] = low[v] = counter[0]
        counter[0] += 1
        stk.append(v)
        onstk.add(v)
        for w in adj[v]:
            if w not in index:
                tarjan(w)
                low[v] = min(low[v], low[w])
            elif w in onstk:
                low[v] = min(low[v], index[w])
        if low[v] == index[v]:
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
        if v not in index:
            tarjan(v)
    cycles = [c for c in sccs if len(c) > 1]

    # Newman Q on undirected file graph under module partition
    und = set()
    for (a, b) in file_edges:
        und.add(tuple(sorted((a, b))))
    m_edges = len(und)
    q = None
    if m_edges > 0:
        deg = defaultdict(int)
        for a, b in und:
            deg[a] += 1
            deg[b] += 1
        q = 0.0
        for mod in mods:
            e_in = sum(1 for a, b in und if files[a] == mod and files[b] == mod)
            d_c = sum(deg[f] for f in files if files[f] == mod)
            q += e_in / m_edges - (d_c / (2 * m_edges)) ** 2
        q = round(q, 4)

    inst = {}
    for m in mods:
        ce, ca = fan_out[m], fan_in[m]
        inst[m] = round(ce / (ca + ce), 4) if (ca + ce) else None

    named_inst = [v for k, v in inst.items() if k != residual and v is not None]
    report = {
        "files_mapped": len(files),
        "files_named": sum(1 for f, m in files.items() if m != residual),
        "modules": mods,
        "named_modules": named,
        "module_edges": [
            {"from": s, "to": d, "import_sites": n} for (s, d), n in sorted(medges.items())
        ],
        "fan_in": fan_in,
        "fan_out": fan_out,
        "fan_in_median_named": statistics.median([fan_in[m] for m in named]) if named else None,
        "fan_out_median_named": statistics.median([fan_out[m] for m in named]) if named else None,
        "instability": inst,
        "instability_mean_named": round(sum(named_inst) / len(named_inst), 4) if named_inst else None,
        "cycles": len(cycles),
        "largest_cycle_size": max((len(c) for c in cycles), default=0),
        "newman_q": q,
        "file_graph_edges_undirected": m_edges,
        "cross_module_import_sites": [
            {"file": s, "target": d, "import": i} for s, d, i in sorted(import_sites)
            if files[s] != files[d]
        ],
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
