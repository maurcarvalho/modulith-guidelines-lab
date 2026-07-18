#!/usr/bin/env python3
"""ISI two-stage sample for keycloak/keycloak (protocol step 9).

Stage 1: draw module pairs with probability proportional to their
cross-module reference-site weight (from data/raw/keycloak/graph.json).
Stage 2: one uniform-random non-test site within the drawn pair.
Pairs may repeat (draws are with replacement over the pair mass), sites are
deduplicated. Fixed seed. Prints the sampled sites with a code snippet
around the reference for classification logging.

Usage: python3 scripts/keycloak_isi_sample.py --repo workdir/keycloak \
    --graph data/raw/keycloak/graph.json --n 20 --seed 20260718
"""
import argparse
import json
import random
from collections import defaultdict
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--graph", required=True)
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--seed", type=int, default=20260718)
    args = ap.parse_args()

    g = json.loads(Path(args.graph).read_text())
    sites = g["cross_module_sites"]  # all main-source (no test sites in graph)
    by_pair = defaultdict(list)
    for s in sites:
        by_pair[(s["src_mod"], s["dst_mod"])].append(s)

    rng = random.Random(args.seed)
    pairs = sorted(by_pair)
    weights = [len(by_pair[p]) for p in pairs]
    picked = []
    seen = set()
    while len(picked) < args.n:
        pair = rng.choices(pairs, weights=weights, k=1)[0]
        site = rng.choice(by_pair[pair])
        key = (site["src_file"], site["ref"])
        if key in seen:
            continue
        seen.add(key)
        picked.append(site)

    repo = Path(args.repo)
    out = []
    for i, s in enumerate(picked, 1):
        text = (repo / s["src_file"]).read_text(errors="replace").splitlines()
        # find first usage line of the simple name (not the import line)
        simple = s["ref"].rsplit(".", 1)[1]
        usage = None
        for ln, line in enumerate(text):
            if simple in line and not line.strip().startswith("import "):
                usage = ln
                break
        lo = max(0, (usage or 0) - 3)
        hi = min(len(text), (usage or 0) + 4)
        snippet = "\n".join("%4d| %s" % (ln + 1, text[ln]) for ln in range(lo, hi))
        out.append({"i": i, "pair": [s["src_mod"], s["dst_mod"]],
                    "kind": s["kind"], "src_file": s["src_file"],
                    "ref": s["ref"], "snippet": snippet})
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
