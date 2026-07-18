#!/usr/bin/env python3
"""Contract stability proxy for discourse/discourse (adapter delta logged in the
module map): no public-surface convention exists, so the surface is the
path-derived defined-symbol proxy: every mapped .rb file under a module's app/
(layer stripped) and lib/ roots, Zeitwerk-camelized to its constant name.
Stability = retained constants / previous constants, over the two latest
repo-global semver MINOR tags (patches and prereleases skipped).

Usage: python3 scripts/discourse_contract_stability.py workdir/discourse data/module-maps/discourse.json vPREV vCURR
"""
import fnmatch
import json
import re
import subprocess
import sys

ROOT, MAP, PREV, CURR = sys.argv[1:5]
mm = json.load(open(MAP))
MODULES, EXCLUDE = mm["modules"], mm["exclude"]
LAYER_RE = re.compile(r"^app/[^/]+/(?:concerns/)?")


def module_of(rel):
    for g in EXCLUDE:
        if fnmatch.fnmatch(rel, g):
            return None
    for name, globs in MODULES.items():
        for g in globs:
            if fnmatch.fnmatch(rel, g):
                return name
    return None


def camelize(seg):
    return "".join(p[:1].upper() + p[1:] for p in seg.split("_") if p)


def surface(tag):
    out = subprocess.run(["git", "ls-tree", "-r", "--name-only", tag],
                         cwd=ROOT, capture_output=True, text=True, check=True).stdout
    syms = set()
    for rel in out.splitlines():
        if not rel.endswith(".rb"):
            continue
        mod = module_of(rel)
        if not mod:
            continue
        # strip the module prefix for plugins to get the in-module path
        inpath = rel
        if rel.startswith("plugins/"):
            inpath = rel.split("/", 2)[2] if rel.count("/") >= 2 else ""
        if inpath.startswith("app/"):
            inpath2 = LAYER_RE.sub("", inpath)
            if inpath2 == inpath:
                continue
        elif inpath.startswith("lib/"):
            inpath2 = inpath[4:]
        else:
            continue
        const = "::".join(camelize(s) for s in inpath2[:-3].split("/"))
        syms.add((mod, const))
    return syms


prev, curr = surface(PREV), surface(CURR)
retained = prev & curr
res = {
    "prev_tag": PREV, "curr_tag": CURR,
    "prev_symbols": len(prev), "curr_symbols": len(curr),
    "retained": len(retained),
    "contract_stability": round(len(retained) / len(prev), 4) if prev else None,
    "proxy": "path-derived defined-symbol surface (no public-surface convention)",
}
print(json.dumps(res, indent=2))
