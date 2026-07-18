#!/usr/bin/env python3
"""ISI two-stage sample draw for mastodon/mastodon
(SHA 9edbe4706a94daa2ad63ee3ec6f1241cc4dd0456, cloned 2026-07-17 from
https://github.com/mastodon/mastodon.git).

Protocol §9 fixed design: stage 1 draws a module pair with probability
proportional to its cross-module reference-site count (from
data/raw/mastodon/graph.json 'sites'); stage 2 draws one uniform-random
non-test site within the pair. Seed 20260718; 20 unique (pair, file, line)
draws with replacement over pairs. Run from the lab root:
    python3.13 data/raw/mastodon/isi_draw.py
"""
import json
import random

g = json.load(open("data/raw/mastodon/graph.json"))
sites = g["sites"]
rng = random.Random(20260718)
weights = {p: len(v) for p, v in sites.items()}
pairs = sorted(weights)
drawn, seen = [], set()
while len(drawn) < 20:
    pr = rng.choices(pairs, weights=[weights[p] for p in pairs], k=1)[0]
    cand = rng.choice(sites[pr])
    if cand[0].startswith("spec/") or "/spec/" in cand[0]:
        continue
    key = (pr, cand[0], cand[1])
    if key in seen:
        continue
    seen.add(key)
    drawn.append((pr, cand[0], cand[1], cand[2]))
for i, (pr, f, ln, txt) in enumerate(drawn, 1):
    print(f"{i:2d}. [{pr}] {f}:{ln}\n    {txt}")
json.dump([{"pair": pr, "file": f, "line": ln, "text": txt}
           for pr, f, ln, txt in drawn],
          open("data/raw/mastodon/isi-drawn.json", "w"), indent=1)
