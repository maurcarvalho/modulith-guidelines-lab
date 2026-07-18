#!/usr/bin/env python3
"""Per-PR aggregated CCI sensitivity variant for elastic/elasticsearch.

Groups qualifying non-merge, non-bot commits by their squash PR linkage
`(#NNNN)` before computing module span (union of modules across a PR's
commits). Windows mirror git_cci.py: last 50 PRs, last 200 PRs, 12 months.

Usage:
  python3 scripts/elasticsearch_cci_per_pr.py --repo workdir/elasticsearch \
      --map data/module-maps/elasticsearch.json --pin-date 2026-07-17 \
      --exclude-authors '<regex>'
"""
import argparse
import datetime
import json
import re
import subprocess
import sys
sys.path.insert(0, "scripts")
from git_cci import match_module  # same matcher, same map semantics

PR_RE = re.compile(r"\(#(\d+)\)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--map", required=True)
    ap.add_argument("--pin-date", required=True)
    ap.add_argument("--exclude-authors", required=True)
    args = ap.parse_args()
    mm = json.load(open(args.map))
    modules = mm["modules"]
    bot_re = re.compile(args.exclude_authors, re.I)
    pin = datetime.date.fromisoformat(args.pin_date)
    cutoff = pin.replace(year=pin.year - 1)

    proc = subprocess.Popen(
        ["git", "log", "--name-only", "--no-renames", "--no-merges",
         "--pretty=format:@%H|%cI|%an|%ae|%s"],
        cwd=args.repo, stdout=subprocess.PIPE, text=True)
    prs = []          # ordered (pr_id, date, set(modules)); newest first
    seen = {}
    unlinked = 0
    cur = None
    for line in proc.stdout:
        line = line.rstrip("\n")
        if line.startswith("@"):
            sha, date, an, ae, subj = line[1:].split("|", 4)
            if bot_re.search(an + "|" + ae):
                cur = None
                continue
            m = PR_RE.search(subj)
            if not m:
                unlinked += 1
                cur = None
                continue
            pr = m.group(1)
            if pr in seen:
                cur = seen[pr]
            else:
                cur = (pr, date, set())
                seen[pr] = cur
                prs.append(cur)
        elif line.strip() and cur is not None:
            mod = match_module(line.strip(), modules)
            if mod:
                cur[2].add(mod)
    proc.stdout.close()
    proc.wait()

    qual = [p for p in prs if p[2]]

    def cci_of(window):
        n = len(window)
        multi = sum(1 for p in window if len(p[2]) >= 2)
        return {"units": n, "multi_module": multi,
                "cci": round(multi / n, 4) if n else None}

    out = {
        "unlinked_commits_skipped": unlinked,
        "qualifying_prs": len(qual),
        "pr50": cci_of(qual[:50]),
        "pr200": cci_of(qual[:200]),
        "months12": cci_of([p for p in qual
                            if datetime.date.fromisoformat(p[1][:10]) >= cutoff]),
    }
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
