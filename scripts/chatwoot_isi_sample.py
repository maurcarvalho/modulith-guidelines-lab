#!/usr/bin/env python3
"""ISI two-stage sample for chatwoot/chatwoot (protocol step 9, fixed design).

Repo: https://github.com/chatwoot/chatwoot.git
Pinned SHA: a61a8bfbc63bbfee1c981b8e80748a1bae87fde6 (clone date 2026-07-17)

Stage 1: draw module pairs with probability proportional to their
reference-site weight (with replacement). Stage 2: one uniform-random site
within the drawn pair (the frame data/raw/chatwoot/ref-sites.tsv holds no test
files: spec/ is outside graph scope). Duplicate sites are re-drawn from the same
seeded stream. Same draw stream as scripts/forem_isi_sample.py; line numbers in
the frame are real source lines (syntax-tree extraction).

Usage (lab root): python3 scripts/chatwoot_isi_sample.py [--context 6]
Writes data/raw/chatwoot/isi-drawn.json and prints the snippets.
"""
import argparse
import json
import random
from collections import defaultdict

SEED, N = 20261118, 20
ap = argparse.ArgumentParser()
ap.add_argument("--context", type=int, default=6)
args = ap.parse_args()

pairs = defaultdict(list)
for row in open("data/raw/chatwoot/ref-sites.tsv"):
    f = row.rstrip("\n").split("\t")
    pairs[(f[0], f[1])].append(f)
keys = sorted(pairs)
weights = [len(pairs[k]) for k in keys]
rng = random.Random(SEED)
drawn, seen = [], set()
while len(drawn) < N:
    k = rng.choices(keys, weights=weights, k=1)[0]
    s = rng.choice(pairs[k])
    sid = (s[2], s[3], s[4])
    if sid in seen:
        continue
    seen.add(sid)
    drawn.append({"pair": f"{s[0]}->{s[1]}", "file": s[2], "line": int(s[3]),
                  "const": s[4], "resolved": s[5], "text": s[6]})
json.dump({"seed": SEED, "n": N, "frame_sites": sum(weights), "frame_pairs": len(keys),
           "drawn": drawn}, open("data/raw/chatwoot/isi-drawn.json", "w"), indent=1)
for i, d in enumerate(drawn, 1):
    print(f"## Site {i}: {d['pair']} ({d['file']}:{d['line']}) `{d['const']}` => {d['resolved']}")
    lines = open(f"workdir/chatwoot/{d['file']}", encoding="utf-8",
                 errors="replace").read().splitlines()
    for j in range(max(0, d["line"] - 1 - args.context),
                   min(len(lines), d["line"] + args.context)):
        print(f"{j + 1:5d}{'>' if j + 1 == d['line'] else ' '} {lines[j]}")
    print()
