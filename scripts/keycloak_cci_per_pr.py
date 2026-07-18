#!/usr/bin/env python3
"""Per-PR aggregated CCI for keycloak/keycloak (sensitivity variant).

Groups qualifying non-merge, bot-excluded commits by the PR number in the
squash/rebase subject suffix `(#NNNN)`; commits without linkage are their own
unit. Unit span = union of modules touched. Reported for the windows whose
raw pr_linkage_share >= 0.5 (protocol step 7); others n/c no-pr-linkage.

Usage: python3 scripts/keycloak_cci_per_pr.py --repo workdir/keycloak \
    --map data/module-maps/keycloak.json
"""
import argparse
import fnmatch
import json
import re
import subprocess
from collections import OrderedDict


def match_module(relpath, modules, _cache={}):
    if relpath in _cache:
        return _cache[relpath]
    for name, globs in modules.items():
        for g in globs:
            if fnmatch.fnmatch(relpath, g):
                _cache[relpath] = name
                return name
    _cache[relpath] = None
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--map", required=True)
    ap.add_argument("--exclude-authors",
                    default=r"\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|weblate")
    args = ap.parse_args()

    modules = json.loads(open(args.map).read())["modules"]
    proc = subprocess.Popen(
        ["git", "log", "--name-only", "--no-renames", "--no-merges",
         "--pretty=format:@%H|%cI|%an|%ae|%s"],
        cwd=args.repo, stdout=subprocess.PIPE, text=True)
    commits = []
    cur = None
    for line in proc.stdout:
        line = line.rstrip("\n")
        if line.startswith("@"):
            sha, date, an, ae, subj = line[1:].split("|", 4)
            cur = (sha, subj, set(), an + "|" + ae)
            commits.append(cur)
        elif line.strip():
            mod = match_module(line.strip(), modules)
            if mod:
                cur[2].add(mod)
    proc.stdout.close()
    proc.wait()

    bot_re = re.compile(args.exclude_authors, re.I)
    pr_re = re.compile(r"\(#(\d+)\)")
    qualifying = [c for c in commits if c[2] and not bot_re.search(c[3])]

    def per_pr(window_commits, n_units):
        units = OrderedDict()
        for sha, subj, mods, _ in window_commits:
            m = pr_re.search(subj)
            key = "pr" + m.group(1) if m else "c" + sha
            units.setdefault(key, set()).update(mods)
            if len(units) > n_units:
                break
        keys = list(units)[:n_units]
        multi = sum(1 for k in keys if len(units[k]) >= 2)
        return {"units": len(keys), "multi_module": multi,
                "cci": round(multi / len(keys), 4)}

    out = {"n50_window_per_pr": per_pr(qualifying, 50),
           "n200_window_per_pr": per_pr(qualifying, 200)}
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
