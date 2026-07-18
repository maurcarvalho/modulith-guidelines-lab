#!/usr/bin/env python3
"""apache/ofbiz-framework: seeded two-stage ISI sample + load-order variant.

Repo: https://github.com/apache/ofbiz-framework.git
Pinned SHA: 2bc6eefafc91857d2de72c968e1b197790f5451d (clone date 2026-07-17)

Stage 1: draw module pairs with probability proportional to reference-site
weight; the site pool is the UNION of (a) cross-component import sites from
graph.json and (b) resolved cross-component string-channel sites from
channel-sites-pool.json (service names, entity names, component:// URLs).
Sampling from the union is a logged decision: in OFBiz the string channels
carry more cross-component traffic than imports (9,193 vs 7,197 sites), and an
import-only sample would miss the platform's canonical integration mechanism.
Channel sites are still never merged into edges_actual.
Stage 2: one uniform-random non-test site within the drawn pair.
Seed: 20260718 (recorded in commands.sh).

Also computes the load-order declared-graph VARIANT (deferred decision from
screening): component-load.xml order interpreted permissively as "a component
may reference any component loaded before it" (framework/*, then
applications/*, themes auto-discovered last); actual import edges pointing
from an earlier-loaded component to a later-loaded one are order inversions.
This is recorded separately in metrics.json; edges_declared stays n/c.

Usage (from lab root):
  python3 scripts/ofbiz_isi_sample.py --seed 20260718
"""
import argparse
import json
import random
from pathlib import Path

RAW = Path("data/raw/ofbiz-framework")

FRAMEWORK_ORDER = ["base", "entity", "security", "datafile", "minilang", "common",
                   "service", "catalina", "entityext", "webapp", "widget",
                   "testtools", "webtools", "rest-api"]
APPLICATION_ORDER = ["datamodel", "party", "securityext", "content", "workeffort",
                     "product", "manufacturing", "accounting", "humanres", "order",
                     "marketing", "commonext"]
THEMES = ["bluelight", "common-theme", "flatgrey", "helveticus", "rainbowstone",
          "tomahawk"]
LOAD_ORDER = FRAMEWORK_ORDER + APPLICATION_ORDER + THEMES


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=20260718)
    ap.add_argument("--n", type=int, default=20)
    args = ap.parse_args()

    graph = json.loads((RAW / "graph.json").read_text())
    chan_pool = json.loads((RAW / "channel-sites-pool.json").read_text())

    pool = {}  # "src->dst" -> [(rel, ref)]
    for pair, sites in graph["isi_pair_sites"].items():
        pool.setdefault(pair, []).extend(("import", r, i) for r, i in sites)
    for pair, sites in chan_pool.items():
        pool.setdefault(pair, []).extend(("channel", r, i) for r, i in sites)
    # drop pairs involving the residual (not a designed module) and test sites
    def ok(site):
        return "/src/test/" not in site[1] and "/testdef/" not in site[1]
    pool = {p: [s for s in v if ok(s)] for p, v in pool.items()
            if not (p.startswith("root->") or p.endswith("->root"))}
    pool = {p: v for p, v in pool.items() if v}

    rng = random.Random(args.seed)
    pairs = sorted(pool)
    weights = [len(pool[p]) for p in pairs]
    draws = []
    for k in range(args.n):
        pair = rng.choices(pairs, weights=weights, k=1)[0]
        kind, rel, ref = rng.choice(pool[pair])
        draws.append({"n": k + 1, "pair": pair, "kind": kind, "file": rel,
                      "ref": ref})
    (RAW / "isi-draw.json").write_text(json.dumps(
        {"seed": args.seed, "total_sites": sum(weights),
         "pairs_in_frame": len(pairs), "draws": draws}, indent=1))
    print(json.dumps(draws, indent=1))

    # ---- load-order variant ----
    rank = {m: i for i, m in enumerate(LOAD_ORDER)}
    inversions = []
    for e in graph["edges"]:
        s, d = e["src"], e["dst"]
        if s in rank and d in rank and rank[s] < rank[d]:
            inversions.append({"src": s, "dst": d, "sites": e["sites"]})
    variant = {
        "interpretation": "component-load.xml order, permissive: edges to any "
                          "earlier-loaded component allowed; framework tier loads "
                          "before applications tier, themes auto-discovered last",
        "load_order": LOAD_ORDER,
        "import_edges_total": graph["edge_count"],
        "order_inversions": len(inversions),
        "order_inversion_sites": sum(i["sites"] for i in inversions),
        "inversion_edges": sorted(inversions, key=lambda x: -x["sites"]),
    }
    (RAW / "load-order-variant.json").write_text(json.dumps(variant, indent=1))
    print("\nload-order inversions:", len(inversions), "of", graph["edge_count"],
          "edges;", variant["order_inversion_sites"], "sites")


if __name__ == "__main__":
    main()
