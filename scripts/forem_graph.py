#!/usr/bin/env python3
"""Actual inter-module dependency graph for forem/forem (group C control).

Repo: https://github.com/forem/forem.git
Pinned SHA: 37f7fa603dbf924ccdadc5862f4c46f4090ebf6e (clone date 2026-07-17)

Method (constant-resolution scan, ruby-rails evaluator playbook):
  1. Build a Zeitwerk path->constant camelization index over every .rb file in
     graph scope (app/** + lib/** minus the canonical exclusion list and
     graph_scope_exclude from the frozen module map JSON). Each constant is owned
     by the module that the frozen map assigns its file to; unmatched files fall
     into the residual module ("core").
  2. Scan every .rb (comment lines stripped) and .erb (only <% %> code segments)
     file for constant-path references; resolve each reference through Ruby-style
     lexical candidates (own nesting first, then top level) with longest-prefix
     match against the index. Self-module references dropped.
  3. Collapse to the module graph (unweighted edges for fan/instability), Tarjan
     SCC for cycles, Newman Q on the deduped undirected file-level graph under
     the module partition.

Precision limits (recorded in module map + metrics caveats): metaprogramming
(const_get/constantize), string-named Sidekiq dispatch, Rails runtime wiring are
invisible; string-embedded constant literals (e.g. class_name: "Article") ARE
matched by the scan and therefore merged into edges (merge rule logged in the
module-map Phase 3 addendum; the same channel is also counted separately in
string_reference_channels).

Usage: python3 scripts/forem_graph.py --repo workdir/forem \
         --map data/module-maps/forem.json --out data/raw/forem/graph.json \
         --sites-out data/raw/forem/ref-sites.tsv
"""
import argparse
import fnmatch
import json
import os
import re
import sys
from collections import defaultdict

LAYER_RE = re.compile(r"^app/[^/]+/(?:concerns/)?")
REF_RE = re.compile(r"\b([A-Z][A-Za-z0-9_]*(?:::[A-Z][A-Za-z0-9_]*)*)")
ERB_CODE_RE = re.compile(r"<%.*?%>", re.S)
# Ruby core / stdlib / framework constants never owned by a mapped file but
# frequently referenced; they resolve nowhere in the index and are simply
# counted as unresolved (never edges). No stoplist is needed beyond the index.


def camelize(seg):
    return "".join(p[:1].upper() + p[1:] if p else "" for p in seg.split("_"))


