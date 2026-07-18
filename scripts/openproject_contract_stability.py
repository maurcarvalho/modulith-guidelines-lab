#!/usr/bin/env python3
"""Contract stability for opf/openproject between the two latest repo-global
semver MINOR tags (v17.5.0 -> v17.6.0; patch releases and prereleases skipped).

Public-surface proxy (adapter delta, logged in the module map): the repo has no
packwerk public/ convention, so the surface is the path-derived defined-constant
set per module (same Zeitwerk camelization as scripts/openproject_graph.py),
listed via `git ls-tree` (no blob checkout needed).
Stability = retained constants / previous constants, aggregated over all mapped
modules (named + residual core).

Usage: python3 scripts/openproject_contract_stability.py workdir/openproject \
           data/module-maps/openproject.json v17.5.0 v17.6.0
"""
import json
import subprocess
import sys

ROOT, MAP, TAG_A, TAG_B = sys.argv[1:5]
mm = json.load(open(MAP))

SKIP = ("spec/", "fixtures/", "assets/", "frontend/", "tasks/", "views/")
ACRONYMS = {"api": "API", "ui": "UI", "url": "URL", "sso": "SSO", "http": "HTTP",
            "json": "JSON", "xml": "XML", "csv": "CSV", "pdf": "PDF", "html": "HTML",
            "ical": "ICal", "oauth": "OAuth"}


def camelize(seg):
    if seg in ACRONYMS:
        return ACRONYMS[seg]
    return "".join(p[:1].upper() + p[1:] for p in seg.split("_") if p)


def surface(tag):
    files = subprocess.run(["git", "ls-tree", "-r", "--name-only", tag],
                           cwd=ROOT, capture_output=True, text=True,
                           check=True).stdout.splitlines()
    out = set()
    for f in files:
        if not f.endswith(".rb") or f.endswith("_spec.rb"):
            continue
        if any(("/" + s) in ("/" + f) for s in SKIP):
            continue
        mod = rel = None
        if f.startswith("modules/"):
            parts = f.split("/", 2)
            if len(parts) < 3 or parts[1] not in mm["modules"]:
                continue
            mod, rest = parts[1], parts[2]
            if rest.startswith("app/"):
                segs = rest.split("/")[2:]  # drop app/<layer>
            elif rest.startswith("lib/"):
                segs = rest.split("/")[1:]
            else:
                continue
        elif f.startswith(("app/", "lib/", "lib_static/")):
            mod = mm.get("residual", "core")
            if f.startswith("app/"):
                segs = f.split("/")[2:]
            else:
                segs = f.split("/")[1:]
        else:
            continue
        if not segs:
            continue
        segs[-1] = segs[-1][:-3]
        out.add((mod, "::".join(camelize(s) for s in segs)))
    return out


a, b = surface(TAG_A), surface(TAG_B)
retained = a & b
print(json.dumps({
    "tag_previous": TAG_A, "tag_current": TAG_B,
    "surface_previous": len(a), "surface_current": len(b),
    "retained": len(retained),
    "contract_stability": round(len(retained) / len(a), 4),
}, indent=1))
