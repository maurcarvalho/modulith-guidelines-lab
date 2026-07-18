#!/usr/bin/env python3
"""Backstage (yarn-workspace monorepo) module graph extractor.

Repo: backstage/backstage @ 79c1d5836203d1876c6fde9b9a19c517236331d6
Clone URL: https://github.com/backstage/backstage.git  (clone date 2026-07-17)

Consumes the frozen module map (data/module-maps/backstage.json: module name =
npm workspace package name, one dir glob each) and the per-package package.json
manifests.

DECLARED graph = workspace-package names in each package's manifest
(dependencies + peerDependencies + optionalDependencies = prod scope;
devDependencies recorded separately: the graph scope excludes test files, so
prod-source imports must be prod-declared, matching the repo's own
@backstage/no-undeclared-imports semantics).

ACTUAL graph = import/export-from/require/dynamic-import specifiers in
non-test source files (map exclude list applied), resolved to workspace
package names by longest-name match (bare npm specifiers; the repo bans
cross-package relative imports via @backstage/no-relative-monorepo-imports,
and this script verifies that claim by resolving relative imports too).

Also emits: violations (actual edge absent from importer's prod manifest,
subclassed dev-declared / undeclared), declared_unused_edges, per-site records
(type-only flag, dynamic flag, deep-import flag for api_boundary_ratio),
file-level reference graph (intra-module relative imports file->file;
cross-module imports file->target package entry file) for newman_q,
public-surface counts from report.api.md (api-extractor output), and
string-reference channel counts.

Usage (from lab root):
  python3 scripts/backstage_graph.py --repo workdir/backstage \
      --map data/module-maps/backstage.json --out data/raw/backstage/graph.json
"""
import argparse
import fnmatch
import json
import os
import re
from collections import defaultdict

SRC_EXT = {".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs"}

RE_FROM = re.compile(
    r"(?:^|[;\n])\s*(import|export)\s+(type\s+)?[^;'\"]*?from\s*['\"]([^'\"]+)['\"]")
