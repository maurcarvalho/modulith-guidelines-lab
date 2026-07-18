#!/usr/bin/env python3
"""n8n-io/n8n — module graph extraction (Phase 3 full evaluation).

Repo: https://github.com/n8n-io/n8n.git
Pinned SHA: 26caaa876f2b787cd665631ce9cf656fd4abca01
Clone date: 2026-07-17

Modules = 56 pnpm workspace packages frozen in data/module-maps/n8n.json.
Declared graph = workspace-package names listed in each package's package.json
(dependencies + devDependencies + peerDependencies + optionalDependencies,
`workspace:*` or plain). Violation = an observed cross-package import whose
target workspace package is NOT declared in the importer's package.json
(the strict TS violation class; same class turbo boundaries calls
"undeclared dependency").

Actual graph, two extractors, merged with per-site provenance:
  1. dependency-cruiser (tool-resolved) per package over .ts/.js/.mjs/.cjs/.tsx,
     with the package tsconfig when present (--ts-pre-compilation-deps so
     type-only imports are captured and flagged).
  2. regex scan over .vue single-file components (dependency-cruiser cannot
     parse Vue SFCs); same specifier→package mapping; edges spot-verified.

Cross-package edges are mapped by import SPECIFIER → workspace package name
(exact name or name + '/subpath'). This is exact in a pnpm workspace: cross-
package imports can only enter through the package name (the editor-ui tsconfig
aliases redirect package-name specifiers to source for typechecking; the
specifier in code is still the package name). Relative imports never leave a
package directory (verified: no '../..'-escaping resolved edge crosses a
package boundary).

File-level graph for newman_q: relative edges resolved lexically
(.ts/.tsx/.js/.vue//index.*) + cross-package edges attributed to the target
package's entry file (adapter delta: logged in the module map).

Public surface (API boundary ratio): package.json `exports` subpath set when
present, else the bare package name only ('main'-only packages). A site is
boundary-respecting when its specifier is the bare name or an exports-declared
subpath; deep subpath imports bypass the surface.

Usage (from lab root, depcruise+typescript on PATH/NODE_PATH):
  python3 scripts/n8n_graph.py --repo workdir/n8n \
      --map data/module-maps/n8n.json --raw-out tmp/n8n-depcruise \
      --out data/raw/n8n/graph.json
"""

import argparse
import fnmatch
import json
import os
import re
import subprocess
import sys
from collections import defaultdict

EXCL_RE = (
    r"(^|/)(node_modules|dist|\.turbo|coverage|__tests__|__snapshots__|__mocks__"
    r"|test|tests|fixtures|e2e|mocks)(/|$)"
    r"|\.(test|spec|stories|cy)\.[cm]?[jt]sx?$|\.test-d\.ts$|\.d\.ts$"
    r"|(^|/)(vite|vitest|jest|playwright)\.config\.[cm]?[jt]s$"
    r"|(^|/)(eslint|gulpfile)\.config\.[cm]?[jt]s$|(^|/)\.storybook(/|$)"
)

IMPORT_RE = re.compile(
    r"""(?:^|\s)import\s+(?:type\s+)?(?:[\w$*{},\s]+?\s+from\s+)?['"]([^'"]+)['"]"""
    r"""|(?:^|\s)export\s+(?:type\s+)?[\w$*{},\s]*?\s+from\s+['"]([^'"]+)['"]"""
    r"""|import\s*\(\s*['"]([^'"]+)['"]\s*\)"""
    r"""|require\s*\(\s*['"]([^'"]+)['"]\s*\)""",
    re.M,
)
TYPE_ONLY_RE = re.compile(r"import\s+type\s")


def load_map(path):
    mm = json.load(open(path))
    modules = {}
    for name, globs in mm["modules"].items():
        # glob convention in the frozen map: '<pkgdir>/**'
        modules[name] = globs[0][: -len("/**")]
    return modules, mm["exclude"]


