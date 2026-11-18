#!/usr/bin/env python3
"""Derive the CCI map for saleor/saleor (SHA
5656e26e190fd42a022145591e01edec264ae398, cloned 2026-07-17 from
https://github.com/saleor/saleor.git).

Starts from the frozen module map (data/module-maps/saleor.json) and applies two
mechanical adjustments for scripts/git_cci.py; the frozen map is not revised:
1. Test-file excludes dropped, as the map's `_cci_keeps_tests` note directs
   (module-owned test files count as module files for CCI).
2. The residual glob `saleor/*.py` is expanded to the direct-child .py files at
   the pinned SHA. git_cci.py matches with fnmatch, whose `*` crosses `/`; left
   as is, the glob would absorb paths such as saleor/tests/... and historical
   top-level directories into the residual.
Run from the lab root:
    python3 data/raw/saleor/derive_cci_map.py
Consumed by: scripts/git_cci.py --apply-excludes
"""
import json
import subprocess

mm = json.load(open("data/module-maps/saleor.json"))
TEST_EXCLUDES = {"**/tests/**", "**/conftest.py", "**/test_*.py"}
top = sorted(f for f in subprocess.run(
    ["git", "-C", "workdir/saleor", "ls-files", "saleor"],
    capture_output=True, text=True, check=True).stdout.split()
    if f.endswith(".py") and f.count("/") == 1)
modules = dict(mm["modules"])
res = mm["residual"]
assert "saleor/*.py" in modules[res]
modules[res] = top + [g for g in modules[res] if g != "saleor/*.py"]
out = {
    "_derivation": "frozen map data/module-maps/saleor.json; test-file excludes "
                   "removed (module-owned tests count for CCI); residual glob "
                   "saleor/*.py expanded to direct-child files at the pinned SHA "
                   "(fnmatch * crosses /). Derived, not a revision of the frozen map.",
    "repo": mm["repo"], "url": mm["url"], "sha": mm["sha"], "clone_date": mm["clone_date"],
    "modules": modules,
    "exclude": [g for g in mm["exclude"] if g not in TEST_EXCLUDES],
    "residual": res,
}
json.dump(out, open("data/raw/saleor/cci-map.json", "w"), indent=1)
print("wrote data/raw/saleor/cci-map.json; residual globs:", modules[res])
