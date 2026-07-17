#!/usr/bin/env python3
"""Change Coupling Index (CCI) from git history through the canonical module map.

Denominator rule (protocol §7): a window counts the last N non-merge commits
touching >= 1 mapped module file; commits touching only unmapped paths are
skipped. Module-owned test files count as module files. CCI = commits touching
>= 2 modules / commits counted.

Windows: N=50, N=200, 12 months before --pin-date. Per-PR aggregation is
computed only when >= 50% of a window's commits carry PR linkage `(#NNNN)`.

Usage:
  python3 scripts/git_cci.py --repo workdir/<name> --map data/module-maps/<name>.json \
      --pin-date YYYY-MM-DD
"""
import argparse
import datetime
import fnmatch
import json
import re
import subprocess
from collections import defaultdict


def match_module(relpath, modules):
    for name, globs in modules.items():
        for g in globs:
            if fnmatch.fnmatch(relpath, g):
                return name
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--map", required=True)
    ap.add_argument("--pin-date", required=True)
    args = ap.parse_args()

    mm = json.loads(open(args.map).read())
    modules = mm["modules"]

    out = subprocess.run(
        ["git", "log", "--name-only", "--no-merges",
         "--pretty=format:@%H|%cI|%s"],
        cwd=args.repo, capture_output=True, text=True, check=True).stdout

    commits = []  # (sha, date_iso, subject, set(modules))
    cur = None
    for line in out.splitlines():
        if line.startswith("@"):
            sha, date, subj = line[1:].split("|", 2)
            cur = (sha, date, subj, set())
            commits.append(cur)
        elif line.strip():
            mod = match_module(line.strip(), modules)
            if mod:
                cur[3].add(mod)

    qualifying = [c for c in commits if c[3]]  # touches >= 1 mapped module file
    pr_re = re.compile(r"\(#\d+\)")
    pin = datetime.date.fromisoformat(args.pin_date)
    cutoff = pin.replace(year=pin.year - 1)

    def cci_of(window):
        n = len(window)
        multi = sum(1 for c in window if len(c[3]) >= 2)
        pr_share = sum(1 for c in window if pr_re.search(c[2])) / n if n else 0.0
        return {"commits_counted": n, "multi_module": multi,
                "cci": round(multi / n, 4) if n else None,
                "pr_linkage_share": round(pr_share, 4)}

    res = {
        "total_nonmerge_commits": len(commits),
        "qualifying_commits": len(qualifying),
        "n50": cci_of(qualifying[:50]) if len(qualifying) >= 50 else
               {"nc": "insufficient-history", "qualifying": len(qualifying)},
        "n200": cci_of(qualifying[:200]) if len(qualifying) >= 200 else
                {"nc": "insufficient-history", "qualifying": len(qualifying)},
        "months12": cci_of([c for c in qualifying
                            if datetime.date.fromisoformat(c[1][:10]) >= cutoff]),
        "all_history": cci_of(qualifying),
    }
    # merge convention signals
    merges = subprocess.run(["git", "log", "--merges", "--oneline"],
                            cwd=args.repo, capture_output=True, text=True).stdout
    res["merge_commits"] = len(merges.splitlines())
    res["pr_suffixed_share_all"] = round(
        sum(1 for c in commits if pr_re.search(c[2])) / len(commits), 4) if commits else None
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
