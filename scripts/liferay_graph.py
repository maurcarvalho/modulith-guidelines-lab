#!/usr/bin/env python3
"""Liferay Portal: declared graph, actual graph, public surface, giant sampling.

Repo: liferay/liferay-portal
Clone URL: https://github.com/liferay/liferay-portal.git
Pinned SHA: 95cae24eab26962f806ee68250fc9379e76b2a3e
Clone date: 2026-07-17

Consumes the frozen module map (data/module-maps/liferay.json: 1,696 OSGi
bundles, longest-prefix-wins, canonical exclude globs). No build.

Declared graph (DIRECT): per-bundle build.gradle non-test dependency lines
(project(":...") paths and group/name artifacts naming an in-tree bundle);
Fragment-Host headers; for the 6 Ant-built top-level bundles (no dependency
block) the checked-in <bundle>.iml module order entries (non-TEST scope).
Public surface: bnd.bnd Export-Package and -exportcontents (first matching
clause wins, "!" negates, "x.*" covers x and its subpackages).
Actual graph: Java `import` statements of tracked, non-excluded sources
resolved through a fully-qualified-class-name index (longest prefix; wildcard
imports resolve through the package index when one module owns the package),
plus same-package sibling references (Java needs no import inside a package)
found by an identifier scan after stripping comments and strings.
JSP `<%@ page import %>` references are a logged VARIANT, never merged into
the canonical Java graph.

Giant sampling (protocol step 10): 10 most central named modules by total
unweighted degree + 10 random stratified by map area (apps/core/dxp/util,
proportional by largest remainder with a floor of one per stratum), seed
20261118, drawn from modules outside the central set. ISI candidates: 20
sites, two-stage (pair drawn proportional to site weight among edges incident
to the sampled modules, then one uniform site), same seed.

Outputs (run from the lab root):
  data/raw/liferay/graph.json, sampling.json, isi_candidates.json
Usage: python3.13 scripts/liferay_graph.py
"""
import fnmatch
import json
import os
import random
import re
import statistics
import subprocess
from collections import defaultdict

REPO = "workdir/liferay"
OUT = "data/raw/liferay"
SEED = 20261118
HEADER = {
    "repo": "liferay/liferay-portal",
    "url": "https://github.com/liferay/liferay-portal.git",
    "sha": "95cae24eab26962f806ee68250fc9379e76b2a3e",
    "clone_date": "2026-07-17",
}

mm = json.load(open("data/module-maps/liferay.json"))
RESIDUAL = mm["residual"]
mod_dir = {m: g[0][:-3] for m, g in mm["modules"].items() if m != RESIDUAL}
dir_mod = {d: m for m, d in mod_dir.items()}
assert len(dir_mod) == len(mod_dir) == 1696
EXCL = re.compile("|".join("(?:%s)" % fnmatch.translate(g) for g in mm["exclude"]))
TOP = ["portal-kernel", "portal-impl", "util-bridges", "util-java", "util-slf4j", "util-taglib"]


def module_of(rel):
    """Longest-prefix-wins over bundle dirs; residual per the frozen map."""
    d = os.path.dirname(rel)
    while d:
        if d in dir_mod:
            return dir_mod[d]
        d = os.path.dirname(d)
    if rel.startswith("portal-web/") or rel.startswith("modules/"):
        return RESIDUAL
    return None


def area(mod):
    d = mod_dir[mod]
    return d.split("/")[1] if d.startswith("modules/") else "top-level"


def read(rel):
    with open(os.path.join(REPO, rel), encoding="utf-8", errors="replace") as f:
        return f.read()


