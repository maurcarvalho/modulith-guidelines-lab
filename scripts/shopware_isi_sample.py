#!/usr/bin/env python3
"""ISI two-stage sampler for shopware/shopware (protocol step 9).

Stage 1: draw module pairs with probability proportional to their
cross-module reference-site weight (with replacement, 20 draws).
Stage 2: one uniform-random non-test site within the drawn pair
(sites de-duplicated across draws; redraw on collision, max 200 attempts).

Input: data/raw/shopware/cross_sites.csv (from scripts/shopware_graph.py).
Seed: 42 (recorded in data/raw/shopware/commands.sh).
Output: sampled sites with +-6-line snippets, JSON on stdout.
"""
import csv
import json
import random
import sys
from collections import defaultdict

SITES = "data/raw/shopware/cross_sites.csv"
REPO = "workdir/shopware"

rows = [r for r in csv.reader(open(SITES))][1:]
pairs = defaultdict(list)
for r in rows:
    pairs[(r[2], r[3])].append(r)

rng = random.Random(42)
pair_keys = sorted(pairs)
weights = [len(pairs[k]) for k in pair_keys]

picked, seen = [], set()
attempts = 0
while len(picked) < 20 and attempts < 200:
    attempts += 1
    k = rng.choices(pair_keys, weights=weights, k=1)[0]
    site = rng.choice(pairs[k])
    key = (site[0], site[1])
    if key in seen:
        continue
    seen.add(key)
    try:
        lines = open(f"{REPO}/{site[0]}", encoding="utf-8", errors="replace").read().split("\n")
    except OSError:
        continue
    ln = int(site[1])
    snippet = "\n".join(lines[max(0, ln - 4):ln + 6])
    picked.append({
        "file": site[0], "line": ln, "pair": f"{site[2]} -> {site[3]}",
        "target": site[4], "target_surface": site[5], "snippet": snippet,
    })
json.dump({"seed": 42, "site_frame": len(rows), "pair_frame": len(pair_keys),
           "sample": picked}, sys.stdout, indent=1)
