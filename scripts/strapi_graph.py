#!/usr/bin/env python3
"""strapi/strapi -- Phase 3 module-graph construction and Study B metrics.

Inputs:
  data/raw/strapi/depcruise.json   (dependency-cruiser 18.1.0 + typescript 5.9.3,
                                    config data/raw/strapi/depcruise.config.cjs)
  data/module-maps/strapi.json     (frozen module map, 37 workspace packages)
  workdir/strapi/packages/*/*/package.json (manifests: names, deps, exports maps)

Resolution model: dependency-cruiser resolves relative/intra-package imports on the
filesystem; cross-workspace imports (@strapi/*, create-strapi*) are intentionally
left unresolved (no node_modules) and are resolved here against the closed set of
workspace package names declared in the manifests, with the `exports`/`source`
fields giving the target entry file. Workspace names are globally unique, so this
mapping is exact for edge existence; only the *file-level* attachment of a deep
subpath falls back to the target package's entry node when the subpath does not
correspond to a source file.

Outputs:
  data/raw/strapi/graph.json    (module graph, metrics, api-boundary accounting)
  data/raw/strapi/sites.jsonl   (one line per cross-module reference site)

Run from the lab root: python3 scripts/strapi_graph.py
"""
import json
import os
import re
import statistics
from collections import defaultdict

LAB = os.getcwd()
REPO = "workdir/strapi"
RAW = "data/raw/strapi"

mm = json.load(open("data/module-maps/strapi.json"))
MODULES = mm["modules"]  # name -> ["packages/<fam>/<dir>/**"]

# path prefix -> module
prefix2mod = {}
for name, globs in MODULES.items():
    for g in globs:
        prefix2mod[g[:-2]] = name  # strip "**" -> "packages/x/y/"
        assert g.endswith("/**")

def path_module(p):
    for pref, name in prefix2mod.items():
        if p.startswith(pref) or p == pref[:-1]:
            return name
    return None

# manifests: package name -> module, exports map, entry sources
name2mod, pkginfo = {}, {}
for name, globs in MODULES.items():
    pdir = globs[0][:-2]  # packages/x/y/
    man = json.load(open(os.path.join(REPO, pdir, "package.json")))
    name2mod[man["name"]] = name
    pkginfo[name] = {"dir": pdir, "pkgname": man["name"],
                     "exports": man.get("exports"), "source": man.get("source"),
                     "main": man.get("main"),
                     "deps": sorted(set(man.get("dependencies", {})) & set()),
                     }
    pkginfo[name]["dep_sections"] = {
        "dependencies": list(man.get("dependencies", {})),
        "devDependencies": list(man.get("devDependencies", {})),
        "peerDependencies": list(man.get("peerDependencies", {})),
    }

WS_NAMES = sorted(name2mod, key=len, reverse=True)

# ---- declared module graph -------------------------------------------------
declared = {}         # (src_mod, dst_mod) -> set(sections)
for name in MODULES:
    for section, deps in pkginfo[name]["dep_sections"].items():
        for d in deps:
            if d in name2mod and name2mod[d] != name:
                declared.setdefault((name, name2mod[d]), set()).add(section)

# ---- exports-map matching for API boundary ---------------------------------
def exports_match(pkgname, subpath):
    """Return ('public'|'wildcard'|'bypass'|'bare-main', source_file_or_None)."""
    mod = name2mod[pkgname]
    info = pkginfo[mod]
    exp = info["exports"]
    key = "." if not subpath else "./" + subpath
    def src_of(v):
        if isinstance(v, str):
            return v
        if isinstance(v, dict):
            return v.get("source") or v.get("types") or v.get("default")
        return None
    if exp is None:
        # no exports map: bare import of main is the public entry; any subpath is
        # filesystem-open (Node legacy resolution) but bypasses the barrel
        if not subpath:
            return "public", info.get("source") or info.get("main")
        return "bypass", None
    if key in exp:
        return "public", src_of(exp[key])
    # wildcard patterns like "./*"
    for k, v in exp.items():
        if "*" in k:
            pat = re.escape(k).replace(r"\*", "(.+)")
            m = re.fullmatch(pat, key)
            if m:
                tgt = src_of(v)
                if tgt and "*" in tgt:
                    tgt = tgt.replace("*", m.group(1))
                return "wildcard", tgt
    return "bypass", None

