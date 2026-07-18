#!/usr/bin/env python3
"""TryGhost/Ghost module graph: declared (workspace manifests) vs actual (import scan).

Self-contained subject reference:
  Repo: TryGhost/Ghost  https://github.com/TryGhost/Ghost.git
  Pinned SHA: 6e15b9d5bcceffcfef78e488f30692ce370ba928  (clone date 2026-07-17)

Declared graph: `workspace:`-protocol entries in each workspace package.json
(dependencies + devDependencies + peerDependencies, split recorded). pnpm uses
an isolated node_modules layout, so an undeclared cross-package import cannot
resolve at runtime: violations here are imports of a workspace package absent
from the importer's manifest, plus relative imports that escape the importing
package's directory into another workspace package.

Actual graph: regex import scan (import-from / export-from / side-effect import /
dynamic import() / require()) over mapped source files (.js .mjs .cjs .ts .mts
.cts .jsx .tsx; .hbs templates carry no imports), collapsed file->module via
data/module-maps/ghost.json. Bare specifiers are mapped through the workspace
package-name table; relative specifiers are path-resolved. Cross-module sites
are logged with file:line for ISI sampling and API-boundary classification
(entrypoint / exports-subpath vs deep internal path).

Usage:
  python3 scripts/ghost_graph.py --repo workdir/ghost \
      --map data/module-maps/ghost.json --out data/raw/ghost/graph.json
"""
import argparse
import fnmatch
import json
import os
import re
import subprocess
from collections import defaultdict

SRC_EXT = (".js", ".mjs", ".cjs", ".ts", ".mts", ".cts", ".jsx", ".tsx")
RESOLVE_EXT = [".js", ".ts", ".jsx", ".tsx", ".mjs", ".cjs", ".mts", ".cts",
               ".json"]

RE_FROM = re.compile(r'\bfrom\s*[\'"]([^\'"\n]+)[\'"]')
RE_DYNIMPORT = re.compile(r'\bimport\s*\(\s*[\'"]([^\'"\n]+)[\'"]')
RE_SIDEEFFECT = re.compile(r'^\s*import\s*[\'"]([^\'"\n]+)[\'"]', re.M)
RE_REQUIRE = re.compile(r'\brequire(?:\.resolve)?\s*\(\s*[\'"]([^\'"\n]+)[\'"]')


def load_map(path):
    mm = json.load(open(path))
    return mm["modules"], mm["exclude"], mm.get("residual")


def excluded(relpath, excludes):
    return any(fnmatch.fnmatch(relpath, g) for g in excludes)


def module_of(relpath, modules):
    for name, globs in modules.items():
        for g in globs:
            if fnmatch.fnmatch(relpath, g):
                return name
    return None


def pkg_dirs(repo):
    """workspace package dirs -> manifest (product groups only; tooling skipped
    upstream by the module map)."""
    out = {}
    pats = ["ghost/*/package.json", "apps/*/package.json",
            "koenig/*/package.json", "packages/*/package.json",
            "packages/*/*/package.json"]
    import glob as _g
    for pat in pats:
        for pj in _g.glob(os.path.join(repo, pat)):
            if "node_modules" in pj:
                continue
            d = json.load(open(pj))
            rel = os.path.relpath(os.path.dirname(pj), repo)
            out[rel] = d
    return out


