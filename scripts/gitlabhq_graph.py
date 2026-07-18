#!/usr/bin/env python3
"""Actual inter-module dependency graph for gitlabhq/gitlabhq (Phase 3 evaluation).

Repo: https://github.com/gitlabhq/gitlabhq
Pinned SHA: a0e6525514ac63625589a3f8aa84d2c35a4b25d6  (clone date 2026-07-17)

Modules: the FROZEN bounded-context map data/module-maps/gitlabhq.json
(53 named contexts + AppResidual). File->module assignment implements the map's
documented Zeitwerk first-segment rule (identical result to the glob set under
single-segment '*' semantics, O(1) per file): a Ruby file under app/<layer>/
(layer not in {assets,views}), app/<layer>/concerns/, or lib/ belongs to context
X iff its first path segment after the root camelizes to a registered context
name; else AppResidual. Snake names are derived from each module's canonical
"lib/<snake>.rb" glob in the frozen map JSON.

Reference scan (per line, .rb files only; view layer excluded by the map):
  1. skip full-line comments and =begin/=end blocks;
  2. REMOVE string-literal bodies ('..' and "..", incl. interpolation content)
     BEFORE token matching: string-embedded constants (class_name: "Ci::X",
     worker names) are a runtime channel counted separately in
     string_reference_channels, never merged into graph edges (protocol rule);
  3. strip inline trailing comments after string removal;
  4. match constant paths (::)?[A-Z]\\w*(::[A-Z]\\w*)*.
Resolution approximates Ruby lexical lookup: candidates are own-namespace
prefixes (innermost first, namespace chain derived from the file's own Zeitwerk
constant) then top level; a candidate ns::T1::...::Tk is accepted iff ns::T1
exists in the defined-constant/namespace index (files + directories under the
mapped roots, camelized with the repo's ActiveSupport acronym list read from
config/initializers/adjust_inflections.rb when present). The defining module is
the module of the longest defined prefix's file (or directory). Self-module
references are dropped from the module graph but kept in the file-level graph
for newman_q (undirected, deduped, self-loops dropped).

Outputs: graph JSON on stdout; every cross-module reference site as JSONL
(file, line, src, dst, const, text) for the seeded ISI sampler.

Usage: python3 scripts/gitlabhq_graph.py workdir/gitlabhq data/module-maps/gitlabhq.json sites_out.jsonl
"""
import json, os, re, sys
from collections import defaultdict

ROOT = sys.argv[1] if len(sys.argv) > 1 else "workdir/gitlabhq"
MAP = sys.argv[2] if len(sys.argv) > 2 else "data/module-maps/gitlabhq.json"
SITES_OUT = sys.argv[3] if len(sys.argv) > 3 else None

mm = json.load(open(MAP))
RESIDUAL = mm["residual"]
named_modules = [m for m in mm["modules"] if m != RESIDUAL]
# snake name from the canonical lib/<snake>.rb glob
snake_of = {}
for m in named_modules:
    for g in mm["modules"][m]:
        if g.startswith("lib/") and g.endswith(".rb") and "/" not in g[4:]:
            snake_of[m] = g[4:-3]
context_of_snake = {v: k for k, v in snake_of.items()}
assert len(snake_of) == len(named_modules), "snake derivation incomplete"

# Inflections from the repo:
# 1. whole-segment Zeitwerk overrides (config/initializers_before_autoloader/004_zeitwerk.rb)
# 2. ActiveSupport acronyms (config/initializers_before_autoloader/000_inflections.rb)
SEGMENT_MAP = {}
zw = os.path.join(ROOT, "config/initializers_before_autoloader/004_zeitwerk.rb")
if os.path.isfile(zw):
    for k, v in re.findall(r"'([a-z0-9_]+)'\s*=>\s*'([A-Za-z0-9]+)'", open(zw).read()):
        SEGMENT_MAP[k] = v
ACRONYMS = {}
infl = os.path.join(ROOT, "config/initializers_before_autoloader/000_inflections.rb")
if os.path.isfile(infl):
    for a in re.findall(r"acronym\s+'([A-Za-z0-9]+)'", open(infl).read()):
        ACRONYMS[a.lower()] = a

def camelize(seg):
    if seg in SEGMENT_MAP:
        return SEGMENT_MAP[seg]
    return "".join(ACRONYMS.get(p, p.capitalize()) for p in seg.split("_"))

def split_root(rel):
    """rel (repo-relative, '/'-separated) -> list of constant path segments, or None if out of scope."""
    segs = rel.split("/")
    if segs[0] == "app":
        if len(segs) < 3 or segs[1] in ("assets", "views"):
            return None
        rest = segs[2:]
        while rest and rest[0] == "concerns":
            rest = rest[1:]
    elif segs[0] == "lib":
        rest = segs[1:]
    else:
        return None
    return rest if rest else None

