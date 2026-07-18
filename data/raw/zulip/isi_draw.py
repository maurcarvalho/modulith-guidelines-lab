#!/usr/bin/env python3.13
"""ISI two-stage sample draw for zulip/zulip (protocol step 9).

Repo: https://github.com/zulip/zulip.git
Pinned SHA: 7b3d58146f52c752c5d8cde3bd4e9ed0cd6daed0  (clone date 2026-07-17)

Stage 1: draw 20 module pairs (with replacement) with probability proportional
to their cross-module import-site weight from data/raw/zulip/graph.json.
Stage 2: one uniform-random non-test site within each drawn pair, without
replacement within a pair while sites remain (falls back to replacement if a
pair is drawn more often than it has sites). Seed: 20260718.

Run from lab root: python3.13 data/raw/zulip/isi_draw.py > data/raw/zulip/isi-drawn.json
"""
import json
import random

g = json.load(open("data/raw/zulip/graph.json"))
edge_sites = g["edge_sites"]
pairs = list(edge_sites)
weights = [len(edge_sites[p]) for p in pairs]

rng = random.Random(20260718)
drawn = []
used = {p: set() for p in pairs}
for _ in range(20):
    pair = rng.choices(pairs, weights=weights)[0]
    sites = edge_sites[pair]
    avail = [i for i in range(len(sites)) if i not in used[pair]] or list(range(len(sites)))
    i = rng.choice(avail)
    used[pair].add(i)
    drawn.append({"pair": pair, "site_index": i, **sites[i]})

print(json.dumps({"seed": 20260718, "total_sites": sum(weights),
                  "pair_weights": {p: len(edge_sites[p]) for p in pairs},
                  "sample": drawn}, indent=2))
