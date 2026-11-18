#!/usr/bin/env python3
"""Change Coupling Index (CCI) from git history through the canonical module map.

Denominator rule (protocol §7): a window counts the last N non-merge commits
touching >= 1 mapped module file; commits touching only unmapped paths are
skipped. Module-owned test files count as module files. CCI = commits touching
>= 2 modules / commits counted.

Windows: N=50, N=200, 12 months before --pin-date. Per-PR aggregation is
computed only when >= 50% of a window's commits carry PR linkage `(#NNNN)`.

Amendment 2 (analysis/CALIBRATION.md, approved 2026-07-17): bot-authored commits
are excluded from every window. --exclude-authors takes a case-insensitive regex
matched against author name and email; the standard bot pattern is the default.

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


HEADER_RE = re.compile(r"@[0-9a-f]{40}\|")


def match_module(relpath, modules, excludes=(), _cache={}):
    # Perf memoization (2026-07-18, kibana at 1,230 modules): identical
    # semantics, results cached per unique path.
    # Amendment (2026-07-18, wagtail): optional exclude-glob support, OPT-IN via
    # --apply-excludes; default path is byte-identical to prior behavior.
    if relpath in _cache:
        return _cache[relpath]
    for g in excludes:
        if fnmatch.fnmatch(relpath, g):
            _cache[relpath] = None
            return None
    for name, globs in modules.items():
        for g in globs:
            if fnmatch.fnmatch(relpath, g):
                _cache[relpath] = name
                return name
    _cache[relpath] = None
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--map", required=True)
    ap.add_argument("--pin-date", required=True)
    ap.add_argument("--apply-excludes", action="store_true",
                    help="skip paths matching the map's 'exclude' globs before "
                         "module matching (opt-in; default preserves prior behavior)")
    ap.add_argument("--exclude-authors",
                    default=r"\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot",
                    help="case-insensitive regex over author name/email; '' disables")
    args = ap.parse_args()

    mm = json.loads(open(args.map).read())
    modules = mm["modules"]
    excludes = tuple(mm.get("exclude", [])) if args.apply_excludes else ()

    # Streaming read (2026-07-18, kibana-scale history): identical output,
    # avoids materializing multi-GB logs in memory.
    # errors="replace" (2026-07-18, sylius: non-UTF8 author bytes in 2011-era
    # commits): decoding only affects author/subject text, never paths matched.
    proc = subprocess.Popen(
        ["git", "log", "--name-only", "--no-renames", "--no-merges",
         "--pretty=format:@%H|%cI|%an|%ae|%s"],
        cwd=args.repo, stdout=subprocess.PIPE, text=True, errors="replace")

    commits = []  # (sha, date_iso, subject, set(modules))
    cur = None
    for line in proc.stdout:
        line = line.rstrip("\n")
        # header = "@<40-hex sha>|"; a bare "@" test misreads tracked paths that
        # start with "@" (2026-11-18, calcom: root "@types/" dir in old commits)
        if HEADER_RE.match(line):
            sha, date, an, ae, subj = line[1:].split("|", 4)
            cur = (sha, date, subj, set(), an + "|" + ae)
            commits.append(cur)
        elif line.strip():
            mod = match_module(line.strip(), modules, excludes)
            if mod:
                cur[3].add(mod)
    proc.stdout.close()
    if proc.wait() != 0:
        raise SystemExit("git log failed")

    bot_re = re.compile(args.exclude_authors, re.I) if args.exclude_authors else None
    bots_excluded = [c for c in commits if bot_re and bot_re.search(c[4])]
    commits = [c for c in commits if not (bot_re and bot_re.search(c[4]))]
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
        "bot_commits_excluded": len(bots_excluded),
        "exclude_authors_pattern": args.exclude_authors,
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
