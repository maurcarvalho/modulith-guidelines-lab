#!/usr/bin/env python3
"""
# Repo: https://github.com/meysamhadeli/booking-modular-monolith.git
# SHA: 37104461815d230a1311f734664603ded7a94305  Clone date: 2026-07-17
# Usage (from lab root): python3 data/raw/booking-modular-monolith/<script> workdir/booking-modular-monolith
Actual-graph extractor for booking-modular-monolith.
Parses using directives + namespace-qualified type references in non-test module
source, resolves namespace prefixes to projects via RootNamespace (default =
project name), and reports cross-module edges at two levels:
 (1) project level (compiler-enforced by ProjectReference)
 (2) namespace level inside allowed references (the interesting .NET class)
Also counts string-reference channels (MassTransit publish/consume, gRPC client
calls, DI cross-module registrations, MediatR)."""
import os, re, json, sys
from collections import defaultdict

ROOT = sys.argv[1]
# node -> (root namespace, src glob root, is_test_excluded_dirs)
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
# generated proto namespaces -> owning contract (wire-level, counted as channel not edge)
PROTO_NS = {"BookingFlight": "Flight", "BookingPassenger": "Passenger"}
DOMAIN = ["Booking", "Flight", "Identity", "Passenger"]

def module_of(path):
    for m, p in NODES.items():
        if path.startswith(p + "/") or path == p:
            # BuildingBlocks contains a vestigial nested csproj dir (Mongo has its own csproj); still BuildingBlocks code
            return m
    return None

using_re = re.compile(r'^\s*(?:global\s+)?using\s+(?:static\s+)?([A-Za-z_][\w.]*)\s*;', re.M)
qual_re  = re.compile(r'\b(Booking|Flight|Identity|Passenger|BuildingBlocks|Api|ServiceDefaults|AppHost)\.[A-Z]\w*')

edges = defaultdict(set)          # (src_mod, dst_mod) -> set of files
ns_refs = defaultdict(int)        # (src_mod, dst_mod, ns) -> count of reference sites
proto_refs = defaultdict(list)    # (src_mod, dst_contract) -> files
sites = defaultdict(list)         # (src,dst) -> list of (file, line, text) reference sites
channels = defaultdict(int)

for m, base in NODES.items():
    for dirpath, dirnames, filenames in os.walk(os.path.join(ROOT, base)):
        dirnames[:] = [d for d in dirnames if d not in ("obj", "bin", "tests", "Migrations")]
        rel_dir = os.path.relpath(dirpath, ROOT)
        if "/tests/" in rel_dir + "/" or rel_dir.endswith("/tests"):
            continue
        for fn in filenames:
            if not fn.endswith(".cs"):
                continue
            rel = os.path.relpath(os.path.join(dirpath, fn), ROOT)
            if module_of(rel) != m:
                continue
            text = open(os.path.join(dirpath, fn), encoding="utf-8", errors="replace").read()
            # channels
            channels["masstransit_publish_sites"] += len(re.findall(r'\.Publish(?:Async)?\s*[<(]', text)) if m in DOMAIN else 0
            if m in DOMAIN:
                channels["masstransit_consumer_classes"] += len(re.findall(r':\s*IConsumer<', text))
                channels["grpc_channel_creation_sites"] += len(re.findall(r'GrpcChannel\.ForAddress|CreateGrpcService|GetGrpcClient', text))
                channels["mediatr_send_sites"] += len(re.findall(r'mediator\.Send\(|_mediator\.Send\(', text, re.I))
            # using directives
            for ns in using_re.findall(text):
                head = ns.split(".")[0]
                if head in PROTO_NS and m in DOMAIN and PROTO_NS[head] != m:
                    proto_refs[(m, PROTO_NS[head])].append(rel)
                    continue
                dst = head if head in NODES else None
                if dst and dst != m:
                    edges[(m, dst)].add(rel)
                    ns_refs[(m, dst, ns)] += 1
                    for i, line in enumerate(text.splitlines(), 1):
                        if re.match(r'\s*(?:global\s+)?using\s+(?:static\s+)?' + re.escape(ns) + r'\s*;', line):
                            sites[(m, dst)].append((rel, i, line.strip()))
                            break
            # qualified refs in body (catch references without usings)
            body = using_re.sub("", text)
            for q in set(qual_re.findall(body)):
                if q != m and q in NODES:
                    edges[(m, q)].add(rel)

out = {
    "edges": sorted([f"{a} -> {b}" for (a, b) in edges]),
    "edge_files": {f"{a}->{b}": sorted(fs)[:10] for (a, b), fs in edges.items()},
    "ns_refs": {f"{a}->{b}:{ns}": c for (a, b, ns), c in sorted(ns_refs.items())},
    "proto_contract_refs": {f"{a}->{b}": sorted(set(v)) for (a, b), v in proto_refs.items()},
    "channels": dict(channels),
    "sites_sample": {f"{a}->{b}": v[:20] for (a, b), v in sites.items()},
}
print(json.dumps(out, indent=1))
