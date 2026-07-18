#!/usr/bin/env python3.13
"""Declared + actual module graph for OrchardCMS/OrchardCore.

Repo: https://github.com/OrchardCMS/OrchardCore.git
SHA:  6b7e61a9c552f1e16147d6df13bd2ad360ca5b22 (clone date 2026-07-17)

Declared graph: Manifest.cs [assembly: Feature(... Dependencies = [...])] arrays
(the OrchardCore shell's own runtime dependency system), feature-id -> owning
module via the declaring Manifest.cs, fallback longest module-name prefix.
Constant feature ids (e.g. UserConstants.Features.Users) resolved against
`const string` definitions in src.

Actual graph: (a) csproj <ProjectReference> elements (compiler-exact) collapsed
to modules via data/module-maps/orchardcore.json (companion Abstractions/Core
projects attributed to owning modules, residual = platform-core); (b) C# using
directives resolved through an empirical namespace-ownership table built from
`namespace` declarations per project (SDK ProjectReferences flow transitively,
so a using can legally reach a module with no direct csproj edge).
edges_actual = union of (a) and (b) among the 95 named modules.

Surface convention: a namespace declared in a companion `*.Abstractions`
project is the module's declared public surface; `*.Core` companions are
shared implementation (tracked separately).

Run from the lab root: python3.13 scripts/orchardcore_graph.py
"""
import json
import re
import random
import statistics
import fnmatch
from pathlib import Path
from collections import defaultdict

import networkx as nx

REPO = Path("workdir/orchardcore")
MAP = json.load(open("data/module-maps/orchardcore.json"))
MODULES = [m for m in MAP["modules"] if m != MAP.get("residual")]
RESIDUAL = MAP.get("residual")  # platform-core
OUT = Path("data/raw/orchardcore")
OUT.mkdir(parents=True, exist_ok=True)

EXCLUDE_PARTS = ("/wwwroot/", "/bin/", "/obj/", "/node_modules/", "/Localization/")


def excluded(relpath: str) -> bool:
    return any(s in "/" + relpath for s in EXCLUDE_PARTS)


# ---------- project dir -> module attribution (from the frozen map) ----------
def attribute(relpath: str):
    for name, globs in MAP["modules"].items():
        for g in globs:
            if fnmatch.fnmatch(relpath, g):
                return name
    if relpath.startswith("src/OrchardCore/"):
        return RESIDUAL
    return None


# project name (dir under src/OrchardCore or src/OrchardCore.Modules) -> module
proj_module = {}   # project dir name -> module
proj_dirs = {}     # project dir name -> relpath of dir
for base in ("src/OrchardCore.Modules", "src/OrchardCore"):
    for d in sorted((REPO / base).iterdir()):
        if not d.is_dir():
            continue
        rel = str(d.relative_to(REPO))
        mod = attribute(rel + "/x")  # probe path inside the dir
        if mod:
            proj_module[d.name] = mod
            proj_dirs[d.name] = rel

# ---------- declared graph: Manifest.cs feature dependencies ----------
const_defs = defaultdict(list)  # const name -> [(value, filetext_has_class)]
const_re = re.compile(r'const\s+string\s+(\w+)\s*=\s*"([^"]+)"')
for p in (REPO / "src").rglob("*.cs"):
    rel = str(p.relative_to(REPO))
    if excluded(rel):
        continue
    text = p.read_text(errors="replace")
    if "const string" not in text:
        continue
    for m in const_re.finditer(text):
        const_defs[m.group(1)].append((m.group(2), text))


def resolve_ident(ident: str):
    """Resolve A.B.C -> const string value of C, disambiguated by class A."""
    parts = ident.split(".")
    last = parts[-1]
    cands = const_defs.get(last, [])
    if len({v for v, _ in cands}) == 1:
        return cands[0][0]
    holder = parts[0]
    for v, text in cands:
        if re.search(rf"class\s+{re.escape(holder)}\b", text):
            return v
    return None


