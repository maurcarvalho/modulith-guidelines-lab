#!/usr/bin/env python3
"""calcom/cal.com: per-PR aggregated CCI (sensitivity variant, protocol step 7).

Repo: https://github.com/calcom/cal.com.git
Pinned SHA: f00434927386c9ecdcbd7e6c5f82d22044a245bc
Clone date: 2026-07-17

Same commit stream, denominator rule, map, excludes, and bot pattern as the
scripts/git_cci.py run recorded in data/raw/calcom/commands.sh. Inside each
window, commits carrying the same `(#NNNN)` suffix collapse into one unit
(module set = union); commits without linkage are their own unit.

Usage (from the lab root):
  PYTHONPATH=scripts python3 scripts/calcom_cci_per_pr.py > data/raw/calcom/cci_per_pr.json
"""
import json
import re
import subprocess

from git_cci import HEADER_RE, match_module

BOT = re.compile(r"\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot"
                 r"|calcom-bot|Calcom Bot", re.I)
PR = re.compile(r"\(#(\d+)\)")
mm = json.load(open("data/raw/calcom/cci_map.json"))
out = subprocess.run(
    ["git", "log", "--name-only", "--no-renames", "--no-merges",
     "--pretty=format:@%H|%cI|%an|%ae|%s"],
    cwd="workdir/calcom", capture_output=True, text=True, check=True).stdout
commits = []
for line in out.splitlines():
    if HEADER_RE.match(line):
        _sha, date, an, ae, subj = line[1:].split("|", 4)
        commits.append((date[:10], subj, set(), an + "|" + ae))
    elif line.strip():
        m = match_module(line.strip(), mm["modules"], tuple(mm["exclude"]))
        if m:
            commits[-1][2].add(m)
qual = [c for c in commits if c[2] and not BOT.search(c[3])]
cutoff = "2025-07-09"  # 12 months before the pin date 2026-07-09
res = {}
for label, window in (("n50", qual[:50]), ("n200", qual[:200]),
                      ("months12", [c for c in qual if c[0] >= cutoff])):
    units, singles = {}, []
    for _d, subj, mods, _a in window:
        m = PR.search(subj)
        if m:
            units.setdefault(m.group(1), set()).update(mods)
        else:
            singles.append(mods)
    allu = list(units.values()) + singles
    multi = sum(1 for u in allu if len(u) >= 2)
    res[label] = {"commits": len(window), "pr_units": len(allu), "multi": multi,
                  "per_pr_cci": round(multi / len(allu), 4)}
print(json.dumps(res, indent=1))
