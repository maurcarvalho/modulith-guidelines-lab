#!/usr/bin/env python3
"""Per-PR aggregated CCI for TryGhost/Ghost (sensitivity variant, protocol §7).

Self-contained subject reference:
  Repo: TryGhost/Ghost  https://github.com/TryGhost/Ghost.git
  Pinned SHA: 6e15b9d5bcceffcfef78e488f30692ce370ba928  (clone date 2026-07-17)

Same denominator rule and bot exclusion as scripts/git_cci.py (standard
Amendment 2 pattern). Squash convention: commits carrying the same `(#NNNN)`
suffix collapse into one PR unit (module set = union); commits without linkage
count as their own unit. Reported for the n50 and n200 windows (both windows
have >= 50% PR linkage: 0.78).

Usage:
  python3 scripts/ghost_cci_per_pr.py --repo workdir/ghost \
      --map data/module-maps/ghost.json
"""
import argparse
import fnmatch
import json
import re
import subprocess

BOT = re.compile(r"\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot", re.I)
PR = re.compile(r"\(#(\d+)\)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--map", required=True)
    args = ap.parse_args()
    modules = json.load(open(args.map))["modules"]

    def module_of(p):
        for name, globs in modules.items():
            for g in globs:
                if fnmatch.fnmatch(p, g):
                    return name
        return None

    out = subprocess.run(
        ["git", "log", "--name-only", "--no-renames", "--no-merges",
         "--pretty=format:@%H|%an|%ae|%s"],
        cwd=args.repo, capture_output=True, text=True, check=True).stdout
    commits, cur = [], None
    for line in out.splitlines():
        if line.startswith("@"):
            sha, an, ae, subj = line[1:].split("|", 3)
            cur = [sha, subj, set(), an + ae]
            commits.append(cur)
        elif line.strip():
            m = module_of(line.strip())
            if m:
                cur[2].add(m)
    qual = [c for c in commits if c[2] and not BOT.search(c[3])]

    res = {}
    for label, n in (("n50", 50), ("n200", 200)):
        window = qual[:n]
        units = {}
        singles = []
        for sha, subj, mods, _ in window:
            m = PR.search(subj)
            if m:
                units.setdefault(m.group(1), set()).update(mods)
            else:
                singles.append(mods)
        all_units = list(units.values()) + singles
        multi = sum(1 for u in all_units if len(u) >= 2)
        res[label] = {"pr_units": len(all_units), "multi": multi,
                      "per_pr_cci": round(multi / len(all_units), 4)}
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
