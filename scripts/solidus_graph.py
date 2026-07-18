#!/usr/bin/env python3
"""Actual inter-module dependency graph for solidusio/solidus (Phase 3 evaluation).

Repo: https://github.com/solidusio/solidus.git
Pinned SHA: d4463ad0109036caf507624ad521dd9879406bd9  (clone date 2026-07-17)

Method: Zeitwerk path->constant camelization builds the defined-constant index per
engine gem (module); a line-by-line regex scan over each engine's app/ + lib/
sources (.rb + .erb) finds qualified constant references (Spree::...,
SolidusAdmin::..., etc., including string-embedded ones like class_name:
"Spree::X", counted separately as a string channel); each reference is resolved to
its defining module by longest-prefix match against the index, with namespace-root
fallbacks. Self-module references are dropped from the module graph but kept in
the file-level graph for newman_q.

v2 changes vs the pilot (recorded as adapter deltas in the module map):
- COMMENT STRIPPING: .rb lines whose first non-blank char is '#' and ERB comment
  blocks (<%# .. %>) / HTML comment lines are skipped (pilot lesson: comment hits
  inflate edge site counts).
- collisions list initialization bug fixed; collisions now actually recorded.
- file-level graph for newman_q uses the defining FILE of the referenced constant
  (constant -> defining file recorded at index time), not constant-name proxy
  nodes; undirected, deduped, self-loops dropped.
- emits every cross-module reference site (file, line number, line text, src, dst,
  constant, in_string flag) as JSONL for the seeded ISI sampler.
- defined-constant count per module emitted as the path-derived public-surface
  proxy (adapter delta: no packwerk public/ convention in this repo).

Usage: python3.13 scripts/solidus_graph.py [repo_root] [sites_out.jsonl]
"""
import json, os, re, sys
from collections import defaultdict

ROOT = sys.argv[1] if len(sys.argv) > 1 else "workdir/solidus"
SITES_OUT = sys.argv[2] if len(sys.argv) > 2 else None
MODULES = ["core", "api", "backend", "admin", "promotions", "legacy_promotions", "sample"]
LAYER_RE = re.compile(r"^app/[^/]+/(?:concerns/)?")

def camelize(seg):
    return "".join(p.capitalize() if not p[0].isupper() else p for p in seg.split("_"))

def const_from_path(rel):
    if rel.startswith("app/"):
        rel2 = LAYER_RE.sub("", rel)
        if rel2 == rel:
            return None
    elif rel.startswith("lib/"):
        rel2 = rel[4:]
    else:
        return None
    rel2 = rel2[:-3]
    segs = rel2.split("/")
    return "::".join(camelize(s) for s in segs)

# --- 1. defined-constant index -------------------------------------------------
collisions = []
const_owner = {}        # constant -> module
const_file = {}         # constant -> defining file (repo-relative)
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
                rel_mod = os.path.relpath(full, os.path.join(ROOT, m))
                rel_repo = os.path.relpath(full, ROOT)
                c = const_from_path(rel_mod)
                if c:
                    if c in const_owner and const_owner[c] != m:
                        collisions.append((c, const_owner[c], m))
                    else:
                        const_owner.setdefault(c, m)
                        const_file.setdefault(c, rel_repo)
                    defs_per_module[m].add(c)

NS_FALLBACK = [
    ("SolidusAdmin", "admin"),
    ("SolidusPromotions", "promotions"),
    ("SolidusLegacyPromotions", "legacy_promotions"),
    ("Spree::Api", "api"),
    ("Spree::Admin", "backend"),
    ("Spree::Backend", "backend"),
    ("Spree::Core", "core"),
    ("Spree::Sample", "sample"),
    ("Spree", "core"),
]

REF_RE = re.compile(r"\b((?:Spree|SolidusAdmin|SolidusPromotions|SolidusLegacyPromotions)(?:::[A-Z][A-Za-z0-9_]*)*)")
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

