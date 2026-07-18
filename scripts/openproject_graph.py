#!/usr/bin/env python3
"""Actual inter-module dependency graph for opf/openproject (Phase 3, group B).

Method (Ruby constant-resolution scan, pilot-derived from scripts/solidus_graph.py):
1. Defined-constant index: every non-test .rb file under each mapped module's
   Zeitwerk roots (app/<layer>/ except views/assets, lib/, lib_static/ for core)
   is camelized path->constant. First definer wins; exact collisions logged.
2. Reference scan: every non-test .rb (+ .erb view) file per module, whole-line
   `#` comments stripped from .rb, tokenized with a constant regex (string-embedded
   constants like class_name: "CostEntry" included by design).
3. Resolution: Ruby-like lexical lookup. For a token in a file whose derived
   namespace is N1::N2, exact-match candidates N1::N2::Tok, N1::Tok are tried
   first, then the bare token via longest-prefix walk against the index.
   Unresolved tokens (stdlib, gems) are dropped and counted.
4. Self-references dropped. Outputs module-level directed edges with site counts,
   file-level deduped undirected edges (for newman_q), per-module defined-constant
   counts (complexity-concentration proxy), and every cross-module site (for ISI
   sampling).

Precision limits (recorded in module map): metaprogramming (const_get,
constantize), monkey patches applied at runtime, hook/notification string
channels invisible; those channels are counted separately in metrics.json
string_reference_channels, never merged into these edges.

Usage: python3 scripts/openproject_graph.py workdir/openproject \
           data/module-maps/openproject.json data/raw/openproject/graph.json
"""
import json
import os
import re
import sys
from collections import defaultdict

ROOT = sys.argv[1]
MAP = sys.argv[2]
OUT = sys.argv[3]

mm = json.load(open(MAP))
MODULES = {}  # name -> base dir(s)
for name, globs in mm["modules"].items():
    if name == mm.get("residual"):
        MODULES[name] = ["app", "lib", "lib_static"]  # db/ has no constants
    else:
        base = globs[0].replace("/**", "")
        MODULES[name] = [os.path.join(base, "app"), os.path.join(base, "lib")]

SKIP_DIRS = {"spec", "fixtures", "assets", "node_modules", "frontend", "tasks", "views"}
REF_SKIP_DIRS = {"spec", "fixtures", "assets", "node_modules", "frontend"}

ACRONYMS = {"api": "API", "ui": "UI", "url": "URL", "sso": "SSO", "http": "HTTP",
            "json": "JSON", "xml": "XML", "csv": "CSV", "pdf": "PDF", "html": "HTML",
            "ical": "ICal", "oauth": "OAuth"}


def camelize(seg):
    if seg in ACRONYMS:
        return ACRONYMS[seg]
    return "".join(p[:1].upper() + p[1:] for p in seg.split("_") if p)


def const_from_path(rel_under_root):
    segs = rel_under_root[:-3].split("/")
    return "::".join(camelize(s) for s in segs)


index = {}                 # constant -> module
defs_per_module = defaultdict(set)
collisions = []

for mod, bases in MODULES.items():
    for base in bases:
        d = os.path.join(ROOT, base)
        if not os.path.isdir(d):
            continue
        # Zeitwerk roots: app/<layer> subdirs are roots; lib and lib_static are roots
        roots = []
        if base.endswith("app"):
            for layer in sorted(os.listdir(d)):
                if layer in SKIP_DIRS:
                    continue
                ld = os.path.join(d, layer)
                if os.path.isdir(ld):
                    roots.append(ld)
        else:
            roots.append(d)
        for r in roots:
            for dirpath, dirnames, filenames in os.walk(r):
                dirnames[:] = [x for x in dirnames if x not in SKIP_DIRS]
                for fn in sorted(filenames):
                    if not fn.endswith(".rb") or fn.endswith("_spec.rb"):
                        continue
                    rel = os.path.relpath(os.path.join(dirpath, fn), r)
                    c = const_from_path(rel)
                    if c in index and index[c] != mod:
                        collisions.append((c, index[c], mod))
                    else:
                        index[c] = mod
                        defs_per_module[mod].add(c)

# constant -> defining file (repo-relative) for the file-level graph
const_file = {}
for mod, bases in MODULES.items():
    for base in bases:
        d = os.path.join(ROOT, base)
        if not os.path.isdir(d):
            continue
        roots = [d] if not base.endswith("app") else [
            os.path.join(d, l) for l in sorted(os.listdir(d))
            if l not in SKIP_DIRS and os.path.isdir(os.path.join(d, l))]
        for r in roots:
            for dirpath, dirnames, filenames in os.walk(r):
                dirnames[:] = [x for x in dirnames if x not in SKIP_DIRS]
                for fn in sorted(filenames):
                    if not fn.endswith(".rb") or fn.endswith("_spec.rb"):
                        continue
                    full = os.path.join(dirpath, fn)
                    rel = os.path.relpath(full, r)
                    c = const_from_path(rel)
                    if index.get(c) == mod and c not in const_file:
                        const_file[c] = os.path.relpath(full, ROOT)

