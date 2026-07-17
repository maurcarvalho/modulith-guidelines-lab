#!/usr/bin/env python3
"""
# Repo: https://github.com/meysamhadeli/booking-modular-monolith.git
# SHA: 37104461815d230a1311f734664603ded7a94305  Clone date: 2026-07-17
# Usage (from lab root): python3 data/raw/booking-modular-monolith/<script> workdir/booking-modular-monolith
CCI for booking-modular-monolith. Windows N=50, N=200, 12 months, per-PR.
Domain-module variant (primary): modules = src/Modules/{Booking,Flight,Identity,Passenger}
(tests included as module-owned). All-nodes variant adds BuildingBlocks, Api, Aspire.
Exclusions: lockfiles, obj/bin, assets, deployments, docs."""
import subprocess, json, sys, datetime

ROOT = sys.argv[1]
DOMAIN = {
    "Booking": "src/Modules/Booking/",
    "Flight": "src/Modules/Flight/",
    "Identity": "src/Modules/Identity/",
    "Passenger": "src/Modules/Passenger/",
}
INFRA = {
    "BuildingBlocks": "src/BuildingBlocks/",
    "Api": "src/Api/",
    "Aspire": "src/Aspire/",
}
EXCLUDE_SUBSTR = ["obj/", "bin/", "package-lock.json", "/Migrations/"]

def modules_of(path, mapping):
    for m, p in mapping.items():
        if path.startswith(p):
            if any(x in path for x in EXCLUDE_SUBSTR):
                return None
            return m
    return None

log = subprocess.run(
    ["git", "-C", ROOT, "log", "--name-only", "--no-merges", "--date=iso",
     "--pretty=format:@%H|%ad"],
    capture_output=True, text=True).stdout

commits = []  # (sha, date, set(files))
cur = None
for line in log.splitlines():
    if line.startswith("@"):
        sha, date = line[1:].split("|")
        cur = (sha, date, set())
        commits.append(cur)
    elif line.strip():
        cur[2].add(line.strip())

def cci(commits_subset, mapping):
    multi = 0
    counted = 0
    for sha, date, files in commits_subset:
        mods = set(filter(None, (modules_of(f, mapping) for f in files)))
        if mods:
            counted += 1
            if len(mods) >= 2:
                multi += 1
    return multi, counted

def windowed(mapping, n=None, since=None):
    sel = []
    for c in commits:
        if since and c[1] < since:
            continue
        mods = set(filter(None, (modules_of(f, mapping) for f in c[2])))
        if mods:
            sel.append(c)
        if n and len(sel) >= n:
            break
    return sel

results = {}
for name, mapping in [("domain", DOMAIN), ("all_nodes", {**DOMAIN, **INFRA})]:
    r = {}
    for label, kw in [("n50", {"n": 50}), ("n200", {"n": 200}),
                      ("months12", {"since": "2025-07-17"})]:
        sel = windowed(mapping, **kw)
        multi, counted = cci(sel, mapping)
        r[label] = {"cci": round(multi / counted, 4) if counted else None,
                    "multi": multi, "counted": counted}
    results[name] = r

# per-PR: group commits by merge commit (merge-commit convention).
merges = subprocess.run(
    ["git", "-C", ROOT, "log", "--merges", "--pretty=format:%H %P"],
    capture_output=True, text=True).stdout.splitlines()
pr_units = []
seen = set()
for line in merges:
    parts = line.split()
    mc, p1, p2 = parts[0], parts[1], parts[2] if len(parts) > 2 else None
    if not p2:
        continue
    shas = subprocess.run(["git", "-C", ROOT, "rev-list", "--no-merges", f"{p1}..{p2}"],
                          capture_output=True, text=True).stdout.split()
    files = set()
    for c in commits:
        if c[0] in shas:
            files |= c[2]
            seen.add(c[0])
    if files:
        pr_units.append(files)
# direct commits (not part of any PR) count as their own unit
direct = [c[2] for c in commits if c[0] not in seen]
units = pr_units + direct
linked = sum(1 for c in commits if c[0] in seen)
share_linked = linked / len(commits) if commits else 0
multi = 0
counted = 0
for files in units:
    mods = set(filter(None, (modules_of(f, DOMAIN) for f in files)))
    if mods:
        counted += 1
        if len(mods) >= 2:
            multi += 1
results["per_pr"] = {"cci": round(multi / counted, 4) if counted else None,
                     "units_counted": counted, "pr_units": len(pr_units),
                     "direct_units": len(direct), "commit_linkage_share": round(share_linked, 3)}
results["total_nonmerge_commits"] = len(commits)
print(json.dumps(results, indent=1))
