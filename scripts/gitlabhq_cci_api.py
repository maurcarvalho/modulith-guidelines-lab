#!/usr/bin/env python3
"""CCI N-window fallback for gitlabhq/gitlabhq via the GitLab REST API.

Used when gitlab.com's git backend rejects partial-clone fetch shapes ("GitLab is
currently unable to handle this request due to load"), which blocks `git log
--name-only` on any local partial clone. The REST API is served on a separate
throttle (throttle_unauthenticated_api, 500 req/window) and stays available.

Commit list + authorship come from the LOCAL tree:0 screening clone (canonical
gitlab-org/gitlab master metadata); only per-commit file lists are fetched, from
GET /api/v4/projects/278964/repository/commits/:sha/diff. Window rules are
identical to scripts/gitlabhq_cci.py (= git_cci.py protocol rules + Amendment 2
bot exclusion): newest-first non-merge bot-excluded commits, a commit qualifies
when it touches >= 1 mapped module file (frozen-map Zeitwerk classifier, .rb under
CE app/<layer not assets|views> or lib/; ee/**, spec/**, docs, config unmapped),
fetch until 200 qualifying commits collected -> report n50 (first 50) and n200.
The 12-month window is NOT computable this way (~35k qualifying commits of API
paging); the caller records it n/c.

Usage: python3 scripts/gitlabhq_cci_api.py --repo workdir/gitlabhq-upstream-history \
    --map data/module-maps/gitlabhq.json \
    --exclude-authors '<regex>' [--target 200] > data/raw/gitlabhq/cci-api.json
"""
import argparse, json, re, subprocess, sys, time, urllib.request

sys.path.insert(0, "scripts")
from gitlabhq_cci import build_classifier  # same frozen-map classifier

API = "https://gitlab.com/api/v4/projects/278964/repository/commits/{sha}/diff?per_page=100&page={page}"


def fetch_paths(sha):
    paths, page = [], 1
    while True:
        req = urllib.request.Request(API.format(sha=sha, page=page),
                                     headers={"User-Agent": "modulith-guidelines-lab-cci"})
        for attempt in range(5):
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    body = json.load(r)
                    nxt = r.headers.get("x-next-page", "")
                    rem = r.headers.get("ratelimit-remaining", "")
                break
            except Exception as e:  # noqa: BLE001 (429/5xx backoff)
                if attempt == 4:
                    raise
                time.sleep(30 * (attempt + 1))
        paths += [d.get("new_path") or d.get("old_path") for d in body]
        if rem and rem.isdigit() and int(rem) < 25:
            time.sleep(45)
        if not nxt:
            return paths
        page = int(nxt)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--map", required=True)
    ap.add_argument("--target", type=int, default=200)
    ap.add_argument("--exclude-authors",
                    default=r"\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot")
    args = ap.parse_args()

    classify = build_classifier(args.map)
    log = subprocess.run(["git", "log", "--no-merges", "--pretty=format:%H|%cI|%an|%ae|%s"],
                         cwd=args.repo, capture_output=True, text=True, check=True).stdout
    bot_re = re.compile(args.exclude_authors, re.I)
    pr_re = re.compile(r"\(#\d+\)")
    qualifying = []          # (sha, date, subject, set(modules))
    scanned = fetched = bots = 0
    for line in log.splitlines():
        sha, date, an, ae, subj = line.split("|", 4)
        scanned += 1
        if bot_re.search(an + "|" + ae):
            bots += 1
            continue
        mods = set()
        for p in fetch_paths(sha):
            m = classify(p)
            if m:
                mods.add(m)
        fetched += 1
        time.sleep(0.15)
        if mods:
            qualifying.append((sha, date, subj, mods))
            if len(qualifying) % 25 == 0:
                print(f"  {len(qualifying)} qualifying / {fetched} fetched / {scanned} scanned",
                      file=sys.stderr)
        if len(qualifying) >= args.target:
            break

    def cci_of(window):
        n = len(window)
        multi = sum(1 for c in window if len(c[3]) >= 2)
        spans = [len(c[3]) for c in window]
        hist = {}
        for s in spans:
            hist[str(s)] = hist.get(str(s), 0) + 1
        return {"commits_counted": n, "multi_module": multi,
                "cci": round(multi / n, 4) if n else None,
                "mean_span": round(sum(spans) / n, 4) if n else None,
                "span_histogram": dict(sorted(hist.items(), key=lambda x: int(x[0]))),
                "pr_linkage_share": round(sum(1 for c in window if pr_re.search(c[2])) / n, 4) if n else 0.0}

    res = {"history_source": "gitlab-org/gitlab master metadata (local tree:0 clone) + REST API diffs",
           "commits_scanned": scanned, "diffs_fetched": fetched, "bot_commits_skipped": bots,
           "exclude_authors_pattern": args.exclude_authors,
           "qualifying_commits": len(qualifying),
           "window_span_dates": [qualifying[0][1], qualifying[-1][1]] if qualifying else None,
           "n50": cci_of(qualifying[:50]),
           "n200": cci_of(qualifying[:200])}
    residual = json.load(open(args.map))["residual"]
    named = [c for c in ((c[0], c[1], c[2], c[3] - {residual}) for c in qualifying) if c[3]]
    res["named_only"] = {"n50": cci_of(named[:50]), "n200": cci_of(named[:200])}
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
