#!/usr/bin/env python3.13
# Repo: avosalmon/modular-monolith-laravel
# URL: https://github.com/avosalmon/modular-monolith-laravel.git
# SHA: 10fa9e08c58468e5b0edb38a44b175cb542e5e46  Clone date: 2026-07-17
# CCI per protocol: non-merge commits touching >= 1 mapped module file;
# span = distinct mapped units touched. Module-owned tests (src/<M>/Tests/)
# count as module files. Lockfiles and unmapped paths excluded.
import json, subprocess
from collections import Counter

NAMED = ["Inventory", "Order", "Payment", "Shipping"]

def module_of(p):
    if p.startswith("src/"):
        parts = p.split("/")
        return parts[1] if len(parts) > 1 and parts[1] in NAMED else None
    if p.startswith("app/"):
        return "Common"
    return None

log = subprocess.run(
    ["git", "-C", "workdir/modular-monolith-laravel", "log", "--name-only",
     "--no-merges", "--pretty=format:@%H|%ci|%s"],
    capture_output=True, text=True).stdout

commits = []  # (sha, date, subject, modules_touched)
cur = None
for line in log.splitlines():
    if line.startswith("@"):
        sha, date, subj = line[1:].split("|", 2)
        cur = (sha, date, subj, set())
        commits.append(cur)
    elif line.strip() and cur is not None:
        if line == "composer.lock":
            continue
        m = module_of(line)
        if m:
            cur[3].add(m)

qualified = [c for c in commits if c[3]]  # newest first

def cci(window):
    if not window:
        return None
    multi = sum(1 for c in window if len(c[3]) >= 2)
    spans = Counter(len(c[3]) for c in window)
    return {"cci": round(multi / len(window), 4), "commits_counted": len(window),
            "mean_span": round(sum(len(c[3]) for c in window) / len(window), 4),
            "span_histogram": dict(sorted(spans.items()))}

def cci_named_only(window):
    w = [(c[0], c[1], c[2], {m for m in c[3] if m != "Common"}) for c in window]
    w = [c for c in w if c[3]]
    return cci(w)

out = {
    "total_nonmerge_commits": len(commits),
    "qualified_commits_total": len(qualified),
    "n50": cci(qualified[:50]) if len(qualified) >= 50 else {"nc": "insufficient-history"},
    "n50_named_modules_only": cci_named_only(qualified[:50]) if len(qualified) >= 50 else {"nc": "insufficient-history"},
    "n200": cci(qualified[:200]) if len(qualified) >= 200 else {"nc": "insufficient-history"},
    "months12": {"nc": "insufficient-history",
                 "note": "history spans 2021-11-22..2022-09-17 (~10 months), shorter than the 12-month window"},
    "per_pr": {"nc": "no-pr-linkage",
               "note": "4 of 115 non-merge commits carry (#N) suffixes (<50%)"},
    "merge_convention": "rebase",
    "merge_convention_evidence": "0 merge commits in history; 4/115 subjects have (#N) suffixes; work landed as direct pushes/rebases",
}
json.dump(out, open("data/raw/modular-monolith-laravel/cci.json", "w"), indent=2)
print(json.dumps(out, indent=2))
