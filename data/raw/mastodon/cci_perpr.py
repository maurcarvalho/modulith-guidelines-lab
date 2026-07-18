#!/usr/bin/env python3
"""Per-PR aggregated CCI + span histograms for mastodon/mastodon
(SHA 9edbe4706a94daa2ad63ee3ec6f1241cc4dd0456, cloned 2026-07-17 from
https://github.com/mastodon/mastodon.git).

Same parse rules as scripts/git_cci.py (non-merge, bot-excluded, qualifying =
touches >= 1 file mapped by data/raw/mastodon/cci-map.json); adds the protocol's
per-PR aggregation (group commits by (#NNNN) PR suffix, span = union of modules)
and span histograms. Run from the lab root:
    python3.13 data/raw/mastodon/cci_perpr.py
"""
import collections
import datetime
import fnmatch
import json
import re
import subprocess

mm = json.load(open("data/raw/mastodon/cci-map.json"))
modules = mm["modules"]
out = subprocess.run(
    ["git", "log", "--name-only", "--no-renames", "--no-merges",
     "--pretty=format:@%H|%cI|%an|%ae|%s"],
    cwd="workdir/mastodon", capture_output=True, text=True, check=True).stdout


def match(p):
    for name, globs in modules.items():
        for g in globs:
            if fnmatch.fnmatch(p, g):
                return name
    return None


memo = {}
commits = []
cur = None
for line in out.splitlines():
    if line.startswith("@"):
        sha, date, an, ae, subj = line[1:].split("|", 4)
        cur = (sha, date, subj, set(), an + "|" + ae)
        commits.append(cur)
    elif line.strip():
        p = line.strip()
        if p not in memo:
            memo[p] = match(p)
        if memo[p]:
            cur[3].add(memo[p])

bot = re.compile(r"\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot", re.I)
commits = [c for c in commits if not bot.search(c[4])]
qual = [c for c in commits if c[3]]
pr = re.compile(r"\(#(\d+)\)")
cutoff = datetime.date(2025, 7, 17)  # 12 months before pin date 2026-07-17


def stats(win, label):
    n = len(win)
    multi = sum(1 for c in win if len(c[3]) >= 2)
    spans = [len(c[3]) for c in win]
    hist = collections.Counter(spans)
    groups = collections.OrderedDict()
    nolink = 0
    for c in win:
        m = pr.search(c[2])
        key = m.group(1) if m else "_c" + c[0]
        if not m:
            nolink += 1
        groups.setdefault(key, set()).update(c[3])
    gp = list(groups.values())
    gn, gm = len(gp), sum(1 for s in gp if len(s) >= 2)
    return {label: {
        "commits": n, "cci": round(multi / n, 4),
        "mean_span": round(sum(spans) / n, 4),
        "span_histogram": {str(k): v for k, v in sorted(hist.items())},
        "pr_linkage_share": round(1 - nolink / n, 4) if n else 0,
        "per_pr_units": gn, "per_pr_multi": gm, "per_pr_cci": round(gm / gn, 4)}}


r = {}
r.update(stats(qual[:50], "n50"))
r.update(stats(qual[:200], "n200"))
r.update(stats([c for c in qual
                if datetime.date.fromisoformat(c[1][:10]) >= cutoff], "months12"))
json.dump(r, open("data/raw/mastodon/cci-perpr.json", "w"), indent=1)
print(json.dumps(r, indent=1))
