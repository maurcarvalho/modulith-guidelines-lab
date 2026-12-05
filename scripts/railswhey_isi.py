#!/usr/bin/env python3
"""ISI site sampling for railswhey/app stages (protocol step 9, fixed two-stage design).

Pool: cross-module reference sites between NAMED modules of the stage graph
(data/raw/railswhey-app/<stage>/graph.json); sites involving the residual are
excluded (they describe the unnamespaced remainder, mostly framework base
classes). Draw: module pair with probability proportional to its remaining site
count, then one uniform-random site within the pair, without replacement, up to
20 sites; census when the pool holds 20 or fewer. Seed 42. Each drawn site is
written with 3 lines of context for classification.

Usage (from the lab root): python3.13 scripts/railswhey_isi.py 6G 7D
Writes data/raw/railswhey-app/<stage>/isi-drawn.json.
"""
import json
import os
import random
import sys

STAGES_DIR = "workdir/railswhey-stages"
RESIDUAL = "unnamespaced"

for code in sys.argv[1:]:
    g = json.load(open(f"data/raw/railswhey-app/{code}/graph.json"))
    pool = {k: list(v) for k, v in g["sites"].items() if RESIDUAL not in k.split("->")}
    rng = random.Random(42)
    total = sum(len(v) for v in pool.values())
    drawn = []
    if total <= 20:
        drawn = [dict(s, pair=k) for k in sorted(pool) for s in pool[k]]
    else:
        while len(drawn) < 20:
            pairs = sorted(k for k in pool if pool[k])
            k = rng.choices(pairs, weights=[len(pool[p]) for p in pairs])[0]
            s = pool[k].pop(rng.randrange(len(pool[k])))
            drawn.append(dict(s, pair=k))
    for s in drawn:
        lines = open(os.path.join(STAGES_DIR, g["stage"], s["file"]), encoding="utf-8").read().splitlines()
        lo, hi = max(0, s["line"] - 4), min(len(lines), s["line"] + 3)
        s["context"] = "\n".join(f"{i + 1}: {lines[i]}" for i in range(lo, hi))
    out = {"stage": g["stage"], "seed": 42, "pool_sites": total,
           "pool_pairs": {k: len(v) + sum(1 for d in drawn if d["pair"] == k) for k, v in pool.items()} if total > 20
           else {k: len(v) for k, v in pool.items()},
           "census": total <= 20, "drawn": drawn}
    with open(f"data/raw/railswhey-app/{code}/isi-drawn.json", "w") as fh:
        json.dump(out, fh, indent=1)
        fh.write("\n")
    print(code, "pool", total, "drawn", len(drawn), file=sys.stderr)
