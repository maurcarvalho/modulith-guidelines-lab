#!/usr/bin/env python3
"""strapi/strapi -- per-PR aggregated CCI + span stats (sensitivity variant).

URL: https://github.com/strapi/strapi.git
SHA: 878314aff3a80bfd0671ab10875193bf4def82ca
Clone date: 2026-07-17

Same denominator rules as scripts/git_cci.py (Amendment 2 bot exclusion, mapped-
file qualification, module-owned tests count). Units = PR groups: qualifying
commits sharing a `(#NNNN)` subject reference are one unit (union of modules);
commits without PR linkage are their own unit. Run from the lab root:
  python3 data/raw/strapi/cci_perpr.py
"""
import datetime
import fnmatch
import json
import re
import subprocess
from collections import Counter

REPO = "workdir/strapi"
MAP = "data/module-maps/strapi.json"
PIN = datetime.date(2026, 7, 17)
BOTS = re.compile(r"\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot", re.I)
PR = re.compile(r"\(#(\d+)\)")

mm = json.load(open(MAP))
modules = mm["modules"]
prefixes = {g[:-2]: n for n, gl in modules.items() for g in gl}

def mod_of(path):
    for pref, n in prefixes.items():
        if path.startswith(pref):
            return n
    return None

out = subprocess.run(
    ["git", "log", "--name-only", "--no-renames", "--no-merges",
     "--pretty=format:@%H|%cI|%an|%ae|%s"],
    cwd=REPO, capture_output=True, text=True, check=True).stdout

commits, cur = [], None
for line in out.splitlines():
    if line.startswith("@"):
        sha, date, an, ae, subj = line[1:].split("|", 4)
        cur = {"sha": sha, "date": date[:10], "subj": subj,
               "bot": bool(BOTS.search(an + "|" + ae)), "mods": set()}
        commits.append(cur)
    elif line.strip():
        m = mod_of(line.strip())
        if m:
            cur["mods"].add(m)

qual = [c for c in commits if not c["bot"] and c["mods"]]

def units_of(window):
    units, by_pr = [], {}
    for c in window:
        m = PR.search(c["subj"])
        if m:
            key = m.group(1)
            if key in by_pr:
                by_pr[key] |= c["mods"]
                continue
            by_pr[key] = set(c["mods"])
            units.append(("pr:" + key, by_pr[key]))
        else:
            units.append((c["sha"], set(c["mods"])))
    return units

def stats(window, label):
    units = units_of(window)
    spans = []
    for key, mods in units:
        spans.append(len(mods))
    n = len(units)
    multi = sum(1 for s in spans if s >= 2)
    commit_spans = [len(c["mods"]) for c in window]
    return {
        "window": label, "commit_units": len(window), "pr_units": n,
        "per_pr_cci": round(multi / n, 4),
        "mean_span_per_commit": round(sum(commit_spans) / len(commit_spans), 4),
        "mean_span_per_pr": round(sum(spans) / n, 4),
        "span_histogram_per_commit": dict(sorted(Counter(commit_spans).items())),
    }

cutoff = PIN.replace(year=PIN.year - 1).isoformat()
# Sensitivity variant: lerna release version-bump commits (subject `release: X.Y.Z`
# or `chore: release ...`) touch every package's package.json mechanically; the
# canonical windows keep them (protocol rule: human non-bot commits touching
# mapped files count), this variant drops them.
REL = re.compile(r"^(release: \d|chore(\(release\))?: (release|v\d))")
qual_norel = [c for c in qual if not REL.match(c["subj"])]
res = {
    "n50": stats(qual[:50], "n50"),
    "n200": stats(qual[:200], "n200"),
    "months12": stats([c for c in qual if c["date"] >= cutoff], "months12"),
    "release_bump_commits_months12": sum(
        1 for c in qual if c["date"] >= cutoff and REL.match(c["subj"])),
    "variant_release_bumps_excluded": {
        "n50": stats(qual_norel[:50], "n50"),
        "n200": stats(qual_norel[:200], "n200"),
        "months12": stats([c for c in qual_norel if c["date"] >= cutoff], "months12"),
    },
}
json.dump(res, open("data/raw/strapi/cci-perpr.json", "w"), indent=1)
print(json.dumps(res, indent=1))