# ---------------------------------------------------------------- bnd.bnd
def parse_bnd(rel):
    """Properties-style headers with backslash continuations."""
    out, key, buf = {}, None, []
    for raw in read(rel).splitlines():
        line = raw.strip()
        if key is None:
            if not line or line.startswith("#"):
                continue
            m = re.match(r"([-\w.]+)\s*[:=]\s*(.*)$", line)
            if not m:
                continue
            key, line = m.group(1), m.group(2)
            buf = []
        cont = line.endswith("\\")
        buf.append(line[:-1] if cont else line)
        if not cont:
            out[key] = "".join(buf)
            key = None
    if key is not None:
        out[key] = "".join(buf)
    return out


def clauses(value):
    """Split a header on commas outside quotes -> [(negated, pattern, attrs)]."""
    res = []
    for part in re.split(r',(?=(?:[^"]*"[^"]*")*[^"]*$)', value or ""):
        segs = [s.strip() for s in part.split(";") if s.strip()]
        attrs = ";".join(s for s in segs if "=" in s)
        for p in (s for s in segs if "=" not in s):
            res.append((p.startswith("!"), p.lstrip("!"), attrs))
    return res


def pat_match(pat, pkg):
    if pat == "*":
        return True
    if pat.endswith(".*"):
        return pkg == pat[:-2] or pkg.startswith(pat[:-1])
    if "*" in pat or "?" in pat:
        return fnmatch.fnmatchcase(pkg, pat)
    return pkg == pat


bnd = {m: parse_bnd(d + "/bnd.bnd") for m, d in mod_dir.items()}
export_clauses = {m: clauses(b.get("Export-Package")) + clauses(b.get("-exportcontents"))
                  for m, b in bnd.items()}
_exp_cache = {}


def exported(mod, pkg):
    k = (mod, pkg)
    if k not in _exp_cache:
        v = False
        for neg, pat, _ in export_clauses[mod]:
            if pat_match(pat, pkg):
                v = not neg
                break
        _exp_cache[k] = v
    return _exp_cache[k]


# ---------------------------------------------------------------- files
tracked = subprocess.run(["git", "-C", REPO, "ls-files"], capture_output=True,
                         text=True, check=True).stdout.splitlines()
java, jsp = [], []
for rel in tracked:
    if rel.endswith(".java"):
        tgt = java
    elif rel.endswith((".jsp", ".jspf")):
        tgt = jsp
    else:
        continue
    if EXCL.match(rel):
        continue
    mod = module_of(rel)
    if mod is not None:
        tgt.append((rel, mod))

PKG_RE = re.compile(r"^\s*package\s+([\w.]+)\s*;", re.M)
IMPORT_RE = re.compile(r"^\s*import\s+(?:static\s+)?([\w.]+(?:\.\*)?)\s*;", re.M)
JSP_IMPORT_RE = re.compile(r'<%@\s*page\s+[^%]*?import\s*=\s*"([^"]+)"')
COMMENT_RE = re.compile(r'/\*.*?\*/|//[^\n]*|"(?:\\.|[^"\\\n])*"', re.S)
IDENT_RE = re.compile(r"\b[A-Z]\w*")

files = []        # index -> (rel, mod, pkg, stem)
fqcn = {}         # dotted -> [file index]
pkg_files = defaultdict(list)   # pkg -> [file index]
imports = []      # per file: [import strings]
idents = []       # per file: set of capitalized identifiers in the body
for rel, mod in java:
    text = read(rel)
    m = PKG_RE.search(text)
    pkg = m.group(1) if m else ""
    stem = os.path.basename(rel)[:-5]
    i = len(files)
    files.append((rel, mod, pkg, stem))
    imports.append(IMPORT_RE.findall(text))
    idents.append(set(IDENT_RE.findall(COMMENT_RE.sub(" ", text))))
    if stem not in ("package-info", "module-info"):
        fqcn.setdefault(pkg + "." + stem, []).append(i)
        pkg_files[pkg].append(i)

pkg_mods = {p: {files[i][1] for i in ix} for p, ix in pkg_files.items()}
stats = defaultdict(int)


