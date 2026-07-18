#!/usr/bin/env python3
"""Study B metrics for TryGhost/Ghost from the scan graph + module map.

Self-contained subject reference:
  Repo: TryGhost/Ghost  https://github.com/TryGhost/Ghost.git
  Pinned SHA: 6e15b9d5bcceffcfef78e488f30692ce370ba928  (clone date 2026-07-17)

Inputs: data/raw/ghost/graph.json (scripts/ghost_graph.py output) + the frozen
module map. Computes: unweighted module-graph degrees, instability, SCC cycles,
dependency attraction, newman_q on the file-level reference graph (nodes are
files; bare cross-package imports land on the target's entry node; "F:"-prefixed
relative targets are normalized back onto scanned files where the extensionless
path matches), api_boundary_ratio (exports-field convention), and the
public-surface census (exported symbols reachable from each package entrypoint,
following relative `export ... from` re-exports; build-output entrypoints
(dist/es/types) fall back to the source tree via the `source` export condition,
`main`, or src/index.*). The residual `core` module's package surface (its
`ghost` npm manifest exports the server bootstrap only) is reported but the
concentration ratio is ALSO given for named modules only (residual excluded);
see the module-map log.

Usage:
  python3 scripts/ghost_metrics.py --repo workdir/ghost \
      --map data/module-maps/ghost.json --graph data/raw/ghost/graph.json \
      --out data/raw/ghost/metrics-graph.json
"""
import argparse
import fnmatch
import json
import os
import re
import statistics
from collections import defaultdict

EXTS = [".js", ".ts", ".jsx", ".tsx", ".mjs", ".cjs", ".mts", ".cts"]

RE_EXPORT_DECL = re.compile(
    r'^\s*export\s+(?:default\s+|abstract\s+)?'
    r'(?:async\s+)?(?:const|let|var|function\*?|class|type|interface|enum)\s+'
    r'([A-Za-z_$][\w$]*)', re.M)
RE_EXPORT_DEFAULT = re.compile(r'^\s*export\s+default\b', re.M)
RE_EXPORT_LIST = re.compile(r'^\s*export\s*\{([^}]*)\}\s*(?:from\s*[\'"]([^\'"]+)[\'"])?', re.M)
RE_EXPORT_STAR = re.compile(r'^\s*export\s*\*\s*(?:as\s+([\w$]+)\s+)?from\s*[\'"]([^\'"]+)[\'"]', re.M)
RE_MODULE_EXPORTS = re.compile(r'^\s*module\.exports\s*=', re.M)
RE_MODULE_EXPORTS_PROP = re.compile(r'^\s*(?:module\.)?exports\.([A-Za-z_$][\w$]*)\s*=', re.M)


def module_of(relpath, modules):
    for name, globs in modules.items():
        for g in globs:
            if fnmatch.fnmatch(relpath, g):
                return name
    return None


def resolve_file(repo, path):
    """extensionless/dir path -> existing file relpath or None."""
    if os.path.isfile(os.path.join(repo, path)):
        return path
    for e in EXTS:
        if os.path.isfile(os.path.join(repo, path + e)):
            return path + e
    for e in EXTS:
        p = os.path.join(path, "index" + e)
        if os.path.isfile(os.path.join(repo, p)):
            return p
    return None


def surface_of(repo, entry, seen=None):
    """count exported symbols reachable from entry, following relative
    re-exports. CommonJS: module.exports = X counts 1; exports.foo each 1."""
    if seen is None:
        seen = set()
    if entry in seen or entry is None:
        return set()
    seen.add(entry)
    try:
        text = open(os.path.join(repo, entry), encoding="utf-8",
                    errors="replace").read()
    except OSError:
        return set()
    syms = set()
    for m in RE_EXPORT_DECL.finditer(text):
        syms.add(m.group(1))
    if RE_EXPORT_DEFAULT.search(text):
        syms.add("default")
    for m in RE_EXPORT_LIST.finditer(text):
        names, src = m.groups()
        for n in names.split(","):
            n = n.strip()
            if not n:
                continue
            n = n.split(" as ")[-1].strip()
            syms.add(n)
    for m in RE_EXPORT_STAR.finditer(text):
        alias, src = m.groups()
        if alias:
            syms.add(alias)
        elif src.startswith("."):
            tgt = resolve_file(
                repo, os.path.normpath(os.path.join(os.path.dirname(entry), src)))
            syms |= {s for s in surface_of(repo, tgt, seen)}
    if RE_MODULE_EXPORTS.search(text):
        syms.add("module.exports")
    for m in RE_MODULE_EXPORTS_PROP.finditer(text):
        syms.add(m.group(1))
    return syms


