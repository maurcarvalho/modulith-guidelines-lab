#!/usr/bin/env python3
"""documenso/documenso: collapse dependency-cruiser file graphs to the module graph.

Repo: https://github.com/documenso/documenso.git
Pinned SHA: 40472bc26c1a78f4c77507e967253a0b2a68d3e7
Clone date: 2026-07-17

Inputs (produced per data/raw/documenso/commands.sh):
  data/raw/documenso/depcruise-remix.json
  data/raw/documenso/depcruise-openpage.json
  data/raw/documenso/depcruise-packages.json
  data/module-maps/documenso.json          (canonical module map)
  workdir/documenso/{apps,packages}/*/package.json (declared graph, live parse)

Output: data/raw/documenso/graph.json + stdout summary.

Notes:
- Declared graph = @documenso/* entries in dependencies+devDependencies of each
  mapped workspace package, filtered to the 11 mapped modules (excluded config/
  asset packages and external @documenso/nodemailer-resend dropped).
- Violations = directed module edges observed in the actual graph but absent
  from the DIRECT declared graph.
- newman_q computed on the deduped undirected file-level reference graph under
  the module partition (only files mapped to modules).
- api_boundary_ratio: cross-module import sites whose raw specifier is exactly
  '@documenso/<pkg>' (resolves to the package.json main barrel index.ts) over
  all cross-module import sites. Deep specifiers ('@documenso/<pkg>/...')
  bypass the barrel.
Stdlib-only (json/fnmatch/collections); python 3.9+.
"""
import fnmatch
import json
import sys
from collections import defaultdict

LAB = "."
RAW = LAB + "/data/raw/documenso"
WD = LAB + "/workdir/documenso"

mm = json.load(open(LAB + "/data/module-maps/documenso.json"))
MODULES = mm["modules"]

MOD_DIRS = {
    "remix": "apps/remix", "openpage-api": "apps/openpage-api",
    "api": "packages/api", "auth": "packages/auth", "ee": "packages/ee",
    "email": "packages/email", "lib": "packages/lib", "prisma": "packages/prisma",
    "signing": "packages/signing", "trpc": "packages/trpc", "ui": "packages/ui",
}
PKGNAME = {m: "@documenso/" + d.split("/")[1] if d.startswith("packages/") else "@documenso/" + m
           for m, d in MOD_DIRS.items()}
NAME2MOD = {v: k for k, v in PKGNAME.items()}


def file_module(path):
    for name, globs in MODULES.items():
        for g in globs:
            if fnmatch.fnmatch(path, g):
                return name
    return None


# ---- declared graph (live parse) ----
declared = set()
for mod, d in MOD_DIRS.items():
    pj = json.load(open(WD + "/" + d + "/package.json"))
    for sect in ("dependencies", "devDependencies"):
        for k in pj.get(sect, {}):
            if k in NAME2MOD and NAME2MOD[k] != mod:
                declared.add((mod, NAME2MOD[k]))

# ---- actual graph from depcruise ----
file_deps = {}          # source -> set of (resolved, specifier, frozenset(deptypes))
unresolved_internal = []
for part in ("remix", "openpage", "packages"):
    d = json.load(open(RAW + "/depcruise-%s.json" % part))
    for m in d["modules"]:
        src = m["source"]
        if src not in file_deps:
            file_deps[src] = set()
        for dep in m["dependencies"]:
            if dep.get("couldNotResolve"):
                spec = dep["module"]
                parts = spec.split("/")
                pkg = "/".join(parts[:2]) if spec.startswith("@documenso/") else None
                if pkg in NAME2MOD:
                    # unresolved workspace import (e.g. prisma codegen output not in
                    # git): fold into the graph via a pseudo target file derived from
                    # the specifier (the file exists after `prisma generate`).
                    tmod = NAME2MOD[pkg]
                    tdir = MOD_DIRS[tmod]
                    rest = "/".join(parts[2:])
                    pseudo = tdir + "/" + (rest + ".ts" if rest else "index.ts")
                    file_deps[src].add((pseudo, spec,
                                        frozenset(dep.get("dependencyTypes", []))))
                    unresolved_internal.append((src, spec))
                elif spec.startswith(("@documenso/", "~/", "@/")):
                    unresolved_internal.append((src, spec))
                continue
            file_deps[src].add((dep["resolved"], dep["module"],
                                frozenset(dep.get("dependencyTypes", []))))

# ---- collapse ----
edge_sites = defaultdict(int)            # (srcmod, dstmod) -> import-site count
edge_type_only = defaultdict(int)
bare_sites = defaultdict(int)            # cross-module sites via barrel specifier
deep_sites = defaultdict(int)
relative_cross = []
file_edges = set()                       # undirected deduped file pairs (mapped files only)
ext_targets = defaultdict(int)           # edges into excluded internal packages
inbound_files = defaultdict(set)         # module -> distinct files imported from outside

for src, deps in file_deps.items():
    sm = file_module(src)
    if sm is None:
        continue
    for resolved, spec, dtypes in deps:
        tm = file_module(resolved)
        if tm is None:
            if resolved.startswith(("packages/", "apps/")):
                ext_targets[resolved.split("/")[0] + "/" + resolved.split("/")[1]] += 1
            continue
        pair = tuple(sorted((src, resolved)))
        file_edges.add(pair)
        if tm == sm:
            continue
        edge_sites[(sm, tm)] += 1
        if "type-only" in dtypes:
            edge_type_only[(sm, tm)] += 1
        inbound_files[tm].add(resolved)
        if spec == PKGNAME.get(tm):
            bare_sites[(sm, tm)] += 1
        elif spec.startswith(PKGNAME.get(tm, "\0") + "/"):
            deep_sites[(sm, tm)] += 1
        else:
            relative_cross.append((src, resolved, spec))

