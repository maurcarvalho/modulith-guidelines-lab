#!/usr/bin/env python3
"""ISI two-stage sample draw for frappe/erpnext (protocol step 9, extension E1).

Repo: https://github.com/frappe/erpnext.git
Pinned SHA: ca5bec2b77b34c92f48eaa89ab258806c952dd3b  (clone date 2026-07-17)

Stage 1: draw 20 module pairs (with replacement) with probability proportional
to their cross-module import-site weight (data/raw/erpnext/sites.jsonl, already
non-test by the canonical exclusions). Stage 2: one uniform-random site within
each drawn pair, without replacement within a pair while sites remain.
Seed: 20261118.

Run from lab root: python3.13 scripts/erpnext_isi_sample.py > data/raw/erpnext/isi-drawn.json
"""
import json
import random
from collections import defaultdict

SEED = 20261118
by_pair = defaultdict(list)
for line in open("data/raw/erpnext/sites.jsonl"):
    s = json.loads(line)
    by_pair[s["importer_module"] + "->" + s["imported_module"]].append(s)
pairs = sorted(by_pair)
weights = [len(by_pair[p]) for p in pairs]

rng = random.Random(SEED)
used = {p: set() for p in pairs}
drawn = []
for _ in range(20):
    pair = rng.choices(pairs, weights=weights)[0]
    sites = by_pair[pair]
    avail = [i for i in range(len(sites)) if i not in used[pair]] or list(range(len(sites)))
    i = rng.choice(avail)
    used[pair].add(i)
    drawn.append({"pair": pair, "site_index": i, **sites[i]})

print(json.dumps({"repo": "frappe/erpnext", "url": "https://github.com/frappe/erpnext.git",
                  "sha": "ca5bec2b77b34c92f48eaa89ab258806c952dd3b",
                  "clone_date": "2026-07-17", "seed": SEED,
                  "total_sites": sum(weights),
                  "pair_weights": dict(zip(pairs, weights)), "sample": drawn}, indent=1))
