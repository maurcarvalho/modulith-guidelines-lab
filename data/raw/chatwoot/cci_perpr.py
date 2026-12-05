#!/usr/bin/env python3
"""Per-PR aggregated CCI (N=50 PR units) for chatwoot/chatwoot
(SHA a61a8bfbc63bbfee1c981b8e80748a1bae87fde6, cloned 2026-07-17 from
https://github.com/chatwoot/chatwoot.git).

Same parse rules as scripts/git_cci.py (non-merge, bot-excluded, qualifying =
touches >= 1 file mapped by data/raw/chatwoot/cci-map.json with its excludes);
commits are grouped by their `(#NNNN)` suffix (span = union of modules); commits
without a PR suffix stay single units. Run from the lab root:
    python3 data/raw/chatwoot/cci_perpr.py
"""
import json
import re
import subprocess
import sys

sys.path.insert(0, "scripts")
from git_cci import match_module  # noqa: E402

BOTS = re.compile(r"\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|chatwoot-bot", re.I)
mm = json.load(open("data/raw/chatwoot/cci-map.json"))
log = subprocess.run(["git", "log", "--name-only", "--no-renames", "--no-merges",
                      "--pretty=format:@%H|%an|%ae|%s"], cwd="workdir/chatwoot",
                     capture_output=True, text=True, errors="replace", check=True).stdout
units, order, cur = {}, [], None
for line in log.splitlines():
    if line.startswith("@"):
        sha, an, ae, subj = line[1:].split("|", 3)
        if BOTS.search(an + "|" + ae):
            cur = None
            continue
        pr = re.search(r"\(#(\d+)\)\s*$", subj)
        key = pr.group(1) if pr else sha
        if key not in units:
            units[key] = set()
            order.append(key)
        cur = units[key]
    elif line.strip() and cur is not None:
        m = match_module(line.strip(), mm["modules"], tuple(mm["exclude"]))
        if m:
            cur.add(m)
window = [units[k] for k in order if units[k]][:50]
multi = sum(len(s) >= 2 for s in window)
print(json.dumps({"per_pr_units": len(window), "multi_module": multi,
                  "cci_per_pr": round(multi / len(window), 4)}, indent=1))
