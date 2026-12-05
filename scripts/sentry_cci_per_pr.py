#!/usr/bin/env python3.13
"""Per-PR aggregated CCI for getsentry/sentry (sensitivity variant, protocol step 7).

Repo: https://github.com/getsentry/sentry
Pinned SHA: cd97a3d139ee7bbd1f8c983824435d574fd0d578 (clone 2026-07-17)

Same denominator rule, exclude handling, and matcher as scripts/git_cci.py
(match_module is imported from it). Commits carrying the same `(#NNNN)` suffix
collapse into one PR unit (module set = union); commits without linkage count
as their own unit. Windows are the same commit windows as git_cci.py (last 50,
last 200, 12 months before the pin date), regrouped into PR units.

Usage: python3.13 scripts/sentry_cci_per_pr.py <repo> <cci_map_json> <pin_date> <bot_regex>
"""
import datetime
import json
import re
import subprocess
import sys

from git_cci import match_module

repo, map_path, pin_date, bot_pat = sys.argv[1:5]
mm = json.load(open(map_path))
modules, excludes = mm["modules"], tuple(mm.get("exclude", []))
bot = re.compile(bot_pat, re.I)
pr_re = re.compile(r"\(#(\d+)\)")

proc = subprocess.Popen(
    ["git", "log", "--name-only", "--no-renames", "--no-merges",
     "--pretty=format:@%H|%cI|%an|%ae|%s"],
    cwd=repo, stdout=subprocess.PIPE, text=True, errors="replace")
commits, cur = [], None
for line in proc.stdout:
    line = line.rstrip("\n")
    if line.startswith("@"):
        sha, date, an, ae, subj = line[1:].split("|", 4)
        cur = (sha, date, subj, set(), an + "|" + ae)
        commits.append(cur)
    elif line.strip():
        mod = match_module(line.strip(), modules, excludes)
        if mod:
            cur[3].add(mod)
if proc.wait() != 0:
    raise SystemExit("git log failed")
qual = [c for c in commits if c[3] and not bot.search(c[4])]
pin = datetime.date.fromisoformat(pin_date)
cutoff = pin.replace(year=pin.year - 1)


def per_pr(window):
    units = {}
    for sha, _d, subj, mods, _a in window:
        m = pr_re.findall(subj)
        key = "pr" + m[-1] if m else "c" + sha      # trailing (#NNNN) is the landing PR
        units.setdefault(key, set()).update(mods)
    linked = sum(1 for c in window if pr_re.search(c[2]))
    multi = sum(1 for v in units.values() if len(v) >= 2)
    return {"commits": len(window), "pr_units": len(units), "multi_module_units": multi,
            "cci_per_pr": round(multi / len(units), 4),
            "pr_linkage_share": round(linked / len(window), 4)}


print(json.dumps({
    "n50": per_pr(qual[:50]), "n200": per_pr(qual[:200]),
    "months12": per_pr([c for c in qual if datetime.date.fromisoformat(c[1][:10]) >= cutoff]),
}, indent=1))
