#!/usr/bin/env python3
"""apache/ofbiz-framework: source-level Java+Groovy inter-component dependency graph.

Repo: https://github.com/apache/ofbiz-framework.git
Pinned SHA: 2bc6eefafc91857d2de72c968e1b197790f5451d (clone date 2026-07-17)

OFBiz compiles every component's src/main/java and src/main/groovy into ONE
Gradle sourceSet (single merged classpath, no inter-component visibility rule),
so the actual compile-level graph is recovered from source: `import` statements
(Java and Groovy share the syntax) resolved through a package->component map
built from the package declarations of the mapped files themselves. Wildcard
imports resolve to the package's component. Same-package cross-component
references (legal in Java without an import; possible because the merged
sourceSet unifies packages) are detected by a word-boundary sibling scan
restricted to packages that span more than one component.

Outputs data/raw/ofbiz-framework/graph.json: module edges with reference-site
counts, fan-in/out, Martin instability, Tarjan SCC cycles, Newman modularity Q
of the undirected file-level reference graph under the component partition,
public-surface counts (public top-level types; Groovy top-level classes are
public by default), and the per-pair site pool for ISI sampling.

Usage (from lab root):
  python3 scripts/ofbiz_graph.py --repo workdir/ofbiz \
      --map data/module-maps/ofbiz-framework.json \
      --out data/raw/ofbiz-framework/graph.json
"""
import argparse
import json
import re
import statistics
from collections import defaultdict
from pathlib import Path

IMPORT_RE = re.compile(
    r"^\s*import\s+(?:static\s+)?([\w.]+(?:\.\*)?)(?:\s+as\s+\w+)?\s*;?\s*$", re.M)
PKG_RE = re.compile(r"^\s*package\s+([\w.]+)\s*;?", re.M)
PUBLIC_TYPE_RE = re.compile(
    r"^\s*public\s+(?:final\s+|abstract\s+|static\s+|sealed\s+|strictfp\s+)*"
    r"(?:class|interface|enum|record|@interface)\s+(\w+)", re.M)
GROOVY_TYPE_RE = re.compile(
    r"^\s*(?:@\w+\s+)*(?:final\s+|abstract\s+)*(?:class|interface|enum|trait)\s+(\w+)",
    re.M)


