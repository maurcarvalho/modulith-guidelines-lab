#!/usr/bin/env python3
"""calcom/cal.com: ISI two-stage sample (protocol step 9).

Repo: https://github.com/calcom/cal.com.git
Pinned SHA: f00434927386c9ecdcbd7e6c5f82d22044a245bc
Clone date: 2026-07-17

Stage 1: draw a module pair with probability proportional to its cross-module
reference-site count (with replacement, seed 20261118).
Stage 2: one uniform-random site inside the drawn pair, without replacement;
an exhausted pair is redrawn. Sites come from data/raw/calcom/sites.jsonl
(scripts/calcom_graph.py); its scope excludes tests, stories, and generated
files, so every site is non-test by construction.

Output: the 20 drawn sites as JSON, each with the import statement and the
lines of the importing file that use the imported names.

Usage (from the lab root):
  python3 scripts/calcom_isi_sample.py > data/raw/calcom/isi-drawn.json
"""
import json
import random
import re
from collections import defaultdict

SEED, N = 20261118, 20
pairs = defaultdict(list)
for line in open("data/raw/calcom/sites.jsonl"):
    s = json.loads(line)
    pairs[(s["from"], s["to"])].append(s)
keys = sorted(pairs)
weights = [len(pairs[k]) for k in keys]
rng = random.Random(SEED)
drawn, taken = [], set()
while len(drawn) < N:
    k = rng.choices(keys, weights=weights, k=1)[0]
    avail = [s for s in pairs[k] if (s["src"], s["line"], s["spec"]) not in taken]
    if not avail:
        continue
    s = rng.choice(avail)
    taken.add((s["src"], s["line"], s["spec"]))
    lines = open("workdir/calcom/" + s["src"], encoding="utf-8", errors="replace").read().split("\n")
    i = s["line"] - 1
    start = i
    while start > 0 and not re.match(r"\s*(import|export|const|let|var|await|return|\w+\s*[=:(])", lines[start]):
        start -= 1
    stmt = "\n".join(lines[start:i + 1])
    names = set(re.findall(r"[A-Za-z_$][\w$]*", re.sub(r"[\"'][^\"']*[\"']", "", stmt))) - {
        "import", "export", "from", "type", "as", "const", "await", "default", "require", "return"}
    uses = [(n + 1, l.strip()[:200]) for n, l in enumerate(lines)
            if not start <= n <= i and any(re.search(r"\b%s\b" % re.escape(x), l) for x in names)][:8]
    drawn.append({"n": len(drawn) + 1, "pair": "%s -> %s" % k, "pair_sites": len(pairs[k]),
                  "src": s["src"], "line": s["line"], "spec": s["spec"], "target": s["target"],
                  "type_only": s["type_only"], "statement": stmt, "uses": uses})
print(json.dumps({"seed": SEED, "total_sites": sum(weights), "pairs": len(keys), "sites": drawn}, indent=1))
