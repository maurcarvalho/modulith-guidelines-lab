#!/usr/bin/env python3
"""Liferay Portal: contract stability between the two latest quarterly release tags.

Clone URL: https://github.com/liferay/liferay-portal.git
Pinned SHA: 95cae24eab26962f806ee68250fc9379e76b2a3e
Clone date: 2026-07-17

Tags: 2026.q1.0 -> 2026.q2.0 (repo-global YYYY.qN.P release tags, the two
latest at or before the pin date; N is read as the minor component).
Public surface per bundle: top-level Java types in packages that carry a
`packageinfo` file (the per-package OSGi semantic version that bnd baseline
checks; Liferay places one in every exported package). Bundles are the dirs
of the frozen module map; canonical exclude globs applied.
contract_stability = exported types of the previous tag still exported by the
same bundle and package at the next tag / exported types of the previous tag.
bnd-baseline signal: exported packages whose packageinfo MAJOR version was
bumped (a declared breaking change) or that disappeared.
Usage: python3.13 scripts/liferay_contract_stability.py > data/raw/liferay/contract_stability.json
"""
import fnmatch
import json
import os
import re
import subprocess

REPO = "workdir/liferay"
TAGS = ["2026.q1.0", "2026.q2.0"]
mm = json.load(open("data/module-maps/liferay.json"))
dir_mod = {g[0][:-3]: m for m, g in mm["modules"].items() if m != mm["residual"]}
EXCL = re.compile("|".join("(?:%s)" % fnmatch.translate(g) for g in mm["exclude"]))
ROOT = re.compile(r"^(?:src/main/(?:java|resources)|src)/(.+)/([^/]+)$")


def git(*a, **kw):
    return subprocess.run(["git", "-C", REPO] + list(a), capture_output=True,
                          text=True, check=True, **kw).stdout


def snapshot(tag):
    types, pinfo = set(), {}
    for rel in git("ls-tree", "-r", "--name-only", tag).splitlines():
        base = os.path.basename(rel)
        if not (base == "packageinfo" or rel.endswith(".java")) or EXCL.match(rel):
            continue
        d = os.path.dirname(rel)
        while d and d not in dir_mod:
            d = os.path.dirname(d)
        if not d:
            continue
        m = ROOT.match(rel[len(d) + 1:])
        if not m:
            continue
        pkg = m.group(1).replace("/", ".")
        if base == "packageinfo":
            pinfo[(dir_mod[d], pkg)] = rel
        elif base[:-5] not in ("package-info", "module-info"):
            types.add((dir_mod[d], pkg, base[:-5]))
    keys = sorted(pinfo)
    out = git("cat-file", "--batch", input="".join("%s:%s\n" % (tag, pinfo[k]) for k in keys))
    vers = dict(zip(keys, re.findall(r"version\s+(\d+)\.(\d+)\.(\d+)", out)))
    assert len(vers) == len(keys), (len(vers), len(keys))
    return {t for t in types if (t[0], t[1]) in vers}, vers


prev_t, prev_v = snapshot(TAGS[0])
next_t, next_v = snapshot(TAGS[1])
kept = prev_t & next_t
common = [k for k in prev_v if k in next_v]
major = [k for k in common if next_v[k][0] != prev_v[k][0]]
minor = [k for k in common if next_v[k][0] == prev_v[k][0] and next_v[k][1] != prev_v[k][1]]
removed = [k for k in prev_v if k not in next_v]
print(json.dumps({
    "repo": "liferay/liferay-portal",
    "url": "https://github.com/liferay/liferay-portal.git",
    "sha": "95cae24eab26962f806ee68250fc9379e76b2a3e",
    "clone_date": "2026-07-17",
    "tags": TAGS,
    "tag_commits": {t: git("rev-parse", t + "^{commit}").strip() for t in TAGS},
    "prev_exported_types": len(prev_t),
    "kept_exported_types": len(kept),
    "contract_stability": round(len(kept) / len(prev_t), 4),
    "next_exported_types": len(next_t),
    "bnd_baseline_signal": {
        "exported_packages_prev": len(prev_v),
        "exported_packages_next": len(next_v),
        "packages_removed": len(removed),
        "packages_major_bumped": len(major),
        "packages_minor_bumped": len(minor),
        "package_level_stability": round(1 - (len(removed) + len(major)) / len(prev_v), 4),
        "major_bumped": sorted("%s:%s %s->%s" % (k[0], k[1], ".".join(prev_v[k]), ".".join(next_v[k]))
                               for k in major),
        "removed": sorted("%s:%s" % k for k in removed),
    },
}, indent=1))