def strip_comments(src):
    src = re.sub(r"/\*.*?\*/", " ", src, flags=re.S)
    src = re.sub(r"//[^\n]*", " ", src)
    src = re.sub(r'"(?:\\.|[^"\\])*"', '""', src)
    return src


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--map", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    repo = Path(args.repo)
    mm = json.loads(Path(args.map).read_text())
    residual = mm.get("residual")
    # prefix map: component dir prefix -> module name (globs are '<parent>/<name>/**')
    prefixes = {}
    for name, globs in mm["modules"].items():
        for g in globs:
            if g.endswith("/**"):
                prefixes[g[:-3] + "/"] = name

    def module_of(rel):
        for pref, name in prefixes.items():
            if rel.startswith(pref):
                return name
        return residual  # root-level files (framework/start is explicit residual)

    # ---- collect main source files (tests excluded from the graph) ----
    files = {}  # rel -> module
    for ext in ("*.java", "*.groovy"):
        for p in repo.rglob(ext):
            rel = p.relative_to(repo).as_posix()
            if "/src/main/" not in rel:
                continue
            if rel.startswith(("runtime/", "docs/", "lib/", "gradle/", "spotbugs/",
                               "docker/", ".github/", "buildSrc/")):
                continue
            files[rel] = module_of(rel)

    # ---- package declarations, fqcn map, package->modules ----
    texts = {}
    pkg_of = {}
    fqcn = {}          # fqcn -> rel (top-level type == filename stem, plus scanned types)
    pkg_modules = defaultdict(set)
    for rel in files:
        text = (repo / rel).read_text(errors="replace")
        texts[rel] = text
        m = PKG_RE.search(text)
        pkg = m.group(1) if m else ""
        pkg_of[rel] = pkg
        pkg_modules[pkg].add(files[rel])
        stem = Path(rel).stem
        if pkg:
            fqcn[pkg + "." + stem] = rel
            # Groovy files can declare classes not matching the filename
            if rel.endswith(".groovy"):
                for t in GROOVY_TYPE_RE.findall(strip_comments(text)):
                    fqcn.setdefault(pkg + "." + t, rel)

    def resolve(imp):
        if imp.endswith(".*"):
            pkg = imp[:-2]
            mods = pkg_modules.get(pkg)
            if mods and len(mods) == 1:
                return ("pkg", pkg, next(iter(mods)))
            if mods:  # spanning package: ambiguous, attribute to none (counted)
                return ("pkg-ambiguous", pkg, None)
            return None
        if imp in fqcn:
            return ("file", fqcn[imp], files[fqcn[imp]])
        # inner-class or static-member import: longest known FQCN prefix
        parts = imp.split(".")
        for i in range(len(parts) - 1, 1, -1):
            cand = ".".join(parts[:i])
            if cand in fqcn:
                return ("file", fqcn[cand], files[fqcn[cand]])
        # fall back to package prefix
        for i in range(len(parts) - 1, 1, -1):
            cand = ".".join(parts[:i])
            mods = pkg_modules.get(cand)
            if mods and len(mods) == 1:
                return ("pkg", cand, next(iter(mods)))
        return None

    edge_sites = defaultdict(list)   # (src_mod, dst_mod) -> [(src_rel, import)]
    file_edges = set()               # undirected file-level for Newman Q
    unresolved_internal = 0
    ambiguous = 0
    for rel, text in texts.items():
        for imp in IMPORT_RE.findall(text):
            if not imp.startswith("org.apache.ofbiz"):
                continue
            r = resolve(imp)
            if r is None:
                unresolved_internal += 1
                continue
            kind, target, dmod = r
            if dmod is None:
                ambiguous += 1
                continue
            smod = files[rel]
            if kind == "file" and target != rel:
                file_edges.add(frozenset((rel, target)))
            if dmod != smod:
                edge_sites[(smod, dmod)].append((rel, imp))

    # ---- same-package cross-component sibling scan (spanning packages only) ----
    spanning = {p: ms for p, ms in pkg_modules.items() if len(ms) > 1 and p}
    span_sites = 0
    by_pkg = defaultdict(list)
    for rel in files:
        if pkg_of[rel] in spanning:
            by_pkg[pkg_of[rel]].append(rel)
    for pkg, members in by_pkg.items():
        for rel in members:
            body = strip_comments(texts[rel])
            for other in members:
                if other == rel or files[other] == files[rel]:
                    continue
                cname = Path(other).stem
                if cname == "package-info":
                    continue
                if re.search(r"\b%s\b" % re.escape(cname), body):
                    edge_sites[(files[rel], files[other])].append(
                        (rel, "same-package:" + cname))
                    file_edges.add(frozenset((rel, other)))
                    span_sites += 1

    # ---- module graph metrics (unweighted edges) ----
    edges = sorted(edge_sites.keys())
    mods = sorted(set(files.values()))
    fan_out = defaultdict(set)
    fan_in = defaultdict(set)
    for s, d in edges:
        fan_out[s].add(d)
        fan_in[d].add(s)
    named = [m for m in mods if m != residual]
    fi = {m: len(fan_in[m]) for m in mods}
    fo = {m: len(fan_out[m]) for m in mods}
    inst = {m: (fo[m] / (fi[m] + fo[m])) if (fi[m] + fo[m]) else None for m in mods}
    inst_vals = [v for v in inst.values() if v is not None]

    # Tarjan SCC
    idx = {}
    low = {}
    onstk = {}
    stack = []
    sccs = []
    counter = [0]
    import sys
    sys.setrecursionlimit(10000)

    def strong(v):
        idx[v] = low[v] = counter[0]
        counter[0] += 1
        stack.append(v)
        onstk[v] = True
        for w in fan_out[v]:
            if w not in idx:
                strong(w)
                low[v] = min(low[v], low[w])
            elif onstk.get(w):
                low[v] = min(low[v], idx[w])
        if low[v] == idx[v]:
            comp = []
            while True:
                w = stack.pop()
                onstk[w] = False
                comp.append(w)
                if w == v:
                    break
            sccs.append(comp)

    for v in mods:
        if v not in idx:
            strong(v)
    cyc = [c for c in sccs if len(c) > 1]

    # Newman Q, undirected file-level graph, component partition
    deg = defaultdict(int)
    m_edges = 0
    intra = defaultdict(int)
    for e in file_edges:
        a, b = tuple(e)
        deg[a] += 1
        deg[b] += 1
        m_edges += 1
        if files[a] == files[b]:
            intra[files[a]] += 1
    q = 0.0
    if m_edges:
        deg_mod = defaultdict(int)
        for f, d in deg.items():
            deg_mod[files[f]] += d
        for mmod in mods:
            e_ii = intra[mmod] / m_edges
            a_i = deg_mod[mmod] / (2 * m_edges)
            q += e_ii - a_i * a_i

    # public surface per module
    surface = defaultdict(int)
    for rel, text in texts.items():
        if rel.endswith(".java"):
            surface[files[rel]] += len(PUBLIC_TYPE_RE.findall(text))
        else:
            body = strip_comments(text)
            n = len(GROOVY_TYPE_RE.findall(body))
            surface[files[rel]] += n if n else 1  # a Groovy script is one callable unit

    fan_all = [fi[m] for m in mods] + [fo[m] for m in mods]
    med_fan = statistics.median(fan_all) if fan_all else 0
    god = []
    if len(mods) >= 8 and med_fan >= 1:
        thr = 3 * med_fan
        god = sorted(m for m in mods if fi[m] > thr or fo[m] > thr)

    surf_vals = [surface[m] for m in mods if surface[m] > 0]
    out = {
        "repo": "apache/ofbiz-framework",
        "sha": "2bc6eefafc91857d2de72c968e1b197790f5451d",
        "files_scanned": len(files),
        "modules_with_source": len([m for m in mods if any(v == m for v in files.values())]),
        "spanning_packages": {p: sorted(ms) for p, ms in sorted(spanning.items())},
        "same_package_cross_module_sites": span_sites,
        "unresolved_internal_imports": unresolved_internal,
        "ambiguous_wildcard_imports": ambiguous,
        "edges": [{"src": s, "dst": d, "sites": len(edge_sites[(s, d)])}
                  for s, d in edges],
        "edge_count": len(edges),
        "fan_in": fi,
        "fan_out": fo,
        "median_fan_in": statistics.median([fi[m] for m in mods]),
        "median_fan_out": statistics.median([fo[m] for m in mods]),
        "instability": {m: (round(v, 4) if v is not None else None)
                        for m, v in inst.items()},
        "instability_mean": round(statistics.mean(inst_vals), 4) if inst_vals else None,
        "cycles": len(cyc),
        "largest_cycle_size": max((len(c) for c in cyc), default=0),
        "cycle_members": [sorted(c) for c in sorted(cyc, key=len, reverse=True)],
        "dependency_attraction": round(max(fi.values()) / len(mods), 4) if mods else None,
        "newman_q": round(q, 4),
        "newman_q_file_edges": m_edges,
        "public_surface": dict(sorted(surface.items())),
        "complexity_concentration": round(max(surf_vals) / statistics.mean(surf_vals), 4)
        if surf_vals else None,
        "median_fan_basis": med_fan,
        "god_modules": god,
        "isi_pair_sites": {f"{s}->{d}": [list(x) for x in edge_sites[(s, d)]]
                           for s, d in edges},
    }
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(out, indent=1))
    print(json.dumps({k: out[k] for k in
                      ("files_scanned", "edge_count", "cycles", "largest_cycle_size",
                       "median_fan_in", "median_fan_out", "instability_mean",
                       "dependency_attraction", "newman_q", "complexity_concentration",
                       "same_package_cross_module_sites",
                       "unresolved_internal_imports")}, indent=1))
    print("god_modules:", god)
    print("spanning packages:", len(spanning))


if __name__ == "__main__":
    main()
