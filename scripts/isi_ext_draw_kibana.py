#!/usr/bin/env python3
"""ISI sample-size sensitivity (analysis/EXTENSION-PLAN.md E3): kibana draw.

Same frame and two-stage design as the frozen 20-site sample
(scripts/kibana_sampled.py): module pairs incident to the 20 sampled modules
of data/raw/kibana/sampled.json, pair drawn with probability proportional to
its reference-site weight (graph.json edge_sites), then one uniform non-test
site within the pair (same grep and test filters as the original).
New seed 20261118; sites in the frozen sample (isi_candidates.json) and sites
already drawn are redrawn. Pairs are drawn with replacement (the frozen draw
kept 20 distinct pairs; here only sites are deduplicated, per E3).

Output: data/raw/kibana/isi_ext_candidates.json = {"stream": [...],
"empty_pair_draws": [...]}. The stream is 80 ordered sites; the first 60
accepted sites in stream order form the extension sample, and a site rejected
at classification as a scan artifact is replaced by the next unused stream
entry. A drawn pair with no non-test grep site is logged and redrawn.

Run from the lab root: python3 scripts/isi_ext_draw_kibana.py
"""
import json
import random
import re
import subprocess

SEED, STREAM = 20261118, 80
REPO, RAW = "workdir/kibana", "data/raw/kibana"

g = json.load(open(f"{RAW}/graph.json"))
mm = json.load(open("data/module-maps/kibana.json"))
samp = json.load(open(f"{RAW}/sampled.json"))
sampled = set(samp["central_10"] + samp["random_10_stratified"])
mod_dir = {m: globs[0][:-3] for m, globs in mm["modules"].items()}
used = {(c["file"], c["line"]) for c in json.load(open(f"{RAW}/isi_candidates.json"))}
assert len(used) == 20

edges = {tuple(k.split(" -> ")): v for k, v in g["edge_sites"].items()}
inc = sorted(e for e in edges if e[0] in sampled or e[1] in sampled)
weights = [edges[e] for e in inc]

TEST_SEG = re.compile(
    r"(^|/)(test|tests|__tests__|__mocks__|__fixtures__|fixtures|mocks|e2e|cypress|"
    r"test_suites|integration_tests|storybook|\.storybook|examples|test_serverless|"
    r"ftr_e2e|plugin_functional|dev-tools|dev_docs|translations)(/|$)")
TEST_SUF = re.compile(r"\.(test|spec|stories|mock|mocks)\.(ts|tsx|js|jsx|mjs|cjs)$")

cache = {}


def pair_sites(s, t):
    if (s, t) not in cache:
        out = subprocess.run(
            ["grep", "-rn", "--include=*.ts", "--include=*.tsx", "--include=*.js",
             "--include=*.jsx", "-E", "from '%s[/']|require\\('%s" % (t, t), mod_dir[s]],
            cwd=REPO, capture_output=True, text=True, env={"LC_ALL": "C"}).stdout
        found = []
        for line in out.splitlines():
            try:
                fpath, lno, code = line.split(":", 2)
            except ValueError:
                continue
            if TEST_SEG.search(fpath) or TEST_SUF.search(fpath):
                continue
            found.append((fpath, int(lno), code.strip()))
        cache[(s, t)] = sorted(found)  # sorted: independent of grep traversal order
    return cache[(s, t)]


rng = random.Random(SEED)
stream, empty = [], []
while len(stream) < STREAM:
    s, t = rng.choices(inc, weights=weights)[0]
    found = pair_sites(s, t)
    if not found:
        empty.append("%s -> %s" % (s, t))
        continue
    f, ln, code = rng.choice(found)
    if (f, ln) in used:
        continue
    used.add((f, ln))
    stream.append({"id": len(stream) + 1, "src": s, "dst": t,
                   "file": f, "line": ln, "code": code})

assert len({(c["file"], c["line"]) for c in stream}) == STREAM
json.dump({"stream": stream, "empty_pair_draws": empty},
          open(f"{RAW}/isi_ext_candidates.json", "w"), indent=1)
print(f"kibana: {len(inc)} incident pairs, weight {sum(weights)}, "
      f"stream {len(stream)}, empty-pair draws {len(empty)}")
