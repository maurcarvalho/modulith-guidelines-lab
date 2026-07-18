#!/usr/bin/env python3
"""Actual + declared inter-module dependency graph for instructure/canvas-lms.

Repo: https://github.com/instructure/canvas-lms.git
Pinned SHA: 1c9f0bb8013ed69c4f2efe11fd483025469b7e6c (clone date 2026-07-17)
Module map: data/module-maps/canvas-lms.json (58 named gem/engine units +
residual host "canvas-core" = app/ lib/ config/ db/ script/).

Method (scan-verified tier): Zeitwerk path->constant camelization builds the
defined-constant index per module (gems: lib/; plugin engines: lib/ + app/<layer>/;
host: app/<layer>/ + lib/), augmented by a column-0 `class|module X` definition scan
(catches non-Zeitwerk roots such as ActiveSupport::Callbacks::Suspension). A regex
scan over comment-stripped sources finds constant references; qualified tokens
(A::B) are matched anywhere including string literals (catches class_name: "A::B");
single-segment tokens are matched only outside string literals, except explicit
class_name:/class_name => string arguments, which are extracted as references
(prose false-positive guard). String literals are stripped escape-aware BEFORE
comment stripping (a `#{}` interpolation otherwise truncates the line and leaks
string prose as tokens); %w/%i word-lists are treated as strings; heredoc bodies
are skipped. Segments of an already-matched qualified token are not re-matched as
single tokens. Resolution follows Ruby lexical nesting: each file's Zeitwerk
constant yields a nesting chain (Own::Const -> Own -> global); the first indexed
match wins, so relative references to a module's own nested constants resolve to
self instead of colliding with same-named host constants. ERB files: only <% %>
ruby segments are scanned. Self-module references are kept only for the
file-level newman_q graph.

Precision limits (recorded in module-map log): metaprogramming (const_get,
constantize), AR macro DSLs provided by gems (acts_as_list, has_attachment,
simply_versioned, ...), and require-path coupling are invisible to the constant
scan; macro sites are counted as a separate channel by commands.sh, never merged
into edges. Column-0 reopens of core/stdlib/Rails constants inside a module are
counted as monkey-patch sites, not indexed as ownership.

Declared graph: per-gem Gemfile `gem "x", path:` + gemspec `add_dependency "x"`
(sibling names only); host: Gemfile.d/*.rb `gem "x"` entries (comment-stripped)
plus the plugins.rb inline_plugins %w[] list.

Usage: python3 scripts/canvas_graph.py workdir/canvas-lms data/module-maps/canvas-lms.json > data/raw/canvas-lms/graph.json
"""
import json
import os
import re
import sys
from collections import defaultdict

ROOT = sys.argv[1] if len(sys.argv) > 1 else "workdir/canvas-lms"
MAP = sys.argv[2] if len(sys.argv) > 2 else "data/module-maps/canvas-lms.json"

mm = json.load(open(MAP))
GEMS = {}   # module name -> repo-relative dir
for name, globs in mm["modules"].items():
    GEMS[name] = globs[0].replace("/**", "")
RESIDUAL = mm.get("residual", "canvas-core")
RESIDUAL_DIRS = [g.replace("/**", "") for g in mm.get("residual_globs", [])]

TEST_DIRS = {"spec", "spec_canvas", "test", "fixtures", "vendor", "node_modules"}
LAYER_RE = re.compile(r"^app/[^/]+/(?:concerns/)?")

# Ruby core/stdlib/Rails/known-third-party roots: never ownable, column-0 defs on
# these are monkey-patch reopens.
DENY = {
    "ActiveRecord", "ActiveSupport", "ActiveModel", "ActionController", "ActionView",
    "ActionMailer", "ActionDispatch", "ActiveJob", "ActionCable", "Rails", "Rack",
    "Rake", "RSpec", "Bundler", "Gem", "ERB", "JSON", "YAML", "CSV", "Psych",
    "Time", "Date", "DateTime", "Digest", "URI", "Net", "OpenSSL", "Base64",
    "File", "Dir", "IO", "Kernel", "Object", "String", "Integer", "Float", "Hash",
    "Array", "Struct", "OpenStruct", "StringIO", "Tempfile", "Pathname", "Logger",
    "Mutex", "Thread", "Set", "Range", "Regexp", "Marshal", "Process", "Signal",
    "Exception", "StandardError", "RuntimeError", "ArgumentError", "Comparable",
    "Enumerable", "Enumerator", "Method", "Proc", "Symbol", "Module", "Class",
    "Math", "Random", "SecureRandom", "Zlib", "Timeout", "Benchmark", "Encoding",
    "BasicObject", "GC", "ObjectSpace", "NilClass", "TrueClass", "FalseClass",
    "Delayed", "Switchman", "GraphQL", "Folio", "WillPaginate", "Nokogiri",
    "Sentry", "Datadog", "InstStatsd", "Aws", "I18n", "Oj", "Redis", "Faraday",
    "HTTParty", "Mail", "RuboCop", "Shackles", "Guardrail", "Marginalia", "IRB",
    "Warning", "Ractor", "Fiber", "Numeric", "Complex", "Rational", "Data",
}


