#!/usr/bin/env python3
"""Actual inter-module dependency graph for spree/spree (Phase 3).

Repo: spree/spree | https://github.com/spree/spree.git
Pinned SHA: 3b2a8625f1009f9ff9d12468c039702bf2697baf | clone date 2026-07-17
Modules (frozen map data/module-maps/spree.json): core, api, admin, dashboard,
emails, each rooted at spree/<name>/.

Method (solidus_graph.py pattern, pilot-validated): a Zeitwerk path->constant
camelization index maps every .rb under each gem's app/ + lib/ to the constant it
defines; a regex scan over app/ + lib/ sources (.rb + .erb, full-line Ruby comments
and ERB <%# %> comments stripped first) finds qualified Spree::... constant
references (including string-embedded ones like class_name: "Spree::X"); each
reference resolves to its defining module by longest-prefix match against the
index, falling back to namespace ownership (Spree::Api -> api, Spree::Admin ->
admin, Spree::Dashboard -> dashboard, Spree -> core). Self-references dropped from
module edges. spec/, vendor/, node_modules/, fixtures/ excluded per the frozen map.

Outputs (stdout JSON): module edges with site/file counts, fan-in/out,
instability, SCC cycles, newman_q on the file-level reference graph under the
module partition, defined-constant surface per module, resolution diagnostics.
Side file: cross-module reference sites JSONL for ISI sampling (arg 2).

Precision limits (recorded in module map): metaprogramming (const_get,
constantize), unqualified relative constant references inside the shared Spree
namespace, monkey patches, and Rails string-reference channels are invisible.
"""
import json, os, re, sys
from collections import defaultdict

ROOT = sys.argv[1] if len(sys.argv) > 1 else "workdir/spree"
SITES_OUT = sys.argv[2] if len(sys.argv) > 2 else None
MODULES = ["core", "api", "admin", "dashboard", "emails"]
GEMROOT = {m: os.path.join("spree", m) for m in MODULES}
LAYER_RE = re.compile(r"^app/[^/]+/(?:concerns/)?")
SKIP_DIRS = ("spec", "vendor", "node_modules", "fixtures")

ACRONYMS = {"api": "Api", "cli": "Cli", "csv": "Csv", "json": "Json", "oauth": "Oauth"}

def camelize(seg):
    return "".join(ACRONYMS.get(p, p.capitalize() if p and not p[0].isupper() else p)
                   for p in seg.split("_"))

def const_from_path(rel):
    # rel like app/models/spree/product.rb or lib/spree/api.rb (relative to gem root)
    if rel.startswith("app/"):
        rel2 = LAYER_RE.sub("", rel)
        if rel2 == rel:
            return None
    elif rel.startswith("lib/"):
        rel2 = rel[4:]
    else:
        return None
    if not rel2.endswith(".rb"):
        return None
    segs = rel2[:-3].split("/")
    return "::".join(camelize(s) for s in segs)

# --- 1. defined-constant index --------------------------------------------------
const_owner = {}
const_file = {}
defs_per_module = defaultdict(set)
collisions = []
for m in MODULES:
    for base in ("app", "lib"):
        d = os.path.join(ROOT, GEMROOT[m], base)
        if not os.path.isdir(d):
            continue
        for dirpath, dirnames, filenames in os.walk(d):
            dirnames[:] = [x for x in dirnames if x not in SKIP_DIRS]
            for fn in filenames:
                if not fn.endswith(".rb"):
                    continue
                full = os.path.join(dirpath, fn)
                rel_gem = os.path.relpath(full, os.path.join(ROOT, GEMROOT[m]))
                c = const_from_path(rel_gem)
                if c:
                    if c in const_owner and const_owner[c] != m:
                        collisions.append((c, const_owner[c], m))
                    else:
                        const_owner.setdefault(c, m)
                        const_file.setdefault(c, os.path.relpath(full, ROOT))
                    defs_per_module[m].add(c)

NS_FALLBACK = [
    ("Spree::Api", "api"),
    ("Spree::Admin", "admin"),
    ("Spree::Dashboard", "dashboard"),
    ("Spree::Core", "core"),
    ("Spree", "core"),  # root namespace defined in core
]

REF_RE = re.compile(r"\b(Spree(?:::[A-Z][A-Za-z0-9_]*)*)")
RB_COMMENT_RE = re.compile(r"^\s*#")
ERB_COMMENT_RE = re.compile(r"<%#.*?%>", re.S)

def resolve(const):
    parts = const.split("::")
    for i in range(len(parts), 0, -1):
        pref = "::".join(parts[:i])
        if pref in const_owner:
            return const_owner[pref], pref, "index"
    for pref, mod in NS_FALLBACK:
        if const == pref or const.startswith(pref + "::"):
            return mod, None, "ns-fallback"
    return None, None, "unresolved"

def strip_comments(text, is_erb):
    if is_erb:
        text = ERB_COMMENT_RE.sub("", text)
        return text
    return "\n".join(l for l in text.splitlines() if not RB_COMMENT_RE.match(l))

