#!/usr/bin/env python3
"""Contract stability for OrchardCMS/OrchardCore.

Repo: https://github.com/OrchardCMS/OrchardCore.git
SHA:  6b7e61a9c552f1e16147d6df13bd2ad360ca5b22 (clone date 2026-07-17)

Rule (MEASUREMENT_PLAYBOOK.md 4): semver-parse repo-global tags, skip
prereleases, compare the two latest MINOR releases: v2.2.0 vs v3.0.0 (the
tag series is v2.2.x -> v3.0.x; the comparison therefore crosses a major
boundary, noted in caveats). Surface = public type declarations
(project, kind, name) in `*.Abstractions` projects under src/OrchardCore/.
Canonical number: companion Abstractions projects of the 95 named modules
(module contracts); platform-core Abstractions reported separately.
Stability = retained / previous.

Run from the lab root: python3 scripts/orchardcore_contract_stability.py
"""
import json
import re
import subprocess
from collections import defaultdict

REPO = "workdir/orchardcore"
MAP = json.load(open("data/module-maps/orchardcore.json"))
RESIDUAL = MAP.get("residual")
TAGS = ("v2.2.0", "v3.0.0")

# project dir name -> module (companion attribution from the frozen map)
import fnmatch
def attribute(rel):
    for name, globs in MAP["modules"].items():
        for g in globs:
            if fnmatch.fnmatch(rel, g):
                return name
    if rel.startswith("src/OrchardCore/"):
        return RESIDUAL
    return None

pub_re = re.compile(
    r"public\s+(?:sealed\s+|static\s+|abstract\s+|partial\s+|readonly\s+|ref\s+)*"
    r"(class|record|interface|enum|struct|delegate)\s+([A-Za-z_]\w*)")

def surface(tag):
    out = subprocess.run(
        ["git", "grep", "-E",
         "public (sealed |static |abstract |partial |readonly |ref )*"
         "(class|record|interface|enum|struct|delegate) [A-Za-z_]",
         tag, "--", ":(glob)src/OrchardCore/*Abstractions*/**/*.cs",
         ":(glob)src/OrchardCore/*Abstractions*/*.cs"],
        cwd=REPO, capture_output=True, text=True)
    mod_types, plat_types = set(), set()
    for line in out.stdout.splitlines():
        try:
            _, path, content = line.split(":", 2)
        except ValueError:
            continue
        proj = path.split("/")[2]
        m = pub_re.search(content)
        if not m:
            continue
        entry = (proj, m.group(1), m.group(2))
        mod = attribute(path.replace("\\", "/"))
        (plat_types if mod in (RESIDUAL, None) else mod_types).add(entry)
    return mod_types, plat_types

prev_mod, prev_plat = surface(TAGS[0])
cur_mod, cur_plat = surface(TAGS[1])
res = {
    "tags_compared": list(TAGS),
    "module_contract_types_prev": len(prev_mod),
    "module_contract_types_cur": len(cur_mod),
    "module_contract_retained": len(prev_mod & cur_mod),
    "contract_stability_modules": round(len(prev_mod & cur_mod) / len(prev_mod), 4),
    "platform_contract_types_prev": len(prev_plat),
    "platform_contract_retained": len(prev_plat & cur_plat),
    "contract_stability_platform": round(len(prev_plat & cur_plat) / len(prev_plat), 4),
    "note": "v2.2.0 -> v3.0.0 crosses a major boundary (no two successive "
            "same-major minors exist in the tag series: 2.1 -> 2.2 -> 3.0); "
            "removals include project renames/merges in the 3.0 reorganization.",
}
json.dump(res, open("data/raw/orchardcore/contract_stability.json", "w"), indent=2)
print(json.dumps(res, indent=2))
