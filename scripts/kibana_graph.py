#!/usr/bin/env python3
"""Kibana module graph: actual (import scan) + declared (kibana.jsonc + kbn_references).

Repo: elastic/kibana
Clone URL: https://github.com/elastic/kibana.git
Pinned SHA: e637780dd067ba174b6223065da80671b96c6367
Clone date: 2026-07-17

Actual graph: every cross-module import in Kibana must use the @kbn/<pkg> id
(enforced repo-wide by @kbn/imports/uniform_imports); module ids in the frozen
map ARE the @kbn ids, so a scan of import/require/export-from/import() specs
resolves cross-module edges exactly. Relative imports that escape the owning
module directory are boundary bypasses (counted separately). Test files are
excluded per the frozen map exclusion list.

Declared graph: union of (a) per-module tsconfig.json `kbn_references`
(strings "@kbn/x" or {"path": "../other"}), (b) plugin manifest
requiredPlugins/requiredBundles (plugin-id -> @kbn id via manifests_all.json),
(c) optionalPlugins flagged as guarded/optional edges.

Outputs data/raw/kibana/graph.json. Execute from the lab root.
Usage: python3.13 scripts/kibana_graph.py
"""
import json
import os
import re
import subprocess
import sys
from collections import defaultdict

REPO = "workdir/kibana"
MAP = "data/module-maps/kibana.json"
MANIFESTS = "data/raw/kibana/manifests_all.json"
OUT = "data/raw/kibana/graph.json"

EXT = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs")
TEST_SEG = re.compile(
    r"(^|/)(test|tests|__tests__|__mocks__|__fixtures__|fixtures|mocks|e2e|cypress|"
    r"test_suites|integration_tests|storybook|\.storybook|examples|test_serverless|"
    r"ftr_e2e|plugin_functional|dev-tools|dev_docs|translations)(/|$)")
TEST_SUF = re.compile(r"\.(test|spec|stories|mock|mocks)\.(ts|tsx|js|jsx|mjs|cjs)$")

IMPORT_RE = re.compile(
    r"""(?:^|\s)import\s+(type\s+)?[\w${},*\s]*?from\s+['"]([^'"]+)['"]"""
    r"""|(?:^|\s)export\s+(type\s+)?[\w{},*\s]*?from\s+['"]([^'"]+)['"]"""
    r"""|import\s*\(\s*['"]([^'"]+)['"]"""
    r"""|require\(\s*['"]([^'"]+)['"]"""
    r"""|(?:^|;)\s*import\s+['"]([^'"]+)['"]""", re.M)


def strip_jsonc(text):
    # String-aware JSONC strip: glob values like "src/**/*" must not be
    # mistaken for comments (bug found on kibana tsconfigs, 2026-07-18).
    out = []
    i, n = 0, len(text)
    in_str = False
    while i < n:
        c = text[i]
        if in_str:
            out.append(c)
            if c == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if c == '"':
                in_str = False
            i += 1
        elif c == '"':
            in_str = True
            out.append(c)
            i += 1
        elif c == "/" and i + 1 < n and text[i + 1] == "/":
            while i < n and text[i] != "\n":
                i += 1
        elif c == "/" and i + 1 < n and text[i + 1] == "*":
            i += 2
            while i + 1 < n and not (text[i] == "*" and text[i + 1] == "/"):
                i += 1
            i += 2
        else:
            out.append(c)
            i += 1
    return re.sub(r",\s*([}\]])", r"\1", "".join(out))


