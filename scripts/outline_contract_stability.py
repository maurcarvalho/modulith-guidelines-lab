#!/usr/bin/env python3
"""outline/outline contract stability between the two latest repo-global minor
release tags (v1.8.0 -> v1.9.0; prereleases like v1.9.2-0 and patch releases
like v1.9.1 skipped per protocol).

Proxy (adapter delta, logged in the module map): outline has no public-surface
convention, so the public surface is the path-derived exported-symbol set of
each mapped tree (server/, shared/, plugins/) at each tag: the set of
(relative filepath, exported symbol name) pairs from top-level `export`
declarations in non-test .ts/.tsx/.js files. Stability = retained / previous.

Usage:
  python3 scripts/outline_contract_stability.py --prev workdir/outline-v1.8.0 \
      --new workdir/outline-v1.9.0 --map data/module-maps/outline.json
"""
import argparse
import fnmatch
import json
import os
import re

EXTS = (".ts", ".tsx", ".js", ".jsx")

DECL_RE = re.compile(
    r"^export\s+(?:declare\s+)?(?:abstract\s+)?(?:async\s+)?"
    r"(?:function\*?|class|const|let|var|enum|interface|type|namespace)\s+([A-Za-z0-9_$]+)",
    re.M,
)
BRACE_RE = re.compile(r"^export\s+(?:type\s+)?\{([^}]*)\}", re.M | re.S)
DEFAULT_RE = re.compile(r"^export\s+default\b", re.M)


def surface(root, excludes):
    syms = set()
    for base in ("server", "shared", "plugins"):
        for dirpath, dirnames, filenames in os.walk(os.path.join(root, base)):
            dirnames[:] = [d for d in dirnames if d != "node_modules"]
            for fn in filenames:
                if not fn.endswith(EXTS):
                    continue
                rel = os.path.relpath(os.path.join(dirpath, fn), root)
                if any(fnmatch.fnmatch(rel, g) for g in excludes):
                    continue
                text = open(os.path.join(root, rel), encoding="utf-8",
                            errors="replace").read()
                for m in DECL_RE.finditer(text):
                    syms.add((rel, m.group(1)))
                for m in BRACE_RE.finditer(text):
                    for part in m.group(1).split(","):
                        name = part.strip()
                        if not name:
                            continue
                        if " as " in name:
                            name = name.split(" as ")[-1].strip()
                        name = name.replace("type ", "").strip()
                        if name:
                            syms.add((rel, name))
                if DEFAULT_RE.search(text):
                    syms.add((rel, "default"))
    return syms


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prev", required=True)
    ap.add_argument("--new", required=True)
    ap.add_argument("--map", required=True)
    args = ap.parse_args()
    excludes = json.load(open(args.map))["exclude"]
    prev = surface(args.prev, excludes)
    new = surface(args.new, excludes)
    retained = prev & new
    print(json.dumps({
        "prev_tag": os.path.basename(args.prev),
        "new_tag": os.path.basename(args.new),
        "prev_symbols": len(prev),
        "new_symbols": len(new),
        "retained": len(retained),
        "stability": round(len(retained) / len(prev), 4) if prev else None,
    }, indent=2))


if __name__ == "__main__":
    main()