# --- 2. reference scan ------------------------------------------------------------
pair_sites = defaultdict(int)
pair_files = defaultdict(set)
file_edges = set()          # (src_file, dst_file) cross- AND intra-module, deduped
file_module = {}
unresolved = defaultdict(int)
resolution_counts = defaultdict(int)
sites = []

for m in MODULES:
    for base in ("app", "lib"):
        d = os.path.join(ROOT, GEMROOT[m], base)
        if not os.path.isdir(d):
            continue
        for dirpath, dirnames, filenames in os.walk(d):
            dirnames[:] = [x for x in dirnames if x not in SKIP_DIRS]
            for fn in filenames:
                is_erb = fn.endswith(".erb")
                if not (fn.endswith(".rb") or is_erb):
                    continue
                full = os.path.join(dirpath, fn)
                rel = os.path.relpath(full, ROOT)
                file_module[rel] = m
                try:
                    raw = open(full, encoding="utf-8", errors="replace").read()
                except OSError:
                    continue
                text = strip_comments(raw, is_erb)
                for lineno, line in enumerate(text.splitlines(), 1):
                    for match in REF_RE.finditer(line):
                        const = match.group(1)
                        dst, dst_pref, how = resolve(const)
                        resolution_counts[how] += 1
                        if dst is None:
                            unresolved[const] += 1
                            continue
                        if dst_pref:
                            dfile = const_file[dst_pref]
                            if dfile != rel:
                                file_edges.add((rel, dfile))
                        if dst == m:
                            continue
                        pair_sites[(m, dst)] += 1
                        pair_files[(m, dst)].add(rel)
                        sites.append({"src_module": m, "dst_module": dst,
                                      "file": rel, "line": lineno,
                                      "const": const, "code": line.strip()[:300]})

# --- 3. module graph metrics -------------------------------------------------------
edges = sorted(pair_sites.keys())
fan_out = {m: len([e for e in edges if e[0] == m]) for m in MODULES}
fan_in = {m: len([e for e in edges if e[1] == m]) for m in MODULES}

def median(xs):
    xs = sorted(xs); n = len(xs)
    return (xs[n//2] if n % 2 else (xs[n//2-1]+xs[n//2])/2)

med_in, med_out = median(list(fan_in.values())), median(list(fan_out.values()))
inst = {m: (fan_out[m]/(fan_in[m]+fan_out[m]) if fan_in[m]+fan_out[m] else None)
        for m in MODULES}
inst_vals = [v for v in inst.values() if v is not None]

# SCC (iterative Tarjan not needed at 5 nodes; recursive fine)
adj = defaultdict(list)
for a, b in edges:
    adj[a].append(b)
idx, low, onstk, stk, sccs = {}, {}, set(), [], []
ctr = [0]
def sc(v):
    idx[v] = low[v] = ctr[0]; ctr[0] += 1
    stk.append(v); onstk.add(v)
    for w in adj[v]:
        if w not in idx:
            sc(w); low[v] = min(low[v], low[w])
        elif w in onstk:
            low[v] = min(low[v], idx[w])
    if low[v] == idx[v]:
        comp = []
        while True:
            w = stk.pop(); onstk.discard(w); comp.append(w)
            if w == v: break
        sccs.append(comp)
for v in MODULES:
    if v not in idx:
        sc(v)
cycles = [c for c in sccs if len(c) > 1]

# Newman Q: undirected deduped file-level reference graph, module partition
und = set()
for a, b in file_edges:
    und.add(tuple(sorted((a, b))))
m2 = len(und)
deg = defaultdict(int)
for a, b in und:
    deg[a] += 1; deg[b] += 1
Q = 0.0
if m2:
    intra = sum(1 for a, b in und if file_module[a] == file_module[b])
    Q = intra / m2
    comm_deg = defaultdict(int)
    for n, dg in deg.items():
        comm_deg[file_module[n]] += dg
    Q -= sum((dd/(2*m2))**2 for dd in comm_deg.values())

if SITES_OUT:
    with open(SITES_OUT, "w") as f:
        for s in sites:
            f.write(json.dumps(s) + "\n")

out = {
    "modules": MODULES,
    "defined_constants_per_module": {m: len(defs_per_module[m]) for m in MODULES},
    "collisions": collisions[:20],
    "edges_actual": [{"from": a, "to": b, "sites": pair_sites[(a, b)],
                      "files": len(pair_files[(a, b)])} for a, b in edges],
    "fan_in": fan_in, "fan_out": fan_out,
    "median_fan_in": med_in, "median_fan_out": med_out,
    "instability": inst,
    "instability_mean": sum(inst_vals)/len(inst_vals) if inst_vals else None,
    "cycles": len(cycles), "largest_cycle": max((len(c) for c in cycles), default=0),
    "cycle_members": cycles,
    "newman_q": round(Q, 4), "newman_nodes": len(file_module), "newman_edges": m2,
    "resolution_counts": dict(resolution_counts),
    "top_unresolved": sorted(unresolved.items(), key=lambda x: -x[1])[:15],
}
print(json.dumps(out, indent=1))
