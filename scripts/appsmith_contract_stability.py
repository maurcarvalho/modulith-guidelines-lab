#!/usr/bin/env python3
"""appsmithorg/appsmith: contract stability between the two latest minor tags.

Surface (adapter delta, same as the keycloak run): path-derived top-level types,
one per src/main/java file in a mapped module, keyed (module, FQCN) because the
plugin modules reuse package names. Stability = retained / previous. File lists
come from `git ls-tree` (no checkout, no blobs). The contract-tier-only variant
(appsmith-interfaces) is reported next to the canonical all-modules value.

Usage: python3 scripts/appsmith_contract_stability.py --repo workdir/appsmith \
    --map data/module-maps/appsmith.json --prev v2.1 --curr v2.2
"""
import argparse
import fnmatch
import json
import subprocess


def surface(repo, tag, modules):
    out = subprocess.run(["git", "ls-tree", "-r", "--name-only", tag, "--", "app/server"],
                         cwd=repo, capture_output=True, text=True, check=True).stdout
    s = set()
    for rel in out.splitlines():
        if "/src/main/java/" not in rel or not rel.endswith(".java"):
            continue
        mod = next((m for m, gs in modules.items()
                    if any(fnmatch.fnmatch(rel, g) for g in gs)), None)
        if mod:
            s.add((mod, rel.split("/src/main/java/", 1)[1][:-5].replace("/", ".")))
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--map", required=True)
    ap.add_argument("--prev", required=True)
    ap.add_argument("--curr", required=True)
    a = ap.parse_args()
    mm = json.load(open(a.map))
    prev, curr = (surface(a.repo, t, mm["modules"]) for t in (a.prev, a.curr))
    assert prev and curr, "empty surface: tag or path wrong"

    def stab(p, c):
        return {"previous": len(p), "current": len(c), "retained": len(p & c),
                "removed": len(p - c), "stability": round(len(p & c) / len(p), 4)}
    tier = lambda s: {x for x in s if x[0] == "appsmith-interfaces"}
    print(json.dumps({
        "repo": "appsmithorg/appsmith", "url": mm["url"], "sha": mm["sha"],
        "clone_date": mm["clone_date"], "prev_tag": a.prev, "curr_tag": a.curr,
        "all_modules": stab(prev, curr), "contract_tier_only": stab(tier(prev), tier(curr)),
        "removed": sorted("%s:%s" % x for x in prev - curr)}, indent=1))


if __name__ == "__main__":
    main()
