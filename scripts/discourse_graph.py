#!/usr/bin/env python3
"""Actual inter-module dependency graph for discourse/discourse (group B).

Method: definition-site constant index + nesting-aware reference resolution.
Pass 1 walks every mapped Ruby source (.rb/.rake/.erb under the frozen module
map, canonical exclusions applied) and records every `module`/`class` definition
line with its lexical nesting (indentation-tracked stack; Discourse code is
syntax_tree-formatted so indentation is reliable) -> constant fullname ->
(module, file). Pass 2 re-walks the same files, strips comments (`#` to EOL,
keeping `#{}` interpolations), extracts constant tokens
[A-Z]\\w*(::[A-Z]\\w*)*, and resolves each against the index: innermost lexical
namespace prefix first, then outer, then top-level, with longest-prefix
trimming of the token's trailing segments. First hit wins. References resolving
to the referencing file's own module are kept for the file-level graph (newman
modularity) but dropped from module edges. Unresolved tokens (stdlib, Rails,
gems) are dropped and counted.

Outputs (paths relative to lab root):
  data/raw/discourse/graph.json   module edges + counts + per-module stats
  data/raw/discourse/sites.jsonl  every cross-module reference site (ISI frame)

Usage: python3 scripts/discourse_graph.py workdir/discourse data/module-maps/discourse.json data/raw/discourse
"""
import fnmatch
import json
import os
import re
import sys
from collections import defaultdict

ROOT, MAP, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
mm = json.load(open(MAP))
MODULES, EXCLUDE, RESIDUAL = mm["modules"], mm["exclude"], mm["residual"]

DEF_RE = re.compile(r"^(\s*)(?:module|class)\s+(::)?([A-Z][A-Za-z0-9_:]*)")
END_RE = re.compile(r"^(\s*)end\b")
TOKEN_RE = re.compile(r"(::)?\b([A-Z][A-Za-z0-9_]*(?:::[A-Z][A-Za-z0-9_]*)*)\b")
COMMENT_RE = re.compile(r"#(?!\{).*$")  # keep #{...} interpolation


def module_of(rel):
    for g in EXCLUDE:
        if fnmatch.fnmatch(rel, g):
            return None
    for name, globs in MODULES.items():
        for g in globs:
            if fnmatch.fnmatch(rel, g):
                return name
    return None


def ruby_files():
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = sorted(d for d in dirnames if d not in (".git", "node_modules", "vendor"))
        for fn in sorted(filenames):
            if not fn.endswith((".rb", ".rake", ".erb")):
                continue
            full = os.path.join(dirpath, fn)
            rel = os.path.relpath(full, ROOT)
            m = module_of(rel)
            if m:
                yield rel, full, m


def walk_lines(full):
    """Yield (lineno, line, nesting_list) with an indentation-tracked stack."""
    stack = []  # (indent, name)
    try:
        lines = open(full, encoding="utf-8", errors="replace").read().splitlines()
    except OSError:
        return
    for i, line in enumerate(lines, 1):
        mdef = DEF_RE.match(line)
        if mdef:
            ind = len(mdef.group(1))
            while stack and stack[-1][0] >= ind:
                stack.pop()
            if mdef.group(2):  # `module ::Foo` reopens at top level
                stack.clear()
            yield i, line, [s[1] for s in stack]
            stack.append((ind, mdef.group(3)))
            continue
        mend = END_RE.match(line)
        if mend and stack and len(mend.group(1)) == stack[-1][0]:
            stack.pop()
        yield i, line, [s[1] for s in stack]


files = list(ruby_files())
print(f"ruby files mapped: {len(files)}", file=sys.stderr)

# ---- pass 1: definition sites ------------------------------------------------
# definers: fullname -> module -> [defining files]. Ownership is resolved in a
# deterministic post-pass (Discourse plugins routinely REOPEN core, gem, and
# other plugins' namespaces to bolt on integrations; first-definer-wins over an
# arbitrary walk order misattributes those roots).
definers = defaultdict(lambda: defaultdict(list))
for rel, full, mod in files:
    if not full.endswith((".rb", ".rake")):
        continue
    for _, line, nesting in walk_lines(full):
        mdef = DEF_RE.match(line)
        if not mdef:
            continue
        name = mdef.group(3)
        fullname = "::".join(nesting + [name]) if nesting else name
        definers[fullname][mod].append(rel)

