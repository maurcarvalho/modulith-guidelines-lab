#!/usr/bin/env python3.13
"""Actual inter-module constant-reference graph for alphagov/whitehall (held-out, group C).

Repo: https://github.com/alphagov/whitehall.git
Pinned SHA: de262c088dd6114f67b3e62065e07ccb1657235f (clone date 2026-07-17)

Method (syntax tree, tree-sitter ruby grammar; no regex reference discovery):
  1. Universe and file->module assignment come from the frozen map
     data/module-maps/whitehall.json, expanded with glob(recursive=True) exactly as
     at screening (first named module whose globs match, else residual, minus the
     exclude list). The script asserts the screening census (672 files, 139 named).
  2. Constant index: every class/module definition and constant assignment found in
     the syntax tree, fully qualified by lexical nesting. A constant defined in
     files of more than one module is owned by the module of the file whose Zeitwerk
     path names it; when no such file exists it is a shared namespace and is never a
     resolution target (references to it fall through to shorter/outer candidates).
  3. References: `constant` and static `scope_resolution` nodes. Not references:
     class/module definition names, assignment targets, method names, constants
     after a dynamic scope. Comments, strings, heredocs, symbols are not syntax-tree
     constants, so they cannot produce a reference. Superclass constants count.
  4. Resolution: Ruby lexical lookup (each enclosing scope, innermost first, then top
     level), exact match first, then longest-prefix truncation of the path.
  5. Module graph (unweighted edges), SCCs, Newman Q on the deduped undirected
     file-level graph under the module partition, two-stage ISI draw.

Invisible to this graph (counted separately in commands.sh, never merged): string
class names (constantize, class_name:, polymorphic/STI type strings), Sidekiq job
dispatch by string, ERB views (outside the frozen .rb universe), inheritance-chain
constant lookup (a constant reachable only through an ancestor resolves at top level
or not at all).

Usage (from the lab root):
  python3.13 scripts/whitehall_graph.py --repo workdir/whitehall \
      --map data/module-maps/whitehall.json --out data/raw/whitehall/graph.json \
      --isi-out data/raw/whitehall/isi-drawn.json --isi-seed 20261118
"""
import argparse
import glob
import json
import os
import random
import re
from collections import defaultdict

import networkx as nx
from tree_sitter_language_pack import get_parser

RUBY = get_parser("ruby")
LAYER_RE = re.compile(r"^app/[^/]+/(?:concerns/)?")
# Ruby core / gem constants that the tree reopens (lib/patches/string.rb,
# lib/carrier_wave/, lib/friendly_id/, lib/govspeak/). The bare root is external and
# never a resolution target; constants the tree defines beneath it stay indexed.
EXTERNAL_REOPENED = {"String", "CarrierWave", "FriendlyId", "Govspeak"}


def camelize(seg):
    return "".join(p[:1].upper() + p[1:] for p in seg.split("_"))


def zeitwerk_const(rel):
    rel2 = LAYER_RE.sub("", rel) if rel.startswith("app/") else rel[4:]
    return "::".join(camelize(s) for s in rel2[:-3].split("/"))


def text(n):
    return n.text.decode("utf-8", "replace")


def static_chain(n):
    while n is not None and n.type == "scope_resolution":
        n = n.child_by_field_name("scope")
    return n is None or n.type == "constant"


def parse(buf):
    """-> (definitions [fqname], references [(const, line, [scopes innermost-last])])."""
    defs, refs = [], []

    def walk(n, scopes, field):
        ptype = n.parent.type if n.parent else ""
        if n.type in ("class", "module"):
            name = n.child_by_field_name("name")
            if name is not None and static_chain(name):
                nm = text(name)
                fq = nm[2:] if nm.startswith("::") else "::".join(([scopes[-1]] if scopes else []) + [nm])
                defs.append(fq)
                for c in n.children:
                    if c.id != name.id:   # the definition name is never a reference
                        walk(c, scopes + [fq] if c.type == "body_statement" else scopes,
                             n.field_name_for_child(n.children.index(c)))
                return
        if n.type == "scope_resolution" and static_chain(n):
            if field == "left" and ptype in ("assignment", "operator_assignment"):
                return
            refs.append((text(n), n.start_point[0] + 1, scopes))
            return
        if n.type == "constant":
            if field == "left" and ptype in ("assignment", "operator_assignment"):
                defs.append("::".join(([scopes[-1]] if scopes else []) + [text(n)]))
                return
            if (field == "name" and ptype in ("scope_resolution", "method", "singleton_method")) \
                    or (field == "method" and ptype == "call"):
                return
            refs.append((text(n), n.start_point[0] + 1, scopes))
            return
        for i, c in enumerate(n.children):
            walk(c, scopes, n.field_name_for_child(i))

    tree = RUBY.parse(buf)
    walk(tree.root_node, [], None)
    return defs, refs, tree.root_node.has_error


