#!/usr/bin/env python3
"""Actual module graph for plausible/analytics (Elixir/Phoenix contexts).

Method (generic-agent Elixir notes + protocol step 6): build a symbol table of
every module defined by `defmodule` in the mapped scope (lib/**, extra/lib/**),
owned via the frozen module map (data/module-maps/plausible.json, named modules
before the `core` residual per module_precedence). Then scan every mapped source
file for module references: `alias`/`import`/`use`/`require` directives (with
`{...}` expansion and `as:` handling) plus fully-qualified module tokens and
alias-resolved single-segment usages. A reference resolves to the LONGEST
defined-module prefix; unresolved roots (Phoenix, Ecto, stdlib, deps) are
dropped. Heredocs, strings, and #-comments are stripped before scanning so doc
examples and dynamic string references do not count as static edges (string
channels are counted separately in plausible_channels.py).

Outputs (repo-relative):
  data/raw/plausible/sites.jsonl  one JSON per cross-module reference site
  data/raw/plausible/graph.json   module edges, degrees, SCCs, newman_q input,
                                  public-surface counts, ABR
Run from the lab root: python3.13 scripts/plausible_graph.py
"""
import json
import os
import re
import sys
from collections import defaultdict
from fnmatch import fnmatch

REPO = "workdir/plausible"
MAP = "data/module-maps/plausible.json"
OUT_DIR = "data/raw/plausible"

mm = json.load(open(MAP))
MODULES = mm["modules"]
PRECEDENCE = mm["module_precedence"]

SRC_EXT = (".ex", ".exs", ".eex", ".heex")


def owner_of(relpath):
    for name in PRECEDENCE:
        for g in MODULES[name]:
            if fnmatch(relpath, g):
                return name
    return None


def _keep_newlines(rep):
    # replacement preserving the match's newline count (line numbers stay true)
    def f(m):
        return rep + "\n" * m.group(0).count("\n")
    return f


def strip_noise(text):
    # heredocs (doc examples are the big false-positive source)
    text = re.sub(r'"""[\s\S]*?"""', _keep_newlines('""'), text)
    text = re.sub(r"'''[\s\S]*?'''", _keep_newlines("''"), text)
    # sigil strings that commonly hold prose/paths
    text = re.sub(r'~[a-zA-Z]"(?:[^"\\]|\\.)*"', '""', text)
    # plain strings and charlists
    text = re.sub(r'"(?:[^"\\]|\\.)*"', '""', text)
    # comments (after strings are gone, # cannot be inside one)
    text = re.sub(r"#[^\n]*", "", text)
    return text


# ---- pass 1: census + symbol table ----------------------------------------
files = []  # (relpath, owner)
for base in ("lib", "extra/lib"):
    for root, dirs, names in os.walk(os.path.join(REPO, base)):
        for n in sorted(names):
            if not n.endswith(SRC_EXT):
                continue
            rel = os.path.relpath(os.path.join(root, n), REPO)
            own = owner_of(rel)
            if own:
                files.append((rel, own))

deftable = {}  # full module name -> (owner, relpath)
schema_mods = set()  # defined modules that are Ecto schemas
pubdef_by_module = defaultdict(int)  # public `def ` count per map module
raw_by_file = {}
for rel, own in files:
    raw = open(os.path.join(REPO, rel), encoding="utf-8", errors="replace").read()
    raw_by_file[rel] = raw
    clean = strip_noise(raw)
    for m in re.finditer(r"defmodule\s+([A-Z][A-Za-z0-9_.]*)", clean):
        name = m.group(1)
        if name not in deftable:
            deftable[name] = (own, rel)
        if re.search(r'\bschema\s+"', raw) or re.search(r"\bembedded_schema\b", clean):
            schema_mods.add(name)
    pubdef_by_module[own] += len(re.findall(r"^\s*def\s+[a-z_]", clean, re.M))

# longest-prefix resolution helper
DEFINED = sorted(deftable, key=len, reverse=True)
prefix_cache = {}


def resolve(token):
    if token in prefix_cache:
        return prefix_cache[token]
    parts = token.split(".")
    hit = None
    for i in range(len(parts), 0, -1):
        cand = ".".join(parts[:i])
        if cand in deftable:
            hit = cand
            break
    prefix_cache[token] = hit
    return hit


ALIAS_LINE = re.compile(
    r"^\s*(alias|import|use|require)\s+([A-Z][A-Za-z0-9_.]*)"
    r"(?:\.\{([^}]*)\})?(?:\s*,\s*as:\s*([A-Z][A-Za-z0-9_]*))?",
    re.M,
)
QUALIFIED = re.compile(r"\b([A-Z][A-Za-z0-9_]*(?:\.[A-Z][A-Za-z0-9_]*)+)\b")
SINGLE = re.compile(r"\b([A-Z][A-Za-z0-9_]*)\b")

# ---- pass 2: references ----------------------------------------------------
sites = []  # dicts
edge_sites = defaultdict(int)  # (src_mod, tgt_mod) -> site count
file_edges = set()  # undirected file pairs for newman_q
schema_ref_sites = 0

