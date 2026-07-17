#!/usr/bin/env python3.13
"""ISI site sampler for evolutionary-architecture-by-example (all four chapters).

Repo: https://github.com/evolutionary-architecture/evolutionary-architecture-by-example
Pinned SHA: 04c3f717d96f505d8355fac517c780904982d5bd  (cloned 2026-07-17)

Two-stage design (protocol step 9), fixed seed 42: draw module pairs with
probability proportional to their type-resolved reference-site count, then one
uniform-random non-test site within the drawn pair, without replacement, up to
20 sites per chapter (census when the pool holds <= 20 sites). using-directive
sites are module-level evidence only and are excluded from the pool.

Run from lab root: python3.13 scripts/evolutionary_architecture_isi.py
Prints candidate sites + code snippets for manual Khononov-level classification
(logged in data/raw/evolutionary-architecture/chapter-<N>/isi-sample.md).
"""
import json
import random
from collections import defaultdict
from pathlib import Path

REPO = Path("workdir/evolutionary-architecture")
OUT = Path("data/raw/evolutionary-architecture")
SEED = 42

for ch in (1, 2, 3, 4):
    g = json.loads((OUT / f"chapter-{ch}" / "graph.json").read_text())
    sites = g["cross_module_sites"]
    rng = random.Random(SEED)
    by_pair = defaultdict(list)
    for s in sites:
        by_pair[(s["src"], s["dst"])].append(s)
    chosen = []
    pool = {p: list(v) for p, v in by_pair.items()}
    while len(chosen) < min(20, len(sites)) and any(pool.values()):
        pairs = [p for p in pool if pool[p]]
        weights = [len(pool[p]) for p in pairs]
        p = rng.choices(pairs, weights=weights)[0]
        s = pool[p].pop(rng.randrange(len(pool[p])))
        chosen.append(s)
    print(f"##### chapter {ch}: {len(chosen)} of {len(sites)} sites")
    for i, s in enumerate(chosen, 1):
        lines = (REPO / s["file"]).read_text(encoding="utf-8-sig").splitlines()
        lo, hi = max(0, s["line"] - 3), min(len(lines), s["line"] + 2)
        print(f"--- [{i}] {s['src']}->{s['dst']} type={s['type']} {s['file']}:{s['line']}")
        for n in range(lo, hi):
            print(f"    {n+1}: {lines[n]}")
