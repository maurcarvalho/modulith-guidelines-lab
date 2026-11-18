#!/usr/bin/env python3
"""ISI sample-size sensitivity (analysis/EXTENSION-PLAN.md E3): posthog draw.

Same two-stage design as the frozen 20-site sample (scripts/posthog_metrics.py):
module pair with probability proportional to its cross-module import-site
weight, then one uniform site within the pair. Frame =
data/raw/posthog/import_sites.json (tests/evals/migrations excluded upstream).
New seed 20261118; sites in the frozen sample (metrics2.json isi_sample) and
sites already drawn are redrawn.

Output: data/raw/posthog/isi_ext_candidates.json, an ordered stream of 80
sites. The first 60 accepted sites in stream order form the extension sample;
a site rejected at classification as a scan artifact is replaced by the next
unused stream entry, so the result does not depend on when a rejection occurs.

Run from the lab root: python3 scripts/isi_ext_draw_posthog.py
"""
import json
import random
from collections import defaultdict

SEED, STREAM = 20261118, 80
RAW = "data/raw/posthog"


def key(s):
    return (s["importer"], s["imported"], s["line_number"])


sites = json.load(open(f"{RAW}/import_sites.json"))
used = {key(s) for s in json.load(open(f"{RAW}/metrics2.json"))["isi_sample"]}
assert len(used) == 20

by_pair = defaultdict(list)
for s in sites:
    by_pair[tuple(s["pair"])].append(s)
pairs = sorted(by_pair)
weights = [len(by_pair[p]) for p in pairs]

rng = random.Random(SEED)
stream = []
while len(stream) < STREAM:
    p = rng.choices(pairs, weights=weights)[0]
    s = rng.choice(by_pair[p])
    if key(s) in used:
        continue
    used.add(key(s))
    stream.append(dict(s, id=len(stream) + 1))

assert len({key(s) for s in stream}) == STREAM
json.dump(stream, open(f"{RAW}/isi_ext_candidates.json", "w"), indent=1)
print(f"posthog: {len(sites)} frame sites, {len(pairs)} pairs, stream {len(stream)}")
