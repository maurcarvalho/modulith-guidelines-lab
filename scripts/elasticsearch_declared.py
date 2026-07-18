#!/usr/bin/env python3
"""Declared inter-module dependency graph for elastic/elasticsearch.

Two declaration layers are extracted and compared:

1. Gradle build layer: per-module build.gradle project() dependencies in
   PRODUCTION configurations (api, implementation, compileOnly, runtimeOnly),
   plus two documented implicit idioms:
     - root build.gradle (line ~317) injects `compileOnly project(':server')`
       into every project applying BaseInternalPluginBuildPlugin (all in-tree
       esplugin modules: modules/*, plugins/*, x-pack/plugin/* with esplugin);
     - `esplugin { extendedPlugins = [...] }` declares guarded SPI/classloader
       extension edges (plugin-name -> module resolved via esplugin names).
2. JPMS layer: module-info.java `requires` clauses in production sources,
   with JPMS module names resolved to map modules by containment.

Nested Gradle subprojects fold into their top-level map module (frozen map
decision); qa/, examples/ and test configurations are excluded.

Usage:
  python3 scripts/elasticsearch_declared.py --repo workdir/elasticsearch \
      --map data/module-maps/elasticsearch.json > data/raw/elasticsearch/declared.json
"""
import argparse
import json
import re
from collections import defaultdict
from pathlib import Path

PROD_CONFIGS = ("api", "implementation", "compileOnly", "runtimeOnly")
DEP_RE = re.compile(
    r"^\s*(api|implementation|compileOnly|runtimeOnly)\s*[\( ]\s*"
    r"(?:project\s*\(\s*(?:path\s*:\s*)?['\"](:[^'\"]+)['\"]"
    r"|project\s*\(\s*(?:path\s*:\s*)?xpackModule\s*\(\s*['\"]([^'\"]+)['\"]\s*\)\s*\))",
    re.M,
)
ESPLUGIN_NAME_RE = re.compile(r"esplugin\s*\{[^}]*?name\s*=?\s*['\"]([^'\"]+)['\"]", re.S)
EXTENDED_RE = re.compile(r"extendedPlugins\s*=\s*\[([^\]]*)\]")
MODULE_DECL_RE = re.compile(r"^\s*(?:open\s+)?module\s+([\w.]+)\s*\{", re.M)
REQUIRES_RE = re.compile(r"^\s*requires\s+(?:static\s+)?(?:transitive\s+)?([\w.]+)\s*;", re.M)
EXPORTS_RE = re.compile(r"^\s*exports\s+([\w.]+)\s*(to\s+[\w.,\s]+)?;", re.M)


def module_dirs(mm):
    return {name: globs[0][:-3] for name, globs in mm["modules"].items()}  # strip '/**'