def subpath_public(spec, name, manifest):
    """True if bare spec hits the package public surface: the bare name itself,
    or a subpath matched by an `exports` map key (wildcards honoured)."""
    if spec == name:
        return True
    sub = "." + spec[len(name):]  # './deep/path'
    exports = manifest.get("exports")
    if not isinstance(exports, dict):
        return False
    for key in exports:
        if not key.startswith("."):
            return True if sub == "." else False  # conditions-only exports map
        if key == sub:
            return True
        if "*" in key:
            pre, _, post = key.partition("*")
            if sub.startswith(pre) and sub.endswith(post):
                return True
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--map", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    modules, excludes, residual = load_map(args.map)

    # ---- file -> module ----
    files = subprocess.run(["git", "ls-files"], cwd=args.repo,
                           capture_output=True, text=True, check=True
                           ).stdout.splitlines()
    fmod = {}
    for f in files:
        if not f.endswith(SRC_EXT):
            continue
        if excluded(f, excludes):
            continue
        m = module_of(f, modules)
        if m:
            fmod[f] = m
    fset = set(fmod)

    # ---- workspace manifests: names + declared graph ----
    manifests = pkg_dirs(args.repo)
    name2mod, mod2manifest = {}, {}
    for reldir, man in manifests.items():
        m = module_of(reldir + "/package.json", modules)
        if m and man.get("name"):
            name2mod[man["name"]] = m
            mod2manifest[m] = man
    declared = {}  # (from,to) -> {"kinds": [dep|devDep|peerDep]}
    for m, man in mod2manifest.items():
        for kind, key in (("dep", "dependencies"), ("devDep", "devDependencies"),
                          ("peerDep", "peerDependencies")):
            for dep, spec in (man.get(key) or {}).items():
                if dep in name2mod and isinstance(spec, str) \
                        and spec.startswith("workspace:"):
                    t = name2mod[dep]
                    if t != m:
                        declared.setdefault((m, t), []).append(kind)

    # ---- import scan ----
    edges = defaultdict(lambda: {"sites": 0, "entry": 0, "deep": 0,
                                 "relative_escape": 0, "site_list": []})
    file_pairs = set()  # undirected deduped (nodeA,nodeB) for newman_q; bare
    # cross-module imports land on a synthetic <module>#entry node
    external_tryghost = defaultdict(int)  # published @tryghost/* npm deps
    unresolved_rel = 0
    for f, srcmod in fmod.items():
        try:
            text = open(os.path.join(args.repo, f), encoding="utf-8",
                        errors="replace").read()
        except OSError:
            continue
        seen_spans = set()
        for rx in (RE_FROM, RE_DYNIMPORT, RE_SIDEEFFECT, RE_REQUIRE):
            for mt in rx.finditer(text):
                if mt.span() in seen_spans:
                    continue
                seen_spans.add(mt.span())
                spec = mt.group(1)
                line = text.count("\n", 0, mt.start()) + 1
                if spec.startswith("."):
                    tgt = os.path.normpath(
                        os.path.join(os.path.dirname(f), spec))
                    tmod = module_of(tgt, modules) or \
                        module_of(tgt + "/x", modules)  # dir-glob edge case
                    if tmod is None:
                        unresolved_rel += 1
                        continue
                    file_pairs.add(tuple(sorted((f, "F:" + tgt))))
                    if tmod != srcmod:
                        e = edges[(srcmod, tmod)]
                        e["sites"] += 1
                        e["relative_escape"] += 1
                        e["site_list"].append([f, line, spec, "relative"])
                else:
                    seg = spec.split("/")
                    name = "/".join(seg[:2]) if spec.startswith("@") else seg[0]
                    if name in name2mod:
                        tmod = name2mod[name]
                        if tmod == srcmod:
                            continue
                        man = mod2manifest[tmod]
                        pub = subpath_public(spec, name, man)
                        e = edges[(srcmod, tmod)]
                        e["sites"] += 1
                        e["entry" if pub else "deep"] += 1
                        e["site_list"].append(
                            [f, line, spec, "entry" if pub else "deep"])
                        file_pairs.add(tuple(sorted((f, tmod + "#entry"))))
                    elif name.startswith("@tryghost/"):
                        external_tryghost[name] += 1

    out = {
        "repo": "TryGhost/Ghost",
        "sha": "6e15b9d5bcceffcfef78e488f30692ce370ba928",
        "residual": residual,
        "files_mapped": len(fset),
        "unresolved_relative_imports": unresolved_rel,
        "declared_edges": [
            {"from": a, "to": b, "kinds": sorted(set(k))}
            for (a, b), k in sorted(declared.items())],
        "actual_edges": [
            {"from": a, "to": b, **{k: v for k, v in e.items()
                                    if k != "site_list"},
             "site_list": e["site_list"]}
            for (a, b), e in sorted(edges.items())],
        "external_tryghost_npm": dict(sorted(external_tryghost.items())),
        "file_pairs": sorted(file_pairs),
    }
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    json.dump(out, open(args.out, "w"), indent=1)
    print(f"files mapped: {len(fset)}  declared edges: {len(declared)}  "
          f"actual edges: {len(edges)}  "
          f"sites: {sum(e['sites'] for e in edges.values())}")


if __name__ == "__main__":
    main()
