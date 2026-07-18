#!/usr/bin/env python3
"""ISI two-stage sampler for instructure/canvas-lms.

Repo: https://github.com/instructure/canvas-lms.git
Pinned SHA: 1c9f0bb8013ed69c4f2efe11fd483025469b7e6c (clone date 2026-07-17)

Protocol step 9 (fixed design): collect every cross-module reference site from the
same scan that produced graph.json (scripts/canvas_graph.py logic, imported by
re-execution of its scan phase), then draw 20 module pairs with probability
proportional to their reference-site weight and one uniform-random non-test site
within each drawn pair (with replacement over pairs; duplicate concrete sites are
redrawn within the pair). Seed fixed and recorded.

Usage: python3 scripts/canvas_isi_sample.py workdir/canvas-lms data/module-maps/canvas-lms.json 42 20
"""
import os
import random
import re
import sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else "workdir/canvas-lms"
MAP = sys.argv[2] if len(sys.argv) > 2 else "data/module-maps/canvas-lms.json"
SEED = int(sys.argv[3]) if len(sys.argv) > 3 else 42
N = int(sys.argv[4]) if len(sys.argv) > 4 else 20

# Re-execute the graph script up to (and including) its scan machinery, but
# collect concrete sites instead of aggregated counts.
src = open(os.path.join(os.path.dirname(__file__), "canvas_graph.py")).read()
head = src.split("# ---------------------------------------------------------------- reference scan")[0]
ns = {}
sys_argv = sys.argv
sys.argv = ["canvas_graph.py", ROOT, MAP]
exec(head, ns)
sys.argv = sys_argv

QUAL_RE = re.compile(r"\b([A-Z][A-Za-z0-9_]*(?:::[A-Z][A-Za-z0-9_]*)+)")
SINGLE_RE = re.compile(r"\b([A-Z][A-Za-z0-9_]*)\b")
STRING_RE = re.compile(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'')
PCTW_RE = re.compile(r"%[wWiI][\[(][^\])]*[\])]")
HEREDOC_RE = re.compile(r"<<[~-]?['\"]?([A-Z_][A-Za-z0-9_]*)['\"]?")
CLASSNAME_RE = re.compile(r'class_name(?::|\s*=>)\s*["\']([A-Z][A-Za-z0-9_:]*)["\']')
ERB_RE = re.compile(r"<%[-=]?(.*?)[-=]?%>", re.S)
NESTED_DEF_RE = re.compile(r"^\s*(?:class|module)\s+([A-Z][A-Za-z0-9_:]*)")

const_owner = ns["const_owner"]
const_roots = set(c.split("::")[0] for c in const_owner)

def resolve(const):
    parts = const.split("::")
    if parts[0] not in const_roots:
        return None
    for i in range(len(parts), 0, -1):
        hit = const_owner.get("::".join(parts[:i]))
        if hit:
            return hit
    return None

sites = {}  # (src_mod, dst_mod) -> list of (file, lineno, const, raw_line)

def scan_file(mod, full, base_dir):
    rel_repo = os.path.relpath(full, ROOT)
    try:
        text = open(full, encoding="utf-8", errors="replace").read()
    except OSError:
        return
    own_const = None
    if full.endswith(".erb"):
        text = "\n".join(ERB_RE.findall(text))
    else:
        rel_mod = os.path.relpath(full, os.path.join(ROOT, base_dir)) if base_dir else rel_repo
        own_const = ns["const_from_rel"](rel_mod)
    chain = []
    if own_const:
        parts = own_const.split("::")
        chain = ["::".join(parts[:i]) for i in range(len(parts), 0, -1)]
    heredoc_end = None
    local_defs = set()
    for lineno, raw in enumerate(text.splitlines(), 1):
        if heredoc_end is not None:
            if raw.strip() == heredoc_end:
                heredoc_end = None
            continue
        if raw.lstrip().startswith("#"):
            continue
        cn_hits = set(CLASSNAME_RE.findall(raw))
        strings = STRING_RE.findall(raw)
        nostr = PCTW_RE.sub(" ", STRING_RE.sub(" ", raw))
        code = nostr.split("#", 1)[0]
        hd = HEREDOC_RE.search(code)
        if hd:
            heredoc_end = hd.group(1)
        nd = NESTED_DEF_RE.match(code)
        if nd:
            local_defs.add(nd.group(1))
            local_defs.add(nd.group(1).split("::")[-1])
        refs = (QUAL_RE.findall(code)
                + [q for s in strings for q in QUAL_RE.findall(s)]
                + SINGLE_RE.findall(QUAL_RE.sub(" ", code))
                + list(cn_hits))
        for const in refs:
            if const in local_defs:
                continue
            hit = None
            for pref in chain:
                hit = const_owner.get(pref + "::" + const)
                if hit:
                    break
            hit = hit or resolve(const)
            if hit is None or hit[0] == mod:
                continue
            sites.setdefault((mod, hit[0]), []).append((rel_repo, lineno, const, raw.rstrip()[:160]))

for mod, d in ns["GEMS"].items():
    for full in ns["iter_source_files"](d):
        scan_file(mod, full, d)
for d in ns["RESIDUAL_DIRS"]:
    if os.path.isdir(os.path.join(ROOT, d)):
        for full in ns["iter_source_files"](d):
            scan_file(ns["RESIDUAL"], full, d)

rng = random.Random(SEED)
pairs = sorted(sites.keys())
weights = [len(sites[p]) for p in pairs]
chosen = []
seen = set()
attempts = 0
while len(chosen) < N and attempts < N * 20:
    attempts += 1
    pair = rng.choices(pairs, weights=weights, k=1)[0]
    site = rng.choice(sites[pair])
    key = (pair, site[0], site[1])
    if key in seen:
        continue
    seen.add(key)
    chosen.append((pair, site))

print(f"# seed={SEED} n={len(chosen)} site_frame={sum(weights)} pairs={len(pairs)}")
for i, ((s, d), (f, ln, c, snippet)) in enumerate(chosen, 1):
    print(f"{i:02d}\t{s} -> {d}\t{f}:{ln}\t{c}\t{snippet}")
