#!/usr/bin/env python3.13
"""getsentry/sentry contract stability on the defined-symbol surface proxy.

Repo: https://github.com/getsentry/sentry
Pinned SHA: cd97a3d139ee7bbd1f8c983824435d574fd0d578 (clone 2026-07-17)

Adapter delta (no public-surface convention in Django apps): surface = top-level
public def/class/assign names per mapped non-migration file (path-qualified),
over the frozen map. Stability = retained / previous between two tag exports.

Usage: python3.13 scripts/sentry_contract_stability.py <map_json> <prev_tree> <new_tree> <prev_tag> <new_tag>
"""
import ast
import json
import os
import sys

from sentry_graph import make_classifier

map_path, prev_dir, new_dir, prev_tag, new_tag = sys.argv[1:6]
mm = json.load(open(map_path))
classify = make_classifier(mm)
RES = mm["residual"]


def surface(root):
    out = {}
    for d, _dirs, fs in os.walk(os.path.join(root, "src", "sentry")):
        for f in fs:
            rel = os.path.relpath(os.path.join(d, f), root)
            if not f.endswith(".py") or "/migrations/" in rel:
                continue
            mod = classify(rel)
            if mod is None:
                continue
            try:
                tree = ast.parse(open(os.path.join(root, rel), encoding="utf8").read())
            except SyntaxError:
                continue
            for node in tree.body:
                names = []
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    names = [node.name]
                elif isinstance(node, ast.Assign):
                    names = [t.id for t in node.targets if isinstance(t, ast.Name)]
                for n in names:
                    if not n.startswith("_"):
                        out[rel[:-3] + ":" + n] = mod
    return out


prev, new = surface(prev_dir), surface(new_dir)
ret = prev.keys() & new.keys()
pn = {k for k, m in prev.items() if m != RES}
print(json.dumps({
    "repo": "getsentry/sentry", "url": "https://github.com/getsentry/sentry",
    "sha": "cd97a3d139ee7bbd1f8c983824435d574fd0d578", "clone_date": "2026-07-17",
    "tags": [prev_tag, new_tag], "prev_symbols": len(prev), "new_symbols": len(new),
    "retained": len(ret), "stability": round(len(ret) / len(prev), 4),
    "named_only": {"prev_symbols": len(pn), "retained": len(pn & new.keys()),
                   "stability": round(len(pn & new.keys()) / len(pn), 4)},
    "proxy": "path-qualified top-level public defined-symbol surface (adapter delta)",
}, indent=1))