def self_check():
    src = (b'module A\n  class B::C < D\n    X = 1 # E::F\n    def f = Integer("G #{H::I}") + s.k::J + ::K::L.m(n: {M: 1})\n'
           b'    y = <<~T\n      N::O\n    T\n  end\nend\n')
    defs, refs, err = parse(src)
    assert defs == ["A", "A::B::C", "A::B::C::X"], defs
    assert [(c, s[-1]) for c, _, s in refs] == [("D", "A"), ("H::I", "A::B::C"), ("::K::L", "A::B::C")], refs
    assert not err


def main():
    self_check()
    ap = argparse.ArgumentParser()
    for a in ("--repo", "--map", "--out", "--isi-out"):
        ap.add_argument(a, required=True)
    ap.add_argument("--isi-seed", type=int, required=True)
    ap.add_argument("--isi-n", type=int, default=20)
    args = ap.parse_args()
    mm = json.load(open(args.map))
    residual = mm["residual"]

    def expand(globs):
        return {os.path.relpath(p, args.repo) for g in globs
                for p in glob.glob(os.path.join(args.repo, g), recursive=True)}

    excluded = expand(mm["exclude"])
    file_module = {}
    for name, globs in mm["modules"].items():   # frozen order: named first, residual last
        for rel in sorted(expand(globs) - excluded):
            file_module.setdefault(rel, name)
    mods = list(mm["modules"])
    census = {m: sum(1 for v in file_module.values() if v == m) for m in mods}
    named_files = sum(v for m, v in census.items() if m != residual)
    assert (len(file_module), named_files) == (672, 139), census   # screening census

    # ---- parse once: definitions + references ------------------------------
    parsed, definers, syntax_errors = {}, defaultdict(list), 0
    for rel in sorted(file_module):
        defs, refs, err = parse(open(os.path.join(args.repo, rel), "rb").read())
        parsed[rel] = refs
        syntax_errors += err
        for d in dict.fromkeys(defs):
            definers[d].append(rel)

    owner, shared_namespaces = {}, []   # constant -> (module, file)
    for const, files in definers.items():
        if const in EXTERNAL_REOPENED:
            continue
        canonical = [f for f in files if zeitwerk_const(f) == const]
        owners = {file_module[f] for f in files}
        if canonical:
            owner[const] = (file_module[canonical[0]], canonical[0])
        elif len(owners) == 1:
            owner[const] = (owners.pop(), files[0])
        else:
            shared_namespaces.append(const)

    def resolve(const, scopes):
        if const.startswith("::"):
            const, scopes = const[2:], []
        parts = const.split("::")
        for j in range(len(parts), 0, -1):          # exact, then longest prefix
            head = "::".join(parts[:j])
            for scope in reversed(scopes):
                # lexical scope chain: innermost cref, then each enclosing cref
                if scope + "::" + head in owner:
                    return scope + "::" + head
            if head in owner:
                return head
        return None

    # ---- reference pass ------------------------------------------------------
    sites = defaultdict(list)           # "src->dst" -> [[file, line, const, resolved, text]]
    file_pairs, resolved_n, unresolved = set(), 0, defaultdict(int)
    for rel, refs in parsed.items():
        src = file_module[rel]
        lines = open(os.path.join(args.repo, rel), encoding="utf-8", errors="replace").read().splitlines()
        for const, line, scopes in refs:
            hit = resolve(const, scopes)
            if hit is None:
                unresolved[const] += 1
                continue
            resolved_n += 1
            dst, dst_file = owner[hit]
            if dst_file != rel:
                file_pairs.add(tuple(sorted((rel, dst_file))))
            if dst != src:
                sites[f"{src}->{dst}"].append([rel, line, const, hit, lines[line - 1].strip()[:200]])

    # ---- module graph --------------------------------------------------------
    edges = sorted(tuple(k.split("->")) for k in sites)
    g = nx.DiGraph()
    g.add_nodes_from(mods)
    g.add_edges_from(edges)
    fan_in, fan_out = dict(g.in_degree()), dict(g.out_degree())

    def median(xs):
        xs, n = sorted(xs), len(xs)
        return xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2

    inst = {m: round(fan_out[m] / (fan_in[m] + fan_out[m]), 4) if fan_in[m] + fan_out[m] else None for m in mods}
    inst_vals = [v for v in inst.values() if v is not None]
    cycles = [sorted(c) for c in nx.strongly_connected_components(g) if len(c) > 1]
    fg = nx.Graph(list(file_pairs))
    q = nx.community.modularity(
        fg, [{f for f in fg if file_module[f] == m} for m in mods if any(file_module[f] == m for f in fg)])

    surface = defaultdict(int)          # defined-constant surface per module (proxy)
    for const, (m, _) in owner.items():
        surface[m] += 1
    named = [m for m in mods if m != residual]
    named_avg = sum(surface[m] for m in named) / len(named)

    out = {
        "repo": "alphagov/whitehall", "url": "https://github.com/alphagov/whitehall.git",
        "sha": "de262c088dd6114f67b3e62065e07ccb1657235f", "clone_date": "2026-07-17",
        "reference_discovery": "tree-sitter ruby syntax tree",
        "files_in_scope": len(file_module), "files_per_module": census,
        "files_with_syntax_errors": syntax_errors,
        "defined_constants": len(owner), "defined_constants_per_module": dict(surface),
        "shared_namespaces_not_resolution_targets": sorted(shared_namespaces),
        "external_reopened_not_resolution_targets": sorted(EXTERNAL_REOPENED),
        "modules": mods,
        "edges_actual": [{"from": a, "to": b, "sites": len(sites[f"{a}->{b}"]),
                          "files": len({s[0] for s in sites[f"{a}->{b}"]})} for a, b in edges],
        "edge_count": len(edges),
        "cross_module_sites": sum(len(v) for v in sites.values()),
        "fan_in": fan_in, "fan_out": fan_out,
        "median_fan_in": median(fan_in.values()), "median_fan_out": median(fan_out.values()),
        "max_fan_in": max(fan_in.values()), "max_fan_out": max(fan_out.values()),
        "instability": inst, "instability_mean": round(sum(inst_vals) / len(inst_vals), 4),
        "cycles": len(cycles), "largest_cycle_size": max(map(len, cycles), default=0),
        "cycle_members": cycles,
        "dependency_attraction": round(max(fan_in.values()) / len(mods), 4),
        "complexity_concentration_named": round(max(surface[m] for m in named) / named_avg, 4),
        "complexity_concentration_with_residual":
            round(max(surface.values()) / (sum(surface.values()) / len(mods)), 4),
        "newman_q": round(q, 4), "newman_nodes": fg.number_of_nodes(), "newman_edges": fg.number_of_edges(),
        "resolved_refs": resolved_n, "unresolved_refs": sum(unresolved.values()),
        "top_unresolved": sorted(unresolved.items(), key=lambda x: -x[1])[:40],
        "sites": dict(sites),
    }
    json.dump(out, open(args.out, "w"), indent=1)

    # ---- ISI two-stage draw (protocol step 9) --------------------------------
    rng = random.Random(args.isi_seed)
    pairs = sorted(sites)
    drawn, seen = [], set()
    total_unique = len({(p, s[0], s[1]) for p in pairs for s in sites[p]})
    while len(drawn) < min(args.isi_n, total_unique):
        pair = rng.choices(pairs, weights=[len(sites[p]) for p in pairs], k=1)[0]
        s = rng.choice(sites[pair])
        if (pair, s[0], s[1]) in seen:
            continue
        seen.add((pair, s[0], s[1]))
        drawn.append({"pair": pair, "file": s[0], "line": s[1], "const": s[2], "resolved": s[3], "text": s[4]})
    json.dump({"seed": args.isi_seed, "design": "two-stage: pair ~ site weight, then uniform site",
               "drawn": drawn}, open(args.isi_out, "w"), indent=1)
    print(json.dumps({k: v for k, v in out.items() if k not in ("sites", "top_unresolved")}, indent=1))


if __name__ == "__main__":
    main()