def resolve(imp, src_mod):
    """-> list of target file indexes (one class), or ('pkg', module) for a wildcard."""
    wild = imp.endswith(".*")
    parts = (imp[:-2] if wild else imp).split(".")
    for n in range(len(parts), 1, -1):
        cand = fqcn.get(".".join(parts[:n]))
        if cand:
            mods = {files[i][1] for i in cand}
            if len(mods) == 1:
                return cand[:1]
            if src_mod in mods:      # duplicate class, own copy wins
                return [next(i for i in cand if files[i][1] == src_mod)]
            stats["ambiguous_duplicate_fqcn_sites"] += 1
            return None
    if wild:
        mods = pkg_mods.get(imp[:-2])
        if mods:
            if len(mods) == 1:
                return ("pkg", next(iter(mods)), imp[:-2])
            if src_mod in mods:
                return None
            stats["ambiguous_split_package_wildcards"] += 1
    return None


edge_sites = defaultdict(int)          # (src_mod, dst_mod) -> import sites
sites_by_pair = defaultdict(list)      # (src_mod, dst_mod) -> [(src file idx, ref, kind)]
file_edges = set()                     # undirected (i, j), i < j
api_total = api_public = 0
api_by_target = defaultdict(lambda: [0, 0])


def add_site(i, smod, dmod, dpkg, ref, kind):
    global api_total, api_public
    edge_sites[(smod, dmod)] += 1
    sites_by_pair[(smod, dmod)].append((i, ref, kind))
    if RESIDUAL not in (smod, dmod):
        pub = exported(dmod, dpkg)
        api_total += 1
        api_public += pub
        api_by_target[dmod][0] += 1
        api_by_target[dmod][1] += pub


for i, (rel, mod, pkg, stem) in enumerate(files):
    imported_simple = set()
    for imp in imports[i]:
        r = resolve(imp, mod)
        if not imp.endswith(".*"):
            imported_simple.add(imp.rsplit(".", 1)[1])
        if not r:
            continue
        if r[0] == "pkg":
            if r[1] != mod:
                stats["wildcard_cross_module_sites"] += 1
                add_site(i, mod, r[1], r[2], imp, "import-wildcard")
            continue
        j = r[0]
        if j == i:
            continue
        file_edges.add((i, j) if i < j else (j, i))
        dmod = files[j][1]
        if dmod != mod:
            add_site(i, mod, dmod, files[j][2], imp, "import")
    # same-package siblings need no import in Java
    for j in pkg_files.get(pkg, ()):
        if j == i:
            continue
        name = files[j][3]
        if name in idents[i] and name not in imported_simple:
            file_edges.add((i, j) if i < j else (j, i))
            dmod = files[j][1]
            if dmod != mod:
                stats["same_package_cross_module_sites"] += 1
                add_site(i, mod, dmod, pkg, pkg + "." + name, "same-package")

# ---------------------------------------------------------------- JSP variant
jsp_sites = defaultdict(int)
for rel, mod in jsp:
    if mod == RESIDUAL:
        continue
    for grp in JSP_IMPORT_RE.findall(read(rel)):
        for imp in (x.strip() for x in grp.split(",")):
            r = resolve(imp, mod) if imp else None
            if not r:
                continue
            dmod = r[1] if r[0] == "pkg" else files[r[0]][1]
            if dmod != mod and dmod != RESIDUAL:
                jsp_sites[(mod, dmod)] += 1

# ---------------------------------------------------------------- declared graph
base_mods = defaultdict(list)
for m, d in mod_dir.items():
    base_mods[os.path.basename(d)].append(m)
ART = {"com.liferay.portal.kernel": "portal-kernel", "com.liferay.portal.impl": "portal-impl",
       "com.liferay.util.bridges": "util-bridges", "com.liferay.util.java": "util-java",
       "com.liferay.util.slf4j": "util-slf4j", "com.liferay.util.taglib": "util-taglib"}
