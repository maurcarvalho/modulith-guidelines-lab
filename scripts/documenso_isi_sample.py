#!/usr/bin/env python3
"""documenso/documenso: ISI two-stage sample (protocol step 9).

Repo: https://github.com/documenso/documenso.git
Pinned SHA: 40472bc26c1a78f4c77507e967253a0b2a68d3e7
Clone date: 2026-07-17

Stage 1: draw module pairs with probability proportional to their cross-module
import-site weight (with replacement, 20 draws, fixed seed 20260718).
Stage 2: one uniform-random non-test site within each drawn pair (without
replacement inside a pair; if a pair's sites are exhausted, redraw).
Site = one file-level cross-module import (from the dependency-cruiser graphs,
including unresolved-but-prefix-mapped @documenso/prisma generated imports).
Output: TSV of sampled sites (classification added manually in
data/raw/documenso/isi-sample.md). Stdlib-only; python 3.9+.
"""
import fnmatch
import json
import random
from collections import defaultdict

SEED = 20260718
RAW = "data/raw/documenso"
mm = json.load(open("data/module-maps/documenso.json"))
MODULES = mm["modules"]
MOD_DIRS = {
    "remix": "apps/remix", "openpage-api": "apps/openpage-api",
    "api": "packages/api", "auth": "packages/auth", "ee": "packages/ee",
    "email": "packages/email", "lib": "packages/lib", "prisma": "packages/prisma",
    "signing": "packages/signing", "trpc": "packages/trpc", "ui": "packages/ui",
}
PKGNAME = {m: "@documenso/" + d.split("/")[1] if d.startswith("packages/") else "@documenso/" + m
           for m, d in MOD_DIRS.items()}
NAME2MOD = {v: k for k, v in PKGNAME.items()}


def file_module(path):
    for name, globs in MODULES.items():
        for g in globs:
            if fnmatch.fnmatch(path, g):
                return name
    return None


sites = defaultdict(list)  # (srcmod, dstmod) -> [(srcfile, specifier)]
seen = set()
for part in ("remix", "openpage", "packages"):
    d = json.load(open(RAW + "/depcruise-%s.json" % part))
    for m in d["modules"]:
        src = m["source"]
        sm = file_module(src)
        if sm is None:
            continue
        for dep in m["dependencies"]:
            spec = dep["module"]
            if dep.get("couldNotResolve"):
                pkg = "/".join(spec.split("/")[:2]) if spec.startswith("@documenso/") else None
                tm = NAME2MOD.get(pkg)
            else:
                tm = file_module(dep["resolved"])
            if tm is None or tm == sm:
                continue
            key = (src, spec)
            if key in seen:
                continue
            seen.add(key)
            sites[(sm, tm)].append((src, spec))

rng = random.Random(SEED)
pairs = sorted(sites)
weights = [len(sites[p]) for p in pairs]
sampled = []
taken = set()
while len(sampled) < 20:
    pair = rng.choices(pairs, weights=weights, k=1)[0]
    avail = [s for s in sites[pair] if s not in taken]
    if not avail:
        continue
    site = rng.choice(avail)
    taken.add(site)
    sampled.append((pair, site))

print("seed=%d total_sites=%d pairs=%d" % (SEED, sum(weights), len(pairs)))
for i, ((sm, tm), (src, spec)) in enumerate(sampled, 1):
    print("%02d\t%s->%s\t%s\t%s" % (i, sm, tm, src, spec))
