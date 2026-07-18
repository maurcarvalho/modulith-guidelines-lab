#!/usr/bin/env python3
"""API Boundary Ratio for elastic/elasticsearch via JPMS exports.

Public-surface convention: JPMS `exports` clauses in module-info.java
(production sources). For every cross-module import site whose TARGET module
has at least one JPMS descriptor, the site is boundary-respecting when the
imported package is exported unqualified, or exported `to` a set that includes
the importing module's JPMS module name.

Ratio = respecting sites / sites-into-JPMS-covered-targets. Sites into
targets without JPMS descriptors are out of the denominator (no declared
public surface); their share is reported as coverage.

Usage:
  python3 scripts/elasticsearch_api_boundary.py \
      --graph data/raw/elasticsearch/graph.json \
      --declared data/raw/elasticsearch/declared.json \
      --map data/module-maps/elasticsearch.json
"""
import argparse
import json
from collections import defaultdict


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--graph", required=True)
    ap.add_argument("--declared", required=True)
    ap.add_argument("--map", required=True)
    args = ap.parse_args()
    mm = json.load(open(args.map))
    dir_to_mod = sorted(((g[0][:-3] + "/", n) for n, g in mm["modules"].items()),
                        key=lambda x: -len(x[0]))
    def src_module(path):
        for d, n in dir_to_mod:
            if path.startswith(d):
                return n
        return None
    g = json.load(open(args.graph))
    d = json.load(open(args.declared))
    exports = d["jpms"]["exports"]          # module -> [[pkg, "to x, y" or None], ...]
    name_to_module = d["jpms"]["name_to_module"]
    module_jpms_names = defaultdict(set)    # map module -> its JPMS module names
    for jn, m in name_to_module.items():
        module_jpms_names[m].add(jn)

    exp_unqual = defaultdict(set)           # module -> exported pkgs (unqualified)
    exp_qual = defaultdict(dict)            # module -> pkg -> set(target jpms names)
    for m, lst in exports.items():
        for pkg, to in lst:
            if to:
                names = {t.strip() for t in to[len("to"):].split(",") if t.strip()}
                exp_qual[m].setdefault(pkg, set()).update(names)
            else:
                exp_unqual[m].add(pkg)

    covered = 0
    respecting = 0
    uncovered = 0
    offenders = defaultdict(int)            # (src_mod_prefixless target, pkg) counts
    for site in g["cross_module_sites"]:
        tgt = site["target"]
        if tgt not in exports or not exports[tgt]:
            uncovered += 1
            continue
        imp = site["import"].replace("static ", "")
        # derive package: strip trailing type/member segments until a known
        # exported package matches; fallback: strip one segment
        parts = imp.split(".")
        pkg = None
        for i in range(len(parts) - 1, 1, -1):
            cand = ".".join(parts[:i])
            if cand in exp_unqual[tgt] or cand in exp_qual.get(tgt, {}):
                pkg = cand
                break
        if pkg is None:
            pkg = ".".join(parts[:-1])
        covered += 1
        if pkg in exp_unqual[tgt]:
            respecting += 1
        elif pkg in exp_qual.get(tgt, {}):
            sm = src_module(site["file"])
            if sm and module_jpms_names.get(sm) and \
                    (module_jpms_names[sm] & exp_qual[tgt][pkg]):
                respecting += 1
            else:
                offenders[(tgt, pkg)] += 1
        else:
            offenders[(tgt, pkg)] += 1

    total = covered + uncovered
    print(json.dumps({
        "sites_total": total,
        "sites_into_jpms_targets": covered,
        "coverage_share": round(covered / total, 4) if total else None,
        "respecting": respecting,
        "api_boundary_ratio": round(respecting / covered, 4) if covered else None,
        "top_nonpublic_imports": sorted(
            ({"target": t, "package": p, "sites": n}
             for (t, p), n in offenders.items()), key=lambda x: -x["sites"])[:25],
    }, indent=2))


if __name__ == "__main__":
    main()
