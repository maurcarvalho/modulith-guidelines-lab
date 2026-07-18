#!/usr/bin/env python3
"""n8n-io/n8n — contract stability between the two latest repo-global minor tags.

Repo: https://github.com/n8n-io/n8n.git
Pinned SHA: 26caaa876f2b787cd665631ce9cf656fd4abca01
Clone date: 2026-07-17

Tag rule (playbook §4): semver-parse repo-global tags (format n8n@X.Y.Z),
skip prereleases and path-scoped tags (n8n-workflow@*, @n8n/*@*), compare the
two latest MINOR releases (patch releases skipped): n8n@2.30.0 vs n8n@2.31.0,
checked out as git worktrees.

Public-surface proxy (adapter delta, logged in the module map): per module,
the set of (source file, exported symbol) pairs from `export` declarations in
included source files; .vue SFCs contribute (file, 'default'). File identity
is part of the contract in this repo: several packages publish wildcard
`./*` exports, so consumers import by file path and a file move breaks them.

Stability = |retained pairs| / |previous pairs|, aggregated over the modules
of the frozen map present in both tags.

Usage: python3 scripts/n8n_contract_stability.py \
    --old workdir/n8n-tag-2.30.0 --new workdir/n8n-tag-2.31.0 \
    --map data/module-maps/n8n.json
"""
import argparse
import json
import os
import re

EXCL_RE = re.compile(
    r"(^|/)(node_modules|dist|\.turbo|coverage|__tests__|__snapshots__|__mocks__"
    r"|test|tests|fixtures|e2e|mocks)(/|$)"
    r"|\.(test|spec|stories|cy)\.[cm]?[jt]sx?$|\.test-d\.ts$|\.d\.ts$"
    r"|(^|/)(vite|vitest|jest|playwright|eslint|gulpfile)\.config\.[cm]?[jt]s$")

NAMED_RE = re.compile(
    r"^export\s+(?:abstract\s+|declare\s+|async\s+)?"
    r"(?:const|let|var|function\*?|class|interface|type|enum)\s+([A-Za-z0-9_$]+)",
    re.M)
DEFAULT_RE = re.compile(r"^export\s+default\b", re.M)
LIST_RE = re.compile(r"^export\s*(?:type\s*)?\{([^}]*)\}", re.M)


def surface(tree, mm):
    pairs = {}
    for name, globs in mm["modules"].items():
        pkgdir = globs[0][:-3]
        if not os.path.isdir(os.path.join(tree, pkgdir)):
            continue
        s = set()
        for root, dirs, fns in os.walk(os.path.join(tree, pkgdir)):
            rel_root = os.path.relpath(root, tree)
            if EXCL_RE.search(rel_root + "/"):
                dirs[:] = []
                continue
            for fn in fns:
                rel = os.path.join(rel_root, fn)
                if EXCL_RE.search(rel):
                    continue
                if fn.endswith(".vue"):
                    s.add((rel, "default"))
                    continue
                if not re.search(r"\.[cm]?[jt]sx?$", fn):
                    continue
                try:
                    text = open(os.path.join(tree, rel), encoding="utf-8",
                                errors="replace").read()
                except OSError:
                    continue
                for m in NAMED_RE.finditer(text):
                    s.add((rel, m.group(1)))
                if DEFAULT_RE.search(text):
                    s.add((rel, "default"))
                for m in LIST_RE.finditer(text):
                    for item in m.group(1).split(","):
                        item = item.strip()
                        if not item:
                            continue
                        sym = item.split(" as ")[-1].strip() if " as " in item \
                            else item.replace("type ", "").strip()
                        s.add((rel, sym))
        pairs[name] = s
    return pairs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--old", required=True)
    ap.add_argument("--new", required=True)
    ap.add_argument("--map", required=True)
    args = ap.parse_args()
    mm = json.load(open(args.map))
    old = surface(args.old, mm)
    new = surface(args.new, mm)
    common = sorted(set(old) & set(new))
    prev_total = sum(len(old[m]) for m in common)
    retained = sum(len(old[m] & new[m]) for m in common)
    per_module = {m: {"previous": len(old[m]),
                      "retained": len(old[m] & new[m]),
                      "stability": round(len(old[m] & new[m]) / len(old[m]), 4)
                      if old[m] else None}
                  for m in common}
    print(json.dumps({
        "old_tag_modules": len(old), "new_tag_modules": len(new),
        "modules_common": len(common),
        "modules_only_old": sorted(set(old) - set(new)),
        "modules_only_new": sorted(set(new) - set(old)),
        "previous_pairs": prev_total, "retained_pairs": retained,
        "contract_stability": round(retained / prev_total, 4),
        "least_stable": sorted(((m, v) for m, v in per_module.items()
                                if v["stability"] is not None),
                               key=lambda x: x[1]["stability"])[:8],
        "per_module": per_module,
    }, indent=1))


if __name__ == "__main__":
    main()