def resolve_target_file(pkgname, subpath):
    kind, src = exports_match(pkgname, subpath)
    mod = name2mod[pkgname]
    pdir = pkginfo[mod]["dir"]
    if src:
        cand = os.path.normpath(os.path.join(pdir, src))
        for c in (cand, cand + ".ts", cand + ".tsx", cand + ".js",
                  os.path.join(cand, "index.ts"), os.path.join(cand, "index.js")):
            if os.path.exists(os.path.join(REPO, c)):
                return kind, c
    return kind, pdir + "package.json"  # synthetic module-entry node (pdir has trailing slash)

# Scaffold/codegen assets shipped INSIDE packages: these files are copied into
# generated end-user apps (create-strapi-app templates) or applied to user apps
# (upgrade codemod resources); their imports resolve in the *generated* app, not
# in this workspace. Excluding them from the reference graph is an adapter delta
# logged in data/module-maps/strapi.md. They still count as module files for CCI.
SCAFFOLD_PREFIXES = (
    "packages/cli/create-strapi-app/templates/",
    "packages/utils/upgrade/resources/",
)

TYPE_RE_CACHE = {}
def type_only_scan(src_file, spec):
    """depcruise marks unresolved deps 'unknown', losing type-only info; recover
    it by scanning the import statement in the source (regex, logged as scan)."""
    try:
        txt = TYPE_RE_CACHE.setdefault(
            src_file, open(os.path.join(REPO, src_file), encoding="utf-8",
                           errors="replace").read())
    except OSError:
        return False
    pat = re.compile(
        r"(?:import|export)\s+type\s[^;]*?from\s+['\"]" + re.escape(spec) + r"['\"]")
    plain = re.compile(
        r"(?:import|export)\s+(?!type\s)[^;]*?from\s+['\"]" + re.escape(spec) + r"['\"]"
        r"|require\(['\"]" + re.escape(spec) + r"['\"]\)"
        r"|import\(['\"]" + re.escape(spec) + r"['\"]\)")
    return bool(pat.search(txt)) and not plain.search(txt)

# ---- walk depcruise output -------------------------------------------------
dc = json.load(open(f"{RAW}/depcruise.json"))
files_in_scope = set()
file_edges = set()            # undirected file pairs (for newman_q)
mod_edge_sites = defaultdict(list)   # (src_mod, dst_mod) -> [site dict]
external_sites = 0
unmapped_files = []
unresolved_rel = []

for m in dc["modules"]:
    src = m["source"]
    if not src.startswith("packages/"):
        continue
    if src.startswith(SCAFFOLD_PREFIXES):
        continue
    smod = path_module(src)
    if smod is None:
        unmapped_files.append(src)
        continue
    files_in_scope.add(src)
    for dep in m["dependencies"]:
        spec = dep["module"]
        typeonly = "type-only" in dep.get("dependencyTypes", [])
        dyn = bool(dep.get("dynamic"))
        if not dep.get("couldNotResolve"):
            tgt = dep["resolved"]
            tmod = path_module(tgt) if tgt.startswith("packages/") else None
            if tmod is None:
                continue
            file_edges.add(tuple(sorted((src, tgt))))
            if tmod != smod:
                mod_edge_sites[(smod, tmod)].append(
                    {"file": src, "spec": spec, "target_file": tgt,
                     "via": "relative-cross-package", "type_only": typeonly,
                     "dynamic": dyn, "api": "bypass"})
        else:
            hit = next((w for w in WS_NAMES
                        if spec == w or spec.startswith(w + "/")), None)
            if hit is None:
                if spec.startswith("."):
                    unresolved_rel.append((src, spec))
                else:
                    external_sites += 1
                continue
            tmod = name2mod[hit]
            subpath = spec[len(hit) + 1:] if len(spec) > len(hit) else ""
            kind, tfile = resolve_target_file(hit, subpath)
            file_edges.add(tuple(sorted((src, tfile))))
            if tmod != smod:
                mod_edge_sites[(smod, tmod)].append(
                    {"file": src, "spec": spec, "target_file": tfile,
                     "via": "package-name",
                     "type_only": typeonly or type_only_scan(src, spec),
                     "type_only_source": "scan",
                     "dynamic": dyn, "api": kind})

