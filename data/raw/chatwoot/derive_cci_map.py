#!/usr/bin/env python3
"""Derive the CCI map for chatwoot/chatwoot (SHA a61a8bfbc63bbfee1c981b8e80748a1bae87fde6,
cloned 2026-07-17 from https://github.com/chatwoot/chatwoot.git).

scripts/git_cci.py matches with fnmatch (`*` crosses `/`) in dict order, so the
frozen map (data/module-maps/chatwoot.json) is re-expressed, not revised:
  - modules ordered by the frozen `module_precedence` (first match wins);
  - each `**/` expands to both "zero directories" and "*/" (fnmatch-equivalent);
  - mirrored spec globs per module (protocol test-co-change rule; the frozen map
    log deferred `spec/**/<ns>/**` -> owning module to this stage);
  - the frozen exclusion list minus spec/ and tests/ (so mirrors survive),
    consumed with --apply-excludes.
Run from the lab root: python3 data/raw/chatwoot/derive_cci_map.py
"""
import itertools
import json

mm = json.load(open("data/module-maps/chatwoot.json"))


def expand(g):
    parts = g.split("**/")
    return sorted({"".join(a + b for a, b in zip(parts, combo + ("",)))
                   for combo in itertools.product(("", "*/"), repeat=len(parts) - 1)})


def fn(g):
    return [x.replace("**", "*") for x in expand(g)]


NS = {"data_import": ["data_import", "data_imports"]}
modules = {}
for m in mm["module_precedence"]:
    globs = [x for g in mm["modules"][m] for x in fn(g)]
    if m == mm["residual"]:
        globs += fn("spec/**/*.rb")
    elif m == "channel":
        globs += fn("spec/models/channel/**/*.rb")
    else:
        for ns in NS.get(m, [m]):
            globs += fn(f"spec/**/{ns}/**/*.rb")
    modules[m] = globs
out = {
    "_derivation": "frozen map data/module-maps/chatwoot.json re-expressed for fnmatch "
                   "in module_precedence order, plus mirrored spec globs per module; "
                   "derived, not a revision of the frozen map",
    "repo": mm["repo"], "url": mm["url"], "sha": mm["sha"], "clone_date": mm["clone_date"],
    "modules": modules,
    "residual": mm["residual"],
    "exclude": [x for g in mm["exclude"] if not g.startswith(("spec/", "tests/"))
                for x in fn(g)],
}
json.dump(out, open("data/raw/chatwoot/cci-map.json", "w"), indent=1)
print("wrote data/raw/chatwoot/cci-map.json")