DEP_PROJECT = re.compile(r"^\s*(\w+)\s*\(?\s*project\(\s*[\"']([^\"']+)[\"']", re.M)
DEP_ARTIFACT = re.compile(r"^\s*(\w+)\s*\(?\s*group:\s*\"([^\"]+)\",\s*name:\s*\"([^\"]+)\"", re.M)
SKIP_CONF = {"classpath", "exclude", "force"}

declared = defaultdict(set)     # (src, dst) -> {kinds}
decl_stats = defaultdict(int)
for m, d in mod_dir.items():
    gp = d + "/build.gradle"
    text = read(gp) if os.path.exists(os.path.join(REPO, gp)) else ""
    for conf, path in DEP_PROJECT.findall(text):
        if conf.lower().startswith("test") or conf in SKIP_CONF:
            continue
        t = dir_mod.get("modules/" + path.strip(":").replace(":", "/"))
        if t and t != m:
            declared[(m, t)].add("gradle-project:" + conf)
        elif not t:
            decl_stats["project_deps_outside_map"] += 1
    for conf, grp, name in DEP_ARTIFACT.findall(text):
        if conf.lower().startswith("test") or conf in SKIP_CONF:
            continue
        t = ART.get(name) or (name if name in mod_dir and grp.startswith("com.liferay") else None)
        if t and t != m:
            declared[(m, t)].add("gradle-artifact:" + conf)
    host = bnd[m].get("Fragment-Host", "").split(";")[0].strip()
    if host in mod_dir and host != m:
        declared[(m, host)].add("fragment-host")
for m in TOP:
    iml = "%s/%s.iml" % (m, m)
    for tag in re.findall(r"<orderEntry type=\"module\"[^>]*>", read(iml)):
        if 'scope="TEST"' in tag:
            continue
        name = re.search(r'module-name="([^"]+)"', tag).group(1)
        cands = base_mods.get(name, [])
        if len(cands) == 1 and cands[0] != m:
            declared[(m, cands[0])].add("iml-module")
        elif len(cands) != 1:
            decl_stats["iml_entries_unresolved"] += 1

# optional / dynamic import idioms (guarded-edge annotation)
optional_pats = {m: [p for neg, p, a in clauses(b.get("Import-Package"))
                     if not neg and "resolution:=optional" in a] for m, b in bnd.items()}
dynamic_import = {m for m, b in bnd.items() if "DynamicImport-Package" in b}

# ---------------------------------------------------------------- module graph
named = sorted(mod_dir)
edges = {e: n for e, n in edge_sites.items() if RESIDUAL not in e}
residual_edges = {e: n for e, n in edge_sites.items() if RESIDUAL in e}
adj = defaultdict(set)
radj = defaultdict(set)
for s, t in edges:
    adj[s].add(t)
    radj[t].add(s)
fan_out = {m: len(adj[m]) for m in named}
fan_in = {m: len(radj[m]) for m in named}
inst = [fan_out[m] / (fan_in[m] + fan_out[m]) for m in named if fan_in[m] + fan_out[m]]


def sccs(nodes, adj):
    """Iterative Tarjan."""
    index, low, on, stack, out, c = {}, {}, set(), [], [], 0
    for root in nodes:
        if root in index:
            continue
        work = [(root, iter(sorted(adj[root])))]
        index[root] = low[root] = c
        c += 1
        stack.append(root)
        on.add(root)
        while work:
            v, it = work[-1]
            for w in it:
                if w not in index:
                    index[w] = low[w] = c
                    c += 1
                    stack.append(w)
                    on.add(w)
                    work.append((w, iter(sorted(adj[w]))))
                    break
                if w in on:
                    low[v] = min(low[v], index[w])
            else:
                work.pop()
                if work:
                    low[work[-1][0]] = min(low[work[-1][0]], low[v])
                if low[v] == index[v]:
                    comp = []
                    while True:
                        w = stack.pop()
                        on.discard(w)
                        comp.append(w)
                        if w == v:
                            break
                    out.append(comp)
    return out


