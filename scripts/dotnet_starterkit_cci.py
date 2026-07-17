#!/usr/bin/env python3.13
"""CCI for fullstackhero/dotnet-starter-kit.

Repo: https://github.com/fullstackhero/dotnet-starter-kit.git
SHA:  6f381db433dbf317f5a1bdf993df3ffbc99768af (clone date 2026-07-17)

Windows N=50, N=200, 12 months. Denominator rule per protocol: a window counts
the last N non-merge commits touching >= 1 mapped module file (module map:
data/module-maps/dotnet-starter-kit.json). Module-owned test files
(src/Tests/<Module>.Tests/**) count as module files. Lockfiles and generated
dirs excluded. Per-PR CCI computed only if >= 50% of window commits carry a
PR suffix.

Run from the lab root: python3.13 scripts/dotnet_starterkit_cci.py
"""
import json, re, subprocess, fnmatch
from collections import defaultdict
from datetime import datetime, timedelta, timezone

REPO = "workdir/dotnet-starter-kit"
MAP = json.load(open("data/module-maps/dotnet-starter-kit.json"))
MODULES = MAP["modules"]

TEST_MOD = re.compile(r"^src/Tests/([A-Za-z]+)\.Tests/")
EXCLUDE = ["**/bin/**", "**/obj/**", "**/Migrations/**", "**/node_modules/**",
           "**/packages.lock.json", "**/package-lock.json", "**/pnpm-lock.yaml"]

def file_module(path):
    if any(fnmatch.fnmatch(path, g) for g in EXCLUDE):
        return None
    m = re.match(r"^src/Modules/([A-Za-z]+)/", path)
    if m and m.group(1) in MODULES:
        return m.group(1)
    t = TEST_MOD.match(path)
    if t and t.group(1) in MODULES:
        return t.group(1)  # module-owned tests count as module files
    return None

log = subprocess.run(
    ["git", "-C", REPO, "log", "--name-only", "--no-merges", "--no-renames",
     "--pretty=format:@%H|%cI|%s"],
    capture_output=True, text=True).stdout

commits = []  # (sha, date, subject, modules_touched)
cur = None
for line in log.splitlines():
    if line.startswith("@"):
        sha, date, subject = line[1:].split("|", 2)
        cur = {"sha": sha, "date": date, "subject": subject, "mods": set()}
        commits.append(cur)
    elif line.strip() and cur is not None:
        m = file_module(line.strip())
        if m:
            cur["mods"].add(m)

mapped = [c for c in commits if c["mods"]]  # ordered newest-first

def cci(window):
    multi = sum(1 for c in window if len(c["mods"]) >= 2)
    return multi / len(window) if window else None

pr_re = re.compile(r"[(]#\d+[)]\s*$")
def per_pr(window):
    linked = [c for c in window if pr_re.search(c["subject"])]
    if len(linked) < 0.5 * len(window):
        return {"nc": "no-pr-linkage"}, 0
    groups = defaultdict(set)
    for c in linked:
        groups[pr_re.search(c["subject"]).group(0)].update(c["mods"])
    multi = sum(1 for mods in groups.values() if len(mods) >= 2)
    return multi / len(groups), len(groups)

w50 = mapped[:50]
w200 = mapped[:200]
cutoff = datetime.now(timezone.utc) - timedelta(days=365)
w12 = [c for c in mapped if datetime.fromisoformat(c["date"]) >= cutoff]

pp, pp_units = per_pr(w50)
out = {
    "n50": round(cci(w50), 4), "n200": round(cci(w200), 4),
    "months12": round(cci(w12), 4) if w12 else None,
    "per_pr_n50": pp if isinstance(pp, dict) else round(pp, 4),
    "commits_counted": {"n50": len(w50), "n200": len(w200),
                        "months12": len(w12), "per_pr_units": pp_units},
    "pr_linked_share_n50": round(sum(1 for c in w50 if pr_re.search(c["subject"])) / len(w50), 3),
    "total_nonmerge_commits": len(commits),
    "total_mapped_commits": len(mapped),
    "multi_module_examples_n50": [c["subject"] for c in w50 if len(c["mods"]) >= 2][:10],
}
json.dump(out, open("data/raw/dotnet-starter-kit/cci.json", "w"), indent=1)
print(json.dumps(out, indent=1))