# --- 2. reference scan ---------------------------------------------------------
pair_sites = defaultdict(int)
pair_string_sites = defaultdict(int)
pair_files = defaultdict(set)
file_edges = set()               # undirected file-pair edges (deduped)
file_module = {}
unresolved = defaultdict(int)
resolution_counts = defaultdict(int)
sites = []
comment_lines_skipped = 0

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
                if fn.endswith(".erb"):
                    text = ERB_COMMENT_RE.sub("", text)
                for lineno, line in enumerate(text.splitlines(), 1):
                    stripped = line.lstrip()
                    if fn.endswith(".rb") and stripped.startswith("#"):
                        comment_lines_skipped += 1
                        continue
                    if fn.endswith(".erb") and stripped.startswith("<!--"):
                        comment_lines_skipped += 1
                        continue
                    for match in REF_RE.finditer(line):
                        const = match.group(1)
                        dst, dst_pref, how = resolve(const)
                        resolution_counts[how] += 1
                        if dst is None:
                            unresolved[const] += 1
                            continue
                        in_string = match.start() > 0 and line[match.start()-1] in "\"'"
                        # file-level edge for newman_q
                        if dst_pref is not None:
                            dfile = const_file[dst_pref]
                            if dfile != rel:
                                file_edges.add(tuple(sorted((rel, dfile))))
                        if dst == m:
                            continue
                        pair_sites[(m, dst)] += 1
                        if in_string:
                            pair_string_sites[(m, dst)] += 1
                        pair_files[(m, dst)].add(rel)
                        sites.append({"file": rel, "line": lineno, "src": m, "dst": dst,
                                      "const": const, "in_string": in_string,
                                      "text": line.strip()[:240]})

# --- 3. module graph metrics ---------------------------------------------------
edges = sorted(pair_sites.keys())
mods = MODULES
fan_out = {m: len([e for e in edges if e[0] == m]) for m in mods}
fan_in = {m: len([e for e in edges if e[1] == m]) for m in mods}

def median(xs):
    xs = sorted(xs); n = len(xs)
    return (xs[n//2] if n % 2 else (xs[n//2-1]+xs[n//2])/2)

med_in, med_out = median(list(fan_in.values())), median(list(fan_out.values()))
god = sorted({m for m in mods if (med_in and fan_in[m] > 3*med_in) or (med_out and fan_out[m] > 3*med_out)})

inst = {m: (fan_out[m]/(fan_in[m]+fan_out[m]) if fan_in[m]+fan_out[m] else None) for m in mods}
inst_vals = [v for v in inst.values() if v is not None]

# SCC (Tarjan, iterative not needed at 7 nodes)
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
sys.setrecursionlimit(100000)
for v in mods:
    if v not in idx: strongconnect(v)
cycles = [c for c in sccs if len(c) > 1]

# Newman Q on undirected deduped file-level graph, partition = modules
m2 = len(file_edges)
deg = defaultdict(int)
for a, b in file_edges: deg[a] += 1; deg[b] += 1
Q = 0.0
if m2:
    intra = sum(1 for a, b in file_edges if file_module[a] == file_module[b])
    Q = intra / m2
    comm_deg = defaultdict(int)
    for n2, dg in deg.items(): comm_deg[file_module[n2]] += dg
    Q -= sum((dd/(2*m2))**2 for dd in comm_deg.values())

if SITES_OUT:
    with open(SITES_OUT, "w") as fh:
        for s in sites:
            fh.write(json.dumps(s) + "\n")

out = {
    "modules": mods,
    "defined_constants_per_module": {m: len(defs_per_module[m]) for m in mods},
    "collisions": collisions[:20],
    "collision_count": len(collisions),
    "comment_lines_skipped": comment_lines_skipped,
    "edges_actual": [{"from": a, "to": b, "sites": pair_sites[(a, b)],
                      "string_sites": pair_string_sites[(a, b)],
                      "files": len(pair_files[(a, b)])} for a, b in edges],
    "fan_in": fan_in, "fan_out": fan_out,
    "median_fan_in": med_in, "median_fan_out": med_out,
    "god_modules_raw": god,
    "instability": inst,
    "instability_mean": round(sum(inst_vals)/len(inst_vals), 4) if inst_vals else None,
    "cycles": len(cycles), "largest_cycle": max((len(c) for c in cycles), default=0),
    "cycle_members": cycles,
    "newman_q": round(Q, 4), "newman_nodes": len(file_module), "newman_edges": m2,
    "cross_module_sites_total": len(sites),
    "cross_module_string_sites_total": sum(pair_string_sites.values()),
    "resolution_counts": dict(resolution_counts),
    "top_unresolved": sorted(unresolved.items(), key=lambda x: -x[1])[:15],
}
print(json.dumps(out, indent=1))
