#!/usr/bin/env python3.13
# Repo: avosalmon/modular-monolith-laravel
# URL: https://github.com/avosalmon/modular-monolith-laravel.git
# SHA: 10fa9e08c58468e5b0edb38a44b175cb542e5e46  Clone date: 2026-07-17
# Builds the actual inter-module reference graph from PSR-4-resolved `use`
# statements and inline FQCNs (Laracon\ -> src/, App\ -> app/), computes the
# Study B graph metrics, counts violations against the repo's OWN deptrac.yaml
# ruleset (declared graph), and counts string/DI wiring channels.
# deptrac itself could not be executed (no PHP runtime on the measurement
# machine); this is a scan with manually spot-verified edges (scan-verified).
import json, re, sys
from pathlib import Path
from collections import defaultdict
from itertools import combinations

ROOT = Path("workdir/modular-monolith-laravel")
MAP = json.load(open("data/module-maps/modular-monolith-laravel.json"))
NAMED = ["Inventory", "Order", "Payment", "Shipping"]
UNITS = NAMED + ["Common"]

def module_of_path(p: str):
    if p.startswith("src/"):
        m = p.split("/")[1]
        return m if m in NAMED else None
    if p.startswith("app/"):
        return "Common"
    return None

def module_of_ns(ns: str):
    ns = ns.lstrip("\\")
    if ns.startswith("Laracon\\"):
        parts = ns.split("\\")
        return parts[1] if len(parts) > 1 and parts[1] in NAMED else None
    if ns.startswith("App\\"):
        return "Common"
    return None

def is_contract(ns: str):
    return "\\Contracts\\" in ("\\" + ns.lstrip("\\"))

USE_RE = re.compile(r"^use\s+([A-Za-z0-9_\\]+)(?:\s+as\s+\w+)?\s*;", re.M)
FQCN_RE = re.compile(r"[\s=(\[,!.]\\?((?:Laracon|App)\\[A-Za-z0-9_\\]+)")
STR_RE = re.compile(r"""['"]((?:Laracon|App)\\\\?[A-Za-z0-9_\\]+)['"]""")

files = []
for base in ("src", "app"):
    for f in sorted((ROOT / base).rglob("*.php")):
        rel = f.relative_to(ROOT).as_posix()
        if "/Tests/" in rel:
            continue
        files.append(rel)

# file-level reference extraction
site_list = []   # (src_file, src_module, target_ns, dst_module, contract, line)
for rel in files:
    sm = module_of_path(rel)
    if sm is None:
        continue
    text = (ROOT / rel).read_text()
    for i, line in enumerate(text.splitlines(), 1):
        for m in USE_RE.finditer(line):
            ns = m.group(1)
            dm = module_of_ns(ns)
            if dm:
                site_list.append((rel, sm, ns, dm, is_contract(ns), i))
        ls = line.lstrip()
        if not (ls.startswith("use ") or ls.startswith("*") or ls.startswith("//") or ls.startswith("#")):
            for m in FQCN_RE.finditer(line):
                ns = m.group(1)
                dm = module_of_ns(ns)
                if dm:
                    site_list.append((rel, sm, ns, dm, is_contract(ns), i))

site_list = sorted(set(site_list), key=lambda s: (s[0], s[5], s[2]))
cross = [s for s in site_list if s[1] != s[3]]

# module-level unweighted edges (all 5 mapped units)
edges = sorted({(s[1], s[3]) for s in cross})

# declared graph from the repo's deptrac.yaml, folded to module level:
# Common -> Vendor only; Contracts layer -> Vendor, Common (intra-layer allowed);
# each module -> any Contracts, Common, Vendor.
# Folding Contracts into its owning module: allowed cross-module edge M -> M'
# iff every reference lands in M'/Contracts; module -> Common always allowed.
declared_edges = [(a, b) for a in NAMED for b in NAMED if a != b] + \
                 [(m, "Common") for m in NAMED]

