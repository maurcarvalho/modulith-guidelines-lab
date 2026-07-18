#!/usr/bin/env python3
"""PostHog/posthog surface metrics, per-PR CCI, and ISI sample draw.

Repo: https://github.com/PostHog/posthog.git
Pinned SHA: 09130e65b6212bc0a8314741c478ca9924358b3b (clone date 2026-07-17)

1. Public-surface proxy per named module: module-level public def/class symbols
   (non-underscore) via ast over the canonically-scoped .py files (adapter
   delta: Python has no repo-wide export convention here; path-derived
   defined-symbol surface, playbook §4 proxy rule). -> complexity_concentration.
2. api_boundary_ratio: over cross-module import sites whose TARGET is a
   products.* module (the documented facade convention applies to products
   only; targets posthog/ee/common.* have no public-surface convention and are
   excluded from the denominator; adapter delta logged in the module map).
   Hit = imported object inside products.<name>.backend.facade.*.
3. Per-PR aggregated CCI (squash repo: commits grouped by trailing '(#N)').
4. ISI two-stage draw: 20 module pairs w.p. proportional to site weight, then
   one uniform site per drawn pair, dedup redraw; fixed seed 20260718.

Usage: <venv>/bin/python scripts/posthog_metrics.py workdir/posthog \
    data/module-maps/posthog.json <graphdir-with-import_sites.json>
"""
import ast
import datetime
import json
import os
import random
import re
import subprocess
import sys
from collections import defaultdict

EXCLUDE_PARTS = {
    "tests", "test", "__tests__", "fixtures", "test_fixtures", "testdata",
    "mocks", "__mocks__", "e2e", "evals", "eval_harness", "migrations",
}


def main():
    repo, map_path, gdir = sys.argv[1], sys.argv[2], sys.argv[3]
    mm = json.load(open(map_path))
    named = sorted(mm["modules"], key=len, reverse=True)

    def assign(relpath):
        dotted = relpath[:-3].replace("/", ".")
        for m in named:
            if dotted == m or dotted.startswith(m + "."):
                return m
        return None

    # 1. public-surface proxy
    surface = defaultdict(int)
    for root in ("posthog", "ee", "products", "common"):
        for dirpath, dirnames, filenames in os.walk(os.path.join(repo, root)):
            rel = os.path.relpath(dirpath, repo)
            parts = rel.split(os.sep)
            if any(p in EXCLUDE_PARTS or p == "__pycache__" for p in parts):
                dirnames[:] = []
                continue
            for f in filenames:
                if not f.endswith(".py") or f.startswith("test_") or f == "conftest.py":
                    continue
                relf = os.path.join(rel, f)
                mod = assign(relf)
                if not mod:
                    continue
                try:
                    tree = ast.parse(open(os.path.join(repo, relf), "rb").read())
                except (SyntaxError, ValueError):
                    continue
                for node in tree.body:
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef,
                                         ast.ClassDef)) and not node.name.startswith("_"):
                        surface[mod] += 1
    vals = [surface.get(m, 0) for m in mm["modules"]]
    cc = max(vals) / (sum(vals) / len(vals))
    surf_sorted = sorted(surface.items(), key=lambda kv: -kv[1])

    # 2. api_boundary_ratio over products.* targets
    sites = json.load(open(f"{gdir}/import_sites.json"))
    prod_sites = [s for s in sites if s["pair"][1].startswith("products.")]
    facade_re = re.compile(r"^products\.[a-z0-9_]+\.backend\.facade(\.|$)")
    hits = [s for s in prod_sites if facade_re.match(s["imported"])]
    ratio = len(hits) / len(prod_sites) if prod_sites else None

    # 3. per-PR aggregated CCI
    import fnmatch
    modules = mm["modules"]
    cache = {}

    def match_module(p):
        if p in cache:
            return cache[p]
        r = None
        for name, globs in modules.items():
            if any(fnmatch.fnmatch(p, g) for g in globs):
                r = name
                break
        cache[p] = r
        return r

    proc = subprocess.Popen(
        ["git", "log", "--name-only", "--no-renames", "--no-merges",
         "--pretty=format:@%H|%cI|%an|%ae|%s"],
        cwd=repo, stdout=subprocess.PIPE, text=True)
    bot_re = re.compile(r"\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|posthog-bot", re.I)
    pr_re = re.compile(r"\(#(\d+)\)\s*$")
    commits = []
    cur = None
    for line in proc.stdout:
        line = line.rstrip("\n")
        if line.startswith("@"):
            sha, date, an, ae, subj = line[1:].split("|", 4)
            cur = [date, subj, set(), an + "|" + ae]
            commits.append(cur)
        elif line.strip():
            mod = match_module(line.strip())
            if mod:
                cur[2].add(mod)
    proc.stdout.close()
    proc.wait()
    qual = [c for c in commits if c[2] and not bot_re.search(c[3])]
    prs = []  # ordered PR units, newest first
    seen = {}
    no_link = 0
    for c in qual:
        m = pr_re.search(c[1])
        if not m:
            no_link += 1
            prs.append(c[2])
            continue
        k = m.group(1)
        if k in seen:
            seen[k] |= c[2]
        else:
            seen[k] = set(c[2])
            prs.append(seen[k])

    def cci_of(units):
        n = len(units)
        return {"units": n,
                "cci": round(sum(1 for u in units if len(u) >= 2) / n, 4)} if n else None

    cutoff = datetime.date(2025, 7, 17)
    q12 = []
    for c in qual:
        if datetime.date.fromisoformat(c[0][:10]) < cutoff:
            break
        q12.append(c)
    pr12 = {}
    for c in q12:
        m = pr_re.search(c[1])
        k = m.group(1) if m else c[1]
        pr12.setdefault(k, set()).update(c[2])

    per_pr = {"n50": cci_of(prs[:50]), "n200": cci_of(prs[:200]),
              "months12": cci_of(list(pr12.values())),
              "unlinked_commits_treated_as_units": no_link}

    # 4. ISI draw
    rng = random.Random(20260718)
    by_pair = defaultdict(list)
    for s in sites:
        by_pair[tuple(s["pair"])].append(s)
    pairs = sorted(by_pair)
    weights = [len(by_pair[p]) for p in pairs]
    chosen, used = [], set()
    while len(chosen) < 20:
        p = rng.choices(pairs, weights=weights)[0]
        s = rng.choice(by_pair[p])
        key = (s["importer"], s["imported"], s["line_number"])
        if key in used:
            continue
        used.add(key)
        chosen.append(s)

    out = {
        "complexity_concentration": round(cc, 4),
        "surface_top": surf_sorted[:8],
        "surface_total": sum(vals),
        "api_boundary_ratio_products_targets": round(ratio, 4),
        "products_target_sites": len(prod_sites),
        "facade_hit_sites": len(hits),
        "all_cross_sites": len(sites),
        "per_pr_cci": per_pr,
        "isi_sample": chosen,
        "isi_seed": 20260718,
    }
    json.dump(out, open(f"{gdir}/metrics2.json", "w"), indent=1)
    print(json.dumps({k: v for k, v in out.items() if k != "isi_sample"}, indent=1))


if __name__ == "__main__":
    main()