def excluded(relpath, exclude_globs):
    for g in exclude_globs:
        if fnmatch.fnmatch(relpath, g):
            return True
    return False


def pkg_meta(repo, pkgdir):
    pj = os.path.join(repo, pkgdir, "package.json")
    if not os.path.exists(pj):
        return None
    d = json.load(open(pj))
    declared = set()
    for field in ("dependencies", "devDependencies", "peerDependencies",
                  "optionalDependencies"):
        declared.update((d.get(field) or {}).keys())
    exports = d.get("exports")
    subpaths = None
    if isinstance(exports, dict):
        subpaths = {k[2:] for k in exports if k.startswith("./")}
    return {"name": d["name"], "declared": declared, "exports_subpaths": subpaths}


def run_depcruise(repo, pkgdir, raw_out):
    """Run from the package dir (TS resolves tsconfig `include` against CWD);
    re-prefix all paths in the output with pkgdir."""
    out_file = os.path.join(raw_out, pkgdir.replace("/", "__") + ".json")
    if not os.path.exists(out_file):
        cmd = ["depcruise", ".", "--no-config", "--output-type", "json",
               "--ts-pre-compilation-deps", "--exclude", EXCL_RE]
        if os.path.exists(os.path.join(repo, pkgdir, "tsconfig.json")):
            cmd += ["--ts-config", "tsconfig.json"]
        r = subprocess.run(cmd, cwd=os.path.join(repo, pkgdir),
                           capture_output=True, text=True)
        if r.returncode > 1 or not r.stdout.strip().startswith("{"):
            sys.stderr.write(f"depcruise FAILED on {pkgdir}: {r.stderr[-400:]}\n")
            return None
        open(out_file, "w").write(r.stdout)
    dc = json.load(open(out_file))
    for m in dc["modules"]:
        m["source"] = os.path.normpath(os.path.join(pkgdir, m["source"]))
        for dep in m["dependencies"]:
            if dep.get("resolved") and not dep.get("couldNotResolve") \
                    and dep["module"].startswith("."):
                dep["resolved"] = os.path.normpath(
                    os.path.join(pkgdir, dep["resolved"]))
    return dc


