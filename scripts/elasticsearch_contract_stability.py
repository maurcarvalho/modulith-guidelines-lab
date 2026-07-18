#!/usr/bin/env python3
"""Contract stability for elastic/elasticsearch between the two latest minor
release tags (v9.3.0 -> v9.4.0 at the pinned SHA's tag set).

Public surface = JPMS `exports` clauses (unqualified and qualified) in
production module-info.java files, keyed by JPMS module name. Stability =
retained export clauses / previous export clauses, aggregated over JPMS
modules present at the earlier tag (a module removed entirely counts as all
its exports dropped).

Usage:
  python3 scripts/elasticsearch_contract_stability.py --repo workdir/elasticsearch \
      --old v9.3.0 --new v9.4.0
"""
import argparse
import json
import re
import subprocess

MODULE_DECL_RE = re.compile(r"^\s*(?:open\s+)?module\s+([\w.]+)\s*\{", re.M)
EXPORTS_RE = re.compile(r"^\s*exports\s+([\w.]+)\s*(?:to\s+[\w.,\s]+)?;", re.M)


def surface(repo, tag):
    out = subprocess.run(["git", "ls-tree", "-r", "--name-only", tag],
                         cwd=repo, capture_output=True, text=True).stdout
    paths = [p for p in out.splitlines()
             if p.endswith("module-info.java") and "/src/main/" in p
             and "/qa/" not in p and "example" not in p and "/test/" not in p
             and not p.startswith(("client/", "test/", "benchmarks/"))]
    surf = {}
    for p in paths:
        text = subprocess.run(["git", "show", f"{tag}:{p}"], cwd=repo,
                              capture_output=True, text=True).stdout
        text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
        text = re.sub(r"//[^\n]*", " ", text)
        m = MODULE_DECL_RE.search(text)
        if not m:
            continue
        surf[m.group(1)] = set(EXPORTS_RE.findall(text))
    return surf


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--old", required=True)
    ap.add_argument("--new", required=True)
    args = ap.parse_args()
    old = surface(args.repo, args.old)
    new = surface(args.repo, args.new)
    prev_total = sum(len(v) for v in old.values())
    retained = sum(len(v & new.get(k, set())) for k, v in old.items())
    dropped = {k: sorted(v - new.get(k, set())) for k, v in old.items()
               if v - new.get(k, set())}
    print(json.dumps({
        "old_tag": args.old, "new_tag": args.new,
        "jpms_modules_old": len(old), "jpms_modules_new": len(new),
        "exports_old": prev_total, "exports_retained": retained,
        "contract_stability": round(retained / prev_total, 4) if prev_total else None,
        "dropped_exports": dropped,
        "modules_removed": sorted(set(old) - set(new)),
        "modules_added": sorted(set(new) - set(old)),
    }, indent=2))


if __name__ == "__main__":
    main()