def module_of(rel):
    rest = split_root(rel)
    if rest is None:
        return None
    first = rest[0][:-3] if rest[0].endswith(".rb") else rest[0]
    return context_of_snake.get(first, RESIDUAL)

def const_from_path(rel):
    rest = split_root(rel)
    if rest is None or not rest[-1].endswith(".rb"):
        return None
    rest = rest[:-1] + [rest[-1][:-3]]
    return "::".join(camelize(s) for s in rest)

# --- 1. defined-constant/namespace index ---------------------------------------
const_file = {}     # constant path -> defining .rb file (repo-relative), first wins
const_module = {}   # constant path -> module
ns_module = {}      # namespace (from directories) -> module
files = []          # (rel, module, own_const)

for base in ("app", "lib"):
    d = os.path.join(ROOT, base)
    for dirpath, dirnames, filenames in os.walk(d):
        rel_dir = os.path.relpath(dirpath, ROOT).replace(os.sep, "/")
        if rel_dir.startswith("app/assets") or rel_dir.startswith("app/views"):
            dirnames[:] = []
            continue
        rest = split_root(rel_dir + "/x.rb")
        if rest is not None and len(rest) > 1:  # the dir itself maps to a namespace
            ns = "::".join(camelize(s) for s in rest[:-1])
            ns_module.setdefault(ns, module_of(rel_dir + "/x.rb"))
        for fn in filenames:
            if not fn.endswith(".rb"):
                continue
            rel = (rel_dir + "/" + fn) if rel_dir != "." else fn
            mod = module_of(rel)
            if mod is None:
                continue
            c = const_from_path(rel)
            files.append((rel, mod, c))
            if c:
                const_file.setdefault(c, rel)
                const_module.setdefault(c, mod)

# context names are namespaces by construction (registry entries)
for m, s in snake_of.items():
    ns_module.setdefault(camelize(s), m)

def first_seg_defined(cand_first):
    return cand_first in const_module or cand_first in ns_module

def owner_of(cand):
    """longest defined prefix of cand -> (module, defining file or dir-pseudo)."""
    parts = cand.split("::")
    for i in range(len(parts), 0, -1):
        pref = "::".join(parts[:i])
        if pref in const_module:
            return const_module[pref], const_file[pref]
        if pref in ns_module:
            return ns_module[pref], "DIR::" + pref
    return None, None

# --- 2. reference scan ---------------------------------------------------------
TOKEN_RE = re.compile(r"(?<![A-Za-z0-9_:])(::)?([A-Z][A-Za-z0-9_]*(?:::[A-Z][A-Za-z0-9_]*)*)")
DSTR_RE = re.compile(r'"(?:[^"\\]|\\.)*"')
SSTR_RE = re.compile(r"'(?:[^'\\]|\\.)*'")

pair_sites = defaultdict(int)
pair_files = defaultdict(set)
file_edges = set()
unresolved = defaultdict(int)
resolution_counts = defaultdict(int)
comment_lines_skipped = 0
sites_fh = open(SITES_OUT, "w") if SITES_OUT else None

for rel, mod, own_const in files:
    ns_chain = []          # own namespace prefixes, innermost first
    if own_const:
        parts = own_const.split("::")
        for i in range(len(parts), 0, -1):
            ns_chain.append("::".join(parts[:i]))
    try:
        text = open(os.path.join(ROOT, rel), encoding="utf-8", errors="replace").read()
    except OSError:
        continue
    in_block_comment = False
    for lineno, raw in enumerate(text.splitlines(), 1):
        stripped = raw.lstrip()
        if stripped.startswith("=begin"):
            in_block_comment = True
        if in_block_comment:
            comment_lines_skipped += 1
            if stripped.startswith("=end"):
                in_block_comment = False
            continue
        if stripped.startswith("#"):
            comment_lines_skipped += 1
            continue
        line = re.sub(r"<<[-~]?[A-Z_]+", "", raw)  # heredoc openers are not constants
        line = DSTR_RE.sub('""', line)
        line = SSTR_RE.sub("''", line)
        line = re.sub(r"#.*", "", line)
        for match in TOKEN_RE.finditer(line):
            absolute, tok = match.group(1), match.group(2)
            t1 = tok.split("::")[0]
            resolved = None
            if absolute:
                if first_seg_defined(t1):
                    resolved = tok
            else:
                for ns in ns_chain:
                    cand = ns + "::" + tok
                    if (ns + "::" + t1) in const_module or (ns + "::" + t1) in ns_module:
                        resolved = cand
                        break
                if resolved is None and first_seg_defined(t1):
                    resolved = tok
            if resolved is None:
                resolution_counts["unresolved"] += 1
                unresolved[tok] += 1
                continue
            dst_mod, dst_file = owner_of(resolved)
            if dst_mod is None:
                resolution_counts["unresolved"] += 1
                unresolved[tok] += 1
                continue
            resolution_counts["resolved"] += 1
            if dst_file and not dst_file.startswith("DIR::") and dst_file != rel:
                file_edges.add(tuple(sorted((rel, dst_file))))
            if dst_mod == mod:
                continue
            pair_sites[(mod, dst_mod)] += 1
            pair_files[(mod, dst_mod)].add(rel)
            if sites_fh:
                sites_fh.write(json.dumps({"file": rel, "line": lineno, "src": mod,
                                           "dst": dst_mod, "const": tok,
                                           "text": raw.strip()[:240]}) + "\n")