for rel, own in files:
    clean = strip_noise(raw_by_file[rel])
    aliases = {}  # short -> full
    for m in ALIAS_LINE.finditer(clean):
        kind, base, group, as_name = m.groups()
        if group:
            for part in group.split(","):
                part = part.strip()
                if not part or not part[0].isupper():
                    continue
                full = base + "." + part
                aliases[part.split(".")[-1]] = full
        else:
            aliases[as_name or base.split(".")[-1]] = base
    own_defs = {n for n, (o, r) in deftable.items() if r == rel}
    lines = clean.split("\n")
    seen_line_tok = set()
    for ln, line in enumerate(lines, 1):
        tokens = []
        for m in QUALIFIED.finditer(line):
            tok = m.group(1)
            first = tok.split(".")[0]
            if first in aliases:
                tok = aliases[first] + tok[len(first):]
            tokens.append((tok, m.group(1)))
        # single-segment aliased usage (Bar.fun, %Bar{}) not already qualified
        for m in SINGLE.finditer(line):
            t = m.group(1)
            if t in aliases:
                end = m.end()
                nxt = line[end:end + 1]
                if nxt == "." and not QUALIFIED.match(line, m.start()):
                    tokens.append((aliases[t], t))
        for tok, shown in tokens:
            target = resolve(tok)
            if not target or target in own_defs:
                continue
            towner, tfile = deftable[target]
            if tfile == rel:
                continue
            key = (ln, tok)
            if key in seen_line_tok:
                continue
            seen_line_tok.add(key)
            file_edges.add(tuple(sorted((rel, tfile))))
            if towner != own:
                edge_sites[(own, towner)] += 1
                if target in schema_mods:
                    schema_ref_sites += 1
                sites.append({
                    "src_file": rel, "line": ln, "token": shown,
                    "resolved": target, "src_module": own,
                    "tgt_module": towner, "tgt_file": tfile,
                    "tgt_is_schema": target in schema_mods,
                })

# ---- module graph metrics ---------------------------------------------------
edges = sorted(edge_sites)
nodes = sorted(MODULES)
fan_out = defaultdict(set)
fan_in = defaultdict(set)
for s, t in edges:
    fan_out[s].add(t)
    fan_in[t].add(s)

# Tarjan SCC on module graph
idx, low, onstk, stk, sccs = {}, {}, set(), [], []
counter = [0]
adj = defaultdict(list)
for s, t in edges:
    adj[s].append(t)


def strong(v):
    stack = [(v, 0)]
    while stack:
        node, pi = stack.pop()
        if pi == 0:
            idx[node] = low[node] = counter[0]
            counter[0] += 1
            stk.append(node)
            onstk.add(node)
        recurse = False
        for i in range(pi, len(adj[node])):
            w = adj[node][i]
            if w not in idx:
                stack.append((node, i + 1))
                stack.append((w, 0))
                recurse = True
                break
            elif w in onstk:
                low[node] = min(low[node], idx[w])
        if recurse:
            continue
        if pi == 0 or True:
            for w in adj[node]:
                if w in low and w in onstk:
                    low[node] = min(low[node], low[w])
        if low[node] == idx[node]:
            comp = []
            while True:
                w = stk.pop()
                onstk.discard(w)
                comp.append(w)
                if w == node:
                    break
            sccs.append(comp)


for v in nodes:
    if v not in idx:
        strong(v)
multi_sccs = [c for c in sccs if len(c) > 1]

# public surface (Phoenix context entry idiom): defined modules with exactly
# two segments (Plausible.X / PlausibleWeb) owned by a named module
entry_mods = {n: deftable[n][0] for n in deftable
              if len(n.split(".")) == 2 and deftable[n][0] != mm["residual"]}
abr_hits = sum(1 for s in sites if s["resolved"] in entry_mods)
abr_total = len(sites)

out = {
    "nodes": nodes,
    "edges": [{"src": s, "tgt": t, "sites": edge_sites[(s, t)]} for s, t in edges],
    "edge_count": len(edges),
    "site_count": len(sites),
    "fan_in": {n: sorted(fan_in[n]) for n in nodes},
    "fan_out": {n: sorted(fan_out[n]) for n in nodes},
    "sccs_gt1": multi_sccs,
    "defined_modules": len(deftable),
    "schema_modules": len(schema_mods),
    "cross_module_schema_ref_sites": schema_ref_sites,
    "public_surface_pubdef_counts": dict(sorted(pubdef_by_module.items())),
    "entry_modules": sorted(entry_mods),
    "api_boundary": {"contract_sites": abr_hits, "total_sites": abr_total},
    "file_edge_count": len(file_edges),
    "mapped_files": len(files),
}
os.makedirs(OUT_DIR, exist_ok=True)
with open(os.path.join(OUT_DIR, "graph.json"), "w") as f:
    json.dump(out, f, indent=1)
with open(os.path.join(OUT_DIR, "sites.jsonl"), "w") as f:
    for s in sites:
        f.write(json.dumps(s) + "\n")
with open(os.path.join(OUT_DIR, "file_edges.tsv"), "w") as f:
    for a, b in sorted(file_edges):
        f.write(a + "\t" + b + "\n")
with open(os.path.join(OUT_DIR, "file_owners.tsv"), "w") as f:
    for rel, ownm in files:
        f.write(rel + "\t" + ownm + "\n")
print(json.dumps({
    "files": len(files), "defined": len(deftable), "edges": len(edges),
    "sites": len(sites), "sccs_gt1": [len(c) for c in multi_sccs],
    "abr": abr_hits / abr_total if abr_total else None,
}, indent=1))
