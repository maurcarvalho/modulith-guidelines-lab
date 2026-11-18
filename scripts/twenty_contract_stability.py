#!/usr/bin/env python3
"""twentyhq/twenty: contract stability between the two latest repo-global minor tags.

Repo: https://github.com/twentyhq/twenty.git
Pinned SHA: dcd6683cac80aa3d0c9ec199372cacc8020b5e64
Clone date: 2026-07-17

Tag rule (playbook section 4): semver repo-global tags vX.Y.Z; prereleases and
path-scoped tags (sdk/v*) skipped; the two latest MINOR releases are compared
(v2.8.0 vs v2.9.0), exported with `git archive` into two directories.

Surface proxy (adapter delta: the NestJS module directories have no entry-point
convention): per module of the frozen map, the set of (source file, exported
symbol) pairs. Stability = retained pairs / previous pairs over modules present
in both tags. A file move counts as a break (consumers import by file path).

Usage: python3 scripts/twenty_contract_stability.py --old workdir/twenty-tag-v2.8.0 \
    --new workdir/twenty-tag-v2.9.0 --map data/module-maps/twenty.json
"""
import argparse
import fnmatch
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from n8n_contract_stability import DEFAULT_RE, LIST_RE, NAMED_RE  # noqa: E402

SRC_EXT = re.compile(r"\.(ts|tsx|js|jsx|mjs|cjs)$")


def surface(tree, mm):
    pairs = {}
    for root, _d, fns in os.walk(tree):
        for fn in fns:
            if not SRC_EXT.search(fn):
                continue
            rel = os.path.relpath(os.path.join(root, fn), tree)
            if any(fnmatch.fnmatch(rel, g) for g in mm["exclude"]):
                continue
            mod = next((n for n, gl in mm["modules"].items()
                        if any(fnmatch.fnmatch(rel, g) for g in gl)), None)
            if mod is None:
                continue
            s = pairs.setdefault(mod, set())
            text = open(os.path.join(tree, rel), encoding="utf-8", errors="replace").read()
            for m in NAMED_RE.finditer(text):
                s.add((rel, m.group(1)))
            if DEFAULT_RE.search(text):
                s.add((rel, "default"))
            for m in LIST_RE.finditer(text):
                for item in m.group(1).split(","):
                    item = item.strip()
                    if item:
                        s.add((rel, item.split(" as ")[-1].replace("type ", "").strip()))
    return pairs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--old", required=True)
    ap.add_argument("--new", required=True)
    ap.add_argument("--map", required=True)
    a = ap.parse_args()
    mm = json.load(open(a.map))
    old, new = surface(a.old, mm), surface(a.new, mm)
    common = sorted(set(old) & set(new))
    prev = sum(len(old[m]) for m in common)
    kept = sum(len(old[m] & new[m]) for m in common)
    per = {m: round(len(old[m] & new[m]) / len(old[m]), 4) for m in common if old[m]}
    res = mm.get("residual")
    prev_n = sum(len(old[m]) for m in common if m != res)
    kept_n = sum(len(old[m] & new[m]) for m in common if m != res)
    print(json.dumps({
        "old_tag_modules": len(old), "new_tag_modules": len(new),
        "modules_common": len(common),
        "modules_only_old": sorted(set(old) - set(new)),
        "modules_only_new": sorted(set(new) - set(old)),
        "previous_pairs": prev, "retained_pairs": kept,
        "contract_stability": round(kept / prev, 4),
        "named_only_variant": {"previous_pairs": prev_n, "retained_pairs": kept_n,
                               "contract_stability": round(kept_n / prev_n, 4)},
        "least_stable": sorted(per.items(), key=lambda x: x[1])[:10],
        "per_module": per}, indent=1))


if __name__ == "__main__":
    main()
