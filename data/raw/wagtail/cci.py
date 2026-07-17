#!/usr/bin/env python3
"""Pilot: CCI for wagtail at N=50, N=200, 12 months, + per-PR variant.

Usage: python3 cci.py <repo_dir> <out_json>
Reads `git log --name-only --no-merges` output, maps files to modules per the
frozen module map (path-based mirror of graph_metrics.py PREFIXES), computes
commit span. Exclusions: merge commits, lockfiles, locale/, docs/, CHANGELOG,
test and project_template trees, client/ (outside the Python module graph),
and files mapping to no module.
A commit counts toward the denominator only if it touches >= 1 module.
"""

import json
import re
import subprocess
import sys
from collections import Counter

REPO = sys.argv[1]
OUT = sys.argv[2]

DIR_MODULES = [
    ("wagtail/admin/", "admin"),
    ("wagtail/api/", "api"),
    ("wagtail/documents/", "documents"),
    ("wagtail/embeds/", "embeds"),
    ("wagtail/images/", "images"),
    ("wagtail/locales/", "locales"),
    ("wagtail/search/", "search"),
    ("wagtail/sites/", "sites"),
    ("wagtail/snippets/", "snippets"),
    ("wagtail/users/", "users"),
    ("wagtail/utils/", "utils"),
    ("wagtail/contrib/forms/", "contrib.forms"),
    ("wagtail/contrib/frontend_cache/", "contrib.frontend_cache"),
    ("wagtail/contrib/legacy/", "contrib.legacy"),
    ("wagtail/contrib/redirects/", "contrib.redirects"),
    ("wagtail/contrib/routable_page/", "contrib.routable_page"),
    ("wagtail/contrib/search_promotions/", "contrib.search_promotions"),
    ("wagtail/contrib/settings/", "contrib.settings"),
    ("wagtail/contrib/simple_translation/", "contrib.simple_translation"),
    ("wagtail/contrib/sitemaps/", "contrib.sitemaps"),
    ("wagtail/contrib/styleguide/", "contrib.styleguide"),
    ("wagtail/contrib/table_block/", "contrib.table_block"),
    ("wagtail/contrib/typed_table_block/", "contrib.typed_table_block"),
]
EXCLUDE = re.compile(
    r"(^|/)(package-lock\.json|uv\.lock|yarn\.lock|CHANGELOG\.txt)$"
    r"|(^|/)locale/"
    r"|^docs/"
    r"|^wagtail/test/"
    r"|^wagtail/project_template/"
    r"|(^|/)tests?/"
    r"|(^|/)tests\.py$|(^|/)test_[^/]+\.py$"
)


def module_of(path):
    if EXCLUDE.search(path):
        return None
    for prefix, name in DIR_MODULES:
        if path.startswith(prefix):
            return name
    if path.startswith("wagtail/"):
        return "core"
    return None  # client/, docs/, root config: outside the module map


def commits(args):
    out = subprocess.run(
        ["git", "-C", REPO, "log", "--name-only", "--no-merges",
         "--pretty=format:@%H|%s"] + args,
        capture_output=True, text=True, check=True).stdout
    result = []  # (sha, subject, files)
    sha = subj = None
    files = []
    for line in out.splitlines():
        if line.startswith("@"):
            if sha:
                result.append((sha, subj, files))
            sha, subj = line[1:].split("|", 1)
            files = []
        elif line.strip():
            files.append(line.strip())
    if sha:
        result.append((sha, subj, files))
    return result


def cci(commit_list, group_by_pr=False):
    pr_re = re.compile(r"\(#(\d+)\)")
    units = {}
    ordered = []
    for sha, subj, files in commit_list:
        mods = {m for m in (module_of(f) for f in files) if m}
        if not mods:
            continue
        key = sha
        if group_by_pr:
            m = pr_re.search(subj or "")
            key = ("pr", m.group(1)) if m else sha
        if key not in units:
            units[key] = set()
            ordered.append(key)
        units[key] |= mods
    spans = [len(units[k]) for k in ordered]
    counted = len(spans)
    multi = sum(1 for s in spans if s >= 2)
    hist = Counter(spans)
    return {
        "cci": round(multi / counted, 4) if counted else None,
        "units_counted": counted,
        "mean_span": round(sum(spans) / counted, 3) if counted else None,
        "span_histogram": {str(k): v for k, v in sorted(hist.items())},
    }


# Windows: N commits *that touch >= 1 module* -> fetch extra and trim.
def window_n(n):
    cl = commits(["-n", str(n * 6)])
    kept = []
    for c in cl:
        mods = {m for m in (module_of(f) for f in c[2]) if m}
        if mods:
            kept.append(c)
        if len(kept) == n:
            break
    return kept


w50 = window_n(50)
w200 = window_n(200)
w12mo = commits(["--since=12 months ago"])

res = {
    "n50": cci(w50),
    "n200": cci(w200),
    "months12": cci(w12mo),
    "per_pr_n200": cci(w200, group_by_pr=True),
}

# merge convention evidence
merges = subprocess.run(
    ["git", "-C", REPO, "log", "--merges", "--oneline", "-n", "2000",
     "--since=24 months ago"], capture_output=True, text=True).stdout
recent = subprocess.run(
    ["git", "-C", REPO, "log", "--no-merges", "--pretty=%s", "-n", "200"],
    capture_output=True, text=True).stdout.splitlines()
pr_suffix = sum(1 for s in recent if re.search(r"\(#\d+\)$", s.strip()))
res["merge_evidence"] = {
    "merge_commits_24mo": len(merges.splitlines()),
    "pr_suffix_share_last200": round(pr_suffix / len(recent), 3) if recent else None,
}

with open(OUT, "w") as f:
    json.dump(res, f, indent=2)
print(json.dumps(res, indent=2))
