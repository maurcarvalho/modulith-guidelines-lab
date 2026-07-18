#!/usr/bin/env python3
"""ISI site sampler for TryGhost/Ghost (protocol §9 two-stage design).

Self-contained subject reference:
  Repo: TryGhost/Ghost  https://github.com/TryGhost/Ghost.git
  Pinned SHA: 6e15b9d5bcceffcfef78e488f30692ce370ba928  (clone date 2026-07-17)

Stage 1: draw module pairs with probability proportional to their cross-module
reference-site weight (from data/raw/ghost/graph.json, tests already excluded
by the module-map exclusion list). Stage 2: one uniform-random site within the
drawn pair. Draw until 20 unique sites (or exhaustion). Fixed seed recorded
here and in commands.sh. Prints each site with a code-context excerpt for
classification in data/raw/ghost/isi-sample.md.

Usage:
  python3 scripts/ghost_isi_sample.py --graph data/raw/ghost/graph.json \
      --repo workdir/ghost --seed 20260718 --n 20
"""
import argparse
import json
import os
import random


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--graph", required=True)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--seed", type=int, default=20260718)
    ap.add_argument("--n", type=int, default=20)
    args = ap.parse_args()

    g = json.load(open(args.graph))
    pairs = [((e["from"], e["to"]), e["site_list"]) for e in g["actual_edges"]]
    weights = [len(s) for _, s in pairs]
    rng = random.Random(args.seed)
    chosen = []
    seen = set()
    guard = 0
    while len(chosen) < args.n and guard < 10000:
        guard += 1
        (pair, sites) = rng.choices(pairs, weights=weights, k=1)[0]
        site = rng.choice(sites)
        key = (site[0], site[1])
        if key in seen:
            continue
        seen.add(key)
        chosen.append((pair, site))
    for i, ((a, b), (f, line, spec, kind)) in enumerate(chosen, 1):
        print(f"### Site {i}: {a} -> {b}  [{kind}]")
        print(f"{f}:{line}  spec: {spec}")
        try:
            lines = open(os.path.join(args.repo, f), encoding="utf-8",
                         errors="replace").read().splitlines()
            lo, hi = max(0, line - 3), min(len(lines), line + 4)
            for j in range(lo, hi):
                mark = ">" if j + 1 == line else " "
                print(f" {mark} {j+1}: {lines[j][:160]}")
        except OSError:
            print("  (file unreadable)")
        print()


if __name__ == "__main__":
    main()
