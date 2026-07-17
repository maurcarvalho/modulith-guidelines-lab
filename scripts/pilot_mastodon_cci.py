#!/usr/bin/env python3
"""Pilot: CCI for mastodon/mastodon at N=50, N=200, 12 months + per-PR variant +
merge-convention classification. File->module mapping duplicated from
pilot_mastodon_graph.py (pilot friction: should be a shared map artifact)."""
import subprocess, sys, json, re, fnmatch, collections

REPO = sys.argv[1] if len(sys.argv) > 1 else "workdir/mastodon"

RULES = [
    ("cli", "lib/mastodon/cli/**"),
    ("fasp", "app/controllers/api/fasp/**"), ("fasp", "app/lib/fasp/**"),
    ("fasp", "app/models/fasp/**"), ("fasp", "app/models/fasp.rb"), ("fasp", "app/workers/fasp/**"),
    ("trends", "app/models/trends/**"), ("trends", "app/models/trends.rb"),
    ("trends", "app/controllers/api/v1/trends/**"),
    ("web_push", "app/controllers/api/web/**"), ("web_push", "app/controllers/api/v1/push/**"),
    ("web_push", "app/models/web/**"), ("web_push", "app/models/web.rb"),
    ("web_push", "app/serializers/web/**"), ("web_push", "app/workers/web/**"),
    ("search", "app/chewy/**"), ("search", "app/lib/importer/**"),
    ("admin", "app/controllers/admin/**"), ("admin", "app/controllers/api/v1/admin/**"),
    ("admin", "app/helpers/admin/**"), ("admin", "app/lib/admin/**"),
    ("admin", "app/models/admin/**"), ("admin", "app/policies/admin/**"),
    ("admin", "app/views/admin/**"), ("admin", "app/views/admin_mailer/**"),
    ("admin", "app/workers/admin/**"), ("admin", "app/mailers/admin_mailer.rb"),
    ("activitypub", "app/controllers/activitypub/**"), ("activitypub", "app/lib/activitypub/**"),
    ("activitypub", "app/presenters/activitypub/**"), ("activitypub", "app/serializers/activitypub/**"),
    ("activitypub", "app/services/activitypub/**"), ("activitypub", "app/workers/activitypub/**"),
    ("settings", "app/controllers/settings/**"), ("settings", "app/views/settings/**"),
    ("settings", "app/models/user_settings/**"), ("settings", "app/models/user_settings.rb"),
    ("auth", "app/controllers/auth/**"), ("auth", "app/views/auth/**"),
    ("auth", "app/controllers/oauth/**"), ("auth", "app/views/oauth/**"),
    ("core", "app/chewy/**"), ("core", "app/controllers/**"), ("core", "app/helpers/**"),
    ("core", "app/inputs/**"), ("core", "app/lib/**"), ("core", "app/mailers/**"),
    ("core", "app/models/**"), ("core", "app/policies/**"), ("core", "app/presenters/**"),
    ("core", "app/serializers/**"), ("core", "app/services/**"), ("core", "app/validators/**"),
    ("core", "app/workers/**"), ("core", "app/views/**"), ("core", "lib/mastodon/**"),
]
EXCLUDE_IN_MAPPED = ("app/javascript/", "lib/tasks/", "lib/templates/", "lib/generators/")

def module_of(rel):
    if rel.startswith(EXCLUDE_IN_MAPPED): return None
    for mod, pat in RULES:
        if fnmatch.fnmatch(rel, pat) or fnmatch.fnmatch(rel, pat.replace("/**", "/*")):
            return mod
    return None

def commits(args):
    out = subprocess.run(["git", "-C", REPO, "log", "--name-only", "--no-merges",
                          "--pretty=format:@%H|%s"] + args + ["--", "app", "lib"],
                         capture_output=True, text=True).stdout
    res = []
    for block in out.split("@")[1:]:
        lines = block.strip().splitlines()
        sha, _, subj = lines[0].partition("|")
        files = [l for l in lines[1:] if l.strip()]
        mods = sorted({m for m in (module_of(f) for f in files) if m})
        if mods:
            res.append({"sha": sha, "subject": subj, "modules": mods})
    return res

def cci(commit_list):
    n = len(commit_list)
    multi = sum(1 for c in commit_list if len(c["modules"]) >= 2)
    spans = [len(c["modules"]) for c in commit_list]
    hist = collections.Counter(spans)
    return {"cci": round(multi / n, 4) if n else None, "commits_counted": n,
            "multi_module_commits": multi,
            "mean_span": round(sum(spans) / n, 3) if n else None,
            "span_histogram": dict(sorted(hist.items()))}

# pull a deep window once, slice for N=50/N=200; 12mo separately
recent = commits(["-n", "600"])
w50, w200 = recent[:50], recent[:200]
since12 = commits(["--since=2025-07-17"])

# per-PR variant: group by (#NNNN) suffix in subject
PR_RE = re.compile(r"\(#(\d+)\)\s*$")
def per_pr(commit_list):
    groups = collections.defaultdict(set)
    unlinked = 0
    for c in commit_list:
        m = PR_RE.search(c["subject"])
        if m: groups[m.group(1)].update(c["modules"])
        else: unlinked += 1
    n = len(groups)
    multi = sum(1 for mods in groups.values() if len(mods) >= 2)
    return {"cci_per_pr": round(multi / n, 4) if n else None, "prs_counted": n,
            "unlinked_commits": unlinked}

# merge convention: merge density + PR-suffix share over last 500 commits (all paths)
log500 = subprocess.run(["git", "-C", REPO, "log", "-n", "500", "--pretty=format:%P|%s"],
                        capture_output=True, text=True).stdout.splitlines()
merges = sum(1 for l in log500 if len(l.split("|")[0].split()) > 1)
prsuffix = sum(1 for l in log500 if PR_RE.search(l))
convention = ("merge-commit" if merges / len(log500) > 0.2 else
              "squash" if prsuffix / len(log500) > 0.6 else "mixed")

print(json.dumps({
    "n50": cci(w50), "n200": cci(w200), "months12": cci(since12),
    "per_pr_n200": per_pr(w200), "per_pr_12mo": per_pr(since12),
    "merge_stats_last500": {"merge_commits": merges, "pr_suffixed": prsuffix,
                             "total": len(log500)},
    "merge_convention": convention,
}, indent=1))
