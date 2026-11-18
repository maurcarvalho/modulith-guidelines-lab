#!/usr/bin/env python3
"""Per-PR aggregated CCI + span histograms for dolibarr/dolibarr
(SHA 07db77f07132a55c943bcee6a162ce7b1b9a1d0f, cloned 2026-07-17 from
https://github.com/dolibarr/dolibarr.git).

Same parse rules as scripts/git_cci.py (non-merge, bot-excluded, qualifying =
touches >= 1 file mapped by data/raw/dolibarr/cci-map.json); adds the protocol's
per-PR aggregation (group commits by (#NNNN) PR suffix, span = union of modules)
and span histograms. Run from the lab root:
    python3 data/raw/dolibarr/cci_perpr.py
"""
import collections
import datetime
import fnmatch
import json
import re
import subprocess

mm = json.load(open("data/raw/dolibarr/cci-map.json"))
modules = mm["modules"]
out = subprocess.run(
    ["git", "log", "--name-only", "--no-renames", "--no-merges",
     "--pretty=format:@%H|%cI|%an|%ae|%s"],
    cwd="workdir/dolibarr", capture_output=True, text=True, errors="replace", check=True).stdout  # non-UTF8 bytes in old author names


def match(p):
    if any(fnmatch.fnmatch(p, g) for g in mm["exclude"]):  # same as git_cci.py --apply-excludes
        return None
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
cutoff = datetime.date(2026, 7, 17).replace(year=2025)  # 12 months before pin


def stats(win, label):
    n = len(win)
    multi = sum(1 for c in win if len(c[3]) >= 2)
    spans = [len(c[3]) for c in win]
    hist = collections.Counter(spans)
    linked = [c for c in win if pr.search(c[2])]
    res = {
        "window": label, "commits_counted": n, "cci": round(multi / n, 4),
        "mean_span": round(sum(spans) / n, 4),
        "span_histogram": {str(k): v for k, v in sorted(hist.items())},
        "pr_linkage_share": round(len(linked) / n, 4),
    }
    if len(linked) / n >= 0.5:
        groups = collections.defaultdict(set)
        for c in win:
            m = pr.search(c[2])
            key = ("pr", m.group(1)) if m else ("sha", c[0])
            groups[key] |= c[3]
        gm = sum(1 for s in groups.values() if len(s) >= 2)
        res["per_pr_units"] = len(groups)
        res["per_pr_cci"] = round(gm / len(groups), 4)
    else:
        res["per_pr_cci"] = {"nc": "no-pr-linkage"}
    return res


windows = {
    "n50": qual[:50],
    "n200": qual[:200],
    "months12": [c for c in qual
                 if datetime.date.fromisoformat(c[1][:10]) >= cutoff],
}
print(json.dumps({k: stats(v, k) for k, v in windows.items()}, indent=1))
