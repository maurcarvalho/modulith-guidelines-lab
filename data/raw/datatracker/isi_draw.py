#!/usr/bin/env python3
"""ISI two-stage sample for ietf-tools/datatracker (SHA
a828b395dd0c275ae2b1e9ab6ac4e0343f7708d0, cloned 2026-07-17 from
https://github.com/ietf-tools/datatracker.git).

Protocol step 9 (fixed two-stage design): draw module pairs with probability
proportional to their cross-module reference-site weight (with replacement),
then one uniform-random non-test site within the drawn pair; duplicate sites
are redrawn. Sites come from data/raw/datatracker/sites.jsonl (grimp import
sites, tests and migrations already excluded). Seed fixed below.

Run from the lab root:
    python3 data/raw/datatracker/isi_draw.py
"""
import json
import random
from collections import defaultdict

SEED = 20260718
N = 20

sites_by_pair = defaultdict(list)
for line in open("data/raw/datatracker/sites.jsonl"):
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

json.dump(drawn, open("data/raw/datatracker/isi-drawn.json", "w"), indent=1)
for i, s in enumerate(drawn, 1):
    print(f"{i:2d}. {s['importer_module']} -> {s['imported_module']}  "
          f"{s['importer_file']}:{s['line']}  {s['line_contents'].strip()}")
