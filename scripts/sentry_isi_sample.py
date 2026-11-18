#!/usr/bin/env python3.13
"""ISI two-stage sample draw for getsentry/sentry (protocol step 9).

Repo: https://github.com/getsentry/sentry
Pinned SHA: cd97a3d139ee7bbd1f8c983824435d574fd0d578 (clone 2026-07-17)

Frame: every cross-module import site of data/raw/sentry/graph_sites.json
(non-test by construction; residual pairs included, as in the other
dominant-residual repos). Stage 1: draw a module pair with probability
proportional to its site weight. Stage 2: one uniform-random site within the
drawn pair; a site already drawn is redrawn. Seed 20261118.

Usage: python3.13 scripts/sentry_isi_sample.py <graph_sites_json> <out_json> [n=20] [seed=20261118]
"""
import json
import random
import sys
from collections import defaultdict

sites_path, out_path = sys.argv[1:3]
n = int(sys.argv[3]) if len(sys.argv) > 3 else 20
seed = int(sys.argv[4]) if len(sys.argv) > 4 else 20261118

by_pair = defaultdict(list)
for s in json.load(open(sites_path)):
    by_pair[s["pair"]].append(s)
pairs = sorted(by_pair)
weights = [len(by_pair[p]) for p in pairs]
rng = random.Random(seed)
chosen, seen = [], set()
while len(chosen) < n:
    p = rng.choices(pairs, weights=weights)[0]
    s = rng.choice(by_pair[p])
    key = (s["importer"], s["line"], s["imported"])
    if key in seen:
        continue
    seen.add(key)
    chosen.append({"n": len(chosen) + 1, "pair_weight": len(by_pair[p]), **s})
json.dump({"repo": "getsentry/sentry", "sha": "cd97a3d139ee7bbd1f8c983824435d574fd0d578",
           "seed": seed, "frame_sites": sum(weights), "frame_pairs": len(pairs),
           "sample": chosen}, open(out_path, "w"), indent=1)
for s in chosen:
    print(s["n"], s["pair"], s["pair_weight"], f'{s["importer"]}:{s["line"]}', "|", s["stmt"])