def main():
    mm = json.load(open(MAP))
    mod_dirs = {}  # dir -> module
    for name, globs in mm["modules"].items():
        for g in globs:
            mod_dirs[g[:-3] if g.endswith("/**") else g] = name
    dirs_sorted = sorted(mod_dirs, key=len, reverse=True)

    def owner(path):
        for d in dirs_sorted:
            if path.startswith(d + "/"):
                return mod_dirs[d]
        return None

    # ---- source file inventory (map scope, tests excluded) ----
    ls = subprocess.run(["git", "ls-files", "--", "src", "x-pack", "packages"],
                        cwd=REPO, capture_output=True, text=True, check=True).stdout
    files = [f for f in ls.splitlines()
             if f.endswith(EXT) and not TEST_SEG.search(f) and not TEST_SUF.search(f)]
    file_owner = {}
    for f in files:
        m = owner(f)
        if m:
            file_owner[f] = m

    fileset = set(files)

    def resolve_rel(basedir, spec):
        p = os.path.normpath(os.path.join(basedir, spec))
        cands = [p] + [p + e for e in EXT] + [os.path.join(p, "index" + e) for e in EXT]
        for c in cands:
            if c in fileset:
                return c
        return None

    edges = defaultdict(int)            # (src_mod, dst_mod) -> site count
    edge_deep = defaultdict(int)        # deep @kbn subpath imports per edge
    edge_typeonly = defaultdict(int)
    rel_bypass = defaultdict(int)       # cross-module relative imports per edge
    file_edges = set()                  # undirected file-level pairs (newman_q)
    intra_sites = 0
    unresolved_rel = 0
    dyn_sites = 0
    total_cross_sites = 0

    mod_entry = {m: d + "/index" for d, m in mod_dirs.items()}

    for f, src_mod in file_owner.items():
        try:
            text = open(os.path.join(REPO, f), encoding="utf-8", errors="ignore").read()
        except OSError:
            continue
        basedir = os.path.dirname(f)
        for mt in IMPORT_RE.finditer(text):
            g = mt.groups()
            typeonly = bool(g[0] or g[2])
            spec = g[1] or g[3] or g[4] or g[5] or g[6]
            if not spec:
                continue
            if g[4]:
                dyn_sites += 1
            if spec.startswith("@kbn/"):
                parts = spec.split("/")
                target = "/".join(parts[:2])
                if target in mm["modules"]:
                    dst = target
                    if dst != src_mod:
                        edges[(src_mod, dst)] += 1
                        total_cross_sites += 1
                        if len(parts) > 2:
                            edge_deep[(src_mod, dst)] += 1
                        if typeonly:
                            edge_typeonly[(src_mod, dst)] += 1
                        a, b = sorted((f, mod_entry.get(dst, dst)))
                        file_edges.add((a, b))
                    else:
                        intra_sites += 1
            elif spec.startswith("."):
                tgt = resolve_rel(basedir, spec)
                if tgt is None:
                    unresolved_rel += 1
                    continue
                dst = file_owner.get(tgt) or owner(tgt)
                if dst and dst != src_mod:
                    edges[(src_mod, dst)] += 1
                    rel_bypass[(src_mod, dst)] += 1
                    total_cross_sites += 1
                    if typeonly:
                        edge_typeonly[(src_mod, dst)] += 1
                a, b = sorted((f, tgt))
                if a != b:
                    file_edges.add((a, b))
                if dst == src_mod:
                    intra_sites += 1

    # ---- declared graph ----
    manifests = json.load(open(MANIFESTS))
    plugid2mod = {r["plugin_id"]: r["id"] for r in manifests
                  if r.get("plugin_id") and r["id"] in mm["modules"]}
    declared = set()
    optional = set()
    tsconfig_missing = 0
    for d, m in mod_dirs.items():
        tsp = os.path.join(REPO, d, "tsconfig.json")
        if os.path.exists(tsp):
            try:
                cfg = json.loads(strip_jsonc(open(tsp, encoding="utf-8").read()))
            except Exception:
                cfg = {}
            for ref in cfg.get("kbn_references", []):
                if isinstance(ref, str):
                    if ref in mm["modules"] and ref != m:
                        declared.add((m, ref))
                elif isinstance(ref, dict) and "path" in ref:
                    tdir = os.path.normpath(os.path.join(d, os.path.dirname(ref["path"])
                                                         if ref["path"].endswith(".json")
                                                         else ref["path"]))
                    tm = mod_dirs.get(tdir) or owner(tdir + "/x")
                    if tm and tm != m:
                        declared.add((m, tm))
        else:
            tsconfig_missing += 1
        kj = os.path.join(REPO, d, "kibana.jsonc")
        if os.path.exists(kj):
            try:
                man = json.loads(strip_jsonc(open(kj, encoding="utf-8").read()))
            except Exception:
                man = {}
            plug = man.get("plugin") or {}
            for pid in (plug.get("requiredPlugins") or []) + (plug.get("requiredBundles") or []):
                tm = plugid2mod.get(pid)
                if tm and tm != m:
                    declared.add((m, tm))
            for pid in plug.get("optionalPlugins") or []:
                tm = plugid2mod.get(pid)
                if tm and tm != m:
                    declared.add((m, tm))
                    optional.add((m, tm))

    # ---- graph health on unweighted module edges ----
    E = set(edges)
    fan_out = defaultdict(int)
    fan_in = defaultdict(int)
    for s, t in E:
        fan_out[s] += 1
        fan_in[t] += 1
    mods = list(mm["modules"])

    # Tarjan SCC (iterative)
    adj = defaultdict(list)
    for s, t in E:
        adj[s].append(t)
    index = {}
    low = {}
    onstk = {}
    stk = []
    sccs = []
    counter = [0]
    for v0 in mods:
        if v0 in index:
            continue
        work = [(v0, 0)]
        while work:
            v, pi = work[-1]
            if pi == 0:
                index[v] = low[v] = counter[0]
                counter[0] += 1
                stk.append(v)
                onstk[v] = True
            recurse = False
            for i in range(pi, len(adj[v])):
                w = adj[v][i]
                if w not in index:
                    work[-1] = (v, i + 1)
                    work.append((w, 0))
                    recurse = True
                    break
                elif onstk.get(w):
                    low[v] = min(low[v], index[w])
            if recurse:
                continue
            if low[v] == index[v]:
                comp = []
                while True:
                    w = stk.pop()
                    onstk[w] = False
                    comp.append(w)
                    if w == v:
                        break
                if len(comp) > 1:
                    sccs.append(comp)
            work.pop()
            if work:
                p, _ = work[-1]
                low[p] = min(low[p], low[v])

    # newman_q on the undirected deduped file-level graph, module partition
    deg = defaultdict(int)
    m_edges = 0
    intra = defaultdict(int)
    degsum = defaultdict(int)

    def fmod(path):
        if path in file_owner:
            return file_owner[path]
        if path.endswith("/index"):
            return owner(path)
        return owner(path)

    for a, b in file_edges:
        ma, mb = fmod(a), fmod(b)
        if ma is None or mb is None:
            continue
        m_edges += 1
        degsum[ma] += 1
        degsum[mb] += 1
        if ma == mb:
            intra[ma] += 1
    q = 0.0
    if m_edges:
        for c in set(degsum) | set(intra):
            q += intra.get(c, 0) / m_edges - (degsum.get(c, 0) / (2 * m_edges)) ** 2

    out = {
        "files_scanned": len(file_owner),
        "modules": len(mods),
        "edges_actual": len(E),
        "cross_module_sites": total_cross_sites,
        "intra_module_sites": intra_sites,
        "dynamic_import_sites": dyn_sites,
        "unresolved_relative": unresolved_rel,
        "edges_declared": len(declared),
        "optional_declared_edges": len(optional),
        "tsconfig_missing": tsconfig_missing,
        "violations_full": sorted(["%s -> %s" % e for e in E - declared]),
        "declared_unused_full": len(declared - E),
        "rel_bypass_edges": {"%s -> %s" % k: v for k, v in sorted(rel_bypass.items())},
        "fan_in": dict(fan_in),
        "fan_out": dict(fan_out),
        "sccs": sorted(sccs, key=len, reverse=True)[:20],
        "scc_count": len(sccs),
        "newman_q": round(q, 4),
        "file_graph_edges": m_edges,
        "edge_sites": {"%s -> %s" % k: v for k, v in sorted(edges.items())},
        "edge_typeonly": {"%s -> %s" % k: v for k, v in sorted(edge_typeonly.items())},
        "edge_deep": {"%s -> %s" % k: v for k, v in sorted(edge_deep.items())},
        "declared_edges": sorted("%s -> %s" % e for e in declared),
        "optional_edges": sorted("%s -> %s" % e for e in optional),
    }
    json.dump(out, open(OUT, "w"), indent=1)
    print(json.dumps({k: out[k] for k in
                      ["files_scanned", "edges_actual", "cross_module_sites",
                       "edges_declared", "optional_declared_edges",
                       "declared_unused_full", "scc_count", "newman_q",
                       "file_graph_edges", "unresolved_relative",
                       "tsconfig_missing"]}, indent=1))
    print("violations_full:", len(out["violations_full"]))


if __name__ == "__main__":
    sys.exit(main())
