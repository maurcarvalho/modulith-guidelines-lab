#!/usr/bin/env python3
"""Collapse the dependency-cruiser file graph of TryGhost/Ghost to module edges.

Self-contained subject reference:
  Repo: TryGhost/Ghost  https://github.com/TryGhost/Ghost.git
  Pinned SHA: 6e15b9d5bcceffcfef78e488f30692ce370ba928  (clone date 2026-07-17)

Input: JSON from `depcruise ghost apps koenig packages --config
data/raw/ghost/depcruise-graph.cjs --output-type json` (run from workdir/ghost).
pnpm's isolated layout makes a cross-package import resolve to the importer's
node_modules/@tryghost/<pkg> symlink path; those targets are mapped back to
workspace modules by package name (workspace names only; published @tryghost/*
npm packages stay external). Also emits the file-level cross/intra edge list
used for newman_q.

Usage:
  python3 scripts/ghost_depcruise_collapse.py --json <depcruise.json> \
      --map data/module-maps/ghost.json --repo workdir/ghost \
      --out data/raw/ghost/depcruise-modules.json
"""
import argparse
import fnmatch
import json
import re
from collections import defaultdict

WORKSPACE_NAMES = {
    "@tryghost/activitypub": "activitypub",
    "@tryghost/admin": "admin",
    "@tryghost/admin-toolbar": "admin-toolbar",
    "@tryghost/admin-x-design-system": "admin-x-design-system",
    "@tryghost/admin-x-framework": "admin-x-framework",
    "@tryghost/admin-x-settings": "admin-x-settings",
    "@tryghost/announcement-bar": "announcement-bar",
    "@tryghost/comments-ui": "comments-ui",
    "@tryghost/portal": "portal",
    "@tryghost/shade": "shade",
    "@tryghost/signup-form": "signup-form",
    "@tryghost/sodo-search": "sodo-search",
    "ghost-admin": "ghost-admin",
    "ghost": "core",
    "@tryghost/kg-card-factory": "kg-card-factory",
    "@tryghost/kg-clean-basic-html": "kg-clean-basic-html",
    "@tryghost/kg-converters": "kg-converters",
    "@tryghost/kg-default-cards": "kg-default-cards",
    "@tryghost/kg-default-nodes": "kg-default-nodes",
    "@tryghost/kg-default-transforms": "kg-default-transforms",
    "@tryghost/kg-html-to-lexical": "kg-html-to-lexical",
    "@tryghost/kg-lexical-html-renderer": "kg-lexical-html-renderer",
    "@tryghost/kg-markdown-html-renderer": "kg-markdown-html-renderer",
    "@tryghost/kg-simplemde": "kg-simplemde",
    "@tryghost/kg-unsplash-selector": "kg-unsplash-selector",
    "@tryghost/kg-utils": "kg-utils",
    "@tryghost/koenig-lexical": "koenig-lexical",
    "@tryghost/adapter-base-redirects": "adapter-redirects-base",
    "@tryghost/adapter-base-route-settings": "adapter-route-settings-base",
    "@tryghost/adapter-base-scheduling": "adapter-scheduling-base",
    "@tryghost/adapter-base-sso": "adapter-sso-base",
    "@tryghost/custom-field-types": "custom-field-types",
    "@tryghost/i18n": "i18n",
    "@tryghost/parse-email-address": "parse-email-address",
}
NM_RE = re.compile(r"node_modules/((?:@[^/]+/)?[^/]+)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", required=True)
    ap.add_argument("--map", required=True)
    ap.add_argument("--repo", required=True)  # unused; kept for CLI symmetry
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    mm = json.load(open(args.map))
    modules, excludes = mm["modules"], mm["exclude"]

    def excluded(p):
        return any(fnmatch.fnmatch(p, g) for g in excludes)

    def module_of(p):
        for name, globs in modules.items():
            for g in globs:
                if fnmatch.fnmatch(p, g):
                    return name
        return None

    def target_module(p):
        m = NM_RE.search(p)
        if m:
            return WORKSPACE_NAMES.get(m.group(1))
        return module_of(p)

    cruise = json.load(open(args.json))
    edges = defaultdict(int)
    file_edges = set()
    unresolved = 0
    total_deps = 0
    for mod in cruise["modules"]:
        src = mod["source"]
        if "node_modules" in src or excluded(src):
            continue
        smod = module_of(src)
        if smod is None:
            continue
        for dep in mod.get("dependencies", []):
            total_deps += 1
            if dep.get("couldNotResolve"):
                unresolved += 1
                continue
            tgt = dep["resolved"]
            tmod = target_module(tgt)
            if tmod is None or tmod == smod:
                if tmod == smod:
                    file_edges.add((src, tgt, smod, tmod))
                continue
            edges[(smod, tmod)] += 1
            file_edges.add((src, tgt, smod, tmod))
    out = {
        "total_file_deps": total_deps,
        "unresolved_deps": unresolved,
        "module_edges": [{"from": a, "to": b, "sites": n}
                         for (a, b), n in sorted(edges.items())],
        "file_edges_count": len(file_edges),
        "file_edges_cross": sum(1 for e in file_edges if e[2] != e[3]),
    }
    json.dump(out, open(args.out, "w"), indent=1)
    print(f"module edges: {len(edges)}  unresolved: {unresolved}/{total_deps}  "
          f"file edges: {len(file_edges)}")


if __name__ == "__main__":
    main()