def entry_files(repo, pkgdir):
    """source-resolved entry files for a package dir (repo-relative)."""
    man = json.load(open(os.path.join(repo, pkgdir, "package.json")))
    cands = []
    exports = man.get("exports")

    def add(p):
        if isinstance(p, str):
            cands.append(p)
        elif isinstance(p, dict):
            for k in ("source", "import", "require", "default", "types"):
                if k in p:
                    add(p[k])
                    return

    if isinstance(exports, dict):
        for k, v in exports.items():
            if k.startswith("."):
                if "*" not in k:
                    add(v)
            else:
                add(exports)
                break
    if man.get("main"):
        cands.append(man["main"])
    if man.get("module"):
        cands.append(man["module"])
    out = []
    for c in cands:
        p = os.path.normpath(os.path.join(pkgdir, c))
        r = resolve_file(repo, p)
        if r is None and re.search(r"(^|/)(dist|es|build|built|types|umd)/", c):
            # build output: fall back to source twin
            base = re.sub(r"(^|/)(dist|es|build|built|types|umd)/", r"\1src/", c)
            base = re.sub(r"\.d\.ts$", "", base)
            base = re.sub(r"\.(js|cjs|mjs)$", "", base)
            r = resolve_file(repo, os.path.normpath(os.path.join(pkgdir, base)))
        if r and not r.endswith(".json"):
            out.append(r)
    if not out:
        for guess in ("src/index", "index", "lib/index"):
            r = resolve_file(repo, os.path.join(pkgdir, guess))
            if r:
                out.append(r)
                break
    return sorted(set(out))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--map", required=True)
    ap.add_argument("--graph", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    mm = json.load(open(args.map))
    modules = mm["modules"]
    residual = mm.get("residual")
    g = json.load(open(args.graph))
    nodes = list(modules.keys())
    edges = {(e["from"], e["to"]) for e in g["actual_edges"]}

    # ---- degrees (unweighted) ----
    fan_out = {n: 0 for n in nodes}
    fan_in = {n: 0 for n in nodes}
    for a, b in edges:
        fan_out[a] += 1
        fan_in[b] += 1
    med_in = statistics.median(sorted(fan_in.values()))
    med_out = statistics.median(sorted(fan_out.values()))
    inst = [fan_out[n] / (fan_in[n] + fan_out[n])
            for n in nodes if fan_in[n] + fan_out[n] > 0]
    attraction = max(fan_in.values()) / len(nodes)
    # each side's 3x rule applies only where that side's median >= 1
    # (else structurally inert; same reading as the canvas-lms evaluation)
    god = sorted([n for n in nodes
                  if (med_in >= 1 and fan_in[n] > 3 * med_in)
                  or (med_out >= 1 and fan_out[n] > 3 * med_out)])

    # ---- SCC (Tarjan) ----
    adj = defaultdict(list)
    for a, b in edges:
        adj[a].append(b)
    index, low, onstk, stk, sccs = {}, {}, set(), [], []
    counter = [0]

    def strong(v):
        index[v] = low[v] = counter[0]
        counter[0] += 1
        stk.append(v)
        onstk.add(v)
        for w in adj[v]:
            if w not in index:
                strong(w)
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
            if len(comp) > 1:
                sccs.append(comp)

    import sys
    sys.setrecursionlimit(10000)
    for v in nodes:
        if v not in index:
            strong(v)

    # ---- newman_q on file-level pairs ----
    def norm(nid):
        if nid.startswith("F:"):
            p = nid[2:]
            r = resolve_file(args.repo, p)
            return r or p
        return nid

    def mod_of_node(nid):
        if nid.endswith("#entry"):
            return nid[:-len("#entry")]
        return module_of(nid, modules)

    pairs = set()
    for a, b in g["file_pairs"]:
        a, b = norm(a), norm(b)
        if a != b:
            pairs.add(tuple(sorted((a, b))))
    deg = defaultdict(int)
    m2 = 0
    intra = 0
    mdeg = defaultdict(int)
    for a, b in pairs:
        ma, mb = mod_of_node(a), mod_of_node(b)
        if ma is None or mb is None:
            continue
        m2 += 1
        deg[a] += 1
        deg[b] += 1
        mdeg[ma] += 1
        mdeg[mb] += 1
        if ma == mb:
            intra += 1
    q = intra / m2 - sum((d / (2 * m2)) ** 2 for d in mdeg.values())

    # ---- api boundary ratio ----
    entry = sum(e["entry"] for e in g["actual_edges"])
    deep = sum(e["deep"] for e in g["actual_edges"])
    rel = sum(e["relative_escape"] for e in g["actual_edges"])

    # ---- public surface ----
    pkgdir_of = {}
    for name, globs in modules.items():
        pkgdir_of[name] = globs[0].rstrip("*").rstrip("/")
    surfaces = {}
    for name, d in pkgdir_of.items():
        efs = entry_files(args.repo, d)
        syms = set()
        for ef in efs:
            syms |= surface_of(args.repo, ef)
        surfaces[name] = {"entry_files": efs, "surface": len(syms)}
    named = {k: v["surface"] for k, v in surfaces.items() if k != residual}
    avg_named = sum(named.values()) / len(named)
    cc_named = max(named.values()) / avg_named
    all_s = {k: v["surface"] for k, v in surfaces.items()}
    cc_all = max(all_s.values()) / (sum(all_s.values()) / len(all_s))

    out = {
        "modules": len(nodes),
        "edges_actual": len(edges),
        "fan_in": fan_in, "fan_out": fan_out,
        "median_fan_in": med_in, "median_fan_out": med_out,
        "fan_in_max": max(fan_in.values()), "fan_out_max": max(fan_out.values()),
        "instability_mean": round(sum(inst) / len(inst), 4),
        "instability_modules_counted": len(inst),
        "dependency_attraction": round(attraction, 4),
        "god_modules": god,
        "cycles": len(sccs), "sccs": sccs,
        "largest_cycle_size": max((len(s) for s in sccs), default=0),
        "newman_q": round(q, 4),
        "newman_q_file_pairs": m2,
        "api_boundary_ratio": round(entry / (entry + deep + rel), 4),
        "cross_sites": {"entry": entry, "deep": deep, "relative": rel},
        "surfaces": surfaces,
        "complexity_concentration_named": round(cc_named, 4),
        "complexity_concentration_incl_residual": round(cc_all, 4),
        "surface_max_module": max(named, key=named.get),
    }
    json.dump(out, open(args.out, "w"), indent=1)
    print(json.dumps({k: out[k] for k in
                      ("modules", "edges_actual", "median_fan_in",
                       "median_fan_out", "instability_mean",
                       "dependency_attraction", "cycles", "newman_q",
                       "api_boundary_ratio", "complexity_concentration_named",
                       "surface_max_module", "god_modules")}, indent=1))


if __name__ == "__main__":
    main()