def camelize(seg):
    return "".join(p[:1].upper() + p[1:] for p in seg.split("_") if p)


def const_from_rel(rel):
    """rel is relative to a source root with layout app/<layer>/... or lib/..."""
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
    return "::".join(camelize(s) for s in rel2[:-3].split("/"))


def iter_source_files(base_dir, exts=(".rb", ".erb")):
    for dirpath, dirnames, filenames in os.walk(os.path.join(ROOT, base_dir)):
        dirnames[:] = [d for d in dirnames if d not in TEST_DIRS]
        for fn in filenames:
            if fn.endswith(exts) and not fn.endswith("_spec.rb"):
                yield os.path.join(dirpath, fn)


# ---------------------------------------------------------------- constant index
const_owner = {}          # constant -> (module, repo-relative defining file)
camelization_backed = set()   # constants owned via a Zeitwerk-camelized file path
collisions = []
monkey_patch_defs = defaultdict(int)   # module -> column-0 core-const reopen count
def_roots = defaultdict(set)           # module -> set of column-0 roots (audit)
DEF_RE = re.compile(r"^(?:class|module)\s+([A-Z][A-Za-z0-9_]*(?:::[A-Z][A-Za-z0-9_]*)*)")

def index_module(mod, base_dir):
    for full in iter_source_files(base_dir, exts=(".rb",)):
        rel_repo = os.path.relpath(full, ROOT)
        # residual dirs are repo-root layers (app/, lib/): camelize the repo-relative
        # path; gem dirs camelize relative to the gem root
        rel_mod = rel_repo if mod == RESIDUAL else os.path.relpath(full, os.path.join(ROOT, base_dir))
        c = const_from_rel(rel_mod)
        if c:
            root = c.split("::")[0]
            if root not in DENY:
                prev = const_owner.get(c)
                if prev and prev[0] != mod:
                    collisions.append((c, prev[0], mod))
                else:
                    const_owner.setdefault(c, (mod, rel_repo))
                    camelization_backed.add(c)
        try:
            text = open(full, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        for line in text.splitlines():
            m = DEF_RE.match(line)
            if not m:
                continue
            c2 = m.group(1)
            root = c2.split("::")[0]
            def_roots[mod].add(root)
            if root in DENY:
                monkey_patch_defs[mod] += 1
                continue
            prev = const_owner.get(c2)
            if prev is None:
                const_owner[c2] = (mod, rel_repo)
            elif prev[0] != mod:
                # cross-module column-0 reopen: reference, not ownership
                pass

for mod, d in GEMS.items():
    index_module(mod, d)
for d in RESIDUAL_DIRS:
    if os.path.isdir(os.path.join(ROOT, d)):
        index_module(RESIDUAL, d)

# Namespace-reopen correction: a def-scan line like `module Canvas::Migration`
# inside a plugin claims a namespace whose files (Zeitwerk-camelized children)
# overwhelmingly live in another module. Reassign such constants to the module
# owning the most camelized children under the prefix (majority rule, logged).
namespace_reassignments = []
children = defaultdict(lambda: defaultdict(int))
for c, (m, _f) in const_owner.items():
    parts = c.split("::")
    for i in range(1, len(parts)):
        children["::".join(parts[:i])][m] += 1
for c in list(const_owner):
    if c in camelization_backed:
        continue   # only def-scan-claimed namespaces are eligible for reassignment
    m, f = const_owner[c]
    kids = children.get(c)
    if not kids:
        continue
    top = max(kids, key=kids.get)
    if top != m and kids[top] > kids.get(m, 0):
        namespace_reassignments.append([c, m, top, kids[top], kids.get(m, 0)])
        const_owner[c] = (top, const_owner[c][1])

roots_owned = defaultdict(set)
for c, (mod, _f) in const_owner.items():
    roots_owned[c.split("::")[0]].add(mod)
ROOT_SET = set(roots_owned.keys())

# ---------------------------------------------------------------- reference scan
QUAL_RE = re.compile(r"\b([A-Z][A-Za-z0-9_]*(?:::[A-Z][A-Za-z0-9_]*)+)")
SINGLE_RE = re.compile(r"\b([A-Z][A-Za-z0-9_]*)\b")
STRING_RE = re.compile(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'')
PCTW_RE = re.compile(r"%[wWiI][\[(][^\])]*[\])]")
HEREDOC_RE = re.compile(r"<<[~-]?['\"]?([A-Z_][A-Za-z0-9_]*)['\"]?")
CLASSNAME_RE = re.compile(r'class_name(?::|\s*=>)\s*["\']([A-Z][A-Za-z0-9_:]*)["\']')
ERB_RE = re.compile(r"<%[-=]?(.*?)[-=]?%>", re.S)
GUARD_RE = re.compile(r"defined\?\s*\(?\s*([A-Z][A-Za-z0-9_:]*)")
NESTED_DEF_RE = re.compile(r"^\s*(?:class|module)\s+([A-Z][A-Za-z0-9_:]*)")

pair_sites = defaultdict(int)
pair_files = defaultdict(set)
pair_guarded = defaultdict(int)
classname_string_sites = defaultdict(int)   # (src,dst) via class_name: "..." strings
file_partition = {}                          # repo-rel file -> module
file_edges = set()                           # undirected deduped file pairs (newman_q)
resolution = defaultdict(int)


def resolve(const):
    parts = const.split("::")
    if parts[0] not in ROOT_SET:
        return None
    for i in range(len(parts), 0, -1):
        hit = const_owner.get("::".join(parts[:i]))
        if hit:
            return hit
    return None


def scan_file(mod, full, base_dir):
    rel_repo = os.path.relpath(full, ROOT)
    file_partition[rel_repo] = mod
    try:
        text = open(full, encoding="utf-8", errors="replace").read()
    except OSError:
        return
    if full.endswith(".erb"):
        text = "\n".join(seg for seg in ERB_RE.findall(text))
        own_const = None
    else:
        rel_mod = rel_repo if mod == RESIDUAL else os.path.relpath(full, os.path.join(ROOT, base_dir))
        own_const = const_from_rel(rel_mod)
    # lexical nesting chain for relative-constant resolution
    chain = []
    if own_const:
        parts = own_const.split("::")
        for i in range(len(parts), 0, -1):
            chain.append("::".join(parts[:i]))
    heredoc_end = None
    local_defs = set()   # names defined (at any nesting) in this file: relative
                         # references to them must not resolve to other modules
    for raw in text.splitlines():
        if heredoc_end is not None:
            if raw.strip() == heredoc_end:
                heredoc_end = None
            continue
        if raw.lstrip().startswith("#"):
            continue
        cn_hits = set(CLASSNAME_RE.findall(raw))
        strings = STRING_RE.findall(raw)
        nostr = STRING_RE.sub(" ", raw)
        nostr = PCTW_RE.sub(" ", nostr)
        code = nostr.split("#", 1)[0]
        hd = HEREDOC_RE.search(code)
        if hd:
            heredoc_end = hd.group(1)
        if not code.strip() and not strings:
            continue
        nd = NESTED_DEF_RE.match(code)
        if nd:
            local_defs.add(nd.group(1))
            local_defs.add(nd.group(1).split("::")[-1])
        qual_in_strings = [q for s in strings for q in QUAL_RE.findall(s)]
        qual_code = QUAL_RE.findall(code)
        singles = [t for t in SINGLE_RE.findall(QUAL_RE.sub(" ", code))]
        guards = set(GUARD_RE.findall(code))
        refs = qual_code + qual_in_strings + singles + list(cn_hits)
        for const in refs:
            if const in local_defs:
                continue
            hit = None
            for pref in chain:
                hit = const_owner.get(pref + "::" + const)
                if hit:
                    break
            if hit is None:
                hit = resolve(const)
            if hit is None:
                resolution["unresolved-or-external"] += 1
                continue
            dst_mod, dst_file = hit
            resolution["resolved"] += 1
            if dst_file != rel_repo:
                file_edges.add(tuple(sorted((rel_repo, dst_file))))
            if dst_mod == mod:
                continue
            key = (mod, dst_mod)
            pair_sites[key] += 1
            pair_files[key].add(rel_repo)
            if const in guards or any(g.startswith(const) or const.startswith(g) for g in guards):
                pair_guarded[key] += 1
            if const in cn_hits:
                classname_string_sites[key] += 1


for mod, d in GEMS.items():
    for full in iter_source_files(d):
        scan_file(mod, full, d)
for d in RESIDUAL_DIRS:
    if os.path.isdir(os.path.join(ROOT, d)):
        for full in iter_source_files(d):
            scan_file(RESIDUAL, full, d)

# ---------------------------------------------------------------- declared graph
declared = set()
GEM_DECL_RE = re.compile(r'\bgem\s+["\']([A-Za-z0-9_-]+)["\']')
ADD_DEP_RE = re.compile(r'add_dependency\s+["\']([A-Za-z0-9_-]+)["\']')
module_names = set(GEMS.keys())

def strip_ruby_comments(path):
    try:
        return "\n".join(l.split("#", 1)[0] for l in
                         open(path, encoding="utf-8", errors="replace").read().splitlines())
    except OSError:
        return ""

for mod, d in GEMS.items():
    for fname in ("Gemfile",):
        p = os.path.join(ROOT, d, fname)
        if os.path.exists(p):
            for name in GEM_DECL_RE.findall(strip_ruby_comments(p)):
                if name in module_names and name != mod:
                    declared.add((mod, name))
    for fn in os.listdir(os.path.join(ROOT, d)):
        if fn.endswith(".gemspec"):
            for name in ADD_DEP_RE.findall(strip_ruby_comments(os.path.join(ROOT, d, fn))):
                if name in module_names and name != mod:
                    declared.add((mod, name))
    gfd = os.path.join(ROOT, d, "Gemfile.d")
    if os.path.isdir(gfd):
        for fn in os.listdir(gfd):
            if fn.endswith(".rb"):
                for name in GEM_DECL_RE.findall(strip_ruby_comments(os.path.join(gfd, fn))):
                    if name in module_names and name != mod:
                        declared.add((mod, name))

host_declared = set()
gfd = os.path.join(ROOT, "Gemfile.d")
for fn in sorted(os.listdir(gfd)):
    if not fn.endswith(".rb"):
        continue
    body = strip_ruby_comments(os.path.join(gfd, fn))
    for name in GEM_DECL_RE.findall(body):
        if name in module_names:
            host_declared.add(name)
    m = re.search(r"inline_plugins\s*=\s*%w\[([^\]]*)\]", body)
    if m:
        for name in m.group(1).split():
            if name in module_names:
                host_declared.add(name)
for name in host_declared:
    declared.add((RESIDUAL, name))

# ---------------------------------------------------------------- newman_q
files = list(file_partition.keys())
m_edges = len(file_edges)
deg = defaultdict(int)
intra = defaultdict(int)
for a, b in file_edges:
    deg[a] += 1
    deg[b] += 1
    if file_partition[a] == file_partition[b]:
        intra[file_partition[a]] += 1
deg_per_mod = defaultdict(int)
for f, d_ in deg.items():
    deg_per_mod[file_partition[f]] += d_
newman_q = 0.0
if m_edges:
    for mod in set(file_partition.values()):
        newman_q += intra[mod] / m_edges - (deg_per_mod[mod] / (2 * m_edges)) ** 2

# ---------------------------------------------------------------- output
edges = []
for (src, dst), n in sorted(pair_sites.items(), key=lambda kv: -kv[1]):
    edges.append({
        "src": src, "dst": dst, "sites": n,
        "files": len(pair_files[(src, dst)]),
        "guarded_sites": pair_guarded.get((src, dst), 0),
        "classname_string_sites": classname_string_sites.get((src, dst), 0),
        "declared": (src, dst) in declared,
    })

out = {
    "repo": "instructure/canvas-lms",
    "sha": "1c9f0bb8013ed69c4f2efe11fd483025469b7e6c",
    "modules": sorted(module_names) + [RESIDUAL],
    "residual": RESIDUAL,
    "constants_indexed": len(const_owner),
    "constants_per_module": {m: sum(1 for v in const_owner.values() if v[0] == m)
                             for m in sorted(module_names) + [RESIDUAL]},
    "collisions": collisions[:50],
    "collision_count": len(collisions),
    "namespace_reassignments": namespace_reassignments,
    "monkey_patch_defs": dict(monkey_patch_defs),
    "resolution": dict(resolution),
    "declared_edges": sorted(["%s->%s" % e for e in declared]),
    "edges": edges,
    "newman_q": round(newman_q, 4),
    "newman_q_files": len(files),
    "newman_q_file_edges": m_edges,
}
json.dump(out, sys.stdout, indent=1)