def const_from_path(rel):
    """Zeitwerk mapping for paths under app/<layer>/ and lib/."""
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--map", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--sites-out", default=None)
    args = ap.parse_args()

    mm = json.loads(open(args.map).read())
    modules = mm["modules"]
    residual = mm.get("residual") or "residual"
    excludes = mm.get("exclude", []) + mm.get("graph_scope_exclude", [])

    def excluded(rel):
        return any(fnmatch.fnmatch(rel, g) or rel.startswith(g.rstrip("*").rstrip("/") + "/")
                   for g in excludes)

    def module_of(rel):
        for name, globs in modules.items():
            for g in globs:
                if fnmatch.fnmatch(rel, g):
                    return name
        return residual

    # ---- enumerate graph-scope files ----------------------------------------
    files = []  # (rel, module)
    for base in ("app", "lib"):
        for dirpath, dirnames, filenames in os.walk(os.path.join(args.repo, base)):
            for fn in filenames:
                if not (fn.endswith(".rb") or fn.endswith(".erb")):
                    continue
                rel = os.path.relpath(os.path.join(dirpath, fn), args.repo)
                if excluded(rel):
                    continue
                files.append((rel, module_of(rel)))
    file_module = dict(files)

    # ---- defined-constant index ---------------------------------------------
    const_owner = {}   # constant -> (module, file)
    collisions = []
    for rel, mod in files:
        c = const_from_path(rel)
        if not c:
            continue
        if c in const_owner and const_owner[c][0] != mod:
            collisions.append((c, const_owner[c][0], mod))
        else:
            const_owner.setdefault(c, (mod, rel))

    ns_fallback = {camelize(m): m for m in modules}

    def resolve(const, nesting):
        """Ruby-ish resolution: lexical candidates (deepest first) against the
        index; then named-module namespace fallback (a qualified constant whose
        root segment camel-matches a named module belongs to that module even
        when its exact file is not indexed, e.g. metaprogrammed or ERB-local);
        then longest-prefix truncation of the constant path at top level."""
        for i in range(len(nesting), -1, -1):
            cand = "::".join(nesting[:i] + [const]) if i else const
            if cand in const_owner:
                return cand, const_owner[cand]
        parts = const.split("::")
        # namespace fallback only for QUALIFIED constants: bare module-name
        # words appear in prose strings/nested module decls (false positives)
        if len(parts) > 1 and parts[0] in ns_fallback:
            return const, (ns_fallback[parts[0]], None)
        for j in range(len(parts) - 1, 0, -1):
            pref = "::".join(parts[:j])
            if pref in const_owner:
                return pref, const_owner[pref]
        return None, None

    # ---- reference scan -----------------------------------------------------
    pair_sites = defaultdict(int)
    pair_files = defaultdict(set)
    file_pairs = set()          # undirected file-level edges (deduped)
    target_const_sites = defaultdict(int)  # named-module -> core targets
    unresolved = defaultdict(int)
    n_resolved = 0
    sites = []                  # tsv rows for ISI sampling

    for rel, mod in files:
        try:
            text = open(os.path.join(args.repo, rel), encoding="utf-8",
                        errors="replace").read()
        except OSError:
            continue
        if rel.endswith(".erb"):
            code = "\n".join(ERB_CODE_RE.findall(text))
            own = camelize(rel.split("/")[2]) if rel.startswith("app/views/") and mod != residual else None
            nesting = [own] if own else []
        else:
            code = "\n".join(l for l in text.splitlines()
                             if not l.lstrip().startswith("#"))
            own_const = const_from_path(rel)
            nesting = own_const.split("::") if own_const else []
        for lineno, line in enumerate(code.splitlines(), 1):
            for match in REF_RE.finditer(line):
                const = match.group(1)
                hit, owner = resolve(const, nesting)
                if hit is None:
                    unresolved[const] += 1
                    continue
                n_resolved += 1
                dst_mod, dst_file = owner
                if dst_file is not None and dst_file != rel:
                    file_pairs.add(tuple(sorted((rel, dst_file))))
                if dst_mod == mod:
                    continue
                pair_sites[(mod, dst_mod)] += 1
                pair_files[(mod, dst_mod)].add(rel)
                if dst_mod == residual and mod != residual:
                    target_const_sites[hit] += 1
                sites.append((mod, dst_mod, rel, lineno, const,
                              line.strip()[:200]))

    # ---- module graph metrics (unweighted edges, residual included) ---------
    mods = list(modules.keys()) + [residual]
    edges = sorted(pair_sites.keys())
    fan_out = {m: sum(1 for e in edges if e[0] == m) for m in mods}
    fan_in = {m: sum(1 for e in edges if e[1] == m) for m in mods}

    def median(xs):
        xs = sorted(xs)
        n = len(xs)
        return xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2

    med_in, med_out = median(list(fan_in.values())), median(list(fan_out.values()))
    god = sorted(m for m in mods
                 if (med_in and fan_in[m] > 3 * med_in)
                 or (med_out and fan_out[m] > 3 * med_out))
    inst = {m: (fan_out[m] / (fan_in[m] + fan_out[m])
                if fan_in[m] + fan_out[m] else None) for m in mods}
    inst_vals = [v for v in inst.values() if v is not None]

    # Tarjan SCC
    adj = defaultdict(list)
    for a, b in edges:
        adj[a].append(b)
    sys.setrecursionlimit(10000)
    idx, low, onstk, stk, sccs = {}, {}, set(), [], []
    ctr = [0]

    def strong(v):
        idx[v] = low[v] = ctr[0]
        ctr[0] += 1
        stk.append(v)
        onstk.add(v)
        for w in adj[v]:
            if w not in idx:
                strong(w)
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
            strong(v)
    cycles = [c for c in sccs if len(c) > 1]

    # Newman Q, undirected deduped file-level graph, module partition
    m2 = len(file_pairs)
    deg = defaultdict(int)
    intra = 0
    for a, b in file_pairs:
        deg[a] += 1
        deg[b] += 1
        if file_module[a] == file_module[b]:
            intra += 1
    Q = 0.0
    if m2:
        Q = intra / m2
        comm_deg = defaultdict(int)
        for n, d in deg.items():
            comm_deg[file_module[n]] += d
        Q -= sum((d / (2 * m2)) ** 2 for d in comm_deg.values())

    named = list(modules.keys())
    defined_per_module = defaultdict(int)
    for c, (m, _) in const_owner.items():
        defined_per_module[m] += 1

    out = {
        "repo": "forem/forem",
        "sha": "37f7fa603dbf924ccdadc5862f4c46f4090ebf6e",
        "files_in_scope": len(files),
        "defined_constants": len(const_owner),
        "defined_constants_per_module": dict(defined_per_module),
        "collisions": collisions[:20],
        "modules": mods,
        "edges_actual": [{"from": a, "to": b, "sites": pair_sites[(a, b)],
                          "files": len(pair_files[(a, b)])} for a, b in edges],
        "edge_count": len(edges),
        "fan_in": fan_in, "fan_out": fan_out,
        "median_fan_in": med_in, "median_fan_out": med_out,
        "max_fan_in": max(fan_in.values()), "max_fan_out": max(fan_out.values()),
        "god_modules": god,
        "instability": inst,
        "instability_mean": round(sum(inst_vals) / len(inst_vals), 4) if inst_vals else None,
        "cycles": len(cycles),
        "largest_cycle_size": max((len(c) for c in cycles), default=0),
        "cycle_members": cycles,
        "newman_q": round(Q, 4), "newman_nodes": len(deg), "newman_edges": m2,
        "resolved_refs": n_resolved,
        "unresolved_refs": sum(unresolved.values()),
        "top_unresolved": sorted(unresolved.items(), key=lambda x: -x[1])[:25],
        "top_named_to_residual_targets":
            sorted(target_const_sites.items(), key=lambda x: -x[1])[:30],
    }
    with open(args.out, "w") as f:
        json.dump(out, f, indent=1)
    if args.sites_out:
        with open(args.sites_out, "w") as f:
            for s in sites:
                f.write("\t".join(str(x) for x in s) + "\n")
    print(json.dumps({k: out[k] for k in
                      ("files_in_scope", "defined_constants", "edge_count",
                       "median_fan_in", "median_fan_out", "instability_mean",
                       "cycles", "largest_cycle_size", "newman_q",
                       "resolved_refs", "unresolved_refs")}, indent=1))


if __name__ == "__main__":
    main()
