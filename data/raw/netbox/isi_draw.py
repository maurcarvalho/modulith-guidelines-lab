#!/usr/bin/env python3
"""ISI two-stage sample for netbox-community/netbox (SHA
5d05fcc9832b6e039c174ab8afbaa2a9b1ad3579, cloned 2026-07-17 from
https://github.com/netbox-community/netbox.git). Held-out replication (E1).

Protocol step 9 (fixed two-stage design): draw module pairs with probability
proportional to their cross-module reference-site weight (with replacement),
then one uniform-random non-test site within the drawn pair; duplicate sites
are redrawn. Sites come from data/raw/netbox/sites.jsonl (grimp import sites;
tests/ and migrations/ already excluded at graph build). Seed fixed below.

Run from the lab root:
    python3.13 data/raw/netbox/isi_draw.py
"""
import json
import random
from collections import defaultdict

SEED = 20261118
N = 20

sites_by_pair = defaultdict(list)
for line in open("data/raw/netbox/sites.jsonl"):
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

json.dump(drawn, open("data/raw/netbox/isi-drawn.json", "w"), indent=1)
for i, s in enumerate(drawn, 1):
    print(f"{i:2d}. {s['importer_module']} -> {s['imported_module']}  "
          f"{s['importer_file']}:{s['line']}  {s['line_contents'].strip()}")
