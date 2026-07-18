#!/usr/bin/env python3.13
"""Coverage-conditioned CCI variant (b) for zulip/zulip.

Repo: https://github.com/zulip/zulip.git
Pinned SHA: 7b3d58146f52c752c5d8cde3bd4e9ed0cd6daed0  (clone date 2026-07-17)

Denominator: last N non-merge, bot-excluded commits touching >= 1 NAMED-app file
(analytics/confirmation/corporate/zilencer/pgroonga incl. their templates);
span: distinct modules over the FULL canonical partition (named + zerver-core
residual). Answers: when the declared app boundary is exercised at all, how
often does the change also cross another partition module (usually the core)?
Same git-log semantics and Amendment 2 bot pattern as scripts/git_cci.py.

Run from lab root: python3.13 data/raw/zulip/cci_named_conditioned.py
"""
import datetime
import fnmatch
import json
import re
import subprocess
from collections import defaultdict

REPO = "workdir/zulip"
FULL = json.load(open("data/raw/zulip/cci-map.json"))["modules"]
NAMED = set(json.load(open("data/raw/zulip/cci-named-map.json"))["modules"])
PIN = datetime.date(2026, 7, 17)
BOT = re.compile(r"\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot", re.I)

_cache = {}
def match_module(p):
    if p in _cache:
        return _cache[p]
    for name, globs in FULL.items():
        if any(fnmatch.fnmatch(p, g) for g in globs):
            _cache[p] = name
            return name
    _cache[p] = None
    return None

proc = subprocess.Popen(
    ["git", "log", "--name-only", "--no-renames", "--no-merges",
     "--pretty=format:@%H|%cI|%an|%ae|%s"],
    cwd=REPO, stdout=subprocess.PIPE, text=True)
commits = []
cur = None
for line in proc.stdout:
    line = line.rstrip("\n")
    if line.startswith("@"):
        sha, date, an, ae, subj = line[1:].split("|", 4)
        cur = (sha, date, set(), an + "|" + ae)
        commits.append(cur)
    elif line.strip():
        m = match_module(line.strip())
        if m:
            cur[2].add(m)
proc.stdout.close()
assert proc.wait() == 0

commits = [c for c in commits if not BOT.search(c[3])]
qual = [c for c in commits if c[2] & NAMED]
cutoff = PIN.replace(year=PIN.year - 1)

def cci(window):
    n = len(window)
    multi = sum(1 for c in window if len(c[2]) >= 2)
    return {"commits_counted": n, "multi_module": multi,
            "cci": round(multi / n, 4) if n else None}

out = {
    "variant": "named-conditioned denominator, full-partition span",
    "qualifying_commits": len(qual),
    "n50": cci(qual[:50]),
    "n200": cci(qual[:200]),
    "months12": cci([c for c in qual
                     if datetime.date.fromisoformat(c[1][:10]) >= cutoff]),
    "all_history": cci(qual),
}
print(json.dumps(out, indent=2))
