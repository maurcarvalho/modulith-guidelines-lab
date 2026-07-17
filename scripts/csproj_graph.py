#!/usr/bin/env python3
"""Build project- and module-level dependency graphs for a .NET repo from
<ProjectReference> declarations in .csproj files (the MSBuild-enforced graph).

Usage: python3 scripts/csproj_graph.py <repo_root> <module_map_json> <out_json>

Module membership = top-level directory match against the module map globs
(assumes globs of the form 'modules/<name>/**'). Projects outside all modules
are tagged 'platform:<top-dir>' (e.g., framework) and cross-edges into them are
counted separately, not as module edges. Test projects (path contains '/test/'
or name ends with .Tests) are excluded from module-graph edges.

Outputs: project->module assignment, project-level cross-module edges,
module-level unweighted edges, fan-in/out, instability, SCCs, dependency
attraction, api-boundary tally (target project name ending in
.Application.Contracts/.Domain.Shared/.HttpApi.Client = declared surface),
newman_q on the project-level reference graph under the module partition.
"""
import json, os, re, sys
from collections import defaultdict

repo, map_path, out_path = sys.argv[1], sys.argv[2], sys.argv[3]
mm = json.load(open(map_path))
modules = {name: name for name in mm["modules"]}

CONTRACT_SUFFIX = (".Application.Contracts", ".Domain.Shared", ".HttpApi.Client")

def module_of(relpath):
    parts = relpath.replace(os.sep, "/").split("/")
    if parts[0] == "modules" and len(parts) > 1 and parts[1] in modules:
        return parts[1]
    return "platform:" + parts[0]

def is_test(relpath, name):
    p = relpath.replace(os.sep, "/")
    return "/test/" in p or "/demo/" in p or "/app/" in p or "/host/" in p or name.endswith(".Tests") or ".Tests." in name

projects = {}  # relpath(dir) -> {name, module, test}
refs = []      # (src_project_relcsproj, dst_project_relcsproj)
for dirpath, dirnames, filenames in os.walk(repo):
    dirnames[:] = [d for d in dirnames if d not in (".git", "node_modules", "bin", "obj")]
    for fn in filenames:
        if fn.endswith(".csproj"):
            full = os.path.join(dirpath, fn)
            rel = os.path.relpath(full, repo)
            name = fn[:-7]
            projects[rel] = {"name": name, "module": module_of(rel), "test": is_test(rel, name)}
            try:
                txt = open(full, encoding="utf-8", errors="replace").read()
            except OSError:
                continue
            for mref in re.finditer(r'<ProjectReference\s+Include="([^"]+)"', txt):
                tgt = os.path.normpath(os.path.join(dirpath, mref.group(1).replace("\\", "/")))
                refs.append((rel, os.path.relpath(tgt, repo)))

# project-level cross-module edges (non-test sources, module-to-module only)
proj_edges = []
mod_edges = set()
edge_weight = defaultdict(int)
api_hits = 0
cross_total = 0
platform_edges = defaultdict(int)
for src, dst in refs:
    ps, pd = projects.get(src), projects.get(dst)
    if not ps or not pd or ps["test"]:
        continue
    ms, md = ps["module"], pd["module"]
    if ms.startswith("platform:"):
        continue
    if md.startswith("platform:"):
        platform_edges[(ms, md)] += 1
        continue
    if ms == md:
        continue
    proj_edges.append({"from": src, "to": dst, "from_module": ms, "to_module": md,
                       "surface": pd["name"].endswith(CONTRACT_SUFFIX)})
    mod_edges.add((ms, md))
    edge_weight[(ms, md)] += 1
    cross_total += 1
    if pd["name"].endswith(CONTRACT_SUFFIX):
        api_hits += 1

names = sorted(modules)
fan_out = {m: 0 for m in names}
fan_in = {m: 0 for m in names}
for a, b in mod_edges:
    fan_out[a] += 1
    fan_in[b] += 1

def median(xs):
    xs = sorted(xs)
    n = len(xs)
    return (xs[n // 2 - 1] + xs[n // 2]) / 2 if n % 2 == 0 else xs[n // 2]

inst = {}
for m in names:
    ce, ca = fan_out[m], fan_in[m]
    inst[m] = ce / (ca + ce) if (ca + ce) else None

# Tarjan SCC on module graph
adj = defaultdict(list)
for a, b in mod_edges:
    adj[a].append(b)
idx, low, onstk, stk, sccs = {}, {}, set(), [], []
counter = [0]
def strong(v):
    idx[v] = low[v] = counter[0]; counter[0] += 1
    stk.append(v); onstk.add(v)
    for w in adj[v]:
        if w not in idx:
            strong(w); low[v] = min(low[v], low[w])
        elif w in onstk:
            low[v] = min(low[v], idx[w])
    if low[v] == idx[v]:
        comp = []
        while True:
            w = stk.pop(); onstk.discard(w); comp.append(w)
            if w == v:
                break
        if len(comp) > 1:
            sccs.append(comp)
for v in names:
    if v not in idx:
        strong(v)

# newman_q on project-level graph (nodes=non-test module projects, undirected, deduped)
nodes = [p for p, i in projects.items() if not i["test"] and not i["module"].startswith("platform:")]
nodeset = set(nodes)
und = set()
for src, dst in refs:
    if src in nodeset and dst in nodeset:
        und.add(frozenset((src, dst)))
und = [tuple(e) for e in und if len(e) == 2]
m2 = len(und)
deg = defaultdict(int)
for a, b in und:
    deg[a] += 1; deg[b] += 1
q = 0.0
if m2:
    same = sum(1 for a, b in und if projects[a]["module"] == projects[b]["module"]) / m2
    exp = sum((sum(deg[n] for n in nodes if projects[n]["module"] == mod) / (2 * m2)) ** 2 for mod in names)
    q = same - exp

out = {
    "projects_total": len(projects),
    "module_projects_nontest": len(nodes),
    "project_cross_module_edges": proj_edges,
    "module_edges": sorted(mod_edges),
    "edge_weights": {f"{a}->{b}": w for (a, b), w in sorted(edge_weight.items())},
    "platform_edge_sites": sum(platform_edges.values()),
    "fan_in": fan_in, "fan_out": fan_out,
    "median_fan_in": median(list(fan_in.values())), "median_fan_out": median(list(fan_out.values())),
    "instability": inst,
    "instability_mean": (lambda xs: sum(xs) / len(xs) if xs else None)([v for v in inst.values() if v is not None]),
    "sccs": sccs,
    "dependency_attraction": max(fan_in.values()) / len(names) if names else None,
    "api_boundary_ratio": api_hits / cross_total if cross_total else None,
    "api_hits": api_hits, "cross_refs_total": cross_total,
    "newman_q_project_level": q, "newman_edges": m2,
}
json.dump(out, open(out_path, "w"), indent=2)
print(json.dumps({k: out[k] for k in ("projects_total", "module_projects_nontest", "platform_edge_sites",
      "median_fan_in", "median_fan_out", "instability_mean", "dependency_attraction",
      "api_boundary_ratio", "api_hits", "cross_refs_total", "newman_q_project_level")}, indent=1))
print("module edges:", len(mod_edges), "sccs:", sccs)