TOKEN_RE = re.compile(r"\b[A-Z][A-Za-z0-9_]*(?:::[A-Z][A-Za-z0-9_]*)*")
# Manual-audit false positives (Phase 3 weak-edge audit, all sites of edges with
# <= 3 sites source-verified): capitalized English prose inside string literals
# that collides with an indexed constant. (file suffix, token) pairs; sites
# matching are dropped.
FALSE_POSITIVE_SITES = {
    ("modules/ldap_groups/app/services/ldap_groups/synchronize_groups_service.rb", "Entry"),
    ("modules/storages/app/common/storages/adapters/providers/sharepoint/services/create_managed_list_service.rb", "Document"),
}
ERB_RE = re.compile(r"<%(?!#)[=\-]?(.*?)%>", re.S)
COMMENT_RE = re.compile(r"^\s*#")


def longest_prefix_owner(const):
    parts = const.split("::")
    for i in range(len(parts), 0, -1):
        pref = "::".join(parts[:i])
        if pref in index:
            return pref, index[pref]
    return None, None


def resolve(token, ns_parts):
    # exact nested candidates (Ruby lexical scope), innermost first
    for i in range(len(ns_parts), 0, -1):
        cand = "::".join(ns_parts[:i] + [token])
        if cand in index:
            return cand, index[cand]
    return longest_prefix_owner(token)


edge_sites = defaultdict(int)        # (src_mod, dst_mod) -> site count
file_edges = set()                   # undirected deduped (fileA, fileB)
sites = []                           # cross-module reference sites (for ISI)
unresolved = 0
resolved = 0

for mod, bases in MODULES.items():
    for base in bases:
        d = os.path.join(ROOT, base)
        if not os.path.isdir(d):
            continue
        for dirpath, dirnames, filenames in os.walk(d):
            dirnames[:] = [x for x in dirnames if x not in REF_SKIP_DIRS]
            for fn in sorted(filenames):
                is_rb = fn.endswith(".rb") and not fn.endswith("_spec.rb")
                is_erb = fn.endswith(".erb")
                if not (is_rb or is_erb):
                    continue
                full = os.path.join(dirpath, fn)
                relrepo = os.path.relpath(full, ROOT)
                try:
                    text = open(full, encoding="utf-8", errors="replace").read()
                except OSError:
                    continue
                if is_rb:
                    # blank whole-line comments, preserving line numbers
                    lines = [("" if COMMENT_RE.match(l) else l)
                             for l in text.splitlines()]
                else:
                    # ERB: keep only non-comment ruby blocks (<%# ... %> and
                    # template prose/copyright headers masked), preserving
                    # line numbers via newline-preserving masking
                    masked = []
                    pos = 0
                    keep = []
                    for m in ERB_RE.finditer(text):
                        keep.append((m.start(1), m.end(1)))
                    buf = ["\n" if ch == "\n" else " " for ch in text]
                    for a, b in keep:
                        blk = text[a:b]
                        if not COMMENT_RE.match(blk):
                            buf[a:b] = list(blk)
                    lines = "".join(buf).splitlines()
                # namespace of this file for lexical resolution
                ns_parts = []
                if is_rb:
                    relb = os.path.relpath(full, d)
                    segs = relb[:-3].split("/")
                    if base.endswith("app") and len(segs) > 1:
                        segs = segs[1:]  # drop the app/<layer> root dir
                    # lexical namespace = path segments minus the file's own name
                    ns_parts = [camelize(s) for s in segs[:-1]]
                seen_in_file = set()
                for lineno, line in enumerate(lines, 1):
                    for tok in TOKEN_RE.findall(line):
                        rconst, owner = resolve(tok, ns_parts)
                        if owner is None:
                            unresolved += 1
                            continue
                        resolved += 1
                        if (relrepo, tok) in FALSE_POSITIVE_SITES:
                            continue
                        # file-level edge for ALL resolved refs (intra + inter)
                        dst_file = const_file.get(rconst)
                        if dst_file:
                            pair = tuple(sorted((relrepo, dst_file)))
                            if pair[0] != pair[1]:
                                file_edges.add(pair)
                        if owner == mod:
                            continue
                        edge_sites[(mod, owner)] += 1
                        key = (relrepo, tok)
                        if key not in seen_in_file:
                            seen_in_file.add(key)
                        sites.append({"src_module": mod, "dst_module": owner,
                                      "file": relrepo, "line": lineno,
                                      "token": tok, "resolved": rconst})

out = {
    "repo": "opf/openproject",
    "modules": sorted(MODULES),
    "defined_constants": {m: len(s) for m, s in sorted(defs_per_module.items())},
    "edges": [{"src": s, "dst": t, "sites": n}
              for (s, t), n in sorted(edge_sites.items(), key=lambda kv: -kv[1])],
    "file_edges": sorted(file_edges),
    "collisions": collisions[:200],
    "n_collisions": len(collisions),
    "resolved_refs": resolved,
    "unresolved_refs": unresolved,
    "sites": sites,
}
os.makedirs(os.path.dirname(OUT), exist_ok=True)
json.dump(out, open(OUT, "w"), indent=1)
print(f"modules={len(MODULES)} consts={len(index)} edges={len(edge_sites)} "
      f"file_edges={len(file_edges)} sites={len(sites)} "
      f"resolved={resolved} unresolved={unresolved} collisions={len(collisions)}")
