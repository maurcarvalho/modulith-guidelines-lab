#!/usr/bin/env python3
"""vendure-ecommerce/vendure module-graph analysis from dependency-cruiser output.

Inputs: three dependency-cruiser JSON files (backend packages with root tsconfig;
admin-ui with its path-alias tsconfig; dashboard with its @/vdb alias tsconfig),
produced at the pinned SHA (see data/raw/vendure/commands.sh).

Cross-package edge detection:
  - resolved path landing in another packages/<q>/ dir -> edge (deep relative import)
  - unresolved specifier matching @vendure/<npm-name> -> edge to the mapped module
    (workspace packages are not installed, so package-name imports are unresolvable
    by design; the npm-name -> module mapping is exact: lerna fixed-mode workspace)
Intra-package alias imports (@vendure/admin-ui/* inside admin-ui, @/vdb/* inside
dashboard) resolve to files inside the same package and are NOT cross-module edges.

Outputs: module-graph metrics JSON + per-site TSV (importer file, target module,
specifier, class) for ISI sampling and API-boundary classification.

Public-surface classification per site (api_boundary_ratio numerator):
  public  = bare package specifier (barrel entrypoint), a sanctioned exports-map
            subpath (@vendure/common/lib/*, @vendure/dashboard{,/plugin,/vite},
            @vendure/telemetry-plugin{,/preload}), or an admin-ui ng-package
            secondary entrypoint (@vendure/admin-ui/<section>)
  leak    = deep import into another package's src/ (what scripts/check-imports.ts
            would catch for common/core/admin-ui), deep dist/lib import outside the
            exports map, or a relative ../ import escaping the package directory
"""
import argparse
import json
import re
import sys
from collections import defaultdict

NPM_TO_MODULE = {
    "@vendure/core": "core",
    "@vendure/common": "common",
    "@vendure/admin-ui": "admin-ui",
    "@vendure/dashboard": "dashboard",
    "@vendure/admin-ui-plugin": "admin-ui-plugin",
    "@vendure/asset-server-plugin": "asset-server-plugin",
    "@vendure/email-plugin": "email-plugin",
    "@vendure/graphiql-plugin": "graphiql-plugin",
    "@vendure/harden-plugin": "harden-plugin",
    "@vendure/job-queue-plugin": "job-queue-plugin",
    "@vendure/telemetry-plugin": "telemetry-plugin",
}
# tooling packages scoped out of the module map (imports recorded separately)
NPM_TOOLING = {"@vendure/cli", "@vendure/create", "@vendure/testing",
               "@vendure/ui-devkit", "dev-server"}

ADMIN_UI_SECONDARY = {"catalog", "core", "customer", "dashboard", "login",
                      "marketing", "order", "react", "settings", "system"}

DECLARED = {  # from per-package package.json @vendure/* declarations (module map log)
    ("core", "common"),
    ("admin-ui", "common"),
    ("dashboard", "common"), ("dashboard", "core"),
    ("admin-ui-plugin", "admin-ui"), ("admin-ui-plugin", "common"), ("admin-ui-plugin", "core"),
    ("asset-server-plugin", "common"), ("asset-server-plugin", "core"),
    ("email-plugin", "common"), ("email-plugin", "core"),
    ("graphiql-plugin", "common"), ("graphiql-plugin", "core"),
    ("harden-plugin", "common"), ("harden-plugin", "core"),
    ("job-queue-plugin", "common"), ("job-queue-plugin", "core"),
    ("telemetry-plugin", "common"), ("telemetry-plugin", "core"),
}


def module_of(path):
    m = re.match(r"packages/([^/]+)/", path)
    return m.group(1) if m else None


