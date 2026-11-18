#!/usr/bin/env python3.13
"""pimcore/pimcore: ISI two-stage sample (protocol step 9).

Repo: https://github.com/pimcore/pimcore.git
Pinned SHA: 8c45ef1975025a63565cd4766ce259d0301581dd (clone date 2026-07-17)
Run from the lab root after scripts/pimcore_graph.py: python3.13 scripts/pimcore_isi_sample.py

Two-stage design (fixed): 20 draws of a module pair with probability proportional
to the pair's cross-module reference-site weight (with replacement), then one
uniform-random site within the drawn pair (site-level dedupe with redraw). The
mapped scope holds no test files (top-level tests/ is excluded by the map).
Fixed seed: 20261118. Writes data/raw/pimcore/isi_candidates.json and prints each
site with a context snippet for classification in data/raw/pimcore/isi-sample.md.
"""
import json
import random

data = json.load(open("data/raw/pimcore/sites.json"))
pairs = {}
for s in data["sites"]:
    pairs.setdefault((s["src_module"], s["dst_module"]), []).append(s)

rng = random.Random(20261118)
pair_list = sorted(pairs)
weights = [len(pairs[p]) for p in pair_list]

chosen, seen = [], set()
while len(chosen) < 20:
    pair = rng.choices(pair_list, weights=weights, k=1)[0]
    for _ in range(50):
        s = rng.choice(pairs[pair])
        key = (s["file"], s["line"], s["fqcn"])
        if key not in seen:
            seen.add(key)
            chosen.append(s)
            break

with open("data/raw/pimcore/isi_candidates.json", "w") as fh:
    json.dump({k: data[k] for k in ("repo", "url", "sha", "clone_date")}
              | {"seed": 20261118, "frame_sites": len(data["sites"]), "sample": chosen}, fh, indent=1)
    fh.write("\n")

for i, s in enumerate(chosen, 1):
    print(f"--- SITE {i}: {s['src_module']} -> {s['dst_module']}")
    print(f"{s['file']}:{s['line']} kind={s['kind']} target={s['fqcn']} internal={s['dst_internal']}")
    text = open("workdir/pimcore/" + s["file"], encoding="utf-8", errors="replace").read().split("\n")
    for ln in range(max(0, s["line"] - 4), min(len(text), s["line"] + 5)):
        print(f" {'>' if ln == s['line'] - 1 else ' '}{ln + 1:5d} {text[ln]}")
    print()
