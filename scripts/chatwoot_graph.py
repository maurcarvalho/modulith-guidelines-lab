#!/usr/bin/env python3.13
"""Actual inter-module dependency graph for chatwoot/chatwoot (held-out replication, E1).

Repo: https://github.com/chatwoot/chatwoot.git
Pinned SHA: a61a8bfbc63bbfee1c981b8e80748a1bae87fde6 (clone date 2026-07-17)

Method (syntax-tree constant-reference graph through a constant index):
  1. Enumerate every .rb file under app/, enterprise/app/, enterprise/lib/, lib/
     minus the frozen exclusion list; assign each file to exactly one module by
     the frozen map's `module_precedence` (first match; `**/` = zero or more
     directories). The run aborts unless the per-module file counts reproduce the
     expected glob-literal counts (see the FROZEN_COUNTS note).
  2. Constant index from a tree-sitter Ruby parse: every class, every module that
     is more than a pure namespace wrapper, and the Zeitwerk path-derived constant
     of each file. A constant is owned by the module of its defining file.
  3. References: `constant` / `scope_resolution` chains from the syntax tree.
     Comments, strings, heredocs, and symbols are not syntax-tree constants and
     never count. Not counted: class/module definition names (namespace
     declaration lines), constant-assignment targets, method-name constants.
     Resolution: Ruby lexical scope (innermost enclosing class/module outward,
     then top level) for the first segment, then longest indexed prefix.
     Superclass/ancestor lookup is not modeled.
  4. Module graph (unweighted edges), Tarjan SCC, Newman Q on the deduped
     undirected file-level reference graph under the module partition.
  5. String channels are counted separately and never merged into edges.

Usage: python3.13 scripts/chatwoot_graph.py --repo workdir/chatwoot \
         --map data/module-maps/chatwoot.json --out data/raw/chatwoot/graph.json \
         --sites-out data/raw/chatwoot/ref-sites.tsv
"""
import argparse
import json
import os
import re
import statistics
import sys
from collections import defaultdict

from tree_sitter_language_pack import get_parser

RUBY = get_parser("ruby")
ROOTS = ("app", "enterprise/app", "enterprise/lib", "lib")
# Self-check: per-module file counts under the frozen JSON globs applied literally.
# The screening log table (data/module-maps/chatwoot.md) lists captain 129,
# integrations 40, core 775: four files differ (three under
# enterprise/lib/enterprise/captain/ and lib/integrations/captain/processor_service.rb
# contain a /captain/ directory but match no captain glob). The JSON globs are the
# machine-readable map and are consumed as written; the map is not revised.
FROZEN_COUNTS = {"captain": 125, "conversations": 42, "integrations": 41,
                 "whatsapp": 37, "messages": 24, "twilio": 22, "instagram": 13,
                 "data_import": 13, "channel": 12, "notification": 11, "crm": 10,
                 "voice": 8, "core": 778}


def glob_re(g):
    """`**/` = zero or more directories, `**` = anything, `*` = within a segment."""
    out, i = "", 0
    while i < len(g):
        if g.startswith("**/", i):
            out += "(?:.*/)?"
            i += 3
        elif g.startswith("**", i):
            out += ".*"
            i += 2
        elif g[i] == "*":
            out += "[^/]*"
            i += 1
        else:
            out += re.escape(g[i])
            i += 1
    return re.compile("^" + out + "$")


def camelize(seg):
    return "".join(p[:1].upper() + p[1:] for p in seg.split("_"))


def path_const(rel):
    """Zeitwerk constant for app/<layer>/..., enterprise/app/<layer>/..., lib/..."""
    for root, skip in (("enterprise/app/", 1), ("enterprise/lib/", 0),
                       ("app/", 1), ("lib/", 0)):
        if rel.startswith(root):
            segs = rel[len(root):-3].split("/")[skip:]
            return "::".join(camelize(s) for s in segs) if segs else None
    return None


