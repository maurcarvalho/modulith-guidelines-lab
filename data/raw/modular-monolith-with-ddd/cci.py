# Repo: https://github.com/kgrzybek/modular-monolith-with-ddd.git
# SHA:  91c8ef24b4cb6ef558c95d8267fa07d68c7059f8
# Clone date: 2026-07-17
# CCI per MEASUREMENT_PLAYBOOK.md section 4: windows N=50, N=200, 12 months.
# Denominator rule: last N non-merge commits touching >= 1 mapped module file;
# commits touching only unmapped paths skipped. Module-owned tests count.
# Run from lab root: python3 data/raw/modular-monolith-with-ddd/cci.py
import fnmatch
import json
import re
import subprocess
import sys
from collections import Counter

ROOT = "workdir/modular-monolith-with-ddd"
MAP = json.load(open("data/module-maps/modular-monolith-with-ddd.json"))
MODULES = {m: globs for m, globs in MAP["modules"].items()}
EXCLUDE = MAP["exclude"] + ["**/*.lock", "**/packages.lock.json"]


def module_of(path):
    for pat in EXCLUDE:
        if fnmatch.fnmatch(path, pat):
            return None
    for m, globs in MODULES.items():
        for g in globs:
            if fnmatch.fnmatch(path, g):
                return m
    return None


def commits(extra_args):
    out = subprocess.run(
        ["git", "-C", ROOT, "log", "--name-only", "--no-merges",
         "--pretty=format:@%H|%ad", "--date=short"] + extra_args,
        capture_output=True, text=True, check=True).stdout
    result = []
    cur = None
    for line in out.splitlines():
        if line.startswith("@"):
            cur = {"sha": line[1:].split("|")[0], "date": line.split("|")[1],
                   "files": []}
            result.append(cur)
        elif line.strip() and cur is not None:
            cur["files"].append(line.strip())
    return result


def window_cci(commit_list, n=None):
    counted, multi, spans = 0, 0, Counter()
    for c in commit_list:
        mods = {module_of(f) for f in c["files"]}
        mods.discard(None)
        if not mods:
            continue
        counted += 1
        spans[len(mods)] += 1
        if len(mods) >= 2:
            multi += 1
        if n and counted >= n:
            break
    return {
        "cci": round(multi / counted, 4) if counted else None,
        "commits_counted": counted,
        "multi_module_commits": multi,
        "span_histogram": dict(sorted(spans.items())),
        "mean_span": round(
            sum(k * v for k, v in spans.items()) / counted, 3) if counted else None,
    }


all_commits = commits([])  # full history, newest first
w50 = window_cci(all_commits, 50)
w200 = window_cci(all_commits, 200)
recent12 = commits(["--since=2023-04-20", "--until=2024-04-21"])
m12 = window_cci(recent12)

# per-PR aggregation: group by (#NNNN) suffix in subject
out = subprocess.run(
    ["git", "-C", ROOT, "log", "--no-merges", "--pretty=format:%H|%s"],
    capture_output=True, text=True, check=True).stdout
pr_of = {}
for line in out.splitlines():
    sha, subj = line.split("|", 1)
    m = re.search(r"\(#(\d+)\)\s*$", subj)
    pr_of[sha] = m.group(1) if m else None

# linkage share among the N=50 window's counted commits
counted_shas = []
for c in all_commits:
    mods = {module_of(f) for f in c["files"]}
    mods.discard(None)
    if mods:
        counted_shas.append(c["sha"])
    if len(counted_shas) >= 50:
        break
linked = sum(1 for s in counted_shas if pr_of.get(s))
linkage_share = linked / len(counted_shas)

per_pr = None
if linkage_share >= 0.5:
    groups = {}
    for c in all_commits:
        mods = {module_of(f) for f in c["files"]}
        mods.discard(None)
        if not mods:
            continue
        key = pr_of.get(c["sha"]) or c["sha"]
        groups.setdefault(key, set()).update(mods)
        if len(groups) >= 50:
            break
    multi = sum(1 for mods in groups.values() if len(mods) >= 2)
    per_pr = {"cci": round(multi / len(groups), 4), "units": len(groups),
              "linkage_share": round(linkage_share, 3)}

result = {"n50": w50, "n200": w200, "months12": m12, "per_pr": per_pr,
          "pr_linkage_share_n50": round(linkage_share, 3),
          "total_nonmerge_commits": len(all_commits)}
json.dump(result, open(sys.argv[1], "w"), indent=1)
print(json.dumps(result, indent=1))
