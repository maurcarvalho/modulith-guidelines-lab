# Repo: https://github.com/kgrzybek/modular-monolith-with-ddd.git
# SHA:  91c8ef24b4cb6ef558c95d8267fa07d68c7059f8
# Clone date: 2026-07-17
# Module-graph health metrics + file-level newman_q + complexity concentration.
# Consumes data/raw/modular-monolith-with-ddd/graph.json (built by graph.py).
# Run from lab root: python3 data/raw/modular-monolith-with-ddd/graphmetrics.py
import json
import os
import re
import statistics
import sys
from collections import defaultdict

ROOT = "workdir/modular-monolith-with-ddd"
MODULES = ["Administration", "Meetings", "Payments", "Registrations", "UserAccess"]
G = json.load(open("data/raw/modular-monolith-with-ddd/graph.json"))

# ---- unweighted module graph (actual) ----
edges = set()
for k in G["actual_module_edges"]:
    a, b = k.split("->")
    if a in MODULES and b in MODULES:
        edges.add((a, b))

declared = {tuple(e) for e in G["declared_module_edges"]}
violations = sorted(edges - declared)
declared_unused = sorted(declared - edges)

fan_out = {m: sum(1 for (a, b) in edges if a == m) for m in MODULES}
fan_in = {m: sum(1 for (a, b) in edges if b == m) for m in MODULES}
instability = {
    m: (fan_out[m] / (fan_in[m] + fan_out[m])) if (fan_in[m] + fan_out[m]) else 0.0
    for m in MODULES
}

# Tarjan SCC
idx, low, onstk, stack, sccs = {}, {}, set(), [], []
counter = [0]


def strongconnect(v):
    idx[v] = low[v] = counter[0]
    counter[0] += 1
    stack.append(v)
    onstk.add(v)
    for (a, b) in edges:
        if a != v:
            continue
        if b not in idx:
            strongconnect(b)
            low[v] = min(low[v], low[b])
        elif b in onstk:
            low[v] = min(low[v], idx[b])
    if low[v] == idx[v]:
        comp = []
        while True:
            w = stack.pop()
            onstk.discard(w)
            comp.append(w)
            if w == v:
                break
        sccs.append(comp)


for v in MODULES:
    if v not in idx:
        strongconnect(v)
cycle_sccs = [c for c in sccs if len(c) > 1]

# ---- file-level reference graph for newman_q (type-name heuristic) ----
# Nodes: non-test .cs files inside the 5 modules. A file's declared types are
# collected; file A links (undirected) to file B when A mentions a type declared
# in B AND B's namespace is visible to A (same namespace prefix or in A's usings).
decl_re = re.compile(r"\b(?:class|interface|record|struct|enum)\s+([A-Z]\w+)")
ns_re = re.compile(r"^\s*namespace\s+([\w.]+)", re.M)
using_re = re.compile(r"^\s*using\s+(?:static\s+)?([\w.]+)\s*;", re.M)

files = {}  # rel -> {"module","ns","usings","text","types":set}
type_decls = defaultdict(set)  # type name -> {rel files declaring it}
for m in MODULES:
    for dirpath, dirnames, filenames in os.walk(os.path.join(ROOT, "src/Modules", m)):
        dirnames[:] = [d for d in dirnames if d not in ("obj", "bin")]
        if re.search(r"/(Tests|UnitTests|IntegrationTests|ArchTests|SUT)(/|$)", dirpath):
            continue
        for fn in filenames:
            if not fn.endswith(".cs"):
                continue
            full = os.path.join(dirpath, fn)
            rel = os.path.relpath(full, ROOT).replace("\\", "/")
            text = open(full, encoding="utf-8-sig", errors="replace").read()
            nsm = ns_re.search(text)
            files[rel] = {
                "module": m,
                "ns": nsm.group(1) if nsm else "",
                "usings": set(using_re.findall(text)),
                "text": text,
                "types": set(decl_re.findall(text)),
            }
            for t in files[rel]["types"]:
                type_decls[t].add(rel)

word_re = re.compile(r"\b[A-Z]\w+\b")
und_edges = set()
for rel, info in files.items():
    mentioned = set(word_re.findall(info["text"])) - info["types"]
    visible = info["usings"] | {info["ns"]}
    for t in mentioned:
        for target in type_decls.get(t, ()):
            if target == rel:
                continue
            tinfo = files[target]
            ok = tinfo["ns"] in visible or any(
                u == tinfo["ns"] or tinfo["ns"].startswith(u + ".") for u in visible
            ) or tinfo["ns"] == info["ns"] or info["ns"].startswith(tinfo["ns"] + ".")
            if ok:
                und_edges.add(tuple(sorted((rel, target))))

m_edges = len(und_edges)
deg = defaultdict(int)
intra = defaultdict(int)
for a, b in und_edges:
    deg[a] += 1
    deg[b] += 1
    if files[a]["module"] == files[b]["module"]:
        intra[files[a]["module"]] += 1
newman_q = sum(
    intra[mod] / m_edges
    - (sum(deg[f] for f in files if files[f]["module"] == mod) / (2 * m_edges)) ** 2
    for mod in MODULES
)

# ---- complexity concentration: declared public surface per module ----
# Declared surface convention of this repo: IntegrationEvents project types +
# Application/Contracts (UserAccess exposes Application.Contracts to Registrations).
pub_re = re.compile(r"\bpublic\s+(?:sealed\s+|abstract\s+|static\s+|partial\s+)*"
                    r"(?:class|interface|record|struct|enum)\s+([A-Z]\w+)")
surface = {}
for m in MODULES:
    n = 0
    for sub in ("IntegrationEvents", "Application/Contracts"):
        d = os.path.join(ROOT, "src/Modules", m, sub)
        if not os.path.isdir(d):
            continue
        for dirpath, dirnames, filenames in os.walk(d):
            dirnames[:] = [x for x in dirnames if x not in ("obj", "bin")]
            for fn in filenames:
                if fn.endswith(".cs"):
                    text = open(os.path.join(dirpath, fn),
                                encoding="utf-8-sig", errors="replace").read()
                    n += len(pub_re.findall(text))
    surface[m] = n
cc = max(surface.values()) / (sum(surface.values()) / len(surface))

out = {
    "edges_actual_unweighted": sorted(edges),
    "violations": violations,
    "declared_unused_edges": declared_unused,
    "fan_in": fan_in,
    "fan_out": fan_out,
    "median_fan_in": statistics.median(fan_in.values()),
    "median_fan_out": statistics.median(fan_out.values()),
    "instability": {k: round(v, 3) for k, v in instability.items()},
    "instability_mean": round(sum(instability.values()) / len(MODULES), 4),
    "sccs_gt1": cycle_sccs,
    "cycles": len(cycle_sccs),
    "largest_cycle_size": max((len(c) for c in cycle_sccs), default=0),
    "dependency_attraction": round(max(fan_in.values()) / len(MODULES), 4),
    "newman_q": round(newman_q, 4),
    "newman_q_nodes": len(files),
    "newman_q_edges": m_edges,
    "public_surface_per_module": surface,
    "complexity_concentration": round(cc, 4),
}
json.dump(out, open(sys.argv[1], "w"), indent=1)
print(json.dumps(out, indent=1))