violation_sites = []
for s in cross:
    src_file, sm, ns, dm, contract, line = s
    src_is_contract = "/Contracts/" in src_file
    if sm == "Common":                     # Common may not depend on modules
        violation_sites.append(s); continue
    if dm == "Common":                     # module -> Common allowed
        continue
    if src_is_contract and contract:       # Contracts -> Contracts: same deptrac layer
        continue
    if not contract:                       # module -> module internals: violation
        violation_sites.append(s)

violation_edges = sorted({(s[1], s[3]) for s in violation_sites})
used_declared = {(a, b) for (a, b) in edges if (a, b) in declared_edges}
declared_unused = [e for e in declared_edges if e not in used_declared]

# graph health on the 5-unit module graph
fan_in = {u: 0 for u in UNITS}; fan_out = {u: 0 for u in UNITS}
for a, b in edges:
    fan_out[a] += 1; fan_in[b] += 1

def median(xs):
    xs = sorted(xs); n = len(xs)
    return (xs[n//2] if n % 2 else (xs[n//2-1]+xs[n//2])/2)

inst = {}
for u in UNITS:
    ce, ca = fan_out[u], fan_in[u]
    inst[u] = ce / (ca + ce) if (ca + ce) else None
inst_vals = [v for v in inst.values() if v is not None]

# cycles: SCC (Tarjan-lite via iterative Kosaraju) on module digraph
adj = defaultdict(set); radj = defaultdict(set)
for a, b in edges:
    adj[a].add(b); radj[b].add(a)
order, seen = [], set()
for u in UNITS:
    if u in seen: continue
    stack = [(u, iter(adj[u]))]; seen.add(u)
    while stack:
        node, it = stack[-1]
        for v in it:
            if v not in seen:
                seen.add(v); stack.append((v, iter(adj[v]))); break
        else:
            order.append(node); stack.pop()
sccs, assigned = [], set()
for u in reversed(order):
    if u in assigned: continue
    comp, st = [], [u]; assigned.add(u)
    while st:
        n = st.pop(); comp.append(n)
        for v in radj[n]:
            if v not in assigned:
                assigned.add(v); st.append(v)
    sccs.append(comp)
cycles = [c for c in sccs if len(c) > 1]

# newman_q on the file-level reference graph (undirected, deduped pairs)
file_edges = set()
for src_file, sm, ns, dm, contract, line in site_list:
    # resolve target ns to a file if it exists on disk
    tail = ns.lstrip("\\")
    if tail.startswith("Laracon\\"):
        cand = "src/" + tail[len("Laracon\\"):].replace("\\", "/") + ".php"
    else:
        cand = "app/" + tail[len("App\\"):].replace("\\", "/") + ".php"
    if (ROOT / cand).exists() and cand != src_file:
        file_edges.add(tuple(sorted((src_file, cand))))
m_edges = len(file_edges)
deg = defaultdict(int); intra = defaultdict(int)
for a, b in file_edges:
    deg[a] += 1; deg[b] += 1
    if module_of_path(a) == module_of_path(b):
        intra[module_of_path(a)] += 1
dcomm = defaultdict(int)
for f, d in deg.items():
    dcomm[module_of_path(f)] += d
newman_q = sum(intra[c]/m_edges - (dcomm[c]/(2*m_edges))**2 for c in UNITS) if m_edges else None

# dependency attraction: max inbound module edges / module count (5 mapped units)
dep_attr = max(fan_in.values()) / len(UNITS)

# complexity concentration: public surface = PHP class/interface files under
# src/<M>/Contracts/ (declared public surface); Common has no Contracts -> named only
surface = {m: len(list((ROOT / "src" / m / "Contracts").rglob("*.php"))) for m in NAMED}
cc = max(surface.values()) / (sum(surface.values()) / len(surface))

# api boundary ratio: cross-references between NAMED modules hitting Contracts
named_cross = [s for s in cross if s[1] in NAMED and s[3] in NAMED]
abr = sum(1 for s in named_cross if s[4]) / len(named_cross) if named_cross else None

# string/DI channels (counted, never merged into graph edges)
channels = {"config_provider_registrations": 0, "di_container_bindings": 0,
            "event_listener_wiring_cross_module": 0, "string_class_literals": 0,
            "facade_aliases_module_classes": 0}
for rel in ["config/app.php", "bootstrap/app.php"] + [p.relative_to(ROOT).as_posix() for p in (ROOT/"routes").glob("*.php")]:
    p = ROOT / rel
    if p.exists():
        channels["config_provider_registrations"] += len(re.findall(r"Laracon\\[A-Za-z0-9_\\]+::class", p.read_text()))
for rel in files:
    t = (ROOT / rel).read_text()
    if "/Providers/" in rel:
        channels["di_container_bindings"] += len(re.findall(r"->bind\(|->singleton\(|\$bindings\s*=", t))
        if "EventServiceProvider" in rel:
            sm = module_of_path(rel)
            listens = re.findall(r"use\s+(Laracon\\[A-Za-z0-9_\\]+Contracts\\Events\\[A-Za-z0-9_]+)", t)
            channels["event_listener_wiring_cross_module"] += sum(1 for ns in listens if module_of_ns(ns) != sm)
    channels["string_class_literals"] += len(STR_RE.findall(t))

guarded = sum(1 for s in violation_sites
              if re.search(r"interface_exists|class_exists|function_exists",
                           (ROOT / s[0]).read_text().splitlines()[s[5]-1]))

named_files = [f for f in files if module_of_path(f) in NAMED]
out = {
  "files_mapped": len(files),
  "module_map_coverage": round(len(named_files) / len(files), 4),
  "file_counts": {u: sum(1 for f in files if module_of_path(f) == u) for u in UNITS},
  "reference_sites_total": len(site_list),
  "cross_module_sites": len(cross),
  "cross_module_sites_named_pairs": len(named_cross),
  "edges_actual": len(edges),
  "edges_actual_list": edges,
  "edges_declared": len(declared_edges),
  "declared_unused_edges": len(declared_unused),
  "declared_unused_list": declared_unused,
  "violations": len(violation_edges),
  "violation_edges": violation_edges,
  "violation_sites": [{"file": s[0], "line": s[5], "target": s[2]} for s in violation_sites],
  "violation_rate": round(len(violation_edges) / len(edges), 4) if edges else None,
  "guarded_violations": guarded,
  "cycles": len(cycles),
  "largest_cycle_size": max((len(c) for c in cycles), default=0),
  "cycle_members": cycles,
  "fan_in": fan_in, "fan_out": fan_out,
  "median_fan_in": median(list(fan_in.values())),
  "median_fan_out": median(list(fan_out.values())),
  "instability": {k: (round(v, 4) if v is not None else None) for k, v in inst.items()},
  "instability_mean": round(sum(inst_vals)/len(inst_vals), 4) if inst_vals else None,
  "newman_q": round(newman_q, 4) if newman_q is not None else None,
  "file_graph_edges": m_edges,
  "dependency_attraction": round(dep_attr, 4),
  "contracts_surface_files": surface,
  "complexity_concentration": round(cc, 4),
  "api_boundary_ratio": round(abr, 4) if abr is not None else None,
  "string_reference_channels": channels,
  "cross_sites_by_pair": {f"{a}->{b}": sum(1 for s in cross if s[1]==a and s[3]==b) for (a,b) in edges},
}
json.dump(out, open("data/raw/modular-monolith-laravel/graph.json", "w"), indent=2)
print(json.dumps({k: out[k] for k in ("module_map_coverage","edges_actual","violations","violation_rate","cycles","newman_q","dependency_attraction","complexity_concentration","api_boundary_ratio","median_fan_in","median_fan_out","instability_mean","declared_unused_edges","string_reference_channels","cross_module_sites","cross_sites_by_pair","violation_sites","edges_actual_list")}, indent=2))
