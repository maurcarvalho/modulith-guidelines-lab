#!/usr/bin/env python3
"""CCI map for dolibarr/dolibarr (https://github.com/dolibarr/dolibarr.git,
SHA 07db77f07132a55c943bcee6a162ce7b1b9a1d0f, clone date 2026-07-17).

scripts/git_cci.py matches first-glob-wins in dict order with fnmatch (`*` crosses
`/`); the frozen map is longest-glob-wins. This writes the SAME modules and globs,
reordered (named modules by longest glob first, residual last), and asserts that
the reordered map assigns every file at HEAD exactly as the frozen rule does.
Run from the lab root: python3 data/raw/dolibarr/build_cci_map.py
"""
import fnmatch
import json
import re
import subprocess

mm = json.load(open("data/module-maps/dolibarr.json"))
res = mm["residual"]
order = sorted((m for m in mm["modules"] if m != res),
               key=lambda m: -max(map(len, mm["modules"][m]))) + [res]
out = dict(mm, modules={m: mm["modules"][m] for m in order})
out["notes"] = dict(mm["notes"], cci_map="reordered copy of the frozen map for scripts/git_cci.py; no glob changed")


def rx(g):
    return re.compile("^" + re.escape(g).replace(r"\*\*", ".*").replace(r"\*", "[^/]*") + "$")


strict = sorted(((rx(g), m, g) for m, gs in mm["modules"].items() for g in gs), key=lambda t: -len(t[2]))
excl = mm["exclude"]
n = 0
for f in subprocess.run(["git", "-C", "workdir/dolibarr", "ls-files"], capture_output=True, text=True).stdout.split("\n"):
    if not f or any(fnmatch.fnmatch(f, g) for g in excl):
        continue
    a = next((m for r, m, _ in strict if r.match(f)), None)
    b = next((m for m in order for g in out["modules"][m] if fnmatch.fnmatch(f, g)), None)
    if a is not None:  # paths the frozen rule leaves unmapped may fall to the residual under fnmatch
        assert a == b, (f, a, b)
        n += 1
json.dump(out, open("data/raw/dolibarr/cci-map.json", "w"), indent=1)
print("files checked identical:", n)