UND1 = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")

def underscore(seg):
    return UND1.sub("_", seg).lower()

# nested-definition mass per (constant prefix, module)
nested = defaultdict(lambda: defaultdict(int))
for fullname, mods_d in definers.items():
    parts = fullname.split("::")
    for i in range(1, len(parts)):
        pref = "::".join(parts[:i])
        for m in mods_d:
            nested[pref][m] += 1

def has_path_home(const, mod):
    seg = underscore(const.split("::")[-1])
    for f in definers[const][mod]:
        base = os.path.basename(f)
        if base == seg + ".rb" or f"/{seg}/" in f or f.startswith(seg + "/"):
            return True
    return False

# Gem namespaces reopened in-repo heavily enough to defeat the automatic
# external-root test (logged in the module map as an adapter delta):
EXTERNAL_DENYLIST = {"OmniAuth", "OmniAuth::Strategies"}

const_index = {}       # fullname -> (module, representative file)
collisions = []        # disputed constants and their resolution
external_roots = []    # top-level roots judged gem/stdlib reopens; dropped
defs_per_module = defaultdict(set)
for fullname, mods_d in definers.items():
    if fullname in EXTERNAL_DENYLIST:
        external_roots.append(fullname)
        continue
    top_level = "::" not in fullname
    if top_level:
        max_nested = max((nested[fullname][m] for m in mods_d), default=0)
        if not any(has_path_home(fullname, m) for m in mods_d) and max_nested < 5:
            external_roots.append(fullname)
            continue
    ranked = sorted(mods_d, key=lambda m: (-nested[fullname][m],
                                           not has_path_home(fullname, m),
                                           m != "core", m))
    owner = ranked[0]
    const_index[fullname] = (owner, sorted(mods_d[owner])[0])
    defs_per_module[owner].add(fullname)
    if len(mods_d) > 1:
        collisions.append([fullname, owner, sorted(m for m in mods_d if m != owner)])
print(f"constants indexed: {len(const_index)}, disputed: {len(collisions)}, "
      f"external roots dropped: {len(external_roots)}", file=sys.stderr)

# ---- pass 2: reference resolution -------------------------------------------
edge_sites = defaultdict(int)        # (src_mod, dst_mod) -> site count
file_edges = set()                   # undirected file pairs (all resolved refs)
unresolved = 0
resolved = 0
sites_out = open(os.path.join(OUT, "sites.jsonl"), "w")


def resolve(token, nesting):
    parts = token.split("::")
    if nesting is None:  # token written with leading :: -> top-level only
        prefixes = [""]
    else:
        prefixes = ["::".join(nesting[:k]) for k in range(len(nesting), 0, -1)] + [""]
    for pref in prefixes:
        for i in range(len(parts), 0, -1):
            cand = ("::".join(parts[:i])) if not pref else pref + "::" + "::".join(parts[:i])
            hit = const_index.get(cand)
            if hit:
                return cand, hit
    return None, None

for rel, full, mod in files:
    is_erb = full.endswith(".erb")
    for lineno, line, nesting in walk_lines(full):
        code = COMMENT_RE.sub("", line) if not is_erb else line
        mdef = DEF_RE.match(line)
        for lead, tok in TOKEN_RE.findall(code):
            if mdef and tok == mdef.group(3):
                continue  # the definition itself is not a reference
            cand, hit = resolve(tok, None if lead else nesting)
            if not hit:
                unresolved += 1
                continue
            dst_mod, dst_file = hit
            resolved += 1
            if dst_file != rel:
                file_edges.add(tuple(sorted((rel, dst_file))))
            if dst_mod != mod:
                edge_sites[(mod, dst_mod)] += 1
                sites_out.write(json.dumps({
                    "src_module": mod, "dst_module": dst_mod, "file": rel,
                    "line": lineno, "token": tok, "resolved": cand,
                    "snippet": line.strip()[:200]}) + "\n")
