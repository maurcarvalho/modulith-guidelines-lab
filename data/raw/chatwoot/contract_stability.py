#!/usr/bin/env python3
"""Contract-stability proxy for chatwoot/chatwoot
(SHA a61a8bfbc63bbfee1c981b8e80748a1bae87fde6, cloned 2026-07-17 from
https://github.com/chatwoot/chatwoot.git).

Path-derived defined-symbol surface (Zeitwerk camelization of the .rb files in
graph scope: app/, enterprise/app/, enterprise/lib/, lib/ minus the frozen
exclusion list) at the two latest repo-global semver minor tags created on or
before the clone date 2026-07-17 (patch releases and prereleases skipped per the
playbook tag rule; release tags sit on the release branch, so ancestry of the
pinned development-branch SHA is not required). Stability = retained symbols / previous symbols. Adapter
delta: vanilla Rails has no public-surface convention.
Run from the lab root: python3.13 data/raw/chatwoot/contract_stability.py
"""
import json
import re
import subprocess
import sys

sys.path.insert(0, "scripts")
from chatwoot_graph import glob_re, path_const  # noqa: E402

REPO, SHA = "workdir/chatwoot", "a61a8bfbc63bbfee1c981b8e80748a1bae87fde6"


def git(*a):
    return subprocess.run(["git", *a], cwd=REPO, capture_output=True, text=True,
                          check=True).stdout


minors = {}
for row in git("for-each-ref", "--format=%(refname:short) %(creatordate:short)",
               "refs/tags").splitlines():
    t, _, d = row.partition(" ")
    m = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", t)
    if m and d <= "2026-07-17":
        k = (int(m[1]), int(m[2]))
        if k not in minors or int(m[3]) < minors[k][0]:
            minors[k] = (int(m[3]), t)  # the x.y.0 (lowest patch) tag of each minor
prev, new = [minors[k][1] for k in sorted(minors)[-2:]]
excl = [glob_re(g) for g in json.load(open("data/module-maps/chatwoot.json"))["exclude"]]


def syms(tag):
    out = set()
    for f in git("ls-tree", "-r", "--name-only", tag, "--", "app", "enterprise/app",
                 "enterprise/lib", "lib").split("\n"):
        if f.endswith(".rb") and not any(g.match(f) for g in excl):
            c = path_const(f)
            if c:
                out.add(c)
    return out


a, b = syms(prev), syms(new)
print(json.dumps({"tag_prev": prev, "tag_new": new, "prev_symbols": len(a),
                  "new_symbols": len(b), "retained": len(a & b),
                  "contract_stability": round(len(a & b) / len(a), 4),
                  "removed_examples": sorted(a - b)[:10]}, indent=1))
