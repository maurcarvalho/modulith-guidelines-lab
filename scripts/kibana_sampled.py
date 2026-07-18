#!/usr/bin/env python3
"""Kibana giant-repo sampling stage (protocol step 10) + sampled-scope metrics.

Repo: elastic/kibana
Clone URL: https://github.com/elastic/kibana.git
Pinned SHA: e637780dd067ba174b6223065da80671b96c6367
Clone date: 2026-07-17

Sampling frame: 1,230 named modules (> 200 triggers giant sampling).
- 10 most central: total unweighted degree (fan_in + fan_out) in the actual graph.
- 10 random, stratified by manifest type proportional to the frozen map's
  composition (shared-common 508, shared-browser 268, plugin 247,
  shared-server 206, core 1 -> draws 4/2/2/2), seed 20260718, drawn from
  modules not already in the central set.

Sampled-scope outputs: violations (outgoing actual edges of sampled modules
absent from the DIRECT declared graph), declared_unused, public surface per
sampled module (exported symbols of the module entrypoints), and 20 seeded ISI
candidate sites (module pairs drawn proportional to reference-site weight
among edges incident to sampled modules; one uniform non-test site per pair).

Outputs data/raw/kibana/sampled.json + isi_candidates.json. Run from lab root.
Usage: python3.13 scripts/kibana_sampled.py
"""
import json
import os
import random
import re
import subprocess
from collections import defaultdict

REPO = "workdir/kibana"
SEED = 20260718

g = json.load(open("data/raw/kibana/graph.json"))
mm = json.load(open("data/module-maps/kibana.json"))
manifests = json.load(open("data/raw/kibana/manifests_all.json"))
mtype = {r["id"]: r.get("type") for r in manifests}
mod_dir = {m: globs[0][:-3] for m, globs in mm["modules"].items()}

fi, fo = g["fan_in"], g["fan_out"]
mods = list(mm["modules"])
central = sorted(mods, key=lambda m: -(fi.get(m, 0) + fo.get(m, 0)))[:10]

rng = random.Random(SEED)
strata = {"shared-common": 4, "shared-browser": 2, "shared-server": 2, "plugin": 2}
rand = []
for t, k in strata.items():
    pool = sorted(m for m in mods if mtype.get(m) == t and m not in central)
    rand += rng.sample(pool, k)
sampled = central + rand

edges = {tuple(k.split(" -> ")): v for k, v in g["edge_sites"].items()}
declared = set(tuple(k.split(" -> ")) for k in g["declared_edges"])
optional = set(tuple(k.split(" -> ")) for k in g["optional_edges"])

out_edges = [(s, t) for (s, t) in edges if s in sampled]
viol = [(s, t) for (s, t) in out_edges if (s, t) not in declared]
guarded_viol = [e for e in viol if e in optional]
decl_unused = [(s, t) for (s, t) in declared
               if s in sampled and (s, t) not in edges]

# ---- public surface (exported symbols at module entrypoints) ----
EXPORT_DECL = re.compile(
    r"^export\s+(?:declare\s+)?(?:abstract\s+)?"
    r"(?:const|let|var|function|class|interface|type|enum)\s+([A-Za-z_$][\w$]*)", re.M)
EXPORT_BRACE = re.compile(r"^export\s+(?:type\s+)?\{([^}]*)\}", re.M | re.S)
EXPORT_STAR = re.compile(r"^export\s+\*\s+from\s+['\"]([^'\"]+)['\"]", re.M)


def entry_files(mod):
    d = mod_dir[mod]
    cands = ["index.ts", "index.tsx", "index.js",
             "public/index.ts", "server/index.ts", "common/index.ts"]
    return [os.path.join(d, c) for c in cands
            if os.path.exists(os.path.join(REPO, d, c))]


