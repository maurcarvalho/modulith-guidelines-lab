#!/usr/bin/env python3
"""
# Repo: https://github.com/meysamhadeli/booking-modular-monolith.git
# SHA: 37104461815d230a1311f734664603ded7a94305  Clone date: 2026-07-17
# Usage (from lab root): python3 data/raw/booking-modular-monolith/<script> workdir/booking-modular-monolith
Public surface per module + Newman Q on the namespace-resolved file graph."""
import os, re, sys, json
from collections import defaultdict

ROOT = sys.argv[1]
NODES = {
    "Booking":        "src/Modules/Booking/src",
    "Flight":         "src/Modules/Flight/src",
    "Identity":       "src/Modules/Identity/src",
    "Passenger":      "src/Modules/Passenger/src",
    "Api":            "src/Api/src",
    "BuildingBlocks": "src/BuildingBlocks",
    "ServiceDefaults":"src/Aspire/src/ServiceDefaults",
    "AppHost":        "src/Aspire/src/AppHost",
}
pub_re = re.compile(r'^\s*public\s+(?:sealed\s+|abstract\s+|static\s+|partial\s+)*(?:class|record|interface|enum|struct)\s+(\w+)', re.M)
ns_decl_re = re.compile(r'^\s*namespace\s+([\w.]+)', re.M)
using_re = re.compile(r'^\s*(?:global\s+)?using\s+(?:static\s+)?([A-Za-z_][\w.]*)\s*;', re.M)

files = {}           # rel -> (module, namespaces, usings)
ns_to_files = defaultdict(set)
surface = defaultdict(int)

for mod, base in NODES.items():
    for dp, dn, fn in os.walk(os.path.join(ROOT, base)):
        dn[:] = [d for d in dn if d not in ("obj", "bin", "tests", "Migrations")]
        for f in fn:
            if not f.endswith(".cs"):
                continue
            rel = os.path.relpath(os.path.join(dp, f), ROOT)
            txt = open(os.path.join(dp, f), encoding="utf-8", errors="replace").read()
            nss = set(ns_decl_re.findall(txt))
            uss = set(using_re.findall(txt))
            files[rel] = (mod, nss, uss)
            for ns in nss:
                ns_to_files[ns].add(rel)
            surface[mod] += len(pub_re.findall(txt))

# undirected file graph: edge (a,b) if a's usings include a namespace declared by b
edges = set()
for a, (mod, nss, uss) in files.items():
    # resolve relative usings against enclosing namespace roots
    resolved = set()
    for u in uss:
        if u in ns_to_files:
            resolved.add(u)
        else:
            for ns in nss:
                parts = ns.split(".")
                for i in range(len(parts), 0, -1):
                    cand = ".".join(parts[:i]) + "." + u
                    if cand in ns_to_files:
                        resolved.add(cand)
                        break
    for ns in resolved:
        for b in ns_to_files[ns]:
            if b != a:
                edges.add(tuple(sorted((a, b))))

deg = defaultdict(int)
for a, b in edges:
    deg[a] += 1
    deg[b] += 1
m = len(edges)
q = 0.0
for a, b in edges:
    if files[a][0] == files[b][0]:
        q += 1.0
q /= m
# subtract expected
exp = 0.0
mod_deg = defaultdict(int)
for f, d in deg.items():
    mod_deg[files[f][0]] += d
for mod, d in mod_deg.items():
    exp += (d / (2 * m)) ** 2
q -= exp

surf = dict(surface)
avg = sum(surf.values()) / len(surf)
domain = {k: surf[k] for k in ["Booking", "Flight", "Identity", "Passenger"]}
davg = sum(domain.values()) / 4
print(json.dumps({
    "newman_q": round(q, 4),
    "file_nodes": len(files), "file_edges": m,
    "public_surface": surf,
    "complexity_concentration_all": round(max(surf.values()) / avg, 4),
    "complexity_concentration_domain": round(max(domain.values()) / davg, 4),
}, indent=1))
