#!/usr/bin/env python3
"""Contract stability for shopware/shopware between two release trees.

Public surface = non-@internal class-like declarations (class/interface/trait/
enum) under src/, tests and fixtures excluded: the repo's own @internal
convention (enforced by InternalClassRule) defines the public API surface.
Stability = retained public FQCNs / previous public FQCNs.

Usage: python3 scripts/shopware_contract_stability.py <prev_tree> <curr_tree>
(each argument = extracted release tree containing src/)
"""
import json
import os
import re
import sys

NS_RE = re.compile(r'^\s*namespace\s+([A-Za-z_\\][A-Za-z0-9_\\]*)\s*;', re.M)
DECL_RE = re.compile(r'^\s*(?:final\s+|abstract\s+|readonly\s+)*(class|interface|trait|enum)\s+(\w+)', re.M)
SKIP_DIRS = {"Test", "Tests", "test", "tests", "node_modules", "fixtures", "_fixtures", "Demodata"}


def surface(tree):
    out = set()
    for root, dirs, files in os.walk(os.path.join(tree, "src")):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for fn in files:
            if not fn.endswith(".php"):
                continue
            try:
                text = open(os.path.join(root, fn), encoding="utf-8", errors="replace").read()
            except OSError:
                continue
            ns = NS_RE.search(text)
            m = DECL_RE.search(text)
            if not m:
                continue
            if "@internal" in text[:m.start()]:
                continue
            fq = ((ns.group(1) + "\\") if ns else "") + m.group(2)
            out.add(fq)
    return out


prev, curr = surface(sys.argv[1]), surface(sys.argv[2])
retained = prev & curr
print(json.dumps({
    "prev_tree": os.path.basename(sys.argv[1]), "curr_tree": os.path.basename(sys.argv[2]),
    "prev_public": len(prev), "curr_public": len(curr),
    "retained": len(retained), "removed": len(prev - curr), "added": len(curr - prev),
    "contract_stability": round(len(retained) / len(prev), 4) if prev else None,
    "removed_sample": sorted(prev - curr)[:20],
}, indent=1))
