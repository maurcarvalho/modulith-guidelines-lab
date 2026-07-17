#!/usr/bin/env python3
"""Parse ABP [DependsOn(typeof(...))] attributes into a declared module graph.

Usage: python3 scripts/abp_dependson.py <repo_root> <module_map_json> <out_json>

Module class definitions are indexed across modules/*/src and framework/src;
each [DependsOn] on a module class in a named module yields declared edges
from its module to the module owning each referenced type. Edges to framework
classes are counted separately (platform). Test/demo/app trees excluded.
"""
import json, os, re, sys
from collections import defaultdict

repo, map_path, out_path = sys.argv[1], sys.argv[2], sys.argv[3]
mm = json.load(open(map_path))
modnames = set(mm["modules"])

def module_of(rel):
    p = rel.replace(os.sep, "/").split("/")
    if p[0] == "modules" and len(p) > 1 and p[1] in modnames:
        if "/test/" in rel or "/demo/" in rel or "/app/" in rel or "/host/" in rel:
            return None
        return p[1]
    if p[0] == "framework":
        return "platform:framework"
    return None

classdef = {}   # class name -> module
dependson = []  # (class, module, [targets])
pat_class = re.compile(r'\bclass\s+(\w+Module)\b')
pat_dep = re.compile(r'\[\s*DependsOn\s*\(([^\]]*?)\)\s*\]', re.S)
pat_typeof = re.compile(r'typeof\s*\(\s*([\w.]+)\s*\)')

for base in ("modules", "framework"):
    for dirpath, dirnames, filenames in os.walk(os.path.join(repo, base)):
        dirnames[:] = [d for d in dirnames if d not in (".git", "bin", "obj", "node_modules")]
        for fn in filenames:
            if not fn.endswith(".cs"):
                continue
            rel = os.path.relpath(os.path.join(dirpath, fn), repo)
            mod = module_of(rel)
            if mod is None:
                continue
            try:
                txt = open(os.path.join(dirpath, fn), encoding="utf-8", errors="replace").read()
            except OSError:
                continue
            for m in pat_class.finditer(txt):
                classdef.setdefault(m.group(1), mod)
            if "DependsOn" in txt:
                classes = pat_class.findall(txt)
                targets = []
                for dep in pat_dep.finditer(txt):
                    targets += [t.split(".")[-1] for t in pat_typeof.findall(dep.group(1))]
                if classes and targets:
                    dependson.append((classes[0], mod, rel, targets))

edges = set()
platform_deps = 0
unresolved = []
per_class = []
for cls, mod, rel, targets in dependson:
    if mod.startswith("platform:"):
        continue
    resolved = []
    for t in targets:
        tm = classdef.get(t)
        if tm is None:
            unresolved.append((cls, t))
        elif tm.startswith("platform:"):
            platform_deps += 1
        elif tm != mod:
            edges.add((mod, tm))
            resolved.append((t, tm))
    per_class.append({"class": cls, "module": mod, "file": rel,
                      "cross_module_targets": resolved})

out = {
    "declared_module_edges": sorted(edges),
    "module_classes_indexed": len(classdef),
    "dependson_sites": len(dependson),
    "platform_dependson_refs": platform_deps,
    "unresolved_typeofs": unresolved,
    "per_class": per_class,
}
json.dump(out, open(out_path, "w"), indent=2)
print("declared edges:", len(edges))
print(sorted(edges))
print("unresolved:", len(unresolved), "platform refs:", platform_deps)