feature_owner = {}          # feature id -> module
feature_deps = []           # (owning_module, feature_id, dep_feature_id)
unresolved_idents = []
feat_block_re = re.compile(
    r"\[assembly:\s*(Feature|Module)\s*\((.*?)\)\s*\]", re.S)
for mod in MODULES:
    man = REPO / "src/OrchardCore.Modules" / mod / "Manifest.cs"
    if not man.exists():
        continue
    text = man.read_text(errors="replace")
    for kind, body in feat_block_re.findall(text):
        idm = re.search(r'\bId\s*=\s*("([^"]+)"|[\w.]+)', body)
        if idm:
            fid = idm.group(2) or resolve_ident(idm.group(1))
            if fid is None:
                unresolved_idents.append((mod, idm.group(1)))
                continue
        else:
            fid = mod if kind == "Module" else None
            if fid is None:
                continue
        feature_owner.setdefault(fid, mod)
        depm = re.search(r"Dependencies\s*=\s*\[(.*?)\]", body, re.S)
        if depm:
            for entry in depm.group(1).split(","):
                entry = entry.strip()
                if not entry:
                    continue
                if entry.startswith('"'):
                    dep = entry.strip('"')
                else:
                    dep = resolve_ident(entry)
                    if dep is None:
                        unresolved_idents.append((mod, entry))
                        continue
                feature_deps.append((mod, fid, dep))


def feature_to_module(fid: str):
    if fid in feature_owner:
        return feature_owner[fid]
    best = None
    for m in MODULES:
        if fid == m or fid.startswith(m + "."):
            if best is None or len(m) > len(best):
                best = m
    return best


declared = set()
declared_unmapped_deps = []
for src_mod, fid, dep in feature_deps:
    dst = feature_to_module(dep)
    if dst is None:
        declared_unmapped_deps.append((src_mod, fid, dep))
    elif dst != src_mod:
        declared.add((src_mod, dst))

# ---------- actual graph (a): csproj ProjectReference, compiler-exact ----------
csproj_edges = set()            # (src_module, dst_module) among named modules
csproj_edges_residual = set()   # edges into platform-core
csproj_ref_detail = []          # (src_proj, dst_proj, src_mod, dst_mod)
for pname, pdir in proj_dirs.items():
    src_mod = proj_module[pname]
    for csproj in (REPO / pdir).rglob("*.csproj"):
        for m in re.finditer(r'ProjectReference\s+Include="([^"]+)"',
                             csproj.read_text(errors="replace")):
            target = (csproj.parent / m.group(1).replace("\\", "/")).resolve()
            dst_proj = target.parent.name
            dst_mod = proj_module.get(dst_proj)
            csproj_ref_detail.append((pname, dst_proj, src_mod, dst_mod))
            if dst_mod is None or src_mod is None:
                continue
            if src_mod in MODULES and dst_mod in MODULES and src_mod != dst_mod:
                csproj_edges.add((src_mod, dst_mod))
            elif src_mod in MODULES and dst_mod == RESIDUAL:
                csproj_edges_residual.add((src_mod, RESIDUAL))

# ---------- namespace ownership table ----------
ns_owner = defaultdict(set)     # namespace -> set of modules
ns_surface = defaultdict(set)   # namespace -> set of (module, project-kind)
ns_types = defaultdict(dict)    # namespace -> type name -> set of (module, kind)
ns_re = re.compile(r"^\s*namespace\s+([\w.]+)", re.M)
type_re = re.compile(
    r"\b(?:class|record|interface|enum|struct|delegate)\s+([A-Za-z_]\w*)")
cs_by_module = defaultdict(list)  # named module -> [cs files]
for pname, pdir in proj_dirs.items():
    mod = proj_module[pname]
    kind = ("abstractions" if pname.endswith(".Abstractions")
            else "core" if pname.endswith(".Core") else "main")
    for p in (REPO / pdir).rglob("*.cs"):
        rel = str(p.relative_to(REPO))
        if excluded(rel):
            continue
        text = p.read_text(errors="replace")
        file_ns = None
        for m in ns_re.finditer(text):
            file_ns = file_ns or m.group(1)  # first namespace = file namespace
            ns_owner[m.group(1)].add(mod)
            ns_surface[m.group(1)].add((mod, kind))
        if file_ns:
            for t in type_re.findall(text):
                ns_types[file_ns].setdefault(t, set()).add((mod, kind))
        if mod in MODULES:
            cs_by_module[mod].append(p)


