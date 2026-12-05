#!/usr/bin/env python3
"""Per-PR aggregated CCI for odoo/odoo (sensitivity variant).

Repo: https://github.com/odoo/odoo.git
Pinned SHA: 76573511fd58dac5bc0bcb0944c8ae809e82ea3c (clone date 2026-07-17)

Odoo lands PRs rebased through its mergebot, which writes the PR linkage into
the commit BODY (`closes odoo/odoo#N` on the PR head commit, `Part-of:
odoo/odoo#N` on the others), not into a `(#N)` subject suffix; this is why
scripts/git_cci.py reports a subject-suffix linkage share of 0. This script
applies the same denominator and bot rules as git_cci.py (reusing its
matcher), groups each window's commits by that PR number (unlinked commits
are their own unit), and reports commits-with-linkage share per window.

Usage (lab root):
  python3.13 scripts/odoo_cci_per_pr.py > data/raw/odoo/cci_per_pr.json
"""
import datetime
import json
import re
import subprocess
import sys

sys.path.insert(0, "scripts")
from git_cci import match_module  # noqa: E402

BOTS = re.compile(r"\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot"
                  r"|c3p@odoo\.com|robodoo@odoo\.com|26houseRobot", re.I)
PR = re.compile(r"^(?:closes|Part-of:) odoo/odoo#(\d+)\s*$", re.M | re.I)
SINCE = "2025-01-01"  # over-fetch: covers the 12-month window before the pin

mm = json.load(open("data/raw/odoo/cci_map.json"))
modules, excludes = mm["modules"], tuple(mm["exclude"])
raw = subprocess.run(
    ["git", "log", "--name-only", "--no-renames", "--no-merges", f"--since={SINCE}",
     "--pretty=format:%x01%H|%cI|%an|%ae%n%b%x02"],
    cwd="workdir/odoo", capture_output=True, text=True, errors="replace",
    check=True).stdout
commits = []
for chunk in raw.split("\x01")[1:]:
    head, rest = chunk.split("\n", 1) if "\n" in chunk else (chunk, "")
    body, _, names = rest.partition("\x02")
    sha, date, an, ae = head.split("|", 3)
    if BOTS.search(an + "|" + ae):
        continue
    mods = {m for p in names.splitlines() if p.strip()
            and (m := match_module(p.strip(), modules, excludes))}
    if mods:
        prs = PR.findall(body)
        commits.append((sha, date[:10], prs[-1] if prs else None, mods))


def per_pr(window):
    units = {}
    for sha, _, pr, mods in window:
        units.setdefault(pr or sha, set()).update(mods)
    n = len(units)
    multi = sum(len(m) >= 2 for m in units.values())
    return {"commits": len(window),
            "pr_linkage_share": round(sum(1 for c in window if c[2]) / len(window), 4),
            "per_pr_units": n, "multi_module_units": multi,
            "cci_per_pr": round(multi / n, 4)}


cutoff = "2025-07-17"
print(json.dumps({
    "repo": "odoo/odoo", "url": "https://github.com/odoo/odoo.git",
    "sha": "76573511fd58dac5bc0bcb0944c8ae809e82ea3c", "clone_date": "2026-07-17",
    "linkage": "commit-body trailers `closes odoo/odoo#N` / `Part-of: odoo/odoo#N`",
    "map": "data/raw/odoo/cci_map.json (--apply-excludes semantics)",
    "n50": per_pr(commits[:50]), "n200": per_pr(commits[:200]),
    "months12": per_pr([c for c in commits if c[1] >= cutoff]),
}, indent=2))
