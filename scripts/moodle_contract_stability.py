#!/usr/bin/env python3.13
"""moodle/moodle contract stability on the 20 sampled modules (giant sampling).

Repo: https://github.com/moodle/moodle.git
Pinned SHA: 23f47c2e4349231defd8cf56935558e41242ea8e (clone date 2026-07-17)

Surface proxy (adapter delta, no public-surface convention): the defined-symbol
surface of a module = every class/interface/trait/enum plus every top-level
function in its in-scope .php files, file-to-module by the frozen map
(longest-prefix-wins, so a nested plugin is never counted in its parent).
Stability = symbols of the previous minor release still defined in the SAME
module at the next one / symbols at the previous one, pooled over the sample.

Usage (lab root):
  python3.13 scripts/moodle_contract_stability.py workdir/moodle-tag-v5.1.0 \
      workdir/moodle-tag-v5.2.0 data/raw/moodle/sampled.json \
      data/raw/moodle/contract_stability.json
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from moodle_graph import HEADER, PhpFile, in_scope, load_map, module_of  # noqa: E402

prev_root, next_root, sampled_path, out = sys.argv[1:5]
mm, prefixes = load_map()
sampled = json.load(open(sampled_path))["sampled"]


def surface(root):
    sym = {m: set() for m in sampled}
    for d, _, fs in os.walk(root):
        for f in fs:
            rel = os.path.relpath(os.path.join(d, f), root)
            if not f.endswith(".php") or rel.startswith(".git") or not in_scope(rel, mm["exclude"]):
                continue
            m = module_of(rel, prefixes)
            if m in sym:
                pf = PhpFile(open(os.path.join(root, rel), encoding="utf-8", errors="replace").read())
                sym[m] |= {n for n, _ in pf.classes} | {n + "()" for n, _ in pf.functions}
    return sym


a, b = surface(prev_root), surface(next_root)
per, prev_total, kept_total, nc = {}, 0, 0, []
for m in sampled:
    if not a[m]:
        nc.append(m)                       # module absent (or symbol-free) at the previous tag
        continue
    kept = len(a[m] & b[m])
    per[m] = {"prev": len(a[m]), "kept": kept, "next": len(b[m]), "stability": round(kept / len(a[m]), 4)}
    prev_total += len(a[m]); kept_total += kept
res = {**HEADER, "tags": [os.path.basename(prev_root).split("tag-")[-1], os.path.basename(next_root).split("tag-")[-1]],
       "scope": "20 sampled modules (10 central + 10 stratified random, seed 20261118)",
       "prev_symbols": prev_total, "kept": kept_total,
       "contract_stability": round(kept_total / prev_total, 4),
       "mean_of_module_ratios": round(sum(v["stability"] for v in per.values()) / len(per), 4),
       "modules_nc": nc, "per_module": per}
json.dump(res, open(out, "w"), indent=1)
print(json.dumps({k: res[k] for k in ("tags", "prev_symbols", "kept", "contract_stability",
                                      "mean_of_module_ratios", "modules_nc")}))
