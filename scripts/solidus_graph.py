#!/usr/bin/env python3
"""Actual inter-module dependency graph for solidusio/solidus (pilot).

Method: Zeitwerk path->constant camelization builds the defined-constant index per
engine (module); a regex scan over each engine's app/ + lib/ sources (.rb + .erb)
finds qualified constant references (Spree::..., SolidusAdmin::..., etc., including
string-embedded ones like class_name: "Spree::X"); each reference is resolved to its
defining module by longest-prefix match against the index. Self-references dropped.
Precision limits (recorded in module map): metaprogramming (const_get/constantize),
relative (unqualified) constant references, monkey patches invisible.
"""
import json, os, re, sys, subprocess
from collections import defaultdict

ROOT = sys.argv[1] if len(sys.argv) > 1 else "workdir/solidus"
MODULES = ["core", "api", "backend", "admin", "promotions", "legacy_promotions", "sample"]
LAYER_RE = re.compile(r"^app/[^/]+/(?:concerns/)?")

def camelize(seg):
    return "".join(p.capitalize() if not p[0].isupper() else p for p in seg.split("_"))

def const_from_path(rel):
    # rel like app/models/spree/product.rb or lib/spree/core.rb
    if rel.startswith("app/"):
        rel2 = LAYER_RE.sub("", rel)
        if rel2 == rel:  # file directly under app/ (unusual) -> skip
            return None
    elif rel.startswith("lib/"):
        rel2 = rel[4:]
    else:
        return None
    rel2 = rel2[:-3]  # strip .rb
    segs = rel2.split("/")
    return "::".join(camelize(s) for s in segs)

# --- 1. defined-constant index -------------------------------------------------
const_owner = {}   # constant string -> module
defs_per_module = defaultdict(set)
for m in MODULES:
    for base in ("app", "lib"):
        d = os.path.join(ROOT, m, base)
        if not os.path.isdir(d):
            continue
        for dirpath, dirnames, filenames in os.walk(d):
            dirnames[:] = [x for x in dirnames if x not in ("spec", "vendor", "node_modules", "fixtures")]
            for fn in filenames:
                if not fn.endswith(".rb"):
                    continue
                full = os.path.join(dirpath, fn)
                rel = os.path.relpath(full, os.path.join(ROOT, m))
                c = const_from_path(rel)
                if c:
                    # first definer wins; collisions logged
                    if c in const_owner and const_owner[c] != m:
                        collisions.append((c, const_owner[c], m))
                    else:
                        const_owner.setdefault(c, m)
                    defs_per_module[m].add(c)

collisions = []

# Root namespaces owned by construction
NS_FALLBACK = [
    ("SolidusAdmin", "admin"),
    ("SolidusPromotions", "promotions"),
    ("SolidusLegacyPromotions", "legacy_promotions"),
    ("Spree::Api", "api"),
    ("Spree::Admin", "backend"),
    ("Spree::Backend", "backend"),
    ("Spree::Core", "core"),
    ("Spree::Sample", "sample"),
    ("Spree", "core"),  # Spree root module defined in core
]

REF_RE = re.compile(r"\b((?:Spree|SolidusAdmin|SolidusPromotions|SolidusLegacyPromotions)(?:::[A-Z][A-Za-z0-9_]*)*)")

def resolve(const):
    parts = const.split("::")
    for i in range(len(parts), 0, -1):
        pref = "::".join(parts[:i])
        if pref in const_owner:
            return const_owner[pref], "index"
    for pref, mod in NS_FALLBACK:
        if const == pref or const.startswith(pref + "::"):
            return mod, "ns-fallback"
    return None, "unresolved"

# --- 2. reference scan ---------------------------------------------------------
pair_sites = defaultdict(int)     # (src_mod, dst_mod) -> reference-site count
pair_files = defaultdict(set)     # (src_mod, dst_mod) -> distinct source files
file_edges = defaultdict(int)     # (src_file, dst_file) for newman_q (file-level)
file_module = {}                  # rel file -> module
unresolved = defaultdict(int)
resolution_counts = defaultdict(int)

for m in MODULES:
    for base in ("app", "lib"):
        d = os.path.join(ROOT, m, base)
        if not os.path.isdir(d):
            continue
        for dirpath, dirnames, filenames in os.walk(d):
            dirnames[:] = [x for x in dirnames if x not in ("spec", "vendor", "node_modules", "fixtures")]
            for fn in filenames:
                if not (fn.endswith(".rb") or fn.endswith(".erb")):
                    continue
                full = os.path.join(dirpath, fn)
                rel = os.path.relpath(full, ROOT)
                file_module[rel] = m
                try:
                    text = open(full, encoding="utf-8", errors="replace").read()
                except OSError:
                    continue
                own_const = const_from_path(os.path.relpath(full, os.path.join(ROOT, m))) if fn.endswith(".rb") else None
                for match in REF_RE.finditer(text):
                    const = match.group(1)
                    dst, how = resolve(const)
                    resolution_counts[how] += 1
                    if dst is None:
                        unresolved[const] += 1
                        continue
                    # file-level edge (intra AND inter module) for newman_q
                    parts = const.split("::")
                    dst_file = None
                    for i in range(len(parts), 0, -1):
                        pref = "::".join(parts[:i])
                        if pref in const_owner:
                            dst_file = pref
                            break
                    if dst_file and const_owner[dst_file] != m or (dst_file and own_const != dst_file):
                        file_edges[(rel, dst_file)] += 1
                    if dst == m:
                        continue
                    pair_sites[(m, dst)] += 1
                    pair_files[(m, dst)].add(rel)

