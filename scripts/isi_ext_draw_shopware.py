#!/usr/bin/env python3
"""ISI sample-size sensitivity draw for shopware (analysis/EXTENSION-PLAN.md E3).

Same two-stage design as scripts/shopware_isi_sample.py: module pair with
probability proportional to its reference-site weight in the full frame
(data/raw/shopware/cross_sites.csv), then one uniform site within the pair.
Seed 20261118. Sites of the original 20-site sample
(data/raw/shopware/isi-candidates.json) and sites already drawn are redrawn.
A draw listed in REJECTED (scan artifact, found on reading the source) is
logged and replaced by continuing the same seeded stream, so the accepted set
is the first 60 non-rejected draws of one fixed sequence.

Usage (from lab root):
  python3 scripts/isi_ext_draw_shopware.py > data/raw/shopware/isi-ext-candidates.json
"""
import csv
import json
import random
import sys
from collections import defaultdict

SEED, N = 20261118, 60
RAW = "data/raw/shopware"
# (file, line) -> reason; filled in while classifying, never by metric value
REJECTED = {}

rows = list(csv.DictReader(open(f"{RAW}/cross_sites.csv")))
pairs = defaultdict(list)
for r in rows:
    pairs[(r["src_module"], r["dst_module"])].append(r)
original = {(s["file"], s["line"]) for s in json.load(open(f"{RAW}/isi-candidates.json"))["sample"]}
assert len(original) == 20

rng = random.Random(SEED)
keys = sorted(pairs)
weights = [len(pairs[k]) for k in keys]
seen, picked, rejected, attempts = set(original), [], [], 0
while len(picked) < N:
    attempts += 1
    assert attempts < 10000, "frame exhausted"
    k = rng.choices(keys, weights=weights, k=1)[0]
    r = rng.choice(pairs[k])
    key = (r["file"], int(r["line"]))
    if key in seen:
        continue
    seen.add(key)
    site = {"file": r["file"], "line": key[1], "pair": f"{k[0]} -> {k[1]}",
            "target": r["target_fqcn"], "surface": r["surface"]}
    if key in REJECTED:
        rejected.append({**site, "reason": REJECTED[key]})
    else:
        picked.append({"id": f"E{len(picked) + 1}", **site})
assert not {(s["file"], s["line"]) for s in picked} & original
json.dump({"seed": SEED, "site_frame": len(rows), "pair_frame": len(keys),
           "excluded_original": len(original), "attempts": attempts,
           "rejected": rejected, "sample": picked}, sys.stdout, indent=1)
