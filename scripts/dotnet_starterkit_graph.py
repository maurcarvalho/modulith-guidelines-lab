#!/usr/bin/env python3.13
"""Declared + actual module graph for fullstackhero/dotnet-starter-kit.

Repo: https://github.com/fullstackhero/dotnet-starter-kit.git
SHA:  6f381db433dbf317f5a1bdf993df3ffbc99768af (clone date 2026-07-17)

Declared graph: csproj <ProjectReference> elements aggregated to module folders
(src/Modules/<Name>). Actual graph: per-file scan of `using FSH.Modules.<X>...`
directives plus fully-qualified `FSH.Modules.<X>.` references in C# sources,
resolved through the namespace convention FSH.Modules.<Name>[.Contracts]
(verified against RootNamespace defaults). BuildingBlocks (FSH.Framework.*),
Host, Tests are out of module scope per data/module-maps/dotnet-starter-kit.json.

Run from the lab root: python3.13 scripts/dotnet_starterkit_graph.py
"""
import json, re, sys, random
from pathlib import Path
from collections import defaultdict

import networkx as nx

REPO = Path("workdir/dotnet-starter-kit")
MAP = json.load(open("data/module-maps/dotnet-starter-kit.json"))
MODULES = list(MAP["modules"].keys())
OUT = Path("data/raw/dotnet-starter-kit")
OUT.mkdir(parents=True, exist_ok=True)

# ---------- declared graph (csproj ProjectReference, module level) ----------
declared = set()  # (src_module, dst_module)
declared_proj_edges = []
for csproj in (REPO / "src/Modules").rglob("*.csproj"):
    src_mod = csproj.relative_to(REPO / "src/Modules").parts[0]
    for m in re.finditer(r'ProjectReference Include="([^"]+)"', csproj.read_text()):
        target = (csproj.parent / m.group(1).replace("\\", "/")).resolve()
        rel = target.relative_to((REPO / "src").resolve())
        declared_proj_edges.append((str(csproj.relative_to(REPO)), str(rel)))
        if rel.parts[0] == "Modules":
            dst_mod = rel.parts[1]
            if dst_mod != src_mod:
                declared.add((src_mod, dst_mod))

# ---------- actual graph (using-directive / qualified-name scan) ----------
mod_ns = re.compile(r"FSH\.Modules\.([A-Za-z]+)((?:\.[A-Za-z0-9_]+)*)")
framework_ns = re.compile(r"FSH\.Framework\.([A-Za-z]+)")
actual_sites = []       # dicts: file, line, src, dst, contracts(bool), text
file_edges = defaultdict(int)   # (src_file, dst_module) for newman_q file graph
framework_refs = defaultdict(int)

skip = ("/bin/", "/obj/", "/Migrations/")
cs_files = [p for p in (REPO / "src/Modules").rglob("*.cs")
            if not any(s in str(p) for s in skip)]
for p in cs_files:
    rel = p.relative_to(REPO)
    src_mod = rel.parts[2]
    text = p.read_text(errors="replace")
    for i, line in enumerate(text.splitlines(), 1):
        for m in mod_ns.finditer(line):
            dst, tail = m.group(1), m.group(2)
            if dst not in MAP["modules"]:
                continue
            if dst == src_mod:
                continue
            contracts = tail.startswith(".Contracts")
            actual_sites.append({
                "file": str(rel), "line": i, "src": src_mod, "dst": dst,
                "contracts": contracts, "text": line.strip()[:200]})
            file_edges[(str(rel), dst)] += 1
        for m in framework_ns.finditer(line):
            framework_refs[(src_mod, m.group(1))] += 1

actual = sorted({(s["src"], s["dst"]) for s in actual_sites})
violations = [e for e in actual if e not in declared]
declared_unused = [e for e in sorted(declared) if e not in actual]
noncontract_sites = [s for s in actual_sites if not s["contracts"]]

# ---------- module graph metrics ----------
G = nx.DiGraph(); G.add_nodes_from(MODULES); G.add_edges_from(actual)
sccs = [c for c in nx.strongly_connected_components(G) if len(c) > 1]
fan_in = {n: G.in_degree(n) for n in MODULES}
fan_out = {n: G.out_degree(n) for n in MODULES}
import statistics
med_in = statistics.median(fan_in.values())
med_out = statistics.median(fan_out.values())
inst = [fan_out[n] / (fan_in[n] + fan_out[n]) for n in MODULES
        if fan_in[n] + fan_out[n] > 0]
