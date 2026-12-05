#!/usr/bin/env python3
"""ISI two-stage sample for saleor/saleor (SHA
5656e26e190fd42a022145591e01edec264ae398, cloned 2026-07-17 from
https://github.com/saleor/saleor.git).

Protocol step 9 (fixed two-stage design): draw module pairs with probability
proportional to their cross-module reference-site weight (with replacement),
then one uniform-random non-test site within the drawn pair; duplicate sites
are redrawn. Sites come from data/raw/saleor/sites.jsonl (grimp import
sites, tests already excluded per the frozen map; migrations are kept by the map). Seed fixed below.

Run from the lab root:
    python3 data/raw/saleor/isi_draw.py
"""
import json
import random
from collections import defaultdict

SEED = 20261118
N = 20

sites_by_pair = defaultdict(list)
for line in open("data/raw/saleor/sites.jsonl"):
    s = json.loads(line)
    sites_by_pair[(s["importer_module"], s["imported_module"])].append(s)

pairs = sorted(sites_by_pair)
weights = [len(sites_by_pair[p]) for p in pairs]

rng = random.Random(SEED)
drawn, seen = [], set()
while len(drawn) < N:
    pair = rng.choices(pairs, weights=weights, k=1)[0]
    site = rng.choice(sites_by_pair[pair])
    key = (site["importer_file"], site["line"], site["imported"])
    if key in seen:
        continue
    seen.add(key)
    drawn.append(site)

json.dump(drawn, open("data/raw/saleor/isi-drawn.json", "w"), indent=1)
for i, s in enumerate(drawn, 1):
    print(f"{i:2d}. {s['importer_module']} -> {s['imported_module']}  "
          f"{s['importer_file']}:{s['line']}  {s['line_contents'].strip()}")
