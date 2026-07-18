#!/usr/bin/env python3
"""CCI for gitlabhq/gitlabhq measured on canonical upstream history (Phase 3).

Mirror: https://github.com/gitlabhq/gitlabhq  pinned a0e6525514ac63625589a3f8aa84d2c35a4b25d6
History source: https://gitlab.com/gitlab-org/gitlab.git (master), because every
mirror commit is a batched "GitLab Bot" sync commit (module-map log, screening).

Implements scripts/git_cci.py's exact window rules (protocol step 7 + Amendment 2:
last N non-merge, bot-excluded commits touching >= 1 mapped module file; unmapped-
only commits skipped; windows N=50, N=200, 12 months before --pin-date) with one
adapter delta, logged in commands.sh: the file->module matcher is the frozen map's
documented Zeitwerk first-segment rule as an O(1) classifier instead of git_cci.py's
fnmatch loop, because (a) fnmatch's '*' crosses '/' and would mis-assign paths like
app/graphql/types/ci/** to Ci (their Zeitwerk first segment is 'types' ->
AppResidual), and (b) 55 modules x ~6 globs over a ~70k-commit name-only log is
computationally infeasible. Classifier scope (map contract): .rb files under
app/<layer>/ (layer not in {assets,views}) and lib/; everything else (ee/**, spec/**,
doc/**, config/**, db/**, frontend, workhorse, gems/...) is unmapped. ee/** is
dropped: the measured system is the CE tree (module-map decision).

Usage:
  python3 scripts/gitlabhq_cci.py --repo workdir/gitlabhq-cci-history \
      --map data/module-maps/gitlabhq.json --pin-date 2026-07-17 \
      --exclude-authors '<regex>'
"""
import argparse, datetime, json, re, subprocess


def build_classifier(map_path):
    mm = json.load(open(map_path))
    residual = mm["residual"]
    snakes = set()
    for m, globs in mm["modules"].items():
        if m == residual:
            continue
        for g in globs:
            if g.startswith("lib/") and g.endswith(".rb") and "/" not in g[4:]:
                snakes.add((g[4:-3], m))
    snake_map = dict(snakes)

    def classify(path):
        if not path.endswith(".rb"):
            return None
        segs = path.split("/")
        if segs[0] == "app":
            if len(segs) < 3 or segs[1] in ("assets", "views"):
                return None
            rest = segs[2:]
            while rest and rest[0] == "concerns":
                rest = rest[1:]
        elif segs[0] == "lib":
            rest = segs[1:]
        else:
            return None
        if not rest:
            return None
        first = rest[0][:-3] if rest[0].endswith(".rb") else rest[0]
        return snake_map.get(first, residual)

    return classify


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--map", required=True)
    ap.add_argument("--pin-date", required=True)
    ap.add_argument("--exclude-authors",
                    default=r"\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot")
    args = ap.parse_args()

    classify = build_classifier(args.map)
    out = subprocess.run(
        ["git", "log", "--name-only", "--no-renames", "--no-merges",
         "--pretty=format:@%H|%cI|%an|%ae|%s"],
        cwd=args.repo, capture_output=True, text=True, check=True).stdout

    commits = []
    cur = None
    for line in out.splitlines():
        if line.startswith("@") and line.count("|") >= 4:
            sha, date, an, ae, subj = line[1:].split("|", 4)
            cur = (sha, date, subj, set(), an + "|" + ae)
            commits.append(cur)
        elif line.strip() and cur is not None:
            mod = classify(line.strip())
            if mod:
                cur[3].add(mod)

    bot_re = re.compile(args.exclude_authors, re.I) if args.exclude_authors else None
    bots_excluded = [c for c in commits if bot_re and bot_re.search(c[4])]
    commits = [c for c in commits if not (bot_re and bot_re.search(c[4]))]
    qualifying = [c for c in commits if c[3]]
    pr_re = re.compile(r"\(#\d+\)")
    pin = datetime.date.fromisoformat(args.pin_date)
    cutoff = pin.replace(year=pin.year - 1)

    def cci_of(window):
        n = len(window)
        multi = sum(1 for c in window if len(c[3]) >= 2)
        spans = [len(c[3]) for c in window]
        hist = {}
        for s in spans:
            hist[str(s)] = hist.get(str(s), 0) + 1
        pr_share = sum(1 for c in window if pr_re.search(c[2])) / n if n else 0.0
        return {"commits_counted": n, "multi_module": multi,
                "cci": round(multi / n, 4) if n else None,
                "mean_span": round(sum(spans) / n, 4) if n else None,
                "span_histogram": dict(sorted(hist.items(), key=lambda x: int(x[0]))),
                "pr_linkage_share": round(pr_share, 4)}

    res = {
        "history_source": "gitlab-org/gitlab master (canonical); mirror history is sync-bot only",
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
    }
    # named-modules-only sensitivity variant (residual dropped from spans)
    residual = json.load(open(args.map))["residual"]

    def strip_res(window):
        return [(c[0], c[1], c[2], c[3] - {residual}, c[4]) for c in window]

    named_q = [c for c in strip_res(qualifying) if c[3]]
    res["named_only"] = {
        "n50": cci_of(named_q[:50]) if len(named_q) >= 50 else {"nc": "insufficient-history"},
        "n200": cci_of(named_q[:200]) if len(named_q) >= 200 else {"nc": "insufficient-history"},
        "months12": cci_of([c for c in named_q
                            if datetime.date.fromisoformat(c[1][:10]) >= cutoff]),
    }
    merges = subprocess.run(["git", "log", "--merges", "--oneline"],
                            cwd=args.repo, capture_output=True, text=True).stdout
    res["merge_commits_in_range"] = len(merges.splitlines())
    res["pr_suffixed_share_all"] = round(
        sum(1 for c in commits if pr_re.search(c[2])) / len(commits), 4) if commits else None
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
