#!/usr/bin/env python3
"""Constant-resolution module graph for mastodon/mastodon (group C control).

Consumes the frozen module map data/module-maps/mastodon.json EXACTLY
(ordered globs, first-match = innermost-namespace rule; residual `core`).
Graph nodes = the 7 named modules + residual core; files = app/**/*.rb
(excluding app/javascript and the map's exclude list). Views (.haml) are
scoped out of the reference graph (template channel; logged as adapter delta).

Reference resolution: Zeitwerk path-camelization index (Mastodon's inflections
from config/initializers/inflections.rb) over all mapped .rb files; each
constant reference is resolved with Ruby-nesting semantics approximated by
trying the referencing file's own namespace prefixes innermost-first, then the
top-level index (longest prefix). Comments and string literals stripped before
scanning. class_name:/constantize string channels counted separately, never
merged into graph edges.

Usage: python3.13 scripts/mastodon_graph.py workdir/mastodon \
           data/module-maps/mastodon.json > data/raw/mastodon/graph.json
"""
import collections
import fnmatch
import json
import os
import re
import sys

REPO = sys.argv[1] if len(sys.argv) > 1 else "workdir/mastodon"
MAP = sys.argv[2] if len(sys.argv) > 2 else "data/module-maps/mastodon.json"

mm = json.load(open(MAP))
MODULES = list(mm["modules"].items())  # ordered: first match wins
EXCLUDE = mm["exclude"]
RESIDUAL = mm["residual"]


def excluded(rel):
    return any(fnmatch.fnmatch(rel, g) or fnmatch.fnmatch(rel, g.rstrip("*").rstrip("/") + "/*")
               for g in EXCLUDE)


def module_of(rel):
    for name, globs in MODULES:
        for g in globs:
            if fnmatch.fnmatch(rel, g):
                return name
    return None


# Zeitwerk camelization with Mastodon's inflection acronyms (initializers/inflections.rb)
ACRONYMS = {"activitypub": "ActivityPub", "activitystreams": "ActivityStreams",
            "ascii": "ASCII", "cli": "CLI", "deepl": "DeepL", "dsl": "DSL",
            "oauth": "OAuth", "oembed": "OEmbed", "ostatus": "OStatus",
            "pubsubhubbub": "PubSubHubbub", "rest": "REST", "rss": "RSS",
            "statsd": "StatsD", "seo": "SEO", "toc": "TOC", "url": "URL"}


def camelize(seg):
    if seg in ACRONYMS:
        return ACRONYMS[seg]
    return "".join(ACRONYMS.get(p, p.capitalize()) for p in seg.split("_"))


LAYER_DIRS = {"chewy", "controllers", "helpers", "inputs", "lib", "mailers", "models",
              "policies", "presenters", "serializers", "services", "validators", "workers"}


def defined_constant(rel):
    parts = rel.split("/")
    if parts[0] == "app" and len(parts) > 2 and parts[1] in LAYER_DIRS:
        segs = parts[2:]
    else:
        return None
    if segs and segs[0] == "concerns":
        segs = segs[1:]
    if not segs or not segs[-1].endswith(".rb"):
        return None
    segs[-1] = segs[-1][:-3]
    return "::".join(camelize(s) for s in segs)


# ---- collect mapped .rb files ----
rb_files = {}
for root, dirs, files in os.walk(os.path.join(REPO, "app")):
    dirs[:] = [d for d in dirs if d != "javascript"]
    for f in files:
        if not f.endswith(".rb"):
            continue
        rel = os.path.relpath(os.path.join(root, f), REPO)
        if excluded(rel):
            continue
        m = module_of(rel)
        if m:
            rb_files[rel] = m

# ---- defined-constant index ----
full_index = {}   # full constant name -> (file, module)
root_index = {}   # single-segment top-level constant -> (file, module)
surface = collections.Counter()  # defined constants per module (symbol-surface proxy)
for rel, mod in sorted(rb_files.items()):
    c = defined_constant(rel)
    if not c:
        continue
    full_index.setdefault(c, (rel, mod))
    surface[mod] += 1
    if "::" not in c:
        root_index.setdefault(c, (rel, mod))

CONST_RE = re.compile(r"(?<![A-Za-z0-9_:.])([A-Z][A-Za-z0-9_]*(?:::[A-Z][A-Za-z0-9_]*)*)")
COMMENT_RE = re.compile(r"(^|\s)#.*$", re.M)
STRING_RE = re.compile(r"'[^']*'|\"[^\"]*\"")
CLASSNAME_RE = re.compile(r"(?:class_name|source_type):\s*['\"]([A-Za-z0-9:]+)['\"]")
CONSTANTIZE_RE = re.compile(r"\b(?:safe_)?constantize\b|\bconst_get\b")
INCLUDE_RE = re.compile(r"^\s*(?:include|extend|prepend)\s+([A-Z][A-Za-z0-9_:]*)\s*$")


def resolve(name, own_full):
    """Resolve constant `name` seen inside the file defining `own_full`.
    Ruby-nesting approximation: innermost enclosing namespace first, then top level.
    Returns (owner_file, owner_module) or None."""
    nesting = []
    if own_full:
        segs = own_full.split("::")
        for i in range(len(segs) - 1, 0, -1):
            nesting.append("::".join(segs[:i]))
    for ns in nesting:
        hit = full_index.get(ns + "::" + name)
        if hit:
            return hit
    # top-level: longest prefix of the reference against the index
    parts = name.split("::")
    for i in range(len(parts), 0, -1):
        hit = full_index.get("::".join(parts[:i]))
        if hit:
            return hit
    return root_index.get(parts[0])


