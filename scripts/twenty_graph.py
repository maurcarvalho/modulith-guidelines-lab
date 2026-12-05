#!/usr/bin/env python3
"""twentyhq/twenty: module graph extraction (held-out replication, full evaluation).

Repo: https://github.com/twentyhq/twenty.git
Pinned SHA: dcd6683cac80aa3d0c9ec199372cacc8020b5e64
Clone date: 2026-07-17

Modules = the 146 named modules + residual frozen in data/module-maps/twenty.json
(143 NestJS module directories in three families of packages/twenty-server/src,
3 backend lib packages, residual server-platform-infra). The map is consumed as
is: file -> module by first matching glob in map order, after the map's own
exclude globs.

Actual graph (tool-resolved): dependency-cruiser per mapped package with the
package tsconfig (resolves the `src/*` and `@/*` path aliases) and
--ts-pre-compilation-deps (type-only imports are kept and flagged). No
node_modules install: cross-package imports stay unresolved in the raw output
and are resolved here by import SPECIFIER against the closed set of workspace
package names (exact name or name + '/subpath'), attributed to the target
package's entry file for that subpath (src/<subpath>/index.ts, else src/index.ts).

Outputs:
  --out        graph.json  (module edges with site counts, file edges, counters,
               package-tier declared-versus-actual comparison)
  --sites-out  graph_sites.jsonl (one cross-module reference site per line:
               the ISI sampling frame)

Package tier (reported separately from the frozen map's tier): every workspace
package with a package.json. Actual package edges come from a regex scan of
static and literal-dynamic import specifiers over each package's non-test
source (canonical exclude globs), plus relative imports that escape the package
directory. Two declarations are compared:
  manifest  workspace packages listed in the importer's package.json
  lint      the boundary rule as shipped: the rule's own hardcoded package->tag
            table and each package's depConstraints in its .oxlintrc.json

Usage (from the lab root; depcruise + typescript on PATH):
  python3 scripts/twenty_graph.py --repo workdir/twenty \
      --map data/module-maps/twenty.json --raw-out workdir/twenty-depcruise \
      --out data/raw/twenty/graph.json --sites-out data/raw/twenty/graph_sites.jsonl
"""
import argparse
import fnmatch
import glob
import json
import os
import re
import subprocess
from collections import Counter, defaultdict

MAPPED_PKGS = {  # package dir -> tsconfig, in the frozen map's scope
    "packages/twenty-server": "tsconfig.json",
    "packages/twenty-shared": "tsconfig.json",
    "packages/twenty-emails": "tsconfig.json",
    "packages/twenty-client-sdk": "tsconfig.json",
}
SRC_EXT = re.compile(r"\.(ts|tsx|js|jsx|mjs|cjs|mts|cts)$")
IMPORT_RE = re.compile(
    r"""(?:^|[\s;])import\s+(?:type\s+)?(?:[\w$*{},\s]+?\s+from\s+)?['"]([^'"\n]+)['"]"""
    r"""|(?:^|[\s;])export\s+(?:type\s+)?[\w$*{},\s]*?\s+from\s+['"]([^'"\n]+)['"]"""
    r"""|\bimport\s*\(\s*['"]([^'"\n]+)['"]\s*\)"""
    r"""|\brequire\s*\(\s*['"]([^'"\n]+)['"]\s*\)""",
    re.M,
)


def make_matchers(mm):
    excludes = mm["exclude"]
    modules = mm["modules"]
    cache = {}

    def excluded(p):
        return any(fnmatch.fnmatch(p, g) for g in excludes)

    def module_of(p):
        if p not in cache:
            cache[p] = None
            if not excluded(p):
                for name, globs in modules.items():
                    if any(fnmatch.fnmatch(p, g) for g in globs):
                        cache[p] = name
                        break
        return cache[p]

    return excluded, module_of


def workspace_packages(repo):
    pk = {}
    for pj in sorted(glob.glob(os.path.join(repo, "packages/*/package.json"))):
        d = json.load(open(pj))
        pdir = os.path.relpath(os.path.dirname(pj), repo)
        declared = sorted(
            k for kind in ("dependencies", "devDependencies", "peerDependencies",
                           "optionalDependencies") for k in d.get(kind, {}))
        tags = []
        prj = os.path.join(repo, pdir, "project.json")
        if os.path.exists(prj):
            tags = json.load(open(prj)).get("tags") or []
        pk[d["name"]] = {"dir": pdir, "deps": declared, "tags": tags,
                         "exports": sorted((d.get("exports") or {}).keys())
                         if isinstance(d.get("exports"), dict) else []}
    for n in pk:
        pk[n]["deps"] = [x for x in pk[n]["deps"] if x in pk]
    return pk