sites_out.close()
print(f"resolved refs: {resolved}, unresolved (stdlib/gems): {unresolved}",
      file=sys.stderr)

# ---- module-level metrics ----------------------------------------------------
edges = sorted(edge_sites)  # unweighted directed module edges
fan_in = defaultdict(int)
fan_out = defaultdict(int)
for s, d in edges:
    fan_out[s] += 1
    fan_in[d] += 1
mods = list(MODULES)

# SCC (Tarjan) on module graph
adj = defaultdict(list)
for s, d in edges:
    adj[s].append(d)
index_c, low, onstk, st, sccs = {}, {}, set(), [], []
counter = [0]

def tarjan(v):
    stack = [(v, iter(adj[v]))]
    index_c[v] = low[v] = counter[0]; counter[0] += 1
    st.append(v); onstk.add(v)
    while stack:
        node, it = stack[-1]
        advanced = False
        for w in it:
            if w not in index_c:
                index_c[w] = low[w] = counter[0]; counter[0] += 1
                st.append(w); onstk.add(w)
                stack.append((w, iter(adj[w])))
                advanced = True
                break
            elif w in onstk:
                low[node] = min(low[node], index_c[w])
        if advanced:
            continue
        stack.pop()
        if stack:
            low[stack[-1][0]] = min(low[stack[-1][0]], low[node])
        if low[node] == index_c[node]:
            comp = []
            while True:
                w = st.pop(); onstk.discard(w); comp.append(w)
                if w == node:
                    break
            sccs.append(comp)

for v in mods:
    if v not in index_c:
        tarjan(v)
cycles = [c for c in sccs if len(c) > 1]

# newman_q on the file-level reference graph under the module partition
deg = defaultdict(int)
for a, b in file_edges:
    deg[a] += 1
    deg[b] += 1
m_edges = len(file_edges)
q = 0.0
if m_edges:
    intra = defaultdict(int)      # community -> internal edge count
    dsum = defaultdict(int)       # community -> degree sum
    fmod = {}
    for rel, full, mod in files:
        fmod[rel] = mod
    for a, b in file_edges:
        if fmod[a] == fmod[b]:
            intra[fmod[a]] += 1
        dsum[fmod[a]] += 1
        dsum[fmod[b]] += 1
    for c in mods:
        q += intra[c] / m_edges - (dsum[c] / (2 * m_edges)) ** 2

out = {
    "modules": len(mods),
    "edges": [{"src": s, "dst": d, "sites": edge_sites[(s, d)]} for s, d in edges],
    "edge_count": len(edges),
    "profile": {
        "plugin_to_core": sum(1 for s, d in edges if d == RESIDUAL and s != RESIDUAL),
        "core_to_plugin": sum(1 for s, d in edges if s == RESIDUAL and d != RESIDUAL),
        "plugin_to_plugin": sum(1 for s, d in edges if RESIDUAL not in (s, d)),
        "sites_plugin_to_core": sum(v for (s, d), v in edge_sites.items() if d == RESIDUAL and s != RESIDUAL),
        "sites_core_to_plugin": sum(v for (s, d), v in edge_sites.items() if s == RESIDUAL and d != RESIDUAL),
        "sites_plugin_to_plugin": sum(v for (s, d), v in edge_sites.items() if RESIDUAL not in (s, d)),
    },
    "fan_in": dict(fan_in), "fan_out": dict(fan_out),
    "cycles": [sorted(c) for c in cycles],
    "newman_q": round(q, 4),
    "file_edge_count": m_edges,
    "defs_per_module": {k: len(v) for k, v in defs_per_module.items()},
    "disputed_ownership": collisions,
    "external_roots_dropped": sorted(external_roots),
    "resolved_refs": resolved, "unresolved_refs": unresolved,
    "ruby_files_scanned": len(files),
    "constants_indexed": len(const_index),
}
json.dump(out, open(os.path.join(OUT, "graph.json"), "w"), indent=2)
print("written", os.path.join(OUT, "graph.json"), file=sys.stderr)