# ---- module-level metrics --------------------------------------------------
edges = sorted(mod_edge_sites)          # unweighted directed module edges
nodes = sorted(MODULES)
fan_out = defaultdict(int); fan_in = defaultdict(int)
for a, b in edges:
    fan_out[a] += 1; fan_in[b] += 1
fi = [fan_in[n] for n in nodes]; fo = [fan_out[n] for n in nodes]

def tarjan(nodes, adj):
    idx, low, st, on, out, res = {}, {}, [], set(), [0], []
    def strong(v):
        idx[v] = low[v] = out[0]; out[0] += 1
        st.append(v); on.add(v)
        for w in adj.get(v, ()):  # noqa
            if w not in idx:
                strong(w); low[v] = min(low[v], low[w])
            elif w in on:
                low[v] = min(low[v], idx[w])
        if low[v] == idx[v]:
            comp = []
            while True:
                w = st.pop(); on.discard(w); comp.append(w)
                if w == v: break
            res.append(comp)
    import sys
    sys.setrecursionlimit(10000)
    for v in nodes:
        if v not in idx:
            strong(v)
    return res

adj = defaultdict(list)
for a, b in edges:
    adj[a].append(b)
sccs = [c for c in tarjan(nodes, adj) if len(c) > 1]

inst = []
for n in nodes:
    ca, ce = fan_in[n], fan_out[n]
    if ca + ce:
        inst.append(ce / (ca + ce))
instability_mean = sum(inst) / len(inst)

# newman_q on the file-level undirected graph under the module partition
deg = defaultdict(int); m2 = 0
intra = 0
fe = [e for e in file_edges if e[0] != e[1]]
for a, b in fe:
    deg[a] += 1; deg[b] += 1
mtot = len(fe)
comm = {}
for f in set(deg) | files_in_scope:
    comm[f] = path_module(f)
q = 0.0
for a, b in fe:
    if comm.get(a) and comm.get(a) == comm.get(b):
        intra += 1
# Q = sum_c (e_c/m - (d_c/2m)^2)
dc_sum = defaultdict(int); ec = defaultdict(int)
for a, b in fe:
    if comm.get(a): dc_sum[comm[a]] += 1
    if comm.get(b): dc_sum[comm[b]] += 1
    if comm.get(a) and comm.get(a) == comm.get(b):
        ec[comm[a]] += 1
newman_q = sum(ec[c] / mtot - (dc_sum[c] / (2 * mtot)) ** 2 for c in nodes)

# ---- declared vs actual ----------------------------------------------------
actual = set(edges)
decl_all = set(declared)
violations = sorted(actual - decl_all)
declared_unused = sorted(decl_all - actual)
viol_runtime_decl = sorted(  # stricter: declared means runtime `dependencies` only
    e for e in actual
    if e not in {k for k, v in declared.items() if "dependencies" in v})
guarded = sorted(e for e in violations
                 if all(s["dynamic"] for s in mod_edge_sites[e]))
typeonly_edges = sorted(e for e in actual
                        if all(s["type_only"] for s in mod_edge_sites[e]))
# declared-graph cycles (deps+devDeps+peers): the graph the nx task runner sees,
# relevant to the repo's own --nx-ignore-cycles flag
decl_adj = defaultdict(list)
for a, b in decl_all:
    decl_adj[a].append(b)