def txt(n):
    return n.text.decode("utf-8", "replace")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--map", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--sites-out", required=True)
    args = ap.parse_args()

    mm = json.load(open(args.map))
    residual = mm["residual"]
    prec = [(m, [glob_re(g) for g in mm["modules"][m]]) for m in mm["module_precedence"]]
    excl = [glob_re(g) for g in mm["exclude"]]

    def module_of(rel):
        for m, gs in prec:
            if any(g.match(rel) for g in gs):
                return m
        return None

    files = {}
    for root in ROOTS:
        for dp, _, fns in os.walk(os.path.join(args.repo, root)):
            for fn in fns:
                if not fn.endswith(".rb"):
                    continue
                rel = os.path.relpath(os.path.join(dp, fn), args.repo)
                if any(g.match(rel) for g in excl):
                    continue
                m = module_of(rel)
                if m:
                    files[rel] = m
    counts = defaultdict(int)
    for m in files.values():
        counts[m] += 1
    if dict(counts) != FROZEN_COUNTS:
        sys.exit(f"module file counts differ from the frozen map: {dict(counts)}")

    # ---- parse once ----------------------------------------------------------
    trees = {}
    for rel in files:
        src = open(os.path.join(args.repo, rel), "rb").read()
        trees[rel] = (RUBY.parse(src), src)

    # ---- pass 1: constant index ---------------------------------------------
    owner = {}          # constant -> (module, file)
    collisions = []

    def add(const, rel, strong):
        cur = owner.get(const)
        if cur is None:
            owner[const] = (files[rel], rel, strong)
        elif cur[0] != files[rel]:
            collisions.append((const, cur[1], rel))
            if strong and not cur[2]:
                owner[const] = (files[rel], rel, strong)

    def def_name(node, scope):
        name = txt(node.child_by_field_name("name"))
        if name.startswith("::"):
            return name[2:]
        return f"{scope}::{name}" if scope else name

    def index(node, scope, rel, pc):
        for ch in node.named_children:
            if ch.type in ("class", "module"):
                full = def_name(ch, scope)
                body = ch.child_by_field_name("body")
                kids = [k for k in (body.named_children if body else [])
                        if k.type != "comment"]
                wrapper = ch.type == "module" and kids and all(
                    k.type in ("class", "module") for k in kids)
                if not wrapper:
                    add(full, rel, full == pc)
                index(body, full, rel, pc) if body else None
            elif ch.type not in ("method", "singleton_method"):
                index(ch, scope, rel, pc)

    for rel, (tree, _) in trees.items():
        pc = path_const(rel)
        index(tree.root_node, "", rel, pc)
        if pc and pc not in owner:
            add(pc, rel, True)
    namespaces = set()
    for c in owner:
        parts = c.split("::")
        for i in range(1, len(parts) + 1):
            namespaces.add("::".join(parts[:i]))

    def resolve(ref, nesting):
        absolute = ref.startswith("::")
        parts = ref.lstrip(":").split("::")
        scopes = ([] if absolute else list(reversed(nesting))) + [""]
        for s in scopes:
            base = f"{s}::{parts[0]}" if s else parts[0]
            if base in namespaces:
                full = [base] + parts[1:]
                for j in range(len(full), 0, -1):
                    cand = "::".join(full[:j])
                    if cand in owner:
                        return cand
                return None  # namespace-only (or gem constant under a shared root)
        return None

    # ---- pass 2: references --------------------------------------------------
    pair_sites = defaultdict(int)
    pair_files = defaultdict(set)
    file_pairs = set()
    sites = []
    resolved = 0
    unresolved = defaultdict(int)
    target_sites = defaultdict(int)

    def refs(node, nesting, rel):
        t = node.type
        if t in ("class", "module"):
            full = def_name(node, nesting[-1] if nesting else "")
            sup = node.child_by_field_name("superclass")
            if sup:
                refs(sup, nesting, rel)
            body = node.child_by_field_name("body")
            if body:
                refs(body, nesting + [full], rel)
            return
        if t in ("constant", "scope_resolution"):
            scope = node.child_by_field_name("scope") if t == "scope_resolution" else None
            chain_ok = True
            n = node
            while n.type == "scope_resolution":
                sc = n.child_by_field_name("scope")
                if sc is None:
                    break
                if sc.type not in ("constant", "scope_resolution"):
                    chain_ok = False
                    break
                n = sc
            if t == "scope_resolution" and not chain_ok:
                refs(scope, nesting, rel)  # dynamic scope: only its inner constants
                return
            ref = txt(node).replace(" ", "").replace("\n", "")
            hit = resolve(ref, nesting)
            nonlocal_resolved(ref, hit, node, rel)
            return
        if t == "assignment":
            left = node.child_by_field_name("left")
            right = node.child_by_field_name("right")
            if left is not None and left.type not in ("constant", "scope_resolution"):
                refs(left, nesting, rel)
            if right is not None:
                refs(right, nesting, rel)
            return
        if t == "call":
            meth = node.child_by_field_name("method")
            for ch in node.named_children:
                if meth is not None and ch.id == meth.id and ch.type == "constant":
                    continue  # Integer(x)-style method name
                refs(ch, nesting, rel)
            return
        for ch in node.named_children:
            refs(ch, nesting, rel)

    def nonlocal_resolved(ref, hit, node, rel):
        nonlocal resolved
        if hit is None:
            unresolved[ref] += 1
            return
        resolved += 1
        dmod, dfile, _ = owner[hit]
        if dfile != rel:
            file_pairs.add(tuple(sorted((rel, dfile))))
        smod = files[rel]
        if dmod == smod:
            return
        pair_sites[(smod, dmod)] += 1
        pair_files[(smod, dmod)].add(rel)
        target_sites[hit] += 1
        line = node.start_point[0] + 1
        snippet = trees[rel][1].split(b"\n")[line - 1].decode("utf-8", "replace").strip()[:200]
        sites.append((smod, dmod, rel, line, ref, hit, snippet))

    for rel, (tree, _) in trees.items():
        refs(tree.root_node, [], rel)

    # ---- string channels (counted, never merged into edges) ------------------
    def strings_matching(pattern):
        """(file, literal) for literal strings captured by `pattern` in raw source."""
        out = []
        for rel, (_, src) in trees.items():
            for m in re.finditer(pattern, src.decode("utf-8", "replace")):
                out.append((rel, m.group(1) if m.groups() else m.group(0)))
        return out

    def cross(pairs):
        n = 0
        for rel, lit in pairs:
            hit = resolve(lit, [])
            if hit and owner[hit][0] != files[rel]:
                n += 1
        return n

    cn = strings_matching(r"class_name:\s*['\"](:{0,2}[A-Z][\w:]*)['\"]")
    cz_lit = strings_matching(r"['\"](:{0,2}[A-Z][\w:]*)['\"]\.(?:safe_)?constantize")
    channels = {
        "ar_class_name": len(cn),
        "ar_class_name_cross_module": cross(cn),
        "polymorphic_associations": len(strings_matching(
            r"polymorphic:\s*true|\bas:\s*:\w+")),
        "constantize_or_safe_constantize": len(strings_matching(
            r"\.(?:safe_)?constantize\b")),
        "constantize_literal_cross_module": cross(cz_lit),
        "const_get": len(strings_matching(r"\bconst_get\b")),
        "activesupport_notifications": len(strings_matching(
            r"ActiveSupport::Notifications\.(?:instrument|subscribe)")),
        "dispatcher_dispatch_sites": len(strings_matching(
            r"\bdispatcher\.dispatch\(")),
        "listener_classes": sum(1 for r in files if "/listeners/" in r),
        "job_string_names": len(strings_matching(
            r"(?:job_class|worker_class|class_name|\bclass)['\"]?\s*(?::|=>)\s*['\"](:{0,2}[A-Z][\w:]*(?:Job|Worker))['\"]")),
        "enterprise_prepend_overlay": len(strings_matching(
            r"prepend_mod_with|include_mod_with|extend_mod_with")),
    }

    # ---- module graph metrics ------------------------------------------------
    mods = list(mm["module_precedence"])
    edges = sorted(pair_sites)
    fan_out = {m: sum(1 for e in edges if e[0] == m) for m in mods}
    fan_in = {m: sum(1 for e in edges if e[1] == m) for m in mods}
    med_in = statistics.median(fan_in.values())
    med_out = statistics.median(fan_out.values())
    god = sorted(m for m in mods if (med_in and fan_in[m] > 3 * med_in)
                 or (med_out and fan_out[m] > 3 * med_out))
    inst = {m: (round(fan_out[m] / (fan_in[m] + fan_out[m]), 4)
                if fan_in[m] + fan_out[m] else None) for m in mods}
    iv = [v for v in inst.values() if v is not None]

    adj = defaultdict(list)
    for a, b in edges:
        adj[a].append(b)
    idx, low, on, stk, sccs, ctr = {}, {}, set(), [], [], [0]

    def strong(v):
        idx[v] = low[v] = ctr[0]
        ctr[0] += 1
        stk.append(v)
        on.add(v)
        for w in adj[v]:
            if w not in idx:
                strong(w)
                low[v] = min(low[v], low[w])
            elif w in on:
                low[v] = min(low[v], idx[w])
        if low[v] == idx[v]:
            comp = []
            while True:
                w = stk.pop()
                on.discard(w)
                comp.append(w)
                if w == v:
                    break
            sccs.append(sorted(comp))

    for v in mods:
        if v not in idx:
            strong(v)
    cyc = [c for c in sccs if len(c) > 1]

    m2 = len(file_pairs)
    deg, cdeg, intra = defaultdict(int), defaultdict(int), 0
    for a, b in file_pairs:
        deg[a] += 1
        deg[b] += 1
        intra += files[a] == files[b]
    for n, d in deg.items():
        cdeg[files[n]] += d
    q = intra / m2 - sum((d / (2 * m2)) ** 2 for d in cdeg.values()) if m2 else None

    surface = defaultdict(int)
    for c, (m, _, _) in owner.items():
        surface[m] += 1
    named = [m for m in mods if m != residual]
    named_surf = [surface[m] for m in named]
    named_sites = sum(v for (a, b), v in pair_sites.items() if residual not in (a, b))

    out = {
        "repo": "chatwoot/chatwoot",
        "url": "https://github.com/chatwoot/chatwoot.git",
        "sha": "a61a8bfbc63bbfee1c981b8e80748a1bae87fde6",
        "clone_date": "2026-07-17",
        "extractor": "tree-sitter Ruby syntax tree + constant index (scripts/chatwoot_graph.py)",
        "files_in_scope": len(files),
        "files_per_module": dict(counts),
        "parse_error_files": sorted(r for r, (t, _) in trees.items()
                                    if t.root_node.has_error),
        "defined_constants": len(owner),
        "defined_constants_per_module": dict(surface),
        "collisions": sorted(set(collisions))[:30],
        "modules": mods,
        "edges_actual": [{"from": a, "to": b, "sites": pair_sites[(a, b)],
                          "files": len(pair_files[(a, b)])} for a, b in edges],
        "edge_count": len(edges),
        "edge_count_named_only": sum(1 for a, b in edges if residual not in (a, b)),
        "cross_module_sites": sum(pair_sites.values()),
        "cross_module_sites_named_only": named_sites,
        "fan_in": fan_in, "fan_out": fan_out,
        "median_fan_in": med_in, "median_fan_out": med_out,
        "max_fan_in": max(fan_in.values()), "max_fan_out": max(fan_out.values()),
        "god_modules": god,
        "instability": inst,
        "instability_mean": round(sum(iv) / len(iv), 4) if iv else None,
        "cycles": len(cyc),
        "largest_cycle_size": max(map(len, cyc), default=0),
        "cycle_members": cyc,
        "newman_q": round(q, 4) if q is not None else None,
        "newman_nodes": len(deg), "newman_edges": m2,
        "dependency_attraction": round(max(fan_in.values()) / len(mods), 4),
        "complexity_concentration_named": round(
            max(named_surf) / (sum(named_surf) / len(named_surf)), 4),
        "complexity_concentration_with_residual": round(
            max(surface.values()) / (sum(surface.values()) / len(mods)), 4),
        "resolved_refs": resolved,
        "unresolved_refs": sum(unresolved.values()),
        "top_unresolved": sorted(unresolved.items(), key=lambda x: -x[1])[:40],
        "top_cross_module_targets": sorted(target_sites.items(), key=lambda x: -x[1])[:30],
        "string_reference_channels": channels,
    }
    json.dump(out, open(args.out, "w"), indent=1)
    with open(args.sites_out, "w") as f:
        for s in sites:
            f.write("\t".join(str(x) for x in s) + "\n")
    print(json.dumps({k: out[k] for k in (
        "files_in_scope", "defined_constants", "edge_count", "cross_module_sites",
        "median_fan_in", "median_fan_out", "instability_mean", "cycles",
        "largest_cycle_size", "newman_q", "dependency_attraction",
        "complexity_concentration_named", "resolved_refs", "unresolved_refs",
        "string_reference_channels")}, indent=1))


if __name__ == "__main__":
    main()
