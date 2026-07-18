#!/usr/bin/env python3
"""Public-surface proxy metrics for ietf-tools/datatracker.

Repo: https://github.com/ietf-tools/datatracker.git
SHA: a828b395dd0c275ae2b1e9ab6ac4e0343f7708d0 (cloned 2026-07-17, group C control)

Django apps have no public-API convention (api_boundary_ratio is n/c
no-public-surface-convention). Per the playbook's proxy split, the
path-derived defined-symbol surface (top-level `def`/`class` names in
non-test, non-migration module .py files) proxies:
  - complexity_concentration at the pinned SHA: largest module surface / mean
  - contract_stability between the two latest repo-global semver minor tags
    (12.68.0 -> 12.69.0, patch releases skipped), symbols keyed
    (module, file, name); stability = retained / previous.
Adapter delta logged in the module-map .md.

Run from the lab root (worktrees created by commands.sh):
    python3 scripts/datatracker_surface.py
"""
import ast
import json
import pathlib
import re
import sys

sys.path.insert(0, "scripts")
from datatracker_graph import owner  # same frozen-map ownership rules

OUT = "data/raw/datatracker/contract_stability.json"


def dotted(relpath):
    return str(relpath)[:-3].replace("/", ".").replace(".__init__", "")


def surface(root):
    """{(module, file, symbol)} + per-module counts for tree at `root`."""
    syms = set()
    per_module = {}
    for p in sorted(pathlib.Path(root).joinpath("ietf").rglob("*.py")):
        rel = p.relative_to(root)
        mod = owner(dotted(rel))
        if mod is None:
            continue
        try:
            tree = ast.parse(p.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError:
            continue
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                syms.add((mod, str(rel), node.name))
                per_module[mod] = per_module.get(mod, 0) + 1
    return syms, per_module


def main():
    head_syms, head_counts = surface("workdir/datatracker")
    named = {m: c for m, c in head_counts.items() if m != "ietf-root"}
    cc_all = max(head_counts.values()) / (sum(head_counts.values()) / len(head_counts))
    cc_named = max(named.values()) / (sum(named.values()) / len(named))

    prev_syms, _ = surface("workdir/dt-12.68.0")
    curr_syms, _ = surface("workdir/dt-12.69.0")
    retained = len(prev_syms & curr_syms)

    out = {
        "proxy": "path-derived defined-symbol surface (top-level def/class, ast)",
        "head_symbols_total": len(head_syms),
        "per_module_counts_head": dict(sorted(head_counts.items())),
        "complexity_concentration_all_nodes": round(cc_all, 4),
        "complexity_concentration_named_only": round(cc_named, 4),
        "largest_module_head": max(head_counts, key=head_counts.get),
        "prev_tag": "12.68.0",
        "curr_tag": "12.69.0",
        "prev_symbols": len(prev_syms),
        "curr_symbols": len(curr_syms),
        "retained": retained,
        "contract_stability": round(retained / len(prev_syms), 4),
    }
    json.dump(out, open(OUT, "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