if sites_fh:
    sites_fh.close()

# --- 3. module graph metrics ---------------------------------------------------
def metrics(mods, edges):
    fan_out = {m: sum(1 for e in edges if e[0] == m) for m in mods}
    fan_in = {m: sum(1 for e in edges if e[1] == m) for m in mods}
    def median(xs):
        xs = sorted(xs); n = len(xs)
        return xs[n//2] if n % 2 else (xs[n//2-1]+xs[n//2])/2
    med_in, med_out = median(list(fan_in.values())), median(list(fan_out.values()))
    god = sorted(m for m in mods
                 if (med_in and fan_in[m] > 3*med_in) or (med_out and fan_out[m] > 3*med_out))
    inst = {m: (fan_out[m]/(fan_in[m]+fan_out[m]) if fan_in[m]+fan_out[m] else None) for m in mods}
    iv = [v for v in inst.values() if v is not None]
    # Tarjan SCC
    adj = defaultdict(list)
    for a, b in edges: adj[a].append(b)
    ctr = [0]; stack = []; on = set(); idx = {}; low = {}; sccs = []
    sys.setrecursionlimit(10000)
    def sc(v):
        idx[v] = low[v] = ctr[0]; ctr[0] += 1
        stack.append(v); on.add(v)
        for w in adj[v]:
            if w not in idx:
                sc(w); low[v] = min(low[v], low[w])
            elif w in on:
                low[v] = min(low[v], idx[w])
        if low[v] == idx[v]:
            comp = []
            while True:
                w = stack.pop(); on.discard(w); comp.append(w)
                if w == v: break
            sccs.append(comp)
    for v in mods:
        if v not in idx: sc(v)
    cyc = [c for c in sccs if len(c) > 1]
    return {"fan_in": fan_in, "fan_out": fan_out,
            "median_fan_in": med_in, "median_fan_out": med_out,
            "max_fan_in": max(fan_in.values()), "max_fan_out": max(fan_out.values()),
            "god_modules": god,
            "instability_mean": round(sum(iv)/len(iv), 4) if iv else None,
            "cycles": len(cyc), "largest_cycle_size": max((len(c) for c in cyc), default=0),
            "cycle_members": sorted(cyc, key=len, reverse=True)[:5],
            "dependency_attraction": round(max(fan_in.values())/len(mods), 4)}

all_mods = named_modules + [RESIDUAL]
edges_all = sorted(pair_sites.keys())
edges_named = [e for e in edges_all if RESIDUAL not in e]

# Newman Q on undirected deduped file-level graph, partition = module (54 communities)
node_comm = {rel: m for rel, m, _ in files}
m2 = len(file_edges)
deg = defaultdict(int)
intra = 0
for a, b in file_edges:
    deg[a] += 1; deg[b] += 1
    if node_comm[a] == node_comm[b]:
        intra += 1
Q = 0.0
if m2:
    Q = intra / m2
    comm_deg = defaultdict(int)
    for n, dg in deg.items():
        comm_deg[node_comm[n]] += dg
    Q -= sum((dd/(2*m2))**2 for dd in comm_deg.values())

defs_per_module = defaultdict(int)
for _, mod, c in files:
    if c:
        defs_per_module[mod] += 1

out = {
    "modules": all_mods,
    "files_scanned": len(files),
    "defined_constants_per_module": dict(sorted(defs_per_module.items(), key=lambda x: -x[1])),
    "acronyms_loaded": len(ACRONYMS), "segment_overrides_loaded": len(SEGMENT_MAP),
    "comment_lines_skipped": comment_lines_skipped,
    "resolution_counts": dict(resolution_counts),
    "top_unresolved": sorted(unresolved.items(), key=lambda x: -x[1])[:20],
    "edges_actual_count_with_residual": len(edges_all),
    "edges_actual_count_named_only": len(edges_named),
    "edges": [{"from": a, "to": b, "sites": pair_sites[(a, b)], "files": len(pair_files[(a, b)])}
              for a, b in edges_all],
    "graph_with_residual": metrics(all_mods, edges_all),
    "graph_named_only": metrics(named_modules, edges_named),
    "newman_q": round(Q, 4), "newman_nodes": len(node_comm), "newman_edges": m2,
    "newman_intra_share": round(intra/m2, 4) if m2 else None,
}
print(json.dumps(out, indent=1))
