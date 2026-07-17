# Repo: https://github.com/kgrzybek/modular-monolith-with-ddd.git
# SHA:  91c8ef24b4cb6ef558c95d8267fa07d68c7059f8
# Clone date: 2026-07-17
# Builds the declared (csproj ProjectReference) and actual (using-directive) graphs.
# Run from the lab root: python3 data/raw/modular-monolith-with-ddd/graph.py
import json
import os
import re
import sys
from collections import defaultdict

ROOT = "workdir/modular-monolith-with-ddd"
MODULES = ["Administration", "Meetings", "Payments", "Registrations", "UserAccess"]
# Non-module units tracked for context (not counted in module metrics):
CONTEXT_UNITS = ["API", "BuildingBlocks"]


def unit_of(path):
    """Map a repo-relative path to a module or context unit; None if unmapped."""
    p = path.replace("\\", "/")
    m = re.match(r"src/Modules/([^/]+)/", p)
    if m and m.group(1) in MODULES:
        return m.group(1)
    if p.startswith("src/API/"):
        return "API"
    if p.startswith("src/BuildingBlocks/"):
        return "BuildingBlocks"
    return None


def is_test(path):
    p = path.replace("\\", "/")
    return bool(re.search(r"/(Tests|UnitTests|IntegrationTests|ArchTests|SUT)/", p))


# ---- collect csproj files and their ProjectReferences (declared graph) ----
csprojs = {}  # repo-rel csproj path -> {"unit":..., "refs":[repo-rel csproj paths]}
for dirpath, dirnames, filenames in os.walk(os.path.join(ROOT, "src")):
    dirnames[:] = [d for d in dirnames if d not in ("obj", "bin")]
    for fn in filenames:
        if fn.endswith(".csproj"):
            full = os.path.join(dirpath, fn)
            rel = os.path.relpath(full, ROOT).replace("\\", "/")
            text = open(full, encoding="utf-8-sig").read()
            refs = []
            for m in re.finditer(r'ProjectReference\s+Include="([^"]+)"', text):
                tgt = os.path.normpath(
                    os.path.join(os.path.dirname(full), m.group(1).replace("\\", "/"))
                )
                refs.append(os.path.relpath(tgt, ROOT).replace("\\", "/"))
            csprojs[rel] = {"unit": unit_of(rel), "refs": refs, "test": is_test(rel)}

# project name (default RootNamespace) per csproj
proj_ns = {p: os.path.splitext(os.path.basename(p))[0] for p in csprojs}

# declared module-level edges (non-test projects only)
declared_edges = set()
declared_proj_edges = []
integration_events_only = True
for p, info in csprojs.items():
    if info["test"] or info["unit"] not in MODULES:
        continue
    for r in info["refs"]:
        tu = unit_of(r)
        if tu in MODULES and tu != info["unit"]:
            declared_edges.add((info["unit"], tu))
            declared_proj_edges.append((p, r))
            if "IntegrationEvents" not in r:
                integration_events_only = False

# ---- actual graph: using directives in non-test module C# files ----
# Namespace prefixes per module (production projects):
mod_prefix = {m: f"CompanyName.MyMeetings.Modules.{m}" for m in MODULES}

actual_edges = defaultdict(int)  # (src_mod, dst_mod) -> reference-site count
edge_sites = defaultdict(list)  # (src,dst) -> [(file, line, using)]
surface_hits = defaultdict(int)  # (src,dst) -> sites hitting IntegrationEvents ns
nonsurface = defaultdict(list)
bb_edges = defaultdict(int)  # module -> BuildingBlocks using count
api_edges = defaultdict(int)  # API -> module using count

for dirpath, dirnames, filenames in os.walk(os.path.join(ROOT, "src")):
    dirnames[:] = [d for d in dirnames if d not in ("obj", "bin")]
    for fn in filenames:
        if not fn.endswith(".cs"):
            continue
        full = os.path.join(dirpath, fn)
        rel = os.path.relpath(full, ROOT).replace("\\", "/")
        if is_test(rel):
            continue
        u = unit_of(rel)
        if u is None:
            continue
        for i, line in enumerate(open(full, encoding="utf-8-sig"), 1):
            m = re.match(r"\s*using\s+(static\s+)?([A-Za-z_][\w.]*)\s*;", line)
            if not m:
                continue
            ns = m.group(2)
            if u == "API":
                for mod, pref in mod_prefix.items():
                    if ns.startswith(pref):
                        api_edges[mod] += 1
                continue
            if u == "BuildingBlocks":
                for mod, pref in mod_prefix.items():
                    if ns.startswith(pref):
                        actual_edges[("BuildingBlocks", mod)] += 1
                        edge_sites[("BuildingBlocks", mod)].append((rel, i, ns))
                continue
            # u is a module
            if ns.startswith("CompanyName.MyMeetings.BuildingBlocks"):
                bb_edges[u] += 1
                continue
            for mod, pref in mod_prefix.items():
                if mod == u:
                    continue
                if ns.startswith(pref):
                    actual_edges[(u, mod)] += 1
                    edge_sites[(u, mod)].append((rel, i, ns))
                    if ns.startswith(pref + ".IntegrationEvents"):
                        surface_hits[(u, mod)] += 1
                    else:
                        nonsurface[(u, mod)].append((rel, i, ns))

# file counts for coverage
all_cs, mod_cs = 0, 0
for dirpath, dirnames, filenames in os.walk(os.path.join(ROOT, "src")):
    dirnames[:] = [d for d in dirnames if d not in ("obj", "bin")]
    for fn in filenames:
        if fn.endswith(".cs"):
            rel = os.path.relpath(os.path.join(dirpath, fn), ROOT).replace("\\", "/")
            if is_test(rel):
                continue
            u = unit_of(rel)
            if u is not None:
                all_cs += 1
                if u in MODULES:
                    mod_cs += 1

out = {
    "declared_module_edges": sorted(declared_edges),
    "declared_project_edges": sorted(declared_proj_edges),
    "declared_cross_module_refs_are_integration_events_only": integration_events_only,
    "actual_module_edges": {f"{a}->{b}": n for (a, b), n in sorted(actual_edges.items())},
    "surface_hits": {f"{a}->{b}": n for (a, b), n in sorted(surface_hits.items())},
    "nonsurface_sites": {
        f"{a}->{b}": v for (a, b), v in sorted(nonsurface.items())
    },
    "module_to_buildingblocks_using_counts": dict(sorted(bb_edges.items())),
    "api_to_module_using_counts": dict(sorted(api_edges.items())),
    "edge_sites": {f"{a}->{b}": v for (a, b), v in sorted(edge_sites.items())},
    "files_mapped_nontest_cs": all_cs,
    "files_in_named_modules_nontest_cs": mod_cs,
    "n_csproj": len(csprojs),
}
json.dump(out, open(sys.argv[1], "w"), indent=1)
print(json.dumps({k: v for k, v in out.items() if k != "edge_sites"}, indent=1))