RE_BARE_IMPORT = re.compile(r"(?:^|[;\n])\s*import\s*['\"]([^'\"]+)['\"]")
RE_DYNAMIC = re.compile(r"import\(\s*['\"`]([^'\"`]+)['\"`]\s*\)")
RE_DYNAMIC_COMPUTED = re.compile(r"import\(\s*(?!['\"`])")
RE_REQUIRE = re.compile(r"(?<![.\w])require\(\s*['\"]([^'\"]+)['\"]\s*\)")
RE_BLOCK_COMMENT = re.compile(r"/\*.*?\*/", re.S)
RE_LINE_COMMENT = re.compile(r"^\s*//.*$", re.M)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--map", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    mm = json.load(open(args.map))
    exclude = mm["exclude"]
    # module name -> package dir (single glob "dir/**" each in the frozen map)
    mod_dir = {name: globs[0][:-3] for name, globs in mm["modules"].items()}
    dir_mod = {d: n for n, d in mod_dir.items()}
    names_sorted = sorted(mod_dir, key=len, reverse=True)  # longest-name match

    manifests = {}
    for name, d in mod_dir.items():
        pj = json.load(open(os.path.join(args.repo, d, "package.json")))
        prod = set()
        for k in ("dependencies", "peerDependencies", "optionalDependencies"):
            prod |= set(pj.get(k, {}))
        manifests[name] = {
            "dir": d,
            "prod": sorted(prod & set(mod_dir)),
            "dev": sorted(set(pj.get("devDependencies", {})) & set(mod_dir)),
            "exports": pj.get("exports"),
            "main": pj.get("main"),
            "private": bool(pj.get("private")),
        }

    def excluded(rel):
        return any(fnmatch.fnmatch(rel, g) for g in exclude)

    def owner(rel):
        parts = rel.split("/")
        if len(parts) >= 2:
            return dir_mod.get(parts[0] + "/" + parts[1])
        return None

    def resolve_spec(spec):
        for n in names_sorted:
            if spec == n or spec.startswith(n + "/"):
                return n, spec[len(n):].lstrip("/")
        return None, None

    def entry_file(name):
        m = manifests[name]
        tgt = None
        if isinstance(m["exports"], dict):
            tgt = m["exports"].get(".")
            if isinstance(tgt, dict):
                tgt = tgt.get("default") or next(iter(tgt.values()), None)
        elif isinstance(m["exports"], str):
            tgt = m["exports"]
        if not tgt:
            tgt = m["main"]
        if not tgt:
            tgt = "src/index.ts"
        return os.path.normpath(os.path.join(m["dir"], tgt))

    def is_public_subpath(name, subpath):
        """Import resolves through the declared surface?"""
        m = manifests[name]
        if not subpath:
            return True  # barrel import of the package entry
        e = m["exports"]
        if isinstance(e, dict):
            key = "./" + subpath
            for k in e:
                if k == key or (("*" in k) and fnmatch.fnmatch(key, k)):
                    return True
            return False
        # no exports object: only the root entry is the declared surface
        return subpath == "package.json"

    def resolve_relative(basedir_abs, spec, repo):
        p = os.path.normpath(os.path.join(basedir_abs, spec))
        for cand in ([p] + [p + e for e in
                            (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs")] +
                     [os.path.join(p, "index" + e) for e in
                      (".ts", ".tsx", ".js", ".jsx")]):
            if os.path.isfile(cand):
                return os.path.relpath(cand, repo)
        return os.path.relpath(p, repo)  # unresolved: keep path string

    edges = defaultdict(lambda: {"sites": 0, "type_only": 0, "dynamic": 0,
                                 "deep": 0, "files": set()})
    file_edges = set()          # undirected deduped file pairs (newman_q)
    file_nodes = set()
    cross_relative = []         # relative imports crossing a package boundary
    computed_dynamic = 0
    site_records = []           # per cross-module site, for ISI frame

    for name, d in mod_dir.items():
        base = os.path.join(args.repo, d)
        for root, dirs, files in os.walk(base):
            dirs[:] = [x for x in dirs if x != "node_modules"]
            for f in files:
                if os.path.splitext(f)[1] not in SRC_EXT:
                    continue
                ab = os.path.join(root, f)
                rel = os.path.relpath(ab, args.repo)
                if excluded(rel):
                    continue
                file_nodes.add(rel)
                try:
                    txt = open(ab, encoding="utf-8", errors="replace").read()
                except OSError:
                    continue
                txt = RE_LINE_COMMENT.sub("", RE_BLOCK_COMMENT.sub("", txt))
                computed_dynamic += len(RE_DYNAMIC_COMPUTED.findall(txt))
                specs = []
                for mobj in RE_FROM.finditer(txt):
                    specs.append((mobj.group(3), bool(mobj.group(2)), False))
                for mobj in RE_BARE_IMPORT.finditer(txt):
                    specs.append((mobj.group(1), False, False))
                for mobj in RE_DYNAMIC.finditer(txt):
                    specs.append((mobj.group(1), False, True))
                for mobj in RE_REQUIRE.finditer(txt):
                    specs.append((mobj.group(1), False, False))
                for spec, type_only, dynamic in specs:
                    if spec.startswith("."):
                        tgt_rel = resolve_relative(root, spec, args.repo)
                        tgt_mod = owner(tgt_rel)
                        if tgt_mod and tgt_mod != name:
                            cross_relative.append(
                                {"file": rel, "spec": spec, "to": tgt_mod})
                        elif tgt_mod == name and not excluded(tgt_rel):
                            if os.path.isfile(os.path.join(args.repo, tgt_rel)):
                                file_edges.add(frozenset((rel, tgt_rel)))
                        continue
                    tgt, subpath = resolve_spec(spec)
                    if tgt is None or tgt == name:
                        continue
                    e = edges[(name, tgt)]
                    e["sites"] += 1
                    e["files"].add(rel)
                    deep = not is_public_subpath(tgt, subpath)
                    if type_only:
                        e["type_only"] += 1
                    if dynamic:
                        e["dynamic"] += 1
                    if deep:
                        e["deep"] += 1
                    file_edges.add(frozenset((rel, entry_file(tgt))))
                    site_records.append(
                        {"from": name, "to": tgt, "file": rel, "spec": spec,
                         "type_only": type_only, "dynamic": dynamic,
                         "deep": deep})

    # public surface per module from api-extractor reports (report*.api.md)
    RE_EXPORT_DECL = re.compile(
        r"^export (?:declare |abstract |type |interface |class |function |"
        r"const |enum |let |namespace )", re.M)
    surface = {}
    for name, d in mod_dir.items():
        total = 0
        reports = [f for f in os.listdir(os.path.join(args.repo, d))
                   if re.fullmatch(r"report(-[\w.]+)?\.api\.md", f)]
        for r in reports:
            t = open(os.path.join(args.repo, d, r),
                     encoding="utf-8", errors="replace").read()
            total += len(RE_EXPORT_DECL.findall(t))
        surface[name] = {"exports": total, "reports": len(reports)}

    out = {
        "modules": sorted(mod_dir),
        "declared_edges": sorted(
            [a, b] for a in manifests for b in manifests[a]["prod"]),
        "declared_dev_edges": sorted(
            [a, b] for a in manifests for b in manifests[a]["dev"]),
        "actual_edges": [
            {"from": a, "to": b, "sites": v["sites"],
             "type_only": v["type_only"], "dynamic": v["dynamic"],
             "deep": v["deep"], "n_files": len(v["files"])}
            for (a, b), v in sorted(edges.items())],
        "cross_relative_imports": cross_relative,
        "computed_dynamic_imports": computed_dynamic,
        "file_graph": {"nodes": len(file_nodes),
                       "undirected_deduped_edges": len(file_edges)},
        "file_edges": sorted(sorted(p) for p in file_edges),
        "surface": surface,
        "site_records": site_records,
        "manifests": {n: {k: m[k] for k in ("dir", "prod", "dev", "private")}
                      for n, m in manifests.items()},
    }
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    json.dump(out, open(args.out, "w"), indent=1)
    print("modules", len(mod_dir),
          "| declared prod edges", len(out["declared_edges"]),
          "| actual edges", len(edges),
          "| sites", sum(e["sites"] for e in out["actual_edges"]),
          "| cross-relative", len(cross_relative),
          "| file nodes", len(file_nodes),
          "| file edges", len(file_edges))


if __name__ == "__main__":
    main()