actual = set(edge_sites)
violations = sorted(actual - declared)
unused = sorted(declared - actual)

# ---- module-graph health (unweighted) ----
mods = list(MODULES)
fan_out = {m: 0 for m in mods}
fan_in = {m: 0 for m in mods}
for (a, b) in actual:
    fan_out[a] += 1
    fan_in[b] += 1


def median(xs):
    xs = sorted(xs)
    n = len(xs)
    return (xs[n // 2 - 1] + xs[n // 2]) / 2 if n % 2 == 0 else xs[n // 2]


instab = []
for m in mods:
    ce, ca = fan_out[m], fan_in[m]
    if ca + ce:
        instab.append(ce / (ca + ce))
instability_mean = sum(instab) / len(instab)

# Tarjan SCC on module graph
adj = defaultdict(set)
for (a, b) in actual:
    adj[a].add(b)
index_counter = [0]
stack, lowlink, index, on_stack = [], {}, {}, set()
sccs = []


def strongconnect(v):
    index[v] = lowlink[v] = index_counter[0]
    index_counter[0] += 1
    stack.append(v)
    on_stack.add(v)
    for w in adj[v]:
        if w not in index:
            strongconnect(w)
            lowlink[v] = min(lowlink[v], lowlink[w])
        elif w in on_stack:
            lowlink[v] = min(lowlink[v], index[w])
    if lowlink[v] == index[v]:
        comp = []
        while True:
            w = stack.pop()
            on_stack.discard(w)
            comp.append(w)
            if w == v:
                break
        sccs.append(comp)


sys.setrecursionlimit(10000)
for v in mods:
    if v not in index:
        strongconnect(v)
cycles = [sorted(c) for c in sccs if len(c) > 1]

# ---- newman_q on file-level graph ----
deg = defaultdict(int)
intra = defaultdict(int)
tot_deg = defaultdict(int)
m_edges = len(file_edges)
for (a, b) in file_edges:
    ma, mb = file_module(a), file_module(b)
    deg[a] += 1
    deg[b] += 1
    tot_deg[ma] += 1
    tot_deg[mb] += 1
    if ma == mb:
        intra[ma] += 1
q = sum(intra[c] / m_edges - (tot_deg[c] / (2 * m_edges)) ** 2 for c in mods)

# ---- attraction, concentration, api boundary ----
attraction = max(fan_in.values()) / len(mods)
surfaces = {m: len(inbound_files[m]) for m in mods}
nonzero = [v for v in surfaces.values()]
concentration = max(nonzero) / (sum(nonzero) / len(nonzero))
total_sites = sum(edge_sites.values())
total_bare = sum(bare_sites.values())
api_ratio = total_bare / total_sites

out = {
    "repo": "documenso/documenso",
    "sha": "40472bc26c1a78f4c77507e967253a0b2a68d3e7",
    "modules": mods,
    "declared_edges": sorted(map(list, declared)),
    "actual_edges": {"%s->%s" % k: v for k, v in sorted(edge_sites.items())},
    "actual_edge_count": len(actual),
    "declared_edge_count": len(declared),
    "violations": ["%s->%s" % v for v in violations],
    "violation_sites": {"%s->%s" % v: edge_sites[v] for v in violations},
    "declared_unused_edges": ["%s->%s" % u for u in unused],
    "type_only_sites": {"%s->%s" % k: v for k, v in sorted(edge_type_only.items())},
    "type_only_share_cross_module": round(sum(edge_type_only.values()) / total_sites, 4),
    "bare_specifier_sites": total_bare,
    "deep_specifier_sites": sum(deep_sites.values()),
    "relative_cross_module_sites": len(relative_cross),
    "api_boundary_ratio": round(api_ratio, 4),
    "cross_module_sites_total": total_sites,
    "edges_to_excluded_packages": dict(ext_targets),
    "unresolved_internal_specifiers": len(unresolved_internal),
    "unresolved_examples": unresolved_internal[:10],
    "fan_in": fan_in, "fan_out": fan_out,
    "fan_in_median": median(list(fan_in.values())),
    "fan_out_median": median(list(fan_out.values())),
    "fan_in_max": max(fan_in.values()), "fan_out_max": max(fan_out.values()),
    "instability_mean": round(instability_mean, 4),
    "cycles": cycles,
    "newman_q": round(q, 4),
    "file_nodes": len({f for f in file_deps if file_module(f)}),
    "file_edges": m_edges,
    "dependency_attraction": round(attraction, 4),
    "external_surface_files": surfaces,
    "complexity_concentration": round(concentration, 4),
}
json.dump(out, open(RAW + "/graph.json", "w"), indent=2)
print(json.dumps({k: out[k] for k in (
    "declared_edge_count", "actual_edge_count", "violations", "declared_unused_edges",
    "cycles", "newman_q", "dependency_attraction", "complexity_concentration",
    "api_boundary_ratio", "instability_mean", "fan_in_median", "fan_out_median",
    "type_only_share_cross_module", "unresolved_internal_specifiers",
    "relative_cross_module_sites")}, indent=2))
