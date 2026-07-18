#!/usr/bin/env python3
"""strapi/strapi -- public-surface extraction (exported symbol lists).

Public-surface convention: each workspace package's `exports` map (fallback:
`source`/`main`) names its entry files; the surface is the set of symbol names
exported from the entry closure (following relative `export * from` /
`export {..} from` chains inside the package). Symbol extraction is regex-based
on TS/JS source (scan-grade; logged as an adapter delta in the module map).

Usage:
  python3 scripts/strapi_surface.py --root workdir/strapi [--out FILE]
The --root may point at a worktree checked out at a release tag (contract
stability). Module identity = the frozen map's package directories, re-read from
the root's own package.json files.
"""
import argparse
import json
import os
import re

MAP = "data/module-maps/strapi.json"

EXPORT_DECL = re.compile(
    r"^\s*export\s+(?:declare\s+)?(?:abstract\s+)?"
    r"(?:const|let|var|async\s+function\*?|function\*?|class|type|interface|enum|namespace)\s+"
    r"([A-Za-z0-9_$]+)", re.M)
EXPORT_BRACE = re.compile(
    r"^\s*export\s+(?:type\s+)?\{([^}]*)\}(?:\s*from\s*['\"]([^'\"]+)['\"])?", re.M | re.S)
EXPORT_STAR_AS = re.compile(
    r"^\s*export\s+(?:type\s+)?\*\s+as\s+([A-Za-z0-9_$]+)\s+from", re.M)
EXPORT_STAR = re.compile(
    r"^\s*export\s+(?:type\s+)?\*\s+from\s*['\"]([^'\"]+)['\"]", re.M)
EXPORT_DEFAULT = re.compile(r"^\s*export\s+default\b", re.M)
CJS_EXPORTS = re.compile(r"^\s*module\.exports(?:\.([A-Za-z0-9_$]+))?\s*=", re.M)

def resolve_rel(base_dir, rel):
    cand = os.path.normpath(os.path.join(base_dir, rel))
    for c in (cand, cand + ".ts", cand + ".tsx", cand + ".js", cand + ".jsx",
              cand + ".mjs", os.path.join(cand, "index.ts"),
              os.path.join(cand, "index.tsx"), os.path.join(cand, "index.js")):
        if os.path.isfile(c):
            return c
    return None

def file_surface(path, seen, pkg_root):
    if path in seen:
        return set()
    seen.add(path)
    try:
        txt = open(path, encoding="utf-8", errors="replace").read()
    except OSError:
        return set()
    names = set(EXPORT_DECL.findall(txt))
    for grp, frm in EXPORT_BRACE.findall(txt):
        for part in grp.split(","):
            part = part.strip()
            if not part:
                continue
            if " as " in part:
                part = part.split(" as ")[-1].strip()
            part = part.replace("type ", "").strip()
            if part:
                names.add(part)
    names |= set(EXPORT_STAR_AS.findall(txt))
    if EXPORT_DEFAULT.search(txt):
        names.add("default")
    for m in CJS_EXPORTS.findall(txt):
        names.add(m if m else "default")
    for rel in EXPORT_STAR.findall(txt):
        if rel.startswith("."):
            tgt = resolve_rel(os.path.dirname(path), rel)
            if tgt and os.path.commonpath([os.path.abspath(tgt),
                                           os.path.abspath(pkg_root)]) == os.path.abspath(pkg_root):
                names |= file_surface(tgt, seen, pkg_root)
        # cross-package `export * from` is not expanded (logged caveat)
    return names

def entry_sources(man):
    outs = []
    exp = man.get("exports")
    def srcs(v):
        if isinstance(v, str):
            return [v] if not v.startswith("./dist") else []
        if isinstance(v, dict):
            s = v.get("source")
            return [s] if s else []
        return []
    if exp:
        for k, v in exp.items():
            if k == "./package.json" or "*" in k:
                continue
            outs += srcs(v)
    for f in ("source",):
        if man.get(f):
            outs.append(man[f])
    if not outs and man.get("main"):
        outs.append(man["main"])
    return outs

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--out")
    args = ap.parse_args()

    mm = json.load(open(MAP))
    surfaces = {}
    for name, globs in mm["modules"].items():
        pdir = os.path.join(args.root, globs[0][:-3])
        manp = os.path.join(pdir, "package.json")
        if not os.path.isfile(manp):
            surfaces[name] = None  # package absent at this tree
            continue
        man = json.load(open(manp))
        syms = set()
        for src in entry_sources(man):
            f = resolve_rel(pdir, src if src.startswith(".") else "./" + src)
            if f:
                # exclude test entries (e.g. admin ./strapi-admin/test)
                if "/tests/" in f or f.endswith("test.ts"):
                    continue
                syms |= file_surface(f, set(), pdir)
        surfaces[name] = sorted(syms)
    res = {"root": args.root,
           "surface_counts": {k: (len(v) if v is not None else None)
                              for k, v in surfaces.items()},
           "surfaces": surfaces}
    if args.out:
        json.dump(res, open(args.out, "w"), indent=1)
    counts = [c for c in res["surface_counts"].values() if c]
    print(json.dumps(res["surface_counts"], indent=1))
    if counts:
        print("max", max(counts), "mean_all", round(sum(counts) / len(res["surface_counts"]), 2))

if __name__ == "__main__":
    main()