def gradle_path_to_module(path, dirs_by_module):
    """Map a Gradle project path to a map module (top-level fold)."""
    parts = path.lstrip(":").split(":")
    if parts[0] == "server":
        return "server"
    if parts[0] == "libs" and len(parts) >= 2:
        cand = "libs:" + parts[1]
        return cand if cand in dirs_by_module else None
    if parts[0] == "modules" and len(parts) >= 2:
        cand = "modules:" + parts[1]
        return cand if cand in dirs_by_module else None
    if parts[0] == "plugins" and len(parts) >= 2:
        cand = "plugins:" + parts[1]
        return cand if cand in dirs_by_module else None
    if parts[0] == "x-pack" and len(parts) >= 3 and parts[1] == "plugin":
        cand = "xpack:" + parts[2]
        return cand if cand in dirs_by_module else None
    if parts[0] == "x-pack" and len(parts) >= 3 and parts[1] == "libs":
        cand = "xpack-libs:" + parts[2]
        return cand if cand in dirs_by_module else None
    if parts[0] == "distribution" and len(parts) >= 3 and parts[1] == "tools":
        cand = "tools:" + parts[2]
        return cand if cand in dirs_by_module else None
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--map", required=True)
    args = ap.parse_args()
    repo = Path(args.repo)
    mm = json.loads(Path(args.map).read_text())
    dirs = module_dirs(mm)

    edges = defaultdict(set)          # (src,dst) -> set of configs
    out_of_scope = defaultdict(set)   # gradle paths outside the map
    esplugin_names = {}               # plugin name -> module
    extended = defaultdict(list)      # module -> [plugin names]
    has_esplugin = set()

    for mod, d in dirs.items():
        gradles = []
        top = repo / d / "build.gradle"
        if top.exists():
            gradles.append(top)
        for g in (repo / d).rglob("build.gradle"):
            rel = g.relative_to(repo).as_posix()
            if g == top or "/qa/" in rel or "/examples/" in rel or "/src/" in rel or "/build/" in rel:
                continue
            gradles.append(g)
        for g in gradles:
            text = g.read_text(errors="replace")
            # strip comments
            text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
            text = re.sub(r"//[^\n]*", " ", text)
            for cfg, path, xp in DEP_RE.findall(text):
                gp = path if path else ":x-pack:plugin:" + xp
                dst = gradle_path_to_module(gp, dirs)
                if dst is None:
                    out_of_scope[mod].add(gp)
                elif dst != mod:
                    edges[(mod, dst)].add(cfg)
            m = ESPLUGIN_NAME_RE.search(text)
            if "esplugin" in text and g == top:
                has_esplugin.add(mod)
                name = m.group(1) if m else d.split("/")[-1]
                esplugin_names[name] = mod
            for ext in EXTENDED_RE.findall(text):
                names = re.findall(r"['\"]([^'\"]+)['\"]", ext)
                if names and g == top:
                    extended[mod].extend(names)

    # default esplugin names for modules/ and plugins/ (aggregate build.gradle
    # applies internal-es-plugin with name = project.name)
    for mod, d in dirs.items():
        if d.startswith(("modules/", "plugins/")):
            has_esplugin.add(mod)
            esplugin_names.setdefault(d.split("/")[-1], mod)

    # implicit compileOnly :server for every internal esplugin project
    implicit_server = set()
    for mod in sorted(has_esplugin):
        if mod != "server" and ("server" not in [d for (s, d) in edges if s == mod]):
            implicit_server.add(mod)
        edges[(mod, "server")].add("compileOnly-implicit")

    # extendedPlugins guarded edges
    guarded_ext = []
    for mod, plugins in extended.items():
        for pname in plugins:
            dst = esplugin_names.get(pname)
            if dst and dst != mod:
                edges[(mod, dst)].add("extendedPlugins")
                guarded_ext.append([mod, dst, pname])

    # JPMS layer
    jpms_name_to_module = {}
    jpms_requires = defaultdict(set)
    jpms_exports = defaultdict(list)  # map module -> [(pkg, qualified_to or None)]
    for mod, d in dirs.items():
        for mi in (repo / d).rglob("module-info.java"):
            rel = mi.relative_to(repo).as_posix()
            if "/src/main/" not in rel or "/qa/" in rel or "/build/" in rel or "/examples/" in rel:
                continue
            text = mi.read_text(errors="replace")
            text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
            text = re.sub(r"//[^\n]*", " ", text)
            md = MODULE_DECL_RE.search(text)
            if not md:
                continue
            jpms_name_to_module[md.group(1)] = mod
            for req in REQUIRES_RE.findall(text):
                jpms_requires[mod].add(req)
            for pkg, to in EXPORTS_RE.findall(text):
                jpms_exports[mod].append([pkg, to.strip() if to else None])

    jpms_edges = set()
    for mod, reqs in jpms_requires.items():
        for r in reqs:
            dst = jpms_name_to_module.get(r)
            if dst and dst != mod:
                jpms_edges.add((mod, dst))

    gradle_edges = {(s, d) for (s, d) in edges}
    both = gradle_edges & jpms_edges
    report = {
        "gradle_edges": [
            {"from": s, "to": d, "configs": sorted(c)} for (s, d), c in sorted(edges.items())
        ],
        "gradle_edge_count": len(gradle_edges),
        "implicit_server_edges": len(implicit_server),
        "esplugin_modules": sorted(has_esplugin),
        "esplugin_names": esplugin_names,
        "extended_plugins_edges": guarded_ext,
        "out_of_scope_deps": {k: sorted(v) for k, v in sorted(out_of_scope.items())},
        "jpms": {
            "descriptor_modules": len(jpms_name_to_module),
            "map_modules_with_jpms": len({m for m in jpms_requires} | {m for m in jpms_exports}),
            "name_to_module": jpms_name_to_module,
            "edges": sorted(["%s -> %s" % e for e in jpms_edges]),
            "edge_count": len(jpms_edges),
            "exports": {k: v for k, v in sorted(jpms_exports.items())},
            "overlap_with_gradle": len(both),
            "jpms_only": sorted(["%s -> %s" % e for e in jpms_edges - gradle_edges]),
            "gradle_only_count": len(gradle_edges - jpms_edges),
        },
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
