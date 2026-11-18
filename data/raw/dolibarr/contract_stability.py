#!/usr/bin/env python3
"""Contract stability proxy for dolibarr/dolibarr (https://github.com/dolibarr/dolibarr.git,
pinned SHA 07db77f07132a55c943bcee6a162ce7b1b9a1d0f, clone date 2026-07-17).

No public-surface convention exists, so the path-derived defined-symbol surface is
the proxy: Dolibarr's naming convention puts one class in each *.class.php file and
function libraries in *.lib.php files. Surface of a module at a tag = those file
paths under the module's frozen globs (tree listing only: the clone is blob-less,
so symbol- and signature-level diffs are out of reach).
Tag rule adapter: Dolibarr numbers feature releases X.0.0 and patch releases X.0.Y;
the middle number is never incremented. The two latest X.0.0 tags stand in for the
two latest minor releases. Run from the lab root.
"""
import json
import re
import subprocess

mm = json.load(open("data/module-maps/dolibarr.json"))


def rx(g):
    return re.compile("^" + re.escape(g).replace(r"\*\*", ".*").replace(r"\*", "[^/]*") + "$")


excl = [rx(g) for g in mm["exclude"]]
globs = sorted(((rx(g), m, g) for m, gs in mm["modules"].items() for g in gs), key=lambda t: -len(t[2]))
git = lambda *a: subprocess.run(["git", "-C", "workdir/dolibarr", *a], capture_output=True, text=True, check=True).stdout
tags = sorted((t for t in git("tag").split() if re.fullmatch(r"\d+\.0\.0", t)), key=lambda t: int(t.split(".")[0]))
prev, last = tags[-2:]


def surface(tag):
    out = {}
    for f in git("ls-tree", "-r", "--name-only", tag).split("\n"):
        if re.search(r"\.(class|lib)\.php$", f) and not any(r.match(f) for r in excl):
            m = next((m for r, m, _ in globs if r.match(f)), None)
            if m:
                out[f] = m
    return out


a, b = surface(prev), surface(last)
kept = [f for f in a if f in b]
res = mm["residual"]
an = [f for f in a if a[f] != res]
per = {}
for f, m in a.items():
    p = per.setdefault(m, [0, 0])
    p[0] += 1
    p[1] += f in b
print(json.dumps({
    "repo": mm["repo"], "url": mm["url"], "sha": mm["sha"], "clone_date": mm["clone_date"],
    "tags": [prev, last], "exports_prev": len(a), "retained": len(kept), "added": len([f for f in b if f not in a]),
    "contract_stability": round(len(kept) / len(a), 4),
    "named_only": {"exports_prev": len(an), "retained": sum(f in b for f in an),
                   "contract_stability": round(sum(f in b for f in an) / len(an), 4)},
    "per_module_mean": round(sum(k / n for n, k in per.values()) / len(per), 4),
    "modules_below_0.9": {m: round(k / n, 3) for m, (n, k) in per.items() if k / n < 0.9},
    "removed": sorted(f for f in a if f not in b)}, indent=1))
