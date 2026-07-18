#!/usr/bin/env python3
"""ISI two-stage sample for forem/forem (protocol step 9, fixed design).

Repo: https://github.com/forem/forem.git
Pinned SHA: 37f7fa603dbf924ccdadc5862f4c46f4090ebf6e (clone date 2026-07-17)

Stage 1: draw module pairs with probability proportional to their
reference-site weight (with replacement). Stage 2: one uniform-random
non-test site within the drawn pair (sites already exclude spec/cypress by
graph scope). Duplicate sites are re-drawn (same seed stream). Seed fixed.

Usage: python3 scripts/forem_isi_sample.py --sites data/raw/forem/ref-sites.tsv \
         --n 20 --seed 42 --repo workdir/forem
"""
import argparse
import random
from collections import defaultdict


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sites", required=True)
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--context", type=int, default=3)
    args = ap.parse_args()

    pairs = defaultdict(list)
    for line in open(args.sites):
        f = line.rstrip("\n").split("\t")
        if len(f) < 6:
            continue
        pairs[(f[0], f[1])].append(f)

    rng = random.Random(args.seed)
    keys = sorted(pairs)
    weights = [len(pairs[k]) for k in keys]
    chosen, seen = [], set()
    while len(chosen) < args.n:
        k = rng.choices(keys, weights=weights, k=1)[0]
        s = rng.choice(pairs[k])
        sid = (s[2], s[3], s[4])
        if sid in seen:
            continue
        seen.add(sid)
        chosen.append(s)

    for i, s in enumerate(chosen, 1):
        src, dst, path, line, const, snippet = s[0], s[1], s[2], int(s[3]), s[4], s[5]
        print(f"## Site {i}: {src} -> {dst} ({path} ~line {line})")
        print(f"Referenced constant: `{const}`")
        try:
            lines = open(f"{args.repo}/{path}", encoding="utf-8",
                         errors="replace").read().splitlines()
            # line numbers refer to the comment-stripped/ERB-extracted text;
            # locate the snippet in the real file for faithful context
            idx = next((j for j, l in enumerate(lines) if snippet[:60] in l), None)
            if idx is None:
                idx = min(line - 1, len(lines) - 1)
            lo, hi = max(0, idx - args.context), min(len(lines), idx + args.context + 1)
            print("```ruby")
            for j in range(lo, hi):
                print(f"{j+1:5d}  {lines[j]}")
            print("```")
        except OSError:
            print(f"(file unreadable; snippet: {snippet})")
        print()


if __name__ == "__main__":
    main()
