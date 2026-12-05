#!/usr/bin/env python3.13
"""joomla/joomla-cms contract stability on the 20 sampled modules (giant sampling).

Repo: https://github.com/joomla/joomla-cms.git
Pinned SHA: 32122f5d747dcf485e6c4e944a426f18b44e1fc9 (clone date 2026-07-17)

Surface proxy (adapter delta, no public-surface convention): the defined-symbol
surface of a module = every class/interface/trait/enum in its in-scope .php
files, file-to-module by the frozen map. Stability = symbols of the previous
minor release still defined in the SAME module at the next one / symbols at the
previous one, pooled over the sample (all-242-module variant alongside).

Usage (lab root):
  python3.13 scripts/joomla_contract_stability.py workdir/joomla-tag-6.0.0 \
      workdir/joomla-tag-6.1.0 data/raw/joomla/sampled.json \
      data/raw/joomla/contract_stability.json
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from joomla_graph import HEADER, RESIDUAL, load_map, module_of  # noqa: E402
from moodle_graph import PhpFile, in_scope  # noqa: E402

prev_root, next_root, sampled_path, out = sys.argv[1:5]
mm, prefixes = load_map()
sampled = json.load(open(sampled_path))["sampled"]


def surface(root):
    sym = {m: set() for m in mm["modules"]}
    for d, _, fs in os.walk(root):
        for f in fs:
            rel = os.path.relpath(os.path.join(d, f), root)
            if f.endswith(".php") and in_scope(rel, mm["exclude"]) and module_of(rel, prefixes) != RESIDUAL:
                pf = PhpFile(open(os.path.join(root, rel), encoding="utf-8", errors="replace").read())
                sym[module_of(rel, prefixes)] |= {n for n, _ in pf.classes}
    return sym


a, b = surface(prev_root), surface(next_root)


def pooled(mods):
    per = {m: {"prev": len(a[m]), "kept": len(a[m] & b[m]), "next": len(b[m])} for m in mods if a[m]}
    prev, kept = sum(v["prev"] for v in per.values()), sum(v["kept"] for v in per.values())
    return per, prev, kept, [m for m in mods if not a[m]]


per, prev, kept, nc = pooled(sampled)
_, prev_all, kept_all, nc_all = pooled(sorted(mm["modules"]))
res = {**HEADER, "tags": [os.path.basename(r).split("tag-")[-1] for r in (prev_root, next_root)],
       "scope": "20 sampled modules (10 central + 10 stratified random, seed 20261118)",
       "prev_symbols": prev, "kept": kept, "contract_stability": round(kept / prev, 4),
       "modules_without_symbols_at_prev_tag": nc, "per_module": per,
       "all_modules_variant": {"prev_symbols": prev_all, "kept": kept_all,
                               "contract_stability": round(kept_all / prev_all, 4),
                               "modules_without_symbols_at_prev_tag": len(nc_all)}}
json.dump(res, open(out, "w"), indent=1)
print(json.dumps({k: res[k] for k in res if k not in ("per_module", *HEADER)}))
