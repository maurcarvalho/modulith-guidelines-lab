#!/usr/bin/env python3.13
"""pimcore/pimcore: per-PR aggregated CCI (sensitivity variant, protocol step 7).

Repo: https://github.com/pimcore/pimcore.git
Pinned SHA: 8c45ef1975025a63565cd4766ce259d0301581dd (clone date 2026-07-17)
Run from the lab root: python3.13 scripts/pimcore_cci_per_pr.py

Same denominator rule, exclude globs (--apply-excludes semantics), and bot list as
the scripts/git_cci.py run recorded in data/raw/pimcore/cci.json. Commits carrying
the same `(#NNNN)` suffix collapse into one PR unit (module set = union); commits
without linkage count as their own unit. Windows: n50, n200, 12 months.
"""
import datetime
import json
import re
import subprocess
import sys

sys.path.insert(0, "scripts")
from git_cci import match_module  # noqa: E402

MM = json.load(open("data/module-maps/pimcore.json"))
BOT = re.compile(r"\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|"
                 r"Pimcore Deployments Bot", re.I)
PR = re.compile(r"\(#(\d+)\)")
CUTOFF = datetime.date(2025, 7, 17)          # 12 months before the pin date 2026-07-17

out = subprocess.run(["git", "log", "--name-only", "--no-renames", "--no-merges",
                      "--pretty=format:@%H|%cI|%an|%ae|%s"], cwd="workdir/pimcore",
                     capture_output=True, text=True, errors="replace", check=True).stdout
commits = []
for line in out.splitlines():
    if line.startswith("@"):
        sha, date, an, ae, subj = line[1:].split("|", 4)
        commits.append([date, subj, set(), an + "|" + ae])
    elif line.strip():
        mod = match_module(line.strip(), MM["modules"], tuple(MM["exclude"]))
        if mod:
            commits[-1][2].add(mod)
qual = [c for c in commits if c[2] and not BOT.search(c[3])]


def per_pr(window):
    units, singles = {}, []
    for _, subj, mods, _ in window:
        m = PR.search(subj)
        if m:
            units.setdefault(m.group(1), set()).update(mods)
        else:
            singles.append(mods)
    allu = list(units.values()) + singles
    multi = sum(1 for u in allu if len(u) >= 2)
    return {"commits": len(window), "pr_units": len(allu), "linked_prs": len(units),
            "multi_module_units": multi, "cci_per_pr": round(multi / len(allu), 4)}


print(json.dumps({
    "repo": "pimcore/pimcore", "url": MM["url"], "sha": MM["sha"], "clone_date": MM["clone_date"],
    "n50": per_pr(qual[:50]), "n200": per_pr(qual[:200]),
    "months12": per_pr([c for c in qual if datetime.date.fromisoformat(c[0][:10]) >= CUTOFF]),
}, indent=1))
