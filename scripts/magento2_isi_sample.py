#!/usr/bin/env python3
"""magento/magento2 giant-repo module sample + ISI two-stage site sample.

Repo: https://github.com/magento/magento2.git
Pinned SHA: 515d3dd3f21d961885d965a4dbea36c818ef0779 (clone date 2026-07-17)

Giant sampling (protocol step 10; 222 modules > 200): 10 most central modules
(total degree in the canonical actual graph) + 10 random from the remainder,
stratified by the *GraphQl companion skew (module map, screening note): the
random draw takes round(10 * graphql_share) GraphQl companions and the rest
from non-GraphQl modules. Seed: 20260718.

ISI (protocol step 9, fixed two-stage design): sampling frame = module pairs
with >= 1 cross-module use-site where at least one endpoint is in the
20-module sample; draw 20 pairs WITHOUT replacement, probability proportional
to reference-site weight, then one uniform non-test site per pair.
Sites come from data/raw/magento2/sites.json (scripts/magento2_graph.py).

Run from lab root: python3 scripts/magento2_isi_sample.py
Writes data/raw/magento2/sample.json (modules + drawn sites, for the log).
"""
import json
import random
import re

SEED = 20260718
g = json.load(open("data/raw/magento2/graph.json"))
sites = json.load(open("data/raw/magento2/sites.json"))
sites.pop("_meta", None)  # self-containment header, not a pair

deg = {}
for pair, lst in sites.items():
    s, t = pair.split("->")
    deg[s] = deg.get(s, 0) + len(lst)   # out-weight
    deg[t] = deg.get(t, 0) + len(lst)   # in-weight

# central 10 by unweighted total degree (matches graph.json top_by_degree)
central = [x["module"] for x in g["top_by_degree"][:10]]

all_modules = sorted({m for pair in sites for m in pair.split("->")})
# module universe = the 222 named modules; recover from map for completeness
mm = json.load(open("data/module-maps/magento2.json"))
universe = sorted(mm["modules"].keys())
rest = [m for m in universe if m not in central]
gql = [m for m in rest if m.endswith("GraphQl")]
non = [m for m in rest if not m.endswith("GraphQl")]
n_gql = round(10 * len(gql) / len(rest))
rng = random.Random(SEED)
random_pick = sorted(rng.sample(gql, n_gql) + rng.sample(non, 10 - n_gql))
sample_modules = central + random_pick

# ISI frame: pairs touching the sample
frame = [(p, len(lst)) for p, lst in sites.items()
         if any(m in sample_modules for m in p.split("->"))]
frame.sort()
pairs, weights = zip(*frame)
drawn = []
pool = list(frame)
for _ in range(20):
    tot = sum(w for _, w in pool)
    r = rng.uniform(0, tot)
    acc = 0
    for i, (p, w) in enumerate(pool):
        acc += w
        if r <= acc:
            drawn.append(p)
            pool.pop(i)
            break

picked_sites = []
for p in drawn:
    lst = [s for s in sites[p] if "/Test/" not in s[0]]
    f, cls = rng.choice(lst)
    picked_sites.append({"pair": p, "file": f, "imported": "Magento\\" + cls})

out = {"seed": SEED,
       "central_modules": central,
       "random_modules": random_pick,
       "graphql_share_in_rest": round(len(gql) / len(rest), 4),
       "n_graphql_drawn": n_gql,
       "isi_frame_pairs": len(frame),
       "isi_sites": picked_sites}
json.dump(out, open("data/raw/magento2/sample.json", "w"), indent=1)
print(json.dumps(out, indent=1))