decl_sccs = [c for c in tarjan(nodes, decl_adj) if len(c) > 1]
typeonly_viol = sorted(e for e in violations if e in set(typeonly_edges))

# ---- api boundary ratio ----------------------------------------------------
all_sites = [s for e in edges for s in mod_edge_sites[e]]
api_counts = defaultdict(int)
for s in all_sites:
    api_counts[s["api"]] += 1
public = api_counts["public"] + api_counts["wildcard"]
api_ratio = public / len(all_sites)

out = {
    "url": "https://github.com/strapi/strapi.git",
    "sha": "878314aff3a80bfd0671ab10875193bf4def82ca",
    "clone_date": "2026-07-17",
    "files_in_scope": len(files_in_scope),
    "unmapped_files": unmapped_files,
    "unresolved_relative_sites": unresolved_rel,
    "external_dep_sites": external_sites,
    "cross_module_sites": len(all_sites),
    "type_only_site_share": round(
        sum(1 for s in all_sites if s["type_only"]) / len(all_sites), 4),
    "dynamic_site_share": round(
        sum(1 for s in all_sites if s["dynamic"]) / len(all_sites), 4),
    "modules": len(nodes),
    "edges_actual": len(edges),
    "edges_actual_list": [list(e) + [len(mod_edge_sites[e])] for e in edges],
    "edges_declared": len(decl_all),
    "declared_sections": {f"{a}->{b}": sorted(v) for (a, b), v in sorted(declared.items())},
    "violations": [list(e) + [len(mod_edge_sites[e])] for e in violations],
    "violations_count": len(violations),
    "violation_rate": round(len(violations) / len(edges), 4),
    "violations_vs_runtime_deps_only": len(viol_runtime_decl),
    "violations_type_only_edges": [list(e) for e in typeonly_viol],
    "guarded_violations_dynamic_only": [list(e) for e in guarded],
    "declared_unused_edges": [list(e) for e in declared_unused],
    "declared_unused_count": len(declared_unused),
    "cycles": len(sccs),
    "largest_cycle_size": max((len(c) for c in sccs), default=0),
    "cycle_members": sorted(sccs, key=len, reverse=True),
    "declared_graph_cycles": [sorted(c) for c in decl_sccs],
    "scaffold_prefixes_excluded": list(SCAFFOLD_PREFIXES),
    "fan_in_max": max(fi), "fan_in_median": statistics.median(fi),
    "fan_out_max": max(fo), "fan_out_median": statistics.median(fo),
    "fan_in_by_module": {n: fan_in[n] for n in nodes},
    "fan_out_by_module": {n: fan_out[n] for n in nodes},
    "instability_mean": round(instability_mean, 4),
    "dependency_attraction": round(max(fi) / len(nodes), 4),
    "newman_q": round(newman_q, 4),
    "file_graph": {"nodes": len(set(deg) | files_in_scope), "edges": mtot,
                   "intra_module_edges": intra},
    "api_boundary": {"sites": len(all_sites), "public": api_counts["public"],
                     "wildcard": api_counts["wildcard"],
                     "bypass": api_counts["bypass"],
                     "ratio": round(api_ratio, 4)},
    "god_modules_rule": "fan_in or fan_out > 3x median (median fan >= 1 required)",
}
with open(f"{RAW}/graph.json", "w") as f:
    json.dump(out, f, indent=1)
with open(f"{RAW}/sites.jsonl", "w") as f:
    for e in edges:
        for s in mod_edge_sites[e]:
            f.write(json.dumps({"src_mod": e[0], "dst_mod": e[1], **s}) + "\n")
print(json.dumps({k: v for k, v in out.items()
                  if k not in ("edges_actual_list", "declared_sections",
                               "fan_in_by_module", "fan_out_by_module",
                               "unmapped_files", "unresolved_relative_sites",
                               "violations", "declared_unused_edges",
                               "cycle_members")}, indent=1))
