#!/usr/bin/env python3
"""medusajs/medusa: contract stability between the two latest repo-global minor tags.

Repo: https://github.com/medusajs/medusa.git
Pinned SHA: b15b8522126f094eeb435a0c479d25837a63c260
Clone date: 2026-07-17

Tag rule (playbook section 4): repo-global semver tags vX.Y.Z, prereleases and
patch releases skipped: v2.16.0 vs v2.17.0, checked out as sparse worktrees.

Public-surface proxy: per module of the frozen map (first-match globs, canonical
exclusion list), the set of (source file, exported symbol) pairs from `export`
declarations. Export regexes are imported unchanged from
scripts/n8n_contract_stability.py (same proxy as the other workspace monorepos).
Stability = retained pairs / previous pairs. `export *` re-exports carry no
symbol name and are not counted.

Usage: python3 scripts/medusa_contract_stability.py --old workdir/medusa-tag-2.16.0 \
    --new workdir/medusa-tag-2.17.0 --map data/module-maps/medusa.json
"""
import argparse
import fnmatch
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from n8n_contract_stability import DEFAULT_RE, LIST_RE, NAMED_RE  # noqa: E402


def surface(tree, mm):
    pairs = {name: set() for name in mm["modules"]}
    for root, dirs, fns in os.walk(os.path.join(tree, "packages")):
        dirs[:] = [d for d in dirs if d not in ("node_modules", "dist")]
        for fn in fns:
            rel = os.path.relpath(os.path.join(root, fn), tree)
            if not re.search(r"\.[cm]?[jt]sx?$", fn) or any(
                    fnmatch.fnmatch(rel, g) for g in mm["exclude"]):
                continue
            mod = next(n for n, gs in mm["modules"].items()
                       if any(fnmatch.fnmatch(rel, g) for g in gs))
            text = open(os.path.join(tree, rel), encoding="utf-8", errors="replace").read()
            s = pairs[mod]
            s.update((rel, m.group(1)) for m in NAMED_RE.finditer(text))
            if DEFAULT_RE.search(text):
                s.add((rel, "default"))
            for m in LIST_RE.finditer(text):
                for item in filter(None, (i.strip() for i in m.group(1).split(","))):
                    s.add((rel, item.split(" as ")[-1].replace("type ", "").strip()))
    return pairs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--old", required=True)
    ap.add_argument("--new", required=True)
    ap.add_argument("--map", required=True)
    args = ap.parse_args()
    mm = json.load(open(args.map))
    old, new = surface(args.old, mm), surface(args.new, mm)
    common = [m for m in mm["modules"] if old[m] and new[m]]
    per = {m: {"previous": len(old[m]), "retained": len(old[m] & new[m]),
               "stability": round(len(old[m] & new[m]) / len(old[m]), 4)} for m in common}

    def agg(mods):
        prev = sum(per[m]["previous"] for m in mods)
        ret = sum(per[m]["retained"] for m in mods)
        return {"previous_pairs": prev, "retained_pairs": ret,
                "contract_stability": round(ret / prev, 4)}

    named = [m for m in common if m != mm["residual"]]
    print(json.dumps({
        "repo": "medusajs/medusa", "url": "https://github.com/medusajs/medusa.git",
        "sha": "b15b8522126f094eeb435a0c479d25837a63c260", "clone_date": "2026-07-17",
        "tags": ["v2.16.0", "v2.17.0"], "modules_common": len(common),
        "modules_empty_in_either_tag": [m for m in mm["modules"] if m not in common],
        **agg(common), "named_only": agg(named),
        "least_stable": sorted(per.items(), key=lambda x: x[1]["stability"])[:8],
        "per_module": per}, indent=1))


if __name__ == "__main__":
    main()
