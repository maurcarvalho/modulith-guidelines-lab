#!/usr/bin/env python3
"""Sylius/Sylius — ISI two-stage sample (protocol step 9).

Repo: https://github.com/Sylius/Sylius.git
Pinned SHA: 9ab28ca4b5ad5797216fe14e72e4d6cfe29c3fdb (clone date 2026-07-17)
Run from the lab root after scripts/sylius_graph.py: python3 scripts/sylius_isi_sample.py

Two-stage design (fixed): 20 draws of a module pair with probability proportional
to the pair's cross-module reference-site weight (with replacement), then one
uniform-random non-test site within the drawn pair (site-level dedupe with redraw).
Fixed seed: 20260718. Prints each sampled site with a context snippet for
classification in data/raw/sylius/isi-sample.md.
"""
import json
import random

sites = json.load(open("data/raw/sylius/sites.json"))
pairs = {}
for s in sites:
    pairs.setdefault((s["src_module"], s["dst_module"]), []).append(s)

rng = random.Random(20260718)
pair_list = sorted(pairs.keys())
weights = [len(pairs[p]) for p in pair_list]

chosen = []
seen = set()
while len(chosen) < 20:
    pair = rng.choices(pair_list, weights=weights, k=1)[0]
    cands = pairs[pair]
    for _ in range(50):
        s = rng.choice(cands)
        key = (s["file"], s["line"], s["fqcn"])
        if key not in seen:
            seen.add(key)
            chosen.append(s)
            break

for i, s in enumerate(chosen, 1):
    print(f"--- SITE {i}: {s['src_module']} -> {s['dst_module']}")
    print(f"{s['file']}:{s['line']}  target={s['fqcn']}  interface={s['is_interface']}")
    text = open("workdir/sylius/" + s["file"], encoding="utf-8", errors="replace").read().split("\n")
    lo = max(0, s["line"] - 3)
    hi = min(len(text), s["line"] + 4)
    for ln in range(lo, hi):
        mark = ">" if ln == s["line"] - 1 else " "
        print(f" {mark}{ln+1:5d} {text[ln]}")
    print()