# --- 3. module graph metrics ---------------------------------------------------
edges = sorted(pair_sites.keys())
mods = MODULES
fan_out = {m: len([e for e in edges if e[0] == m]) for m in mods}
fan_in = {m: len([e for e in edges if e[1] == m]) for m in mods}

def median(xs):
    xs = sorted(xs); n = len(xs)
    return (xs[n//2] if n % 2 else (xs[n//2-1]+xs[n//2])/2)

med_in, med_out = median(list(fan_in.values())), median(list(fan_out.values()))
god = sorted({m for m in mods if (med_in and fan_in[m] > 3*med_in) or (med_out and fan_out[m] > 3*med_out)}
             | {m for m in mods if med_in == 0 and fan_in[m] > 0 and False})

inst = {m: (fan_out[m]/(fan_in[m]+fan_out[m]) if fan_in[m]+fan_out[m] else None) for m in mods}
inst_vals = [v for v in inst.values() if v is not None]

# SCC (Tarjan) on module graph
adj = defaultdict(list)
for a, b in edges: adj[a].append(b)
index_ctr = [0]; stack = []; onstack = set(); idx = {}; low = {}; sccs = []
def strongconnect(v):
    idx[v] = low[v] = index_ctr[0]; index_ctr[0] += 1
    stack.append(v); onstack.add(v)
    for w in adj[v]:
        if w not in idx:
            strongconnect(w); low[v] = min(low[v], low[w])
        elif w in onstack:
            low[v] = min(low[v], idx[w])
    if low[v] == idx[v]:
        comp = []
        while True:
            w = stack.pop(); onstack.discard(w); comp.append(w)
            if w == v: break
        sccs.append(comp)
for v in mods:
    if v not in idx: strongconnect(v)
cycles = [c for c in sccs if len(c) > 1]

# Newman Q on undirected file-level graph, partition = modules
und = defaultdict(int)
for (a, b), w in file_edges.items():
    # b is a constant name; map to module via owner, node id = "const:"+b
    pass
# Build proper file-level graph: dst constant -> its defining module file path unknown here;
# use constant node grouped into its owner module.
nodes = set()
und_edges = defaultdict(int)
node_comm = {}
for f, m in file_module.items():
    nodes.add(f); node_comm[f] = m
for (src, dstconst), w in file_edges.items():
    dstmod = const_owner[dstconst]
    dnode = "C::" + dstconst
    nodes.add(dnode); node_comm[dnode] = dstmod
    key = tuple(sorted((src, dnode)))
    und_edges[key] += 1  # unweighted per file-pair (dedupe repeats below)
und_edges = {k: 1 for k in und_edges}  # dedupe: unweighted
m2 = sum(und_edges.values())
deg = defaultdict(int)
for (a, b) in und_edges: deg[a] += 1; deg[b] += 1
Q = 0.0
if m2:
    for (a, b) in und_edges:
        if node_comm[a] == node_comm[b]:
            Q += 1.0/m2
    # subtract expected: sum over communities of (sum_deg/2m)^2
    comm_deg = defaultdict(int)
    for n2, dg in deg.items(): comm_deg[node_comm[n2]] += dg
    Q -= sum((dd/(2*m2))**2 for dd in comm_deg.values())

out = {
    "modules": mods,
    "defined_constants_per_module": {m: len(defs_per_module[m]) for m in mods},
    "collisions": collisions[:20],
    "edges_actual": [{"from": a, "to": b, "sites": pair_sites[(a,b)], "files": len(pair_files[(a,b)])} for a, b in edges],
    "fan_in": fan_in, "fan_out": fan_out,
    "median_fan_in": med_in, "median_fan_out": med_out,
    "god_modules": god,
    "instability": inst, "instability_mean": sum(inst_vals)/len(inst_vals) if inst_vals else None,
    "cycles": len(cycles), "largest_cycle": max((len(c) for c in cycles), default=0),
    "cycle_members": cycles,
    "newman_q": round(Q, 4), "newman_nodes": len(nodes), "newman_edges": m2,
    "resolution_counts": dict(resolution_counts),
    "top_unresolved": sorted(unresolved.items(), key=lambda x: -x[1])[:15],
}
print(json.dumps(out, indent=1))
