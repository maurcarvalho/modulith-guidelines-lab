#!/usr/bin/env python3
"""Per-PR aggregated CCI for OrchardCMS/OrchardCore (sensitivity variant).

Repo: https://github.com/OrchardCMS/OrchardCore.git
SHA:  6b7e61a9c552f1e16147d6df13bd2ad360ca5b22 (clone date 2026-07-17)

Groups qualifying non-merge, bot-excluded commits by their `(#NNNN)` PR suffix
(squash convention, linkage share ~0.99 in all windows); a PR unit's span is
the union of modules touched by its commits. Windows: last 50 / 200 PR units,
12 months before the pin date. Same module map, exclusions, and bot pattern as
the git_cci.py run (see data/raw/orchardcore/commands.sh).

Run from the lab root: python3 scripts/orchardcore_cci_per_pr.py
"""
import datetime
import json
import re
import subprocess
import sys

sys.path.insert(0, "scripts")
from git_cci import match_module  # same matcher, same semantics

REPO = "workdir/orchardcore"
MAP = json.load(open("data/module-maps/orchardcore.json"))
MODULES = MAP["modules"]
EXCLUDES = tuple(MAP.get("exclude", []))
BOT = re.compile(r"\[bot\]|dependabot|renovate|github-actions|greenkeeper|"
                 r"snyk-bot|198982749\+Copilot@", re.I)
PR = re.compile(r"\(#(\d+)\)")
PIN = datetime.date(2026, 7, 17)

proc = subprocess.Popen(
    ["git", "log", "--name-only", "--no-renames", "--no-merges",
     "--pretty=format:@%H|%cI|%an|%ae|%s"],
    cwd=REPO, stdout=subprocess.PIPE, text=True, errors="replace")
commits = []
cur = None
for line in proc.stdout:
    line = line.rstrip("\n")
    if line.startswith("@"):
        sha, date, an, ae, subj = line[1:].split("|", 4)
        cur = (sha, date, subj, set(), an + "|" + ae)
        commits.append(cur)
    elif line.strip():
        mod = match_module(line.strip(), MODULES, EXCLUDES)
        if mod:
            cur[3].add(mod)
proc.stdout.close()
proc.wait()

qualifying = [c for c in commits if c[3] and not BOT.search(c[4])]
units = []          # (date, span) per PR unit, newest first
seen = {}
no_pr = 0
for sha, date, subj, mods, _ in qualifying:
    m = PR.search(subj)
    if not m:
        no_pr += 1
        units.append((date, set(mods)))
        continue
    key = m.group(1)
    if key in seen:
        seen[key] |= mods
    else:
        seen[key] = set(mods)
        units.append((date, seen[key]))


def cci_of(window):
    n = len(window)
    multi = sum(1 for _, mods in window if len(mods) >= 2)
    return {"units_counted": n, "multi_module": multi,
            "cci": round(multi / n, 4) if n else None}


cutoff = PIN.replace(year=PIN.year - 1)
res = {
    "pr_units_total": len(units),
    "commits_without_pr_suffix_treated_as_units": no_pr,
    "per_pr_n50": cci_of(units[:50]),
    "per_pr_n200": cci_of(units[:200]),
    "per_pr_months12": cci_of(
        [u for u in units if datetime.date.fromisoformat(u[0][:10]) >= cutoff]),
}
json.dump(res, open("data/raw/orchardcore/cci_per_pr.json", "w"), indent=2)
print(json.dumps(res, indent=2))