def resolve_ns(ns: str):
    """namespace -> owning module set, walking up prefixes."""
    parts = ns.split(".")
    while parts:
        cand = ".".join(parts)
        if cand in ns_owner:
            return cand, ns_owner[cand]
        parts.pop()
    return None, set()


# namespace squatting: a named module declaring types inside a namespace whose
# home (longest module-name prefix) is a DIFFERENT named module
ns_squatting = []
for ns, owners in ns_owner.items():
    home = None
    for m2 in MODULES:
        if ns == m2 or ns.startswith(m2 + "."):
            if home is None or len(m2) > len(home):
                home = m2
    if home:
        for foreign in owners - {home, RESIDUAL}:
            if foreign in MODULES:
                ns_squatting.append({"ns": ns, "home": home, "declared_by": foreign})

# ---------- actual graph (b): using-directive scan in named modules ----------
using_re = re.compile(
    r"^\s*(?:global\s+)?using\s+(?:static\s+)?(?:\w+\s*=\s*)?([\w.]+)\s*;")
sites = []            # cross-module using sites
platform_refs = defaultdict(int)   # module -> count of usings into platform-core
ambiguous_ns = defaultdict(int)
resolution_tiers = defaultdict(int)


def ns_home(ns):
    best = None
    for m2 in MODULES:
        if ns == m2 or ns.startswith(m2 + "."):
            if best is None or len(m2) > len(best):
                best = m2
    return best


def classify_kinds(kinds):
    # deepest reach wins: any main-project type used -> internal
    if "main" in kinds:
        return "internal"
    if "core" in kinds:
        return "core"
    return "abstractions"


for mod in MODULES:
    for p in cs_by_module[mod]:
        rel = str(p.relative_to(REPO))
        text = p.read_text(errors="replace")
        body_words = None  # lazily computed set of identifiers in the file
        for i, line in enumerate(text.splitlines(), 1):
            m = using_re.match(line)
            if not m:
                continue
            ns = m.group(1)
            if not ns.startswith("OrchardCore"):
                continue
            owner_ns, owners = resolve_ns(ns)
            if not owners or owners == {mod}:
                continue
            if owners == {RESIDUAL}:
                platform_refs[mod] += 1
                resolution_tiers["t1-platform"] += 1
                continue
            if len(owners) == 1 and mod not in owners:
                # tier 1: unique owner; surface kind refined by type-level
                # match in the file body (a namespace can span the module's
                # Abstractions and main projects)
                dst = next(iter(owners))
                if body_words is None:
                    body_words = set(re.findall(r"[A-Za-z_]\w*", text))
                kinds = set()
                for t, os_ in ns_types.get(owner_ns, {}).items():
                    if t in body_words:
                        kinds |= {k for (om, k) in os_ if om == dst}
                if not kinds:  # extension-method-only import: all declared kinds
                    kinds = {k for (mm, k) in ns_surface[owner_ns] if mm == dst}
                sites.append({"file": rel, "line": i, "src": mod, "dst": dst,
                              "ns": ns, "surface": classify_kinds(kinds),
                              "tier": 1, "text": line.strip()[:200]})
                resolution_tiers["t1-unique"] += 1
                continue
            # tier 2: multi-owner namespace -> type-level match in file body
            if body_words is None:
                body_words = set(re.findall(r"[A-Za-z_]\w*", text))
            matched = {t: os_ for t, os_ in ns_types.get(owner_ns, {}).items()
                       if t in body_words}
            named_hits = defaultdict(set)   # dst module -> kinds
            platform_hit = False
            for t, os_ in matched.items():
                for (om, kind) in os_:
                    if om == mod:
                        continue
                    if om == RESIDUAL:
                        platform_hit = True
                    elif om in MODULES:
                        named_hits[om].add(kind)
            if named_hits:
                for dst, kinds in named_hits.items():
                    sites.append({"file": rel, "line": i, "src": mod,
                                  "dst": dst, "ns": ns,
                                  "surface": classify_kinds(kinds),
                                  "tier": 2, "text": line.strip()[:200]})
                resolution_tiers["t2-type-match"] += 1
                continue
            if platform_hit:
                platform_refs[mod] += 1
                resolution_tiers["t2-platform"] += 1
                continue
            # tier 3: no type matched (extension-method-only import):
            # fall back to the namespace HOME module
            home = ns_home(owner_ns)
            if home and home != mod and home in owners:
                kinds = {k for (mm, k) in ns_surface[owner_ns] if mm == home}
                sites.append({"file": rel, "line": i, "src": mod, "dst": home,
                              "ns": ns, "surface": classify_kinds(kinds),
                              "tier": 3, "text": line.strip()[:200]})
                resolution_tiers["t3-home"] += 1
            elif home == mod or mod in owners:
                resolution_tiers["t3-self"] += 1
            elif RESIDUAL in owners:
                platform_refs[mod] += 1
                resolution_tiers["t3-platform"] += 1
            else:
                ambiguous_ns[owner_ns] += 1
                resolution_tiers["t3-unresolved"] += 1

