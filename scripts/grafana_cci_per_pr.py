#!/usr/bin/env python3
"""grafana/grafana per-PR CCI (sensitivity variant): commits of the 12-month window
grouped by the `(#NNNN)` squash suffix before computing module span. Same map,
bot pattern, and denominator rule as scripts/git_cci.py (whose matcher is reused).
Repo https://github.com/grafana/grafana.git @ 5342253d0a4b144ab825c8ce055c7cff22fb105e, clone date 2026-07-17.
Usage (lab root): python3.13 scripts/grafana_cci_per_pr.py"""
import json, re, subprocess, sys
from collections import defaultdict
sys.path.insert(0, "scripts")
from git_cci import match_module
mods = json.load(open("data/raw/grafana/cci_map.json"))["modules"]
BOT = re.compile(r"\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|grafana-pr-automation|renovate-sh-app|grafana-delivery-bot|alerting-team|cursor", re.I)
out = subprocess.run(["git", "-c", "core.commitGraph=false", "log", "--name-only", "--no-renames", "--no-merges",
                      "--since=2025-07-17", "--pretty=format:@%H|%an|%ae|%s"], cwd="workdir/grafana",
                     capture_output=True, text=True, errors="replace").stdout
units, cur, n, linked = defaultdict(set), None, 0, 0
for line in out.splitlines():
    if line.startswith("@"):
        sha, an, ae, subj = line[1:].split("|", 3)
        if BOT.search(an + "|" + ae):
            cur = None; continue
        m = re.search(r"\(#(\d+)\)\s*$", subj)
        cur = "pr" + m.group(1) if m else sha
        n += 1; linked += bool(m)
    elif line.strip() and cur:
        mod = match_module(line.strip(), mods)
        if mod:
            units[cur].add(mod)
multi = sum(1 for v in units.values() if len(v) >= 2)
print(json.dumps({"window": "12 months before 2026-07-17", "commits_seen": n, "pr_linked": linked,
                  "per_pr_units": len(units), "multi_module": multi, "per_pr_cci": round(multi / len(units), 4)}, indent=1))