def spec_package(spec, names_longest_first):
    for n in names_longest_first:
        if spec == n or spec.startswith(n + "/"):
            return n
    return None


def lint_rule(repo):
    """Parse the shipped rule's package->tags table and per-package constraints."""
    src = open(os.path.join(
        repo, "packages/twenty-oxlint-rules/rules/enforce-module-boundaries.ts")).read()
    block = re.search(r"PACKAGE_TAG_MAP[^=]*=\s*\{(.*?)\};", src, re.S).group(1)
    tagmap = {m.group(1): re.findall(r"'([^']+)'", m.group(2))
              for m in re.finditer(r"'([^']+)':\s*\[([^\]]*)\]", block)}
    constraints = {}
    for rc in sorted(glob.glob(os.path.join(repo, "packages/*/.oxlintrc.json"))):
        cfg = json.load(open(rc))
        rule = (cfg.get("rules") or {}).get("twenty/enforce-module-boundaries")
        if isinstance(rule, list) and len(rule) > 1 and rule[0] in ("error", "warn"):
            constraints[os.path.basename(os.path.dirname(rc))] = {
                "severity": rule[0],
                "depConstraints": rule[1].get("depConstraints", [])}
    return tagmap, constraints


def lint_allows(src_dirname, dst_dirname, tagmap, constraints):
    """Port of isImportAllowed + resolveImportPackage. None = rule never fires
    (importer not configured, or target absent from the rule's package table)."""
    if src_dirname not in constraints or dst_dirname not in tagmap:
        return None
    if src_dirname == dst_dirname:
        return True
    stags, ttags = tagmap.get(src_dirname, []), tagmap[dst_dirname]
    for c in constraints[src_dirname]["depConstraints"]:
        if c["sourceTag"] not in stags:
            continue
        if not any(t in c["onlyDependOnLibsWithTags"] for t in ttags):
            return False
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--map", required=True)
    ap.add_argument("--raw-out", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--sites-out", required=True)
    args = ap.parse_args()

    mm = json.load(open(args.map))
    excluded, module_of = make_matchers(mm)
    pk = workspace_packages(args.repo)
    names = sorted(pk, key=len, reverse=True)
    dir_to_name = {v["dir"]: k for k, v in pk.items()}
    os.makedirs(args.raw_out, exist_ok=True)

    cnt = Counter()
    unresolved_local = []
    unmapped_ws = Counter()
    entry_missing = Counter()
    edge_sites = Counter()       # (src_mod, dst_mod) -> sites
    edge_type_only = Counter()
    file_edges = set()
    sites = []
    mapped_files = Counter()     # module -> files seen by the cruiser
    lib_surface = Counter()      # sites into the 3 lib packages by entry kind

    for pdir, tsconfig in MAPPED_PKGS.items():
        raw = os.path.join(args.raw_out, os.path.basename(pdir) + ".json")
        with open(raw, "w") as fh:
            subprocess.run(
                ["depcruise", "--no-config", "--ts-config", tsconfig,
                 "--ts-pre-compilation-deps", "--output-type", "json",
                 "--exclude", r"(^|/)(node_modules|dist)(/|$)", "src"],
                cwd=os.path.join(args.repo, pdir), stdout=fh,
                stderr=subprocess.DEVNULL, check=True)
        data = json.load(open(raw))
        for m in data["modules"]:
            if not m["source"].startswith("src/"):
                continue
            src_file = os.path.normpath(os.path.join(pdir, m["source"]))
            src_mod = module_of(src_file)
            if src_mod is None:
                cnt["source_files_excluded_or_unmapped"] += 1
                continue
            mapped_files[src_mod] += 1
            for dep in m.get("dependencies", []):
                cnt["deps_total"] += 1
                spec = dep["module"]
                type_only = "type-only" in dep.get("dependencyTypes", [])
                dst_file = None
                if dep.get("coreModule"):
                    cnt["deps_node_builtin"] += 1
                    continue
                if not dep.get("couldNotResolve"):
                    dst_file = os.path.normpath(os.path.join(pdir, dep["resolved"]))
                    cnt["deps_tool_resolved"] += 1
                else:
                    target = spec_package(spec, names)
                    if target is None:
                        if spec.startswith(".") or spec.startswith("src/") \
                                or spec.startswith("@/"):
                            cnt["deps_unresolved_local"] += 1
                            unresolved_local.append([src_file, spec])
                        else:
                            cnt["deps_external_npm"] += 1
                        continue
                    cnt["deps_workspace_specifier"] += 1
                    tdir = pk[target]["dir"]
                    if tdir not in MAPPED_PKGS:
                        unmapped_ws[target] += 1
                        continue
                    sub = spec[len(target):].strip("/")
                    cand = os.path.join(tdir, "src", sub, "index.ts") if sub \
                        else os.path.join(tdir, "src", "index.ts")
                    if not os.path.exists(os.path.join(args.repo, cand)):
                        entry_missing[spec] += 1
                        cand = os.path.join(tdir, "src", "index.ts")
                    dst_file = cand
                    key = "." if not sub else "./" + sub
                    lib_surface["via_exports_key" if key in pk[target]["exports"]
                                else "deep_subpath_not_in_exports"] += 1
                dst_mod = module_of(dst_file)
                if dst_mod is None:
                    cnt["deps_target_excluded_or_unmapped"] += 1
                    continue
                cnt["deps_mapped"] += 1
                if src_file != dst_file:
                    file_edges.add((src_file, dst_file))
                if src_mod == dst_mod:
                    cnt["sites_intra_module"] += 1
                    continue
                cnt["sites_cross_module"] += 1
                if type_only:
                    cnt["sites_cross_module_type_only"] += 1
                    edge_type_only[(src_mod, dst_mod)] += 1
                if dep.get("dynamic"):
                    cnt["sites_cross_module_dynamic"] += 1
                # relative reach-in into a lib package (bypasses its entry)
                if not dep.get("couldNotResolve") and dst_mod.startswith("pkg/") \
                        and src_mod != dst_mod:
                    lib_surface["relative_reach_in"] += 1
                edge_sites[(src_mod, dst_mod)] += 1
                sites.append({"src": src_mod, "dst": dst_mod, "src_file": src_file,
                              "dst_file": dst_file, "specifier": spec,
                              "type_only": type_only,
                              "dynamic": bool(dep.get("dynamic"))})

    # ---- package tier -------------------------------------------------------
    tagmap, constraints = lint_rule(args.repo)
    pkg_edges = defaultdict(Counter)        # (src, dst) -> {"source": n, "all": n}
    escapes = Counter()
    lint_hits = Counter()
    lint_hit_examples = defaultdict(list)
    for name, info in pk.items():
        pdir = info["dir"]
        for root, dirs, fns in os.walk(os.path.join(args.repo, pdir)):
            dirs[:] = [d for d in dirs if d not in ("node_modules", "dist", ".git")]
            for fn in fns:
                if not SRC_EXT.search(fn):
                    continue
                rel = os.path.relpath(os.path.join(root, fn), args.repo)
                is_source = not excluded(rel)
                try:
                    text = open(os.path.join(args.repo, rel), encoding="utf-8",
                                errors="replace").read()
                except OSError:
                    continue
                for mt in IMPORT_RE.finditer(text):
                    spec = next(g for g in mt.groups() if g)
                    target = spec_package(spec, names)
                    if target is None and spec.startswith("."):
                        tgt = os.path.normpath(os.path.join(os.path.dirname(rel), spec))
                        tp = "/".join(tgt.split("/")[:2])
                        if tp != pdir and tp in dir_to_name:
                            target = dir_to_name[tp]
                            escapes[(name, target)] += 1
                    if target is None or target == name:
                        continue
                    pkg_edges[(name, target)]["all"] += 1
                    if is_source:
                        pkg_edges[(name, target)]["source"] += 1
                    verdict = lint_allows(os.path.basename(pdir),
                                          os.path.basename(pk[target]["dir"]),
                                          tagmap, constraints)
                    if verdict is False:
                        lint_hits[(name, target)] += 1
                        if len(lint_hit_examples[(name, target)]) < 5:
                            lint_hit_examples[(name, target)].append(rel)

    declared_manifest = sorted((s, d) for s, i in pk.items() for d in i["deps"])
    actual_src = sorted(e for e, c in pkg_edges.items() if c["source"] > 0)
    viol_manifest = [e for e in actual_src if e not in set(declared_manifest)]
    unused_manifest = [e for e in declared_manifest if e not in set(actual_src)]
    lint_blind = sorted(
        e for e in actual_src
        if os.path.basename(pk[e[0]]["dir"]) in constraints
        and os.path.basename(pk[e[1]]["dir"]) not in tagmap)

    def fmt(edges):
        return [{"edge": f"{s} -> {d}", "sites_source": pkg_edges[(s, d)]["source"],
                 "sites_all_files": pkg_edges[(s, d)]["all"],
                 "relative_escape_sites": escapes[(s, d)]} for s, d in edges]

    package_tier = {
        "packages": len(pk),
        "tags_project_json": {n: i["tags"] for n, i in sorted(pk.items())},
        "manifest": {
            "edges_declared": len(declared_manifest),
            "edges_actual": len(actual_src),
            "violations": len(viol_manifest),
            "violation_rate": round(len(viol_manifest) / len(actual_src), 4)
            if actual_src else None,
            "violation_edges": fmt(viol_manifest),
            "declared_unused_edges": len(unused_manifest),
            "declared_unused_list": [f"{s} -> {d}" for s, d in unused_manifest],
            "actual_edges": fmt(actual_src),
        },
        "lint_rule": {
            "rule_package_tag_table": tagmap,
            "configured_packages": constraints,
            "workspace_packages_absent_from_rule_table": sorted(
                os.path.basename(i["dir"]) for i in pk.values()
                if os.path.basename(i["dir"]) not in tagmap),
            "rule_violation_sites_all_files": sum(lint_hits.values()),
            "rule_violation_edges": [
                {"edge": f"{s} -> {d}", "sites": n,
                 "examples": lint_hit_examples[(s, d)]}
                for (s, d), n in sorted(lint_hits.items())],
            "edges_from_configured_packages_the_rule_cannot_see": fmt(lint_blind),
        },
    }

    modules = list(mm["modules"].keys())
    out = {
        "repo": "twentyhq/twenty",
        "url": "https://github.com/twentyhq/twenty.git",
        "sha": "dcd6683cac80aa3d0c9ec199372cacc8020b5e64",
        "clone_date": "2026-07-17",
        "extractor": "dependency-cruiser --ts-config <pkg>/tsconfig.json "
                     "--ts-pre-compilation-deps, per mapped package; workspace "
                     "specifiers resolved against package names",
        "modules": modules,
        "residual": mm.get("residual"),
        "mapped_files_by_module": dict(mapped_files),
        "counters": dict(cnt),
        "unresolved_local": unresolved_local,
        "unmapped_workspace_targets": dict(unmapped_ws),
        "entry_missing": dict(entry_missing),
        "lib_package_surface_sites": dict(lib_surface),
        "type_only_share_cross_module": round(
            cnt["sites_cross_module_type_only"] / cnt["sites_cross_module"], 4),
        "adjacency": sorted([s, d, n, edge_type_only[(s, d)]]
                            for (s, d), n in edge_sites.items()),
        "adjacency_columns": ["src", "dst", "sites", "type_only_sites"],
        "file_edges": sorted(file_edges),
        "package_tier": package_tier,
    }
    with open(args.out, "w") as fh:
        json.dump(out, fh, indent=1)
    with open(args.sites_out, "w") as fh:
        for s in sorted(sites, key=lambda x: (x["src_file"], x["specifier"])):
            fh.write(json.dumps(s) + "\n")
    print(json.dumps({"counters": dict(cnt), "module_edges": len(edge_sites),
                      "file_edges": len(file_edges),
                      "unresolved_local": unresolved_local,
                      "unmapped_workspace_targets": dict(unmapped_ws),
                      "entry_missing": dict(entry_missing),
                      "lib_package_surface_sites": dict(lib_surface),
                      "type_only_share_cross_module":
                          out["type_only_share_cross_module"],
                      "package_tier_manifest": {
                          k: v for k, v in package_tier["manifest"].items()
                          if k != "actual_edges"},
                      "package_tier_lint": {
                          k: v for k, v in package_tier["lint_rule"].items()
                          if k not in ("rule_package_tag_table",
                                       "configured_packages")}}, indent=1))


if __name__ == "__main__":
    main()
