#!/usr/bin/env python3
# outline/outline per-PR aggregated CCI (sensitivity variant, protocol step 7).
# Repo: https://github.com/outline/outline.git @ 452961ee6b48e42a79c88307683276e74169dbfe (cloned 2026-07-17)
# Groups qualifying commits by (#NNNN) PR suffix, unions module spans. Run from the lab root.
import json, re, subprocess, datetime, fnmatch
mm = json.load(open('data/module-maps/outline.json'))
modules = mm["modules"]
def match_module(p):
    for name, globs in modules.items():
        for g in globs:
            if fnmatch.fnmatch(p, g):
                return name
    return None
out = subprocess.run(["git", "log", "--name-only", "--no-renames", "--no-merges",
    "--pretty=format:@%H|%cI|%an|%ae|%s"], cwd="workdir/outline",
    capture_output=True, text=True, check=True).stdout
bot = re.compile(r'\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot'
                 r'|outline-translations|copilot|noreply@anthropic\.com', re.I)
pr_re = re.compile(r'\(#(\d+)\)')
commits = []; cur = None
for line in out.splitlines():
    if line.startswith("@"):
        sha, date, an, ae, subj = line[1:].split("|", 4)
        cur = (sha, date, subj, set(), an + "|" + ae); commits.append(cur)
    elif line.strip():
        m = match_module(line.strip())
        if m:
            cur[3].add(m)
commits = [c for c in commits if not bot.search(c[4])]
qual = [c for c in commits if c[3]]
def perpr(window):
    units = []; seen = {}
    for c in window:
        m = pr_re.search(c[2])
        key = m.group(1) if m else c[0]
        if key in seen:
            seen[key][0] |= c[3]
        else:
            seen[key] = [set(c[3])]; units.append(key)
    spans = [len(seen[k][0]) for k in units]
    n = len(spans); multi = sum(1 for s in spans if s >= 2)
    return {"pr_units": n, "multi": multi, "cci": round(multi / n, 4) if n else None}
cutoff = datetime.date(2025, 7, 17)
res = {"n50": perpr(qual[:50]), "n200": perpr(qual[:200]),
       "months12": perpr([c for c in qual if datetime.date.fromisoformat(c[1][:10]) >= cutoff])}
print(json.dumps(res, indent=2))