cyc = sorted((c for c in sccs(named, adj) if len(c) > 1), key=len, reverse=True)
dadj = defaultdict(set)
for s, t in declared:
    dadj[s].add(t)
dcyc = sorted((c for c in sccs(named, dadj) if len(c) > 1), key=len, reverse=True)

# Newman Q: file-level undirected deduped reference graph, module partition
deg = defaultdict(int)
intra = defaultdict(int)
for i, j in file_edges:
    deg[i] += 1
    deg[j] += 1
    if files[i][1] == files[j][1]:
        intra[files[i][1]] += 1
M = len(file_edges)
dsum = defaultdict(int)
for i, d in deg.items():
    dsum[files[i][1]] += d
newman_q = sum(intra[m] / M - (dsum[m] / (2 * M)) ** 2 for m in dsum)

# violations against the DIRECT declared graph, and the transitive variant
viol = sorted(e for e in edges if e not in declared)
closure_cache = {}


def reach(m):
    if m not in closure_cache:
        seen, todo = set(), [m]
        while todo:
            for w in dadj[todo.pop()]:
                if w not in seen:
                    seen.add(w)
                    todo.append(w)
        closure_cache[m] = seen
    return closure_cache[m]


viol_transitive = [e for e in viol if e[1] not in reach(e[0])]


def guarded(e):
    s, t = e
    if s in dynamic_import:
        return True
    tpk = set()
    for i, ref, kind in sites_by_pair[e]:
        r = ref[:-2] if kind == "import-wildcard" else ref.rsplit(".", 1)[0]
        tpk.add(r)
    return any(pat_match(p, k) for p in optional_pats[s] for k in tpk)


guarded_viol = [e for e in viol if guarded(e)]
unused = sorted(e for e in declared if e not in edges)
unused_jsp_used = [e for e in unused if e in jsp_sites]
jsp_only_edges = [e for e in jsp_sites if e not in edges]
jsp_only_viol = [e for e in jsp_only_edges if e not in declared]

# public surface: top-level types in exported packages
surface = defaultdict(int)
for rel, mod, pkg, stem in files:
    if mod != RESIDUAL and stem not in ("package-info", "module-info") and exported(mod, pkg):
        surface[mod] += 1
surf_all = [surface.get(m, 0) for m in named]
surf_pos = [v for v in surf_all if v > 0]

# ---------------------------------------------------------------- giant sampling
central = sorted(named, key=lambda m: (-(fan_in[m] + fan_out[m]), m))[:10]
pools = defaultdict(list)
for m in named:
    if m not in central and area(m) != "top-level":
        pools[area(m)].append(m)
frame = {a: sum(1 for m in named if area(m) == a) for a in ("apps", "core", "dxp", "util")}
tot = sum(frame.values())
quota = {a: max(1, int(10 * n / tot)) for a, n in frame.items()}
rem = sorted(frame, key=lambda a: -(10 * frame[a] / tot - int(10 * frame[a] / tot)))
k = 0
while sum(quota.values()) < 10:
    quota[rem[k % 4]] += 1
    k += 1
while sum(quota.values()) > 10:
    quota[max(quota, key=quota.get)] -= 1
rng = random.Random(SEED)
rand10 = []
for a in ("apps", "core", "dxp", "util"):
    rand10 += rng.sample(sorted(pools[a]), quota[a])
sampled = central + rand10
sset = set(sampled)

s_out = [e for e in edges if e[0] in sset]
s_viol = [e for e in s_out if e not in declared]
s_decl = [e for e in declared if e[0] in sset]
s_unused = [e for e in s_decl if e not in edges]
s_surf = {m: surface.get(m, 0) for m in sampled}
s_pos = [v for v in s_surf.values() if v > 0]