def count_exports(path, depth=0, seen=None):
    """Exported symbol count, following `export * from './x'` one level deep."""
    if seen is None:
        seen = set()
    if path in seen or depth > 2:
        return 0
    seen.add(path)
    try:
        text = open(os.path.join(REPO, path), encoding="utf-8", errors="ignore").read()
    except OSError:
        return 0
    n = len(EXPORT_DECL.findall(text))
    for m in EXPORT_BRACE.finditer(text):
        names = [x for x in m.group(1).split(",") if x.strip()]
        n += len(names)
    base = os.path.dirname(path)
    for m in EXPORT_STAR.finditer(text):
        spec = m.group(1)
        if spec.startswith("."):
            p = os.path.normpath(os.path.join(base, spec))
            for c in [p, p + ".ts", p + ".tsx", os.path.join(p, "index.ts")]:
                if os.path.exists(os.path.join(REPO, c)):
                    n += count_exports(c, depth + 1, seen)
                    break
    return n


surface = {}
for m in sampled:
    efs = entry_files(m)
    surface[m] = {"entry_files": efs, "exported_symbols": sum(count_exports(p) for p in efs)}

vals = [s["exported_symbols"] for s in surface.values() if s["exported_symbols"] > 0]
cc = max(vals) / (sum(vals) / len(vals)) if vals else None

# ---- ISI candidate sites (two-stage seeded draw) ----
inc_edges = [(e, edges[e]) for e in edges if e[0] in sampled or e[1] in sampled]
rng2 = random.Random(SEED + 1)
pair_draws = rng2.choices([e for e, _ in inc_edges],
                          weights=[w for _, w in inc_edges], k=40)
# dedupe preserving order until 20 distinct pairs
pairs = []
for p in pair_draws:
    if p not in pairs:
        pairs.append(p)
pairs = pairs[:20]

TEST_SEG = re.compile(
    r"(^|/)(test|tests|__tests__|__mocks__|__fixtures__|fixtures|mocks|e2e|cypress|"
    r"test_suites|integration_tests|storybook|\.storybook|examples|test_serverless|"
    r"ftr_e2e|plugin_functional|dev-tools|dev_docs|translations)(/|$)")
TEST_SUF = re.compile(r"\.(test|spec|stories|mock|mocks)\.(ts|tsx|js|jsx|mjs|cjs)$")

candidates = []
for (s, t) in pairs:
    d = mod_dir[s]
    rgout = subprocess.run(
        ["grep", "-rn", "--include=*.ts", "--include=*.tsx", "--include=*.js",
         "--include=*.jsx", "-E", "from '%s[/']|require\\('%s" % (t, t), d],
        cwd=REPO, capture_output=True, text=True).stdout
    sites = []
    for line in rgout.splitlines():
        try:
            fpath, lno, code = line.split(":", 2)
        except ValueError:
            continue
        if TEST_SEG.search(fpath) or TEST_SUF.search(fpath):
            continue
        sites.append((fpath, int(lno), code.strip()))
    if not sites:
        continue
    f, ln, code = rng2.choice(sites)
    candidates.append({"src": s, "dst": t, "file": f, "line": ln, "code": code})

json.dump({
    "seed": SEED,
    "central_10": central,
    "random_10_stratified": rand,
    "strata": strata,
    "sampled_out_edges": len(out_edges),
    "sampled_violations": ["%s -> %s" % e for e in viol],
    "sampled_guarded_violations": ["%s -> %s" % e for e in guarded_viol],
    "sampled_declared_unused": len(decl_unused),
    "sampled_declared_out": len([e for e in declared if e[0] in sampled]),
    "public_surface": surface,
    "complexity_concentration_sampled": round(cc, 4) if cc else None,
}, open("data/raw/kibana/sampled.json", "w"), indent=1)
json.dump(candidates, open("data/raw/kibana/isi_candidates.json", "w"), indent=1)
print(json.dumps({"central": central, "random": rand,
                  "out_edges": len(out_edges), "violations": len(viol),
                  "declared_unused": len(decl_unused), "cc": cc,
                  "isi_candidates": len(candidates)}, indent=1))