using_edges = sorted({(s["src"], s["dst"]) for s in sites})
actual = sorted(set(using_edges) | csproj_edges)
declared_direct = sorted(declared)
violations = [e for e in actual if e not in declared]
# transitive variant
DG = nx.DiGraph()
DG.add_nodes_from(MODULES)
DG.add_edges_from(declared)
closure = {(a, b) for a in MODULES for b in nx.descendants(DG, a)}
violations_transitive = [e for e in actual if e not in closure]
declared_unused = [e for e in declared_direct if e not in actual]

# ---------- module graph metrics (named modules, unweighted) ----------
G = nx.DiGraph()
G.add_nodes_from(MODULES)
G.add_edges_from(actual)
sccs = [c for c in nx.strongly_connected_components(G) if len(c) > 1]
fan_in = {n: G.in_degree(n) for n in MODULES}
fan_out = {n: G.out_degree(n) for n in MODULES}
med_in = statistics.median(fan_in.values())
med_out = statistics.median(fan_out.values())
inst = [fan_out[n] / (fan_in[n] + fan_out[n]) for n in MODULES
        if fan_in[n] + fan_out[n] > 0]
instability_mean = sum(inst) / len(inst) if inst else None
dep_attraction = max(fan_in.values()) / len(MODULES)

god = []
if len(MODULES) >= 8 and min(med_in, med_out) >= 1:
    for n in MODULES:
        if fan_in[n] > 3 * med_in or fan_out[n] > 3 * med_out:
            god.append(n)

# ---------- newman_q: file-level graph under the module partition ----------
file_edges = defaultdict(int)
for s in sites:
    file_edges[(s["file"], s["dst"])] += 1
FG = nx.Graph()
for mod in MODULES:
    for p in cs_by_module[mod]:
        FG.add_node(str(p.relative_to(REPO)), module=mod)
dir_groups = defaultdict(list)
for n in FG.nodes:
    dir_groups[str(Path(n).parent)].append(n)
for grp in dir_groups.values():
    for a, b in zip(grp, grp[1:]):
        FG.add_edge(a, b, weight=1)
rep = {}
for n in FG.nodes:
    rep.setdefault(FG.nodes[n]["module"], n)
for (f, dst), w in file_edges.items():
    if dst in rep and f != rep[dst]:
        prev = FG.get_edge_data(f, rep[dst], {"weight": 0})["weight"]
        FG.add_edge(f, rep[dst], weight=prev + w)
partition = [{n for n in FG.nodes if FG.nodes[n]["module"] == m}
             for m in MODULES]
