#!/usr/bin/env python3.13
"""Contract stability proxy for zulip/zulip.

Repo: https://github.com/zulip/zulip.git
Pinned SHA: 7b3d58146f52c752c5d8cde3bd4e9ed0cd6daed0  (clone date 2026-07-17)

Rule: two latest repo-global semver minor tags (prereleases and path-scoped
tags like shared-* / zulip-server-* skipped): 12.0 -> 12.1. Zulip's X.Y
numbering makes Y a maintenance-level bump; semver-parse treats it as minor
(caveat logged). No public-surface convention exists (empty __init__.py, no
__all__ policy), so the surface is the path-derived defined-symbol proxy:
top-level def/class per mapped python file across the seven partition packages
(tests/migrations/fixtures excluded per the canonical exclusion list).
Stability = retained (module-qualified) symbols / previous symbols.

Run from lab root: python3.13 data/raw/zulip/contract_stability.py
Uses temporary git worktrees (removed afterward).
"""
import ast
import json
import os
import subprocess

REPO = "workdir/zulip"
PKGS = ["analytics", "confirmation", "corporate", "pgroonga", "zerver", "zilencer", "zproject"]
TAGS = ["12.0", "12.1"]


def surface(tree_root):
    syms = set()
    for pkg in PKGS:
        base = os.path.join(tree_root, pkg)
        if not os.path.isdir(base):
            continue
        for root, dirs, files in os.walk(base):
            dirs[:] = [d for d in dirs if d not in
                       ("migrations", "tests", "transaction_tests", "fixtures", "__pycache__")]
            for fn in files:
                if not fn.endswith(".py") or fn.startswith("test_") or fn == "conftest.py":
                    continue
                p = os.path.join(root, fn)
                rel = os.path.relpath(p, tree_root)
                try:
                    t = ast.parse(open(p, encoding="utf-8").read())
                except SyntaxError:
                    continue
                for node in t.body:
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                        syms.add((rel, node.name))
    return syms


surfaces = {}
for tag in TAGS:
    wt = f"workdir/zulip-wt-{tag}"
    subprocess.run(["git", "-C", REPO, "worktree", "add", "--detach",
                    os.path.abspath(wt), tag], check=True, capture_output=True)
    surfaces[tag] = surface(wt)
    subprocess.run(["git", "-C", REPO, "worktree", "remove", "--force",
                    os.path.abspath(wt)], check=True, capture_output=True)

prev, new = surfaces[TAGS[0]], surfaces[TAGS[1]]
retained = prev & new
print(json.dumps({
    "tags": TAGS,
    "prev_symbols": len(prev),
    "new_symbols": len(new),
    "retained": len(retained),
    "contract_stability": round(len(retained) / len(prev), 4),
}, indent=2))