# ISI candidates: two-stage, pairs incident to the sampled modules
inc = sorted(e for e in edges if e[0] in sset or e[1] in sset)
w = [edges[e] for e in inc]
rng2 = random.Random(SEED)
picked, seen = [], set()
while len(picked) < 20:
    pair = rng2.choices(inc, weights=w, k=1)[0]
    i, ref, kind = rng2.choice(sites_by_pair[pair])
    if (i, ref) in seen:
        continue
    seen.add((i, ref))
    lines = read(files[i][0]).splitlines()
    simple = (ref[:-2] if kind == "import-wildcard" else ref).rsplit(".", 1)[1]
    use = next((n for n, l in enumerate(lines)
                if re.search(r"\b%s\b" % re.escape(simple), l)
                and not l.lstrip().startswith(("import ", "package ", "*", "/*", "//"))), 0)
    lo, hi = max(0, use - 5), min(len(lines), use + 8)
    picked.append({"i": len(picked) + 1, "pair": list(pair), "pair_weight": edges[pair],
                   "kind": kind, "src_file": files[i][0], "ref": ref,
                   "target_package_exported": exported(pair[1], ref.rsplit(".", 1)[0])
                   if kind != "import-wildcard" else exported(pair[1], ref[:-2]),
                   "edge_declared": pair in declared,
                   "snippet": "\n".join("%4d| %s" % (n + 1, lines[n]) for n in range(lo, hi))})


def fmt(es):
    return ["%s -> %s" % e for e in es]


med = statistics.median
fin = [fan_in[m] for m in named]
fout = [fan_out[m] for m in named]
god = sorted(m for m in named
             if (med(fin) > 0 and fan_in[m] > 3 * med(fin))
             or (med(fout) > 0 and fan_out[m] > 3 * med(fout)))
top_in = max(named, key=lambda m: fan_in[m])

graph = dict(HEADER)
graph.update({
    "java_files_scanned": len(files),
    "java_files_named": sum(1 for f in files if f[1] != RESIDUAL),
    "java_files_residual": sum(1 for f in files if f[1] == RESIDUAL),
    "jsp_files_scanned": len(jsp),
    "modules_named": len(named),
    "modules_with_java": len({f[1] for f in files} - {RESIDUAL}),
    "modules_with_export_package": sum(1 for m in named if export_clauses[m]),
    "modules_with_build_gradle_deps": len({s for s, _ in declared}),
    "resolution_stats": dict(stats),
    "declared_stats": dict(decl_stats),
    "edges_actual": len(edges),
    "cross_module_sites": sum(edges.values()),
    "residual_edges": len(residual_edges),
    "residual_sites": sum(residual_edges.values()),
    "edges_declared": len(declared),
    "declared_kinds": {k: sum(1 for v in declared.values() if any(x.startswith(k) for x in v))
                       for k in ("gradle-project", "gradle-artifact", "fragment-host", "iml-module")},
    "violations": len(viol),
    "violation_rate": round(len(viol) / len(edges), 4),
    "violation_sites": sum(edges[e] for e in viol),
    "violations_not_in_declared_transitive_closure": len(viol_transitive),
    "guarded_violations": len(guarded_viol),
    "violations_by_source_area": {a: sum(1 for e in viol if area(e[0]) == a)
                                  for a in ("apps", "core", "dxp", "util", "top-level")},
    "violation_edges": {"%s -> %s" % e: edges[e] for e in viol},
    "declared_unused_edges": len(unused),
    "declared_unused_but_jsp_referenced": len(unused_jsp_used),
    "jsp_variant": {"jsp_cross_module_sites": sum(jsp_sites.values()),
                    "jsp_edges": len(jsp_sites), "jsp_only_edges": len(jsp_only_edges),
                    "jsp_only_violations": len(jsp_only_viol),
                    "jsp_only_violation_edges": fmt(sorted(jsp_only_viol))},
    "cycles": len(cyc),
    "largest_cycle_size": len(cyc[0]) if cyc else 0,
    "scc_sizes": [len(c) for c in cyc],
    "largest_scc_members": sorted(cyc[0]) if cyc else [],
    "other_sccs": [sorted(c) for c in cyc[1:]],
    "declared_graph_sccs": len(dcyc),
    "declared_graph_scc_sizes": [len(c) for c in dcyc],
    "fan_in_max": max(fin), "fan_in_median": med(fin),
    "fan_out_max": max(fout), "fan_out_median": med(fout),
    "instability_mean": round(sum(inst) / len(inst), 4),
    "instability_modules_with_edges": len(inst),
    "newman_q": round(newman_q, 4),
    "newman_q_file_edges": M,
    "newman_q_files_with_edges": len(deg),
    "dependency_attraction": round(max(fin) / len(named), 4),
    "dependency_attraction_module": "%s (fan-in %d)" % (top_in, fan_in[top_in]),
    "api_boundary_ratio": round(api_public / api_total, 4),
    "api_boundary_sites_total": api_total,
    "api_boundary_sites_exported": api_public,
    "api_boundary_leaks_by_target_top20": {
        m: {"sites": v[0], "non_exported": v[0] - v[1]}
        for m, v in sorted(api_by_target.items(), key=lambda kv: -(kv[1][0] - kv[1][1]))[:20]},
    "public_surface_types_total": sum(surf_all),
    "complexity_concentration_all_modules": round(max(surf_all) / (sum(surf_all) / len(surf_all)), 4),
    "complexity_concentration_exporting_modules": round(max(surf_pos) / (sum(surf_pos) / len(surf_pos)), 4),
    "largest_surface_module": max(named, key=lambda m: surface.get(m, 0)),
    "largest_surface_types": max(surf_all),
    "god_modules": god,
    "god_modules_count": len(god),
    "fan_in": fan_in, "fan_out": fan_out, "public_surface_types": dict(surface),
    "edge_sites": {"%s -> %s" % e: n for e, n in sorted(edges.items())},
    "declared_edges": {"%s -> %s" % e: sorted(v) for e, v in sorted(declared.items())},
})
json.dump(graph, open(OUT + "/graph.json", "w"), indent=1)

