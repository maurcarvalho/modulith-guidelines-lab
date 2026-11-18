#!/usr/bin/env python3
"""ISI two-stage sample for dolibarr/dolibarr
(SHA 07db77f07132a55c943bcee6a162ce7b1b9a1d0f, cloned 2026-07-17 from
https://github.com/dolibarr/dolibarr.git).

Protocol step 9: draw 20 sites; stage 1 draws a module PAIR with probability
proportional to its cross-module reference-site weight, stage 2 draws one
uniform-random site within the pair. Frame = the cross-module sites of the
canonical graph in data/raw/dolibarr/sites.json (test/ is outside the graph
scope, so all sites are non-test; the residual Core is a partition node, so
pairs with Core are in the frame). Fixed seed 20261118, no duplicate sites.
Run from the lab root: python3 data/raw/dolibarr/isi_draw.py
"""
import json
import random
from collections import defaultdict

d = json.load(open("data/raw/dolibarr/sites.json"))
by_pair = defaultdict(list)
for s in d["sites"]:
    by_pair[(s[5], s[6])].append(s)
rng = random.Random(20261118)
pairs = sorted(by_pair)
weights = [len(by_pair[p]) for p in pairs]
drawn, seen = [], set()
while len(drawn) < 20:
    site = rng.choice(by_pair[rng.choices(pairs, weights=weights)[0]])
    if tuple(site[:4]) not in seen:
        seen.add(tuple(site[:4]))
        drawn.append(dict(zip(d["fields"], site)))
json.dump({"repo": d["repo"], "url": d["url"], "sha": d["sha"], "clone_date": d["clone_date"],
           "seed": 20261118, "frame_sites": len(d["sites"]), "frame_pairs": len(pairs), "drawn": drawn},
          open("data/raw/dolibarr/isi-drawn.json", "w"), indent=1)
for i, s in enumerate(drawn, 1):
    print(f"{i:2d}. [{s['src_module']}->{s['dst_module']}] {s['src_file']}:{s['line']} {s['kind']} {s['name']}")
