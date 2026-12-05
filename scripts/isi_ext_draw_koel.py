#!/usr/bin/env python3
"""ISI sample-size sensitivity draw for koel (analysis/EXTENSION-PLAN.md, E3).

Same frame and two-stage design as data/raw/koel/isi_draw.py: frame =
cross_module_sites in data/raw/koel/graph.json; stage 1 draws a module pair
with probability proportional to its reference-site count, stage 2 draws one
uniform site within the pair. New seed 20261118. The 20 sites of the frozen
sample (data/raw/koel/isi-drawn.json) are excluded.

Scan artifacts found while reading the source go in REJECTED; the loop then
keeps drawing from the same stream until 60 sites are accepted, so the
accepted prefix never changes when a rejection is added.

Run from the lab root: python3 scripts/isi_ext_draw_koel.py
Writes data/raw/koel/isi-ext-drawn.json.
"""
import json
import random
from collections import defaultdict

SEED = 20261118
N_NEW = 60
# (src_file, line, target) -> reason; see data/raw/koel/isi-sample-ext.md
REJECTED = {}

g = json.load(open('data/raw/koel/graph.json'))
key = lambda s: (s['src_file'], s['line'], s['target'])
by_pair = defaultdict(list)
for s in g['cross_module_sites']:
    by_pair[(s['src_module'], s['dst_module'])].append(s)

original = {key(s) for s in json.load(open('data/raw/koel/isi-drawn.json'))}
assert len(original) == 20

rng = random.Random(SEED)
pairs = sorted(by_pair)
weights = [len(by_pair[p]) for p in pairs]
seen = set(original)
drawn, accepted = [], 0
while accepted < N_NEW:
    pair = rng.choices(pairs, weights=weights)[0]
    site = rng.choice(by_pair[pair])
    if key(site) in seen:
        continue
    seen.add(key(site))
    reason = REJECTED.get(key(site))
    accepted += reason is None
    drawn.append(dict(site, draw=len(drawn) + 1, rejected=reason))

ok = [s for s in drawn if s['rejected'] is None]
assert len(ok) == N_NEW and not {key(s) for s in drawn} & original
assert len(drawn) - len(ok) == len(REJECTED), 'stale REJECTED entry'
json.dump(drawn, open('data/raw/koel/isi-ext-drawn.json', 'w'), indent=1)
for s in drawn:
    print(f"{s['draw']:2d}. [{s['src_module']}->{s['dst_module']}] "
          f"{s['src_file']}:{s['line']}  {s['target']}"
          + (f"  REJECTED: {s['rejected']}" if s['rejected'] else ''))