def lexical_resolve(repo, srcdir, spec):
    """Resolve a relative specifier to a repo-relative file, or None."""
    base = os.path.normpath(os.path.join(srcdir, spec))
    for cand in (base, base + ".ts", base + ".tsx", base + ".js", base + ".mjs",
                 base + ".cjs", base + ".vue",
                 os.path.join(base, "index.ts"), os.path.join(base, "index.js"),
                 os.path.join(base, "index.vue")):
        if os.path.isfile(os.path.join(repo, cand)):
            return cand
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--map", required=True)
    ap.add_argument("--raw-out", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    os.makedirs(args.raw_out, exist_ok=True)

    modules, exclude_globs = load_map(args.map)
    dir_of = dict(modules)  # name -> pkgdir
    meta = {}
    for name, pkgdir in modules.items():
        m = pkg_meta(args.repo, pkgdir)
        if m:
            assert m["name"] == name, f"{pkgdir}: {m['name']} != {name}"
            meta[name] = m
    names_by_len = sorted(meta.keys(), key=len, reverse=True)

    def spec_to_pkg(spec):
        for n in names_by_len:
            if spec == n or spec.startswith(n + "/"):
                return n, spec[len(n) + 1:] or None
        return None, None

    module_of_file = {}

    def module_of(relpath):
        if relpath in module_of_file:
            return module_of_file[relpath]
        mod = None
        for name, pkgdir in modules.items():
            if relpath.startswith(pkgdir + "/"):
                mod = name
                break
        module_of_file[relpath] = mod
        return mod


    sites = []          # cross-package reference sites
    file_edges = set()  # (src_file, dst_file) undirected-deduped later
    files_seen = set()
    vue_edge_count = 0

    # --- extractor 1: dependency-cruiser per package (.ts/.js) ---
    for name, pkgdir in sorted(modules.items()):
        if name not in meta:  # task-runner-python: no JS
            continue
        dc = run_depcruise(args.repo, pkgdir, args.raw_out)
        if dc is None:
            continue
        for m in dc["modules"]:
            src = m["source"]
            if re.search(EXCL_RE, src) or excluded(src, exclude_globs):
                continue
            if module_of(src) != name:
                continue
            files_seen.add(src)
            for dep in m["dependencies"]:
                spec = dep["module"]
                type_only = "type-only" in (dep.get("dependencyTypes") or [])
                dynamic = bool(dep.get("dynamic"))
                if spec.startswith("."):
                    dst = dep.get("resolved") if not dep.get("couldNotResolve") \
                        else lexical_resolve(args.repo, os.path.dirname(src), spec)
                    # path-normalized target module (no file-existence requirement:
                    # catches imports of other packages' dist/ trees)
                    tgt_path = dst or os.path.normpath(
                        os.path.join(os.path.dirname(src), spec))
                    tgt_mod = module_of(tgt_path + "/") if tgt_path else None
                    if tgt_mod and tgt_mod != name:
                        # relative cross-package reach-in (never entrypoint)
                        sites.append({"src_file": src, "src": name, "dst": tgt_mod,
                                      "specifier": spec, "subpath": "<relative>",
                                      "type_only": type_only, "dynamic": dynamic,
                                      "via": "depcruise-relative"})
                    if dst and not re.search(EXCL_RE, dst) \
                            and not excluded(dst, exclude_globs) and module_of(dst):
                        file_edges.add((src, dst))
                    continue
                pkg, subpath = spec_to_pkg(spec)
                if pkg and pkg != name:
                    sites.append({"src_file": src, "src": name, "dst": pkg,
                                  "specifier": spec, "subpath": subpath,
                                  "type_only": type_only, "dynamic": dynamic,
                                  "via": "depcruise"})

    # --- extractor 2: .vue SFC regex scan ---
    for name, pkgdir in sorted(modules.items()):
        absdir = os.path.join(args.repo, pkgdir)
        for root, dirs, fns in os.walk(absdir):
            rel_root = os.path.relpath(root, args.repo)
            if re.search(EXCL_RE, rel_root + "/"):
                dirs[:] = []
                continue
            for fn in fns:
                if not fn.endswith(".vue"):
                    continue
                rel = os.path.join(rel_root, fn)
                if re.search(EXCL_RE, rel) or excluded(rel, exclude_globs):
                    continue
                files_seen.add(rel)
                text = open(os.path.join(args.repo, rel), encoding="utf-8",
                            errors="replace").read()
                for mt in IMPORT_RE.finditer(text):
                    spec = next(g for g in mt.groups() if g)
                    if spec.startswith("."):
                        dst = lexical_resolve(args.repo, rel_root, spec)
                        tgt_path = dst or os.path.normpath(
                            os.path.join(rel_root, spec))
                        tgt_mod = module_of(tgt_path + "/") if tgt_path else None
                        if tgt_mod and tgt_mod != name:
                            sites.append({"src_file": rel, "src": name,
                                          "dst": tgt_mod, "specifier": spec,
                                          "subpath": "<relative>",
                                          "type_only": False, "dynamic": False,
                                          "via": "vue-scan-relative"})
                        if dst and not re.search(EXCL_RE, dst) \
                                and not excluded(dst, exclude_globs) and module_of(dst):
                            file_edges.add((rel, dst))
                        continue
                    if spec.startswith("@/"):  # intra-package alias
                        dst = lexical_resolve(args.repo, os.path.join(pkgdir, "src"),
                                              spec[2:] if spec != "@/" else ".")
                        if dst:
                            file_edges.add((rel, dst))
                        continue
                    pkg, subpath = spec_to_pkg(spec)
                    if pkg and pkg != name:
                        vue_edge_count += 1
                        sites.append({"src_file": rel, "src": name, "dst": pkg,
                                      "specifier": spec, "subpath": subpath,
                                      "type_only": bool(TYPE_ONLY_RE.search(
                                          text[max(0, mt.start() - 1):mt.end()])),
                                      "dynamic": "import(" in mt.group(0),
                                      "via": "vue-scan"})

    # --- module graph ---
    edge_sites = defaultdict(list)
    for s in sites:
        edge_sites[(s["src"], s["dst"])].append(s)
    edges_actual = sorted(edge_sites.keys())

    declared_edges = set()
    for name, m in meta.items():
        for dep in m["declared"]:
            if dep in modules and dep != name:
                declared_edges.add((name, dep))

    violations = [e for e in edges_actual if e not in declared_edges]
    type_only_edges = [e for e in edges_actual
                       if all(s["type_only"] for s in edge_sites[e])]
    declared_unused = sorted(declared_edges - set(edges_actual))

    # cross-package file edges → attribute to target entry for the file graph
    for s in sites:
        pkgdir = dir_of[s["dst"]]
        sub = s["subpath"] if s["subpath"] not in (None, "<relative>") else "index"
        entry = lexical_resolve(args.repo, pkgdir, "./src/" + sub)
        if entry is None:
            entry = lexical_resolve(args.repo, pkgdir, "./src/index") or \
                (pkgdir + "/package.json")
        file_edges.add((s["src_file"], entry))

    # API boundary ratio over sites
    def respects(s):
        sub = s["subpath"]
        if sub is None:
            return True
        exp = meta[s["dst"]]["exports_subpaths"]
        if exp is not None:
            if sub in exp:
                return True
            return any(fnmatch.fnmatch(sub, p.replace("*", "*")) for p in exp
                       if "*" in p)
        return False  # main-only package: any subpath is a deep import

    n_sites = len(sites)
    respecting = sum(1 for s in sites if respects(s))

    out = {
        "repo": "n8n-io/n8n",
        "sha": subprocess.run(["git", "rev-parse", "HEAD"], cwd=args.repo,
                              capture_output=True, text=True).stdout.strip(),
        "modules": len(modules),
        "js_modules_with_manifest": len(meta),
        "files_in_graph": len(files_seen),
        "cross_package_sites": n_sites,
        "sites_type_only": sum(1 for s in sites if s["type_only"]),
        "sites_dynamic": sum(1 for s in sites if s["dynamic"]),
        "sites_via_vue_scan": vue_edge_count,
        "edges_actual": len(edges_actual),
        "edges_declared": len(declared_edges),
        "violations": len(violations),
        "violation_edges": [list(e) for e in violations],
        "violation_sites": {f"{a}->{b}": len(edge_sites[(a, b)])
                            for a, b in violations},
        "type_only_only_edges": [list(e) for e in type_only_edges],
        "declared_unused_edges": len(declared_unused),
        "declared_unused_list": [list(e) for e in declared_unused],
        "api_sites_total": n_sites,
        "api_sites_respecting": respecting,
        "api_boundary_ratio": round(respecting / n_sites, 4) if n_sites else None,
        "edge_site_counts": {f"{a}->{b}": len(v)
                             for (a, b), v in sorted(edge_sites.items())},
        "adjacency": sorted([list(e) for e in edges_actual]),
        "declared_adjacency": sorted([list(e) for e in declared_edges]),
        "file_edges": sorted([list(e) for e in file_edges]),
    }
    json.dump(out, open(args.out, "w"), indent=1)
    # site dump for ISI sampling
    json.dump(sites, open(args.out.replace(".json", "_sites.json"), "w"), indent=0)
    print(json.dumps({k: out[k] for k in
                      ("files_in_graph", "cross_package_sites", "edges_actual",
                       "edges_declared", "violations", "declared_unused_edges",
                       "api_boundary_ratio", "sites_type_only",
                       "sites_via_vue_scan")}, indent=1))


if __name__ == "__main__":
    main()