mod_edges = collections.Counter()          # (src_mod, dst_mod) -> reference sites
file_edges = collections.Counter()         # (src_file, dst_file) -> count
sites = collections.defaultdict(list)      # (src_mod, dst_mod) -> [(file, line, text)]
classname_cross = []
classname_total = 0
constantize_sites = 0
include_cross = 0

for rel, mod in sorted(rb_files.items()):
    try:
        src = open(os.path.join(REPO, rel), encoding="utf-8", errors="replace").read()
    except OSError:
        continue
    own_full = defined_constant(rel)
    for m_ in CLASSNAME_RE.finditer(src):
        classname_total += 1
        hit = resolve(m_.group(1), own_full)
        if hit and hit[1] != mod:
            classname_cross.append({"file": rel, "target": m_.group(1), "module": hit[1]})
    constantize_sites += len(CONSTANTIZE_RE.findall(src))
    code = STRING_RE.sub("''", COMMENT_RE.sub("", src))
    for ln, line in enumerate(code.splitlines(), 1):
        inc = INCLUDE_RE.match(line)
        for m_ in CONST_RE.finditer(line):
            name = m_.group(1)
            hit = resolve(name, own_full)
            if not hit:
                continue
            ownerf, tmod = hit
            if ownerf == rel:
                continue
            file_edges[(rel, ownerf)] += 1
            if tmod != mod:
                mod_edges[(mod, tmod)] += 1
                sites[(mod, tmod)].append((rel, ln, line.strip()[:200]))
                if inc and inc.group(1) == name:
                    include_cross += 1

# ---- module-level metrics (unweighted edges) ----
mods = sorted({m for _, m in rb_files.items()})
E = sorted({(a, b) for (a, b) in mod_edges})
fan_out = {m: sum(1 for a, b in E if a == m) for m in mods}
fan_in = {m: sum(1 for a, b in E if b == m) for m in mods}


def median(xs):
    xs = sorted(xs)
    n = len(xs)
    return (xs[n // 2 - 1] + xs[n // 2]) / 2 if n % 2 == 0 else xs[n // 2]


# Tarjan SCC
adj = collections.defaultdict(list)
for a, b in E:
    adj[a].append(b)
idx, low, onstk, stk, sccs, ctr = {}, {}, set(), [], [], [0]
sys.setrecursionlimit(100000)


def strongconnect(v):
    idx[v] = low[v] = ctr[0]
    ctr[0] += 1
    stk.append(v)
    onstk.add(v)
    for w in adj[v]:
        if w not in idx:
            strongconnect(w)
            low[v] = min(low[v], low[w])
        elif w in onstk:
            low[v] = min(low[v], idx[w])
    if low[v] == idx[v]:
        comp = []
        while True:
            w = stk.pop()
            onstk.discard(w)
            comp.append(w)
            if w == v:
                break
        sccs.append(comp)


for v in mods:
    if v not in idx:
        strongconnect(v)
cycles = [c for c in sccs if len(c) > 1]

inst = {m: round(fan_out[m] / (fan_in[m] + fan_out[m]), 4)
        for m in mods if fan_in[m] + fan_out[m]}

# Newman Q on undirected deduped file-pair graph, module partition
und = collections.Counter()
for (a, b), w in file_edges.items():
    if a != b:
        und[tuple(sorted((a, b)))] += w
m2 = sum(und.values())
deg = collections.Counter()
for (a, b), w in und.items():
    deg[a] += w
    deg[b] += w
Q = 0.0
if m2:
    intra = sum(w for (a, b), w in und.items() if rb_files[a] == rb_files[b])
    Q = intra / m2
    moddeg = collections.Counter()
    for f, d in deg.items():
        moddeg[rb_files[f]] += d
    Q -= sum((d / (2 * m2)) ** 2 for d in moddeg.values())

med_in, med_out = median(list(fan_in.values())), median(list(fan_out.values()))
god = sorted({m for m in mods
              if (med_in and fan_in[m] > 3 * med_in) or (med_out and fan_out[m] > 3 * med_out)})

out = {
    "rb_files_in_graph": len(rb_files),
    "files_per_module": dict(collections.Counter(rb_files.values())),
    "defined_symbol_surface": dict(surface),
    "modules": mods,
    "module_edges_weighted": {f"{a}->{b}": c for (a, b), c in sorted(mod_edges.items())},
    "edges_actual_unweighted": len(E),
    "fan_in": fan_in, "fan_out": fan_out,
    "fan_in_median": med_in, "fan_out_median": med_out,
    "cycles": len(cycles),
    "largest_cycle_size": max((len(c) for c in cycles), default=0),
    "cycle_members": cycles,
    "instability": inst,
    "instability_mean": round(sum(inst.values()) / len(inst), 4) if inst else None,
    "newman_q_file_graph_module_partition": round(Q, 4),
    "dependency_attraction": round(max(fan_in.values()) / len(mods), 4),
    "god_modules_raw": god,
    "string_channels": {
        "classname_source_type_total": classname_total,
        "classname_cross_module": len(classname_cross),
        "constantize_const_get_sites": constantize_sites,
        "cross_module_concern_includes": include_cross,
    },
    "classname_cross_module_detail": classname_cross,
    "sites": {f"{a}->{b}": v for (a, b), v in sorted(sites.items())},
}
print(json.dumps(out, indent=1))
