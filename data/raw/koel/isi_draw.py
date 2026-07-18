#!/usr/bin/env python3
"""ISI two-stage sample for koel/koel
(SHA 81a3ca88d727bbe51ccb4054b2a2ff3a796e19a4, cloned 2026-07-17 from
https://github.com/koel/koel.git).

Protocol step 9: draw 20 sites; stage 1 draws a module PAIR with probability
proportional to its cross-module reference-site weight, stage 2 draws one
uniform-random non-test site within the pair. Frame = cross_module_sites in
data/raw/koel/graph.json (all sites are non-test: tests/ is outside the graph
scope). Fixed seed 20260718. Run from the lab root:
    python3 data/raw/koel/isi_draw.py
"""
import json
import random
from collections import defaultdict

g = json.load(open('data/raw/koel/graph.json'))
sites = g['cross_module_sites']
by_pair = defaultdict(list)
for s in sites:
    by_pair[(s['src_module'], s['dst_module'])].append(s)

rng = random.Random(20260718)
pairs = sorted(by_pair)
weights = [len(by_pair[p]) for p in pairs]
drawn = []
seen = set()
while len(drawn) < 20:
    pair = rng.choices(pairs, weights=weights)[0]
    site = rng.choice(by_pair[pair])
    key = (site['src_file'], site['line'], site['target'])
    if key in seen:
        continue
    seen.add(key)
    drawn.append(site)

json.dump(drawn, open('data/raw/koel/isi-drawn.json', 'w'), indent=1)
for i, s in enumerate(drawn, 1):
    print(f"{i:2d}. [{s['src_module']}->{s['dst_module']}] "
          f"{s['src_file']}:{s['line']}  {s['target']}")