instability_mean = sum(inst) / len(inst) if inst else None
dep_attraction = max(fan_in.values()) / len(MODULES)

# god modules rule: only when >=8 modules and median fan >= 1
god = []
if len(MODULES) >= 8 and min(med_in, med_out) >= 1:
    for n in MODULES:
        if (med_in and fan_in[n] > 3 * med_in) or (med_out and fan_out[n] > 3 * med_out):
            god.append(n)

# newman_q: file-level reference graph under the module partition (undirected)
FG = nx.Graph()
for p in cs_files:
    rel = str(p.relative_to(REPO)); FG.add_node(rel, module=rel.split("/")[2])
# intra-module structural edges: connect files sharing a directory (proxy for
# same-namespace cohesion) plus cross-module reference edges from the scan
dir_groups = defaultdict(list)
for n in FG.nodes:
    dir_groups[str(Path(n).parent)].append(n)
for grp in dir_groups.values():
    for a, b in zip(grp, grp[1:]):
        FG.add_edge(a, b, weight=1)
# cross-module: file -> representative marker file of dst module (module csproj dir)
rep = {mname: None for mname in MODULES}
for n in FG.nodes:
    m = n.split("/")[2]
    if rep[m] is None:
        rep[m] = n
for (f, dst), w in file_edges.items():
    if rep[dst] and f != rep[dst]:
        FG.add_edge(f, rep[dst], weight=FG.get_edge_data(f, rep[dst], {"weight": 0})["weight"] + w)
partition = [ {n for n in FG.nodes if n.split("/")[2] == m} for m in MODULES ]
newman_q = nx.community.modularity(FG, partition, weight="weight")

# complexity concentration: public types per module / average
pub_re = re.compile(r"^\s*public\s+(?:sealed\s+|static\s+|abstract\s+|partial\s+|readonly\s+)*(?:class|record|interface|enum|struct)\s", re.M)
pub = defaultdict(int)
for p in cs_files:
    m = str(p.relative_to(REPO)).split("/")[2]
    pub[m] += len(pub_re.findall(p.read_text(errors="replace")))
avg_pub = sum(pub.values()) / len(MODULES)
complexity_concentration = max(pub.values()) / avg_pub

# api boundary ratio
abr = sum(1 for s in actual_sites if s["contracts"]) / len(actual_sites)

# ---------- ISI two-stage sample (seed 42, up to 10 sites) ----------
random.seed(42)
pair_sites = defaultdict(list)
for s in actual_sites:
    if "/Tests/" not in s["file"]:
        pair_sites[(s["src"], s["dst"])].append(s)
pairs = list(pair_sites)
weights = [len(pair_sites[p]) for p in pairs]
sample = []
for _ in range(min(10, len(actual_sites))):
    p = random.choices(pairs, weights=weights)[0]
    sample.append(random.choice(pair_sites[p]))

result = {
    "modules": MODULES,
    "declared_edges": sorted(declared),
    "actual_edges": actual,
    "violations": violations,
    "declared_unused_edges": declared_unused,
    "noncontract_cross_module_sites": noncontract_sites,
    "cross_module_sites_total": len(actual_sites),
    "api_boundary_ratio": round(abr, 4),
    "sccs": [sorted(c) for c in sccs],
    "fan_in": fan_in, "fan_out": fan_out,
    "median_fan_in": med_in, "median_fan_out": med_out,
    "instability_mean": round(instability_mean, 4),
    "dependency_attraction": round(dep_attraction, 4),
    "god_modules": god,
    "newman_q": round(newman_q, 4),
    "public_types_per_module": dict(pub),
    "complexity_concentration": round(complexity_concentration, 4),
    "framework_refs_by_module_pkg": {f"{a}->{b}": c for (a, b), c in sorted(framework_refs.items())},
    "declared_project_edges_count": len(declared_proj_edges),
    "isi_sample": sample,
    "cs_files_scanned": len(cs_files),
}
json.dump(result, open(OUT / "graph.json", "w"), indent=1)
print(json.dumps({k: v for k, v in result.items()
                  if k not in ("noncontract_cross_module_sites", "framework_refs_by_module_pkg", "isi_sample")}, indent=1))
print("ISI sample size:", len(sample))