def classify_surface(target_mod, specifier, resolved, could_not_resolve):
    """Return (surface_class, deep_src_flag)."""
    if not could_not_resolve:
        # resolved file path in another package: relative escape or alias leak
        return "leak-relative-cross-package", "/src/" in resolved or resolved.split("/", 2)[2].startswith("src")
    s = specifier
    for npm, mod in NPM_TO_MODULE.items():
        if s == npm:
            return "public-barrel", False
        if s.startswith(npm + "/"):
            sub = s[len(npm) + 1:]
            if mod == "common" and sub.startswith("lib/"):
                return "public-exports-subpath", False
            if mod == "admin-ui" and sub in ADMIN_UI_SECONDARY:
                return "public-ng-entrypoint", False
            if mod == "dashboard" and sub in ("plugin", "vite"):
                return "public-exports-subpath", False
            if mod == "telemetry-plugin" and sub == "preload":
                return "public-exports-subpath", False
            if sub.startswith("src/") or "/src/" in sub:
                return "leak-deep-src", True
            return "leak-deep-unsanctioned", False
    return "unknown", False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dc", nargs="+", required=True, help="dependency-cruiser JSON files")
    ap.add_argument("--out", required=True)
    ap.add_argument("--sites-out", required=True)
    args = ap.parse_args()

    files = {}  # source -> list of (target_module_or_None, specifier, resolved, cnr, kind)
    for fn in args.dc:
        d = json.load(open(fn))
        for m in d["modules"]:
            src = m["source"]
            if not src.startswith("packages/"):
                continue
            files.setdefault(src, [])
            for dep in m["dependencies"]:
                files[src].append((dep["module"], dep["resolved"],
                                   dep.get("couldNotResolve", False),
                                   dep.get("dependencyTypes", [])))

    sites = []          # cross-module reference sites
    tooling_sites = []  # imports of scoped-out tooling packages
    pair_sites = defaultdict(int)
    file_edges = set()  # file-level undirected edges for newman_q (intra+inter)
    unresolved_other = defaultdict(int)

    for src, deps in files.items():
        smod = module_of(src)
        if smod not in NPM_TO_MODULE.values() and smod is not None:
            continue
        for specifier, resolved, cnr, dtypes in deps:
            tmod = None
            if not cnr:
                tmod = module_of(resolved)
                if tmod == smod:
                    file_edges.add(frozenset((src, resolved)))
                    continue
                if tmod is None:
                    continue
                file_edges.add(frozenset((src, resolved)))
            else:
                base = specifier
                hit = None
                for npm in sorted(NPM_TO_MODULE, key=len, reverse=True):
                    if base == npm or base.startswith(npm + "/"):
                        hit = npm
                        break
                if hit:
                    tmod = NPM_TO_MODULE[hit]
                elif any(base == t or base.startswith(t + "/") for t in NPM_TOOLING):
                    tooling_sites.append((src, specifier))
                    continue
                else:
                    if base.startswith("@vendure"):
                        unresolved_other[base] += 1
                    continue
            if tmod == smod:
                continue  # self-import via own package name: not cross-module
            surface, deep_src = classify_surface(tmod, specifier, resolved, cnr)
            sites.append({"from_file": src, "from": smod, "to": tmod,
                          "specifier": specifier, "surface": surface,
                          "deep_src": deep_src})
            pair_sites[(smod, tmod)] += 1

    edges_actual = sorted(pair_sites)
    violations = [e for e in edges_actual if e not in DECLARED]
    declared_unused = sorted(DECLARED - set(edges_actual))

    # module-level unweighted degrees
    fan_out = defaultdict(int)
    fan_in = defaultdict(int)
    mods = sorted(NPM_TO_MODULE.values())
    for a, b in edges_actual:
        fan_out[a] += 1
        fan_in[b] += 1

    def median(xs):
        xs = sorted(xs)
        n = len(xs)
        return (xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2) if n else 0

    inst = []
    for m in mods:
        ce, ca = fan_out[m], fan_in[m]
        if ce + ca:
            inst.append(ce / (ce + ca))
    # SCC (Tarjan) on module graph
    adj = defaultdict(list)
    for a, b in edges_actual:
        adj[a].append(b)
    index = {}
    low = {}
    stack = []
    onstack = set()
    sccs = []
    counter = [0]

    def strongconnect(v):
        index[v] = low[v] = counter[0]
        counter[0] += 1
        stack.append(v)
        onstack.add(v)
        for w in adj[v]:
            if w not in index:
                strongconnect(w)
                low[v] = min(low[v], low[w])
            elif w in onstack:
                low[v] = min(low[v], index[w])
        if low[v] == index[v]:
            comp = []
            while True:
                w = stack.pop()
                onstack.discard(w)
                comp.append(w)
                if w == v:
                    break
            sccs.append(comp)

    sys.setrecursionlimit(10000)
    for v in mods:
        if v not in index:
            strongconnect(v)
    cycles = [c for c in sccs if len(c) > 1]

    # newman_q on the file-level undirected deduped graph under the module partition
    deg = defaultdict(int)
    m2 = 0
    intra = 0
    for e in file_edges:
        e = tuple(e)
        if len(e) == 1:
            continue
        a, b = e
        deg[a] += 1
        deg[b] += 1
        m2 += 2
        if module_of(a) == module_of(b):
            intra += 1
    sum_deg2 = defaultdict(int)
    for f, dg in deg.items():
        sum_deg2[module_of(f)] += dg
    q = 0.0
    m_edges = m2 / 2
    for mod in set(sum_deg2):
        # intra-edge fraction per module
        pass
    intra_per_mod = defaultdict(int)
    for e in file_edges:
        e = tuple(e)
        if len(e) == 1:
            continue
        a, b = e
        if module_of(a) == module_of(b):
            intra_per_mod[module_of(a)] += 1
    for mod in set(list(sum_deg2) + list(intra_per_mod)):
        q += intra_per_mod[mod] / m_edges - (sum_deg2[mod] / m2) ** 2

    surface_counts = defaultdict(int)
    for s in sites:
        surface_counts[s["surface"]] += 1
    public = sum(v for k, v in surface_counts.items() if k.startswith("public"))
    abr = public / len(sites) if sites else None

    out = {
        "modules": mods,
        "edges_actual": [{"from": a, "to": b, "sites": pair_sites[(a, b)]}
                         for a, b in edges_actual],
        "edges_actual_count": len(edges_actual),
        "edges_declared_count": len(DECLARED),
        "violations": [{"from": a, "to": b, "sites": pair_sites[(a, b)]}
                       for a, b in violations],
        "violation_count": len(violations),
        "declared_unused_edges": [list(e) for e in declared_unused],
        "cycles": len(cycles),
        "largest_cycle_size": max((len(c) for c in cycles), default=0),
        "fan_in": {m: fan_in[m] for m in mods},
        "fan_out": {m: fan_out[m] for m in mods},
        "fan_in_max": max(fan_in.values(), default=0),
        "fan_in_median": median([fan_in[m] for m in mods]),
        "fan_out_max": max(fan_out.values(), default=0),
        "fan_out_median": median([fan_out[m] for m in mods]),
        "instability_mean": round(sum(inst) / len(inst), 4) if inst else None,
        "dependency_attraction": round(max(fan_in.values(), default=0) / len(mods), 4),
        "newman_q_file_level": round(q, 4),
        "file_nodes": len(deg),
        "file_edges": int(m_edges),
        "cross_module_sites": len(sites),
        "surface_classes": dict(surface_counts),
        "api_boundary_ratio": round(abr, 4) if abr is not None else None,
        "tooling_package_import_sites": len(tooling_sites),
        "unresolved_other_vendure_specifiers": dict(unresolved_other),
    }
    json.dump(out, open(args.out, "w"), indent=2)
    with open(args.sites_out, "w") as f:
        f.write("from_module\tto_module\tfrom_file\tspecifier\tsurface\n")
        for s in sites:
            f.write(f"{s['from']}\t{s['to']}\t{s['from_file']}\t{s['specifier']}\t{s['surface']}\n")
    print(json.dumps({k: out[k] for k in
                      ("edges_actual_count", "violation_count", "cycles",
                       "cross_module_sites", "api_boundary_ratio",
                       "newman_q_file_level", "dependency_attraction")}, indent=1))


if __name__ == "__main__":
    main()
