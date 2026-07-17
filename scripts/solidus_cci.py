#!/usr/bin/env python3
"""CCI for solidusio/solidus (pilot). Windows: N=50, N=200, 12 months; plus per-PR
variant aggregated over 'Merge pull request #N' merge commits (merge-commit repo).
File->module map: top-level dir in {core,api,backend,admin,promotions,legacy_promotions,sample}.
Exclusions: lockfiles (*.lock, Gemfile.lock), files outside module dirs (docs, CI, top-level).
Spec files INSIDE module dirs are counted (module-owned test co-change is real co-change);
decision logged in module map."""
import json, subprocess, sys
from collections import Counter

ROOT = sys.argv[1] if len(sys.argv) > 1 else "workdir/solidus"
MODULES = {"core", "api", "backend", "admin", "promotions", "legacy_promotions", "sample"}

def to_module(path):
    if path.endswith(".lock"):
        return None
    top = path.split("/", 1)[0]
    return top if top in MODULES else None

def commits_from_log(args):
    out = subprocess.run(["git", "-C", ROOT, "log", "--name-only", "--no-merges",
                          "--pretty=format:@%H"] + args, capture_output=True, text=True).stdout
    commits, cur = [], None
    for line in out.splitlines():
        if line.startswith("@"):
            cur = {"sha": line[1:], "files": []}
            commits.append(cur)
        elif line.strip() and cur is not None:
            cur["files"].append(line.strip())
    return commits

def cci(commits):
    spans = []
    for c in commits:
        mods = {m for m in (to_module(f) for f in c["files"]) if m}
        if mods:                      # commits touching no module files excluded from denominator
            spans.append(len(mods))
    if not spans:
        return None
    multi = sum(1 for s in spans if s >= 2)
    return {"cci": round(multi / len(spans), 4), "commits_counted": len(spans),
            "mean_span": round(sum(spans) / len(spans), 3),
            "span_histogram": dict(sorted(Counter(spans).items()))}

res = {}
res["n50"] = cci(commits_from_log(["-n", "50"]))
res["n200"] = cci(commits_from_log(["-n", "200"]))
res["months12"] = cci(commits_from_log(["--since=12 months ago"]))

# per-PR: last 50 'Merge pull request' merges; PR files = diff first-parent..merge
merges = subprocess.run(["git", "-C", ROOT, "log", "--merges", "--first-parent",
                         "--grep", "Merge pull request", "-n", "50", "--pretty=%H"],
                        capture_output=True, text=True).stdout.split()
spans = []
for m in merges:
    files = subprocess.run(["git", "-C", ROOT, "diff", "--name-only", f"{m}^1", m],
                           capture_output=True, text=True).stdout.split("\n")
    mods = {x for x in (to_module(f.strip()) for f in files if f.strip()) if x}
    if mods:
        spans.append(len(mods))
multi = sum(1 for s in spans if s >= 2)
res["per_pr"] = {"cci": round(multi / len(spans), 4), "prs_counted": len(spans),
                 "mean_span": round(sum(spans) / len(spans), 3),
                 "span_histogram": dict(sorted(Counter(spans).items()))} if spans else None
print(json.dumps(res, indent=1))