newman_q = nx.community.modularity(FG, partition, weight="weight")

# ---------- complexity concentration: public types per named module ----------
pub_re = re.compile(
    r"^\s*public\s+(?:sealed\s+|static\s+|abstract\s+|partial\s+|readonly\s+|ref\s+)*"
    r"(?:class|record|interface|enum|struct|delegate)\s", re.M)
pub = {m: 0 for m in MODULES}
for mod in MODULES:
    for p in cs_by_module[mod]:
        pub[mod] += len(pub_re.findall(p.read_text(errors="replace")))
avg_pub = sum(pub.values()) / len(MODULES)
complexity_concentration = max(pub.values()) / avg_pub

# ---------- api boundary ratio (using-site level) ----------
n_sites = len(sites)
abr = sum(1 for s in sites if s["surface"] == "abstractions") / n_sites
core_share = sum(1 for s in sites if s["surface"] == "core") / n_sites

# ---------- ISI two-stage sample (seed 42, 20 sites, pair-weighted) ----------
random.seed(42)
pair_sites = defaultdict(list)
for s in sites:
    pair_sites[(s["src"], s["dst"])].append(s)
pairs = list(pair_sites)
weights = [len(pair_sites[p]) for p in pairs]
isi_sample = []
for _ in range(min(20, n_sites)):
    p = random.choices(pairs, weights=weights)[0]
    isi_sample.append(random.choice(pair_sites[p]))

result = {
    "_meta": {"repo": "OrchardCMS/OrchardCore",
              "url": "https://github.com/OrchardCMS/OrchardCore.git",
              "sha": "6b7e61a9c552f1e16147d6df13bd2ad360ca5b22",
              "clone_date": "2026-07-17"},
    "modules": len(MODULES),
    "feature_ids_declared": len(feature_owner),
    "feature_dep_declarations": len(feature_deps),
    "declared_module_edges": declared_direct,
    "declared_unmapped_deps": declared_unmapped_deps,
    "unresolved_manifest_idents": unresolved_idents,
    "csproj_module_edges": sorted(csproj_edges),
    "using_module_edges": using_edges,
    "actual_edges": actual,
    "violations": violations,
    "violations_transitive": violations_transitive,
    "declared_unused_edges": declared_unused,
    "cross_module_using_sites": n_sites,
    "platform_core_using_sites": sum(platform_refs.values()),
    "modules_referencing_platform_core": len(platform_refs),
    "csproj_edges_into_platform_core": len(csproj_edges_residual),
    "ambiguous_namespaces": dict(ambiguous_ns),
    "site_resolution_tiers": dict(resolution_tiers),
    "ns_squatting_declarations": ns_squatting,
    "api_boundary_ratio_abstractions": round(abr, 4),
    "core_companion_share": round(core_share, 4),
    "sccs": [sorted(c) for c in sccs],
    "fan_in": fan_in, "fan_out": fan_out,
    "median_fan_in": med_in, "median_fan_out": med_out,
    "instability_mean": round(instability_mean, 4),
    "dependency_attraction": round(dep_attraction, 4),
    "god_modules": god,
    "newman_q": round(newman_q, 4),
    "public_types_per_module": pub,
    "complexity_concentration": round(complexity_concentration, 4),
    "cs_files_scanned": sum(len(v) for v in cs_by_module.values()),
    "isi_sample": isi_sample,
}
json.dump(result, open(OUT / "graph.json", "w"), indent=1)
json.dump(sites, open(OUT / "cross_module_sites.json", "w"), indent=0)
print(json.dumps({k: (len(v) if isinstance(v, list) and k not in
                      ("sccs", "god_modules") else v)
                  for k, v in result.items()
                  if k not in ("fan_in", "fan_out", "public_types_per_module",
                               "isi_sample", "declared_module_edges",
                               "csproj_module_edges", "using_module_edges",
                               "_meta")}, indent=1))
print("edges_declared:", len(declared_direct), "edges_actual:", len(actual),
      "csproj_edges:", len(csproj_edges), "using_edges:", len(using_edges))