samp = dict(HEADER)
samp.update({
    "seed": SEED,
    "central_10": central,
    "central_10_degree": {m: fan_in[m] + fan_out[m] for m in central},
    "random_10_stratified": rand10,
    "strata_frame": frame, "strata_quota": quota,
    "sampled_out_edges": len(s_out),
    "sampled_violations": fmt(sorted(s_viol)),
    "sampled_violation_rate": round(len(s_viol) / len(s_out), 4) if s_out else None,
    "sampled_guarded_violations": fmt(sorted(e for e in s_viol if guarded(e))),
    "sampled_declared_out": len(s_decl),
    "sampled_declared_unused": len(s_unused),
    "sampled_public_surface_types": s_surf,
    "sampled_complexity_concentration": round(max(s_pos) / (sum(s_pos) / len(s_pos)), 4) if s_pos else None,
    "sampled_api_boundary": {m: {"inbound_sites": api_by_target[m][0],
                                 "exported_sites": api_by_target[m][1]}
                             for m in sampled if m in api_by_target},
    "isi_frame_pairs": len(inc), "isi_frame_sites": sum(w),
})
json.dump(samp, open(OUT + "/sampling.json", "w"), indent=1)
cand = dict(HEADER)
cand.update({"seed": SEED, "sites": picked})
json.dump(cand, open(OUT + "/isi_candidates.json", "w"), indent=1)
print(json.dumps({k: v for k, v in graph.items()
                  if not isinstance(v, (dict, list)) or k in
                  ("resolution_stats", "declared_stats", "declared_kinds", "scc_sizes",
                   "violations_by_source_area", "declared_graph_scc_sizes")}, indent=1))
print(json.dumps({k: v for k, v in samp.items() if k != "sampled_api_boundary"}, indent=1))
