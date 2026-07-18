#!/usr/bin/env python3
# outline/outline ISI two-stage draw (protocol step 9). Seed 20260718.
# Repo: https://github.com/outline/outline.git @ 452961ee6b48e42a79c88307683276e74169dbfe (cloned 2026-07-17)
# Stage 1: module pair with probability proportional to reference-site weight;
# Stage 2: uniform non-test site within the drawn pair. Run from the lab root.
import json, random
sites = [json.loads(l) for l in open('data/raw/outline/sites.jsonl')]
pairs = {}
for s in sites:
    pairs.setdefault((s["from"], s["to"]), []).append(s)
rng = random.Random(20260718)
keys = sorted(pairs); weights = [len(pairs[k]) for k in keys]
drawn = []; seen = set()
while len(drawn) < 20 and len(seen) < len(sites):
    k = rng.choices(keys, weights=weights)[0]
    s = rng.choice(pairs[k])
    sid = (s["file"], s["line"])
    if sid in seen:
        continue
    seen.add(sid); drawn.append(s)
json.dump(drawn, open('data/raw/outline/isi-drawn.json', 'w'), indent=2)
for i, s in enumerate(drawn, 1):
    print(i, s["from"], "->", s["to"], f'{s["file"]}:{s["line"]}', s["spec"])
