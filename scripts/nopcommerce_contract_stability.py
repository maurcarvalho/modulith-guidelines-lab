#!/usr/bin/env python3
"""Contract stability for nopCommerce: public top-level types per frozen-map
module at the two latest minor release tags; stability = retained / previous.

Usage: python3 scripts/nopcommerce_contract_stability.py <prev_tree> <curr_tree> \
           data/module-maps/nopcommerce.json <prev_tag> <curr_tag>
Reuses the lexer and declaration scan of scripts/nopcommerce_graph.py.
"""
import fnmatch, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nopcommerce_graph import lex_cs, declared_types

prev_root, curr_root, map_path, prev_tag, curr_tag = sys.argv[1:6]
mm = json.load(open(map_path))


def module_of(rel):
    if any(fnmatch.fnmatch(rel, g) for g in mm["exclude"]):
        return None
    for name, globs in mm["modules"].items():
        if any(fnmatch.fnmatch(rel, g) for g in globs):
            return name
    return None


def surface(root):
    out = {}
    for dp, dn, fn in os.walk(os.path.join(root, "src")):
        dn[:] = [d for d in dn if d not in ("bin", "obj", "node_modules")]
        for f in fn:
            if not f.endswith(".cs"):
                continue
            rel = os.path.relpath(os.path.join(dp, f), root).replace(os.sep, "/")
            mod = module_of(rel)
            if not mod:
                continue
            code = lex_cs(open(os.path.join(root, rel), encoding="utf-8-sig", errors="replace").read())[0]
            for name, ns, vis, _pos, _st in declared_types(code):
                if vis == "public":
                    out.setdefault(mod, set()).add(ns + "." + name)
    return out


prev, curr = surface(prev_root), surface(curr_root)
per = {}
for m in sorted(prev):
    if m in curr:
        per[m] = {"prev": len(prev[m]), "retained": len(prev[m] & curr[m]), "curr": len(curr[m])}
residual = mm.get("residual")


def pooled(mods):
    p = sum(per[m]["prev"] for m in mods)
    return {"prev": p, "retained": sum(per[m]["retained"] for m in mods),
            "stability": round(sum(per[m]["retained"] for m in mods) / p, 4) if p else None}


res = {
    "_meta": {"repo": mm["repo"], "url": mm["url"], "sha": mm["sha"], "clone_date": mm["clone_date"],
              "script": "scripts/nopcommerce_contract_stability.py"},
    "tags": [prev_tag, curr_tag],
    "surface_definition": "public top-level C# types (namespace-qualified), per frozen-map module",
    "modules_at_both_tags": len(per),
    "modules_only_prev": sorted(set(prev) - set(curr)),
    "modules_only_curr": sorted(set(curr) - set(prev)),
    "all_map_modules": pooled(list(per)),
    "named_modules_only": pooled([m for m in per if m != residual]),
    "residual_core_only": pooled([m for m in per if m == residual]),
    "per_module": per,
}
print(json.dumps(res, indent=1))
