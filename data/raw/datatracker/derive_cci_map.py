#!/usr/bin/env python3
"""Derive the CCI map for ietf-tools/datatracker (SHA
a828b395dd0c275ae2b1e9ab6ac4e0343f7708d0, cloned 2026-07-17 from
https://github.com/ietf-tools/datatracker.git).

Starts from the frozen module map (data/module-maps/datatracker.json) and
adjusts ONLY the exclude list for the protocol's CCI rules: module-owned test
files COUNT as module files (test co-change is co-change), so the test-file
excludes are dropped; generated migrations (which live INSIDE app dirs) and
vendored/generated dirs stay excluded. Derivation only; the frozen map is not
revised. Run from the lab root:
    python3 data/raw/datatracker/derive_cci_map.py
Consumed by: scripts/git_cci.py --apply-excludes
"""
import json

mm = json.load(open("data/module-maps/datatracker.json"))

TEST_EXCLUDES = {"**/tests.py", "**/tests_*.py", "**/test_*.py",
                 "**/*_tests.py", "**/factories.py"}
out = {
    "_derivation": "frozen map data/module-maps/datatracker.json with test-file "
                   "excludes removed (protocol test-co-change rule: module-owned "
                   "test files count as module files for CCI); migrations and "
                   "vendored/generated excludes retained. Derived, not a revision "
                   "of the frozen map.",
    "modules": mm["modules"],
    "exclude": [g for g in mm["exclude"] if g not in TEST_EXCLUDES],
    "residual": mm["residual"],
}
json.dump(out, open("data/raw/datatracker/cci-map.json", "w"), indent=1)
print("wrote data/raw/datatracker/cci-map.json")
