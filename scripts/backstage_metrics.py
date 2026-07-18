#!/usr/bin/env python3
"""Backstage Study B metrics from graph.json (scripts/backstage_graph.py output).

Repo: backstage/backstage @ 79c1d5836203d1876c6fde9b9a19c517236331d6
Clone URL: https://github.com/backstage/backstage.git  (clone date 2026-07-17)

Scope adjustments (adapter deltas, logged in module-map .md and metrics caveats):
- Sites in */templates/** are DROPPED: scaffolding payload shipped as data,
  explicitly eslint-ignored by the repo (packages/create-app/.eslintrc.js
  ignorePatterns: ['templates/**']); their imports are code-generation output,
  not references of the owning package. Counted separately.
- Cross-package relative imports (all carrying explicit
  eslint-disable @backstage/no-relative-monorepo-imports waivers) are MERGED
  into the edge set as deep (non-public-surface) reference sites.
- Imports of backstage.inline=true packages (@internal/*,
  @backstage/connections-node) are sanctioned WITHOUT manifest declaration
  (the repo's no-undeclared-imports rule special-cases them; declaring them is
  itself an error). They are actual edges, never violations; counted apart.

Violation semantics (mechanism-faithful, mirrors no-undeclared-imports):
- file role dev iff path-within-package does not match src/** or matches
  src/setupTests.* (test/story/mock files are already excluded by the frozen
  map); role prod otherwise.
- prod-role site: target must be in dependencies ∪ peerDependencies.
- dev-role site: target must be in dependencies ∪ devDependencies ∪
  peerDependencies.
- A violating EDGE has >= 1 violating site. The strict manifest-only variant
  (any edge absent from prod-declared graph) is also reported.

Public surface for api_boundary_ratio (repo convention, mirrors
no-forbidden-package-imports): exports-object subpaths when present, else the
package.json files[] allow-list prefixes; bare package import = public.

Usage (from lab root):
  python3 scripts/backstage_metrics.py --repo workdir/backstage \
      --graph data/raw/backstage/graph.json --out data/raw/backstage/metrics-graph.json
"""
import argparse
import fnmatch
import json
import os
import re
import statistics
from collections import defaultdict


def tarjan_scc(nodes, adj):
    idx = {}
    low = {}
    stack = []
    on = set()
    out = []
    counter = [0]

    def strong(v):
        work = [(v, 0)]
        while work:
            node, pi = work[-1]
            if pi == 0:
                idx[node] = low[node] = counter[0]
                counter[0] += 1
                stack.append(node)
                on.add(node)
            recurse = False
            for w in list(adj.get(node, ()))[pi:]:
                if w not in idx:
                    work[-1] = (node, pi + 1)
                    work.append((w, 0))
                    recurse = True
                    break
                elif w in on:
                    low[node] = min(low[node], idx[w])
                pi += 1
                work[-1] = (node, pi)
            if not recurse:
                work.pop()
                if low[node] == idx[node]:
                    comp = []
                    while True:
                        w = stack.pop()
                        on.discard(w)
                        comp.append(w)
                        if w == node:
                            break
                    out.append(comp)
                if work:
                    parent = work[-1][0]
                    low[parent] = min(low[parent], low[node])
    for v in nodes:
        if v not in idx:
            strong(v)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--graph", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    g = json.load(open(args.graph))
    manifests = g["manifests"]
    mod_dir = {n: m["dir"] for n, m in manifests.items()}
    dir_mod = {d: n for n, d in mod_dir.items()}

    # inline packages + full manifest fields re-read from the repo
    inline = set()
    exports_map = {}
    files_map = {}
    prod_dep = {}
    dev_dep = {}
    for n, m in manifests.items():
        pj = json.load(open(os.path.join(args.repo, m["dir"], "package.json")))
        if (pj.get("backstage") or {}).get("inline"):
            inline.add(n)
        exports_map[n] = pj.get("exports")
        files_map[n] = pj.get("files") or []
        prod_dep[n] = (set(pj.get("dependencies", {})) |
                       set(pj.get("peerDependencies", {}))) & set(mod_dir)
        dev_dep[n] = set(pj.get("devDependencies", {})) & set(mod_dir)

    def owner(path):
        parts = path.split("/")
        return dir_mod.get("/".join(parts[:2]))

    def is_public(target, spec):
        sub = ""
        if spec is not None:
            sub = spec[len(target):].lstrip("/") if spec.startswith(target) \
                else None
        if sub is None or sub == "":
            return spec is not None  # bare import public; relative never
        e = exports_map[target]
        if isinstance(e, dict):
            key = "./" + sub
            return any(k == key or ("*" in k and fnmatch.fnmatch(key, k))
                       for k in e)
        allow = [f.rstrip("/*") for f in files_map[target]] + ["package.json"]
        return any(sub == a or sub.startswith(a + "/") for a in allow)

    # ---- assemble adjusted site list ----
    sites = []
    dropped_template_sites = 0
    for s in g["site_records"]:
        if "/templates/" in s["file"]:
            dropped_template_sites += 1
            continue
        sites.append(dict(s, relative=False,
                          public=is_public(s["to"], s["spec"])))
    for s in g["cross_relative_imports"]:
        if "/templates/" in s["file"]:
            dropped_template_sites += 1
            continue
        frm = owner(s["file"])
        if frm and frm != s["to"]:
            sites.append({"from": frm, "to": s["to"], "file": s["file"],
                          "spec": s["spec"], "type_only": False,
                          "dynamic": False, "deep": True, "relative": True,
                          "public": False})

    # Verified false sites: import specifiers inside code-generation template
    # string literals (not real imports; grep-verified 2026-07-18):
    # - repo-tools server.ts writes a generated file whose contents embed the
    #   import of @backstage/backend-openapi-utils (template literal, line 64).
    # - cli-module-migrate packageLintConfigs.ts holds the string
    #   PREFIX = "module.exports = require('@backstage/cli/config/...')".
    FALSE_SITES = {
        ("packages/repo-tools/src/commands/package/schema/openapi/generate/"
         "server.ts", "@backstage/backend-openapi-utils"),
        ("packages/cli-module-migrate/src/commands/packageLintConfigs.ts",
         "@backstage/cli"),
    }
    sites = [s for s in sites if (s["file"], s["to"]) not in FALSE_SITES]

    def role(site):
        rel_in_pkg = site["file"][len(mod_dir[site["from"]]) + 1:]
        if not rel_in_pkg.startswith("src/"):
            return "dev"
        if re.match(r"src/setupTests\.", rel_in_pkg):
            return "dev"
        return "prod"

    nodes_all = sorted(mod_dir)
    edges = defaultdict(list)
    for s in sites:
        edges[(s["from"], s["to"])].append(s)

    def site_violates(s):
        if s["to"] in inline:
            return False
        if role(s) == "prod":
            return s["to"] not in prod_dep[s["from"]]
        return s["to"] not in (prod_dep[s["from"]] | dev_dep[s["from"]])

    viol_edges = {}
    for k, ss in edges.items():
        v = [s for s in ss if site_violates(s)]
        if v:
            viol_edges[k] = v
    inline_edges = [k for k in edges if k[1] in inline]

    declared = {(a, b) for a in prod_dep for b in prod_dep[a]}
    declared_dev = {(a, b) for a in dev_dep for b in dev_dep[a]}
    # HEADLINE violations: actual edge absent from the importer manifest in ANY
    # dependency field (prod or dev), inline-sanctioned targets exempt. This is
    # the undeclared-import notion the repo's own mechanism polices.
    strict_viol = [k for k in edges
                   if k not in declared and k not in declared_dev
                   and k[1] not in inline]
    # Subclasses of the headline violations
    def edge_kinds(k):
        return {("relative-waived" if s["relative"] else
                 "type-only" if s["type_only"] else "value")
                for s in edges[k]}
    waived_only = [k for k in strict_viol
                   if edge_kinds(k) == {"relative-waived"}]
    # Mechanism-faithful check of @backstage/no-undeclared-imports: value-kind,
    # non-relative sites only (the rule skips type imports and local paths)
    mech_sites = []
    for s in sites:
        if s["relative"] or s["type_only"] or s["to"] in inline:
            continue
        if role(s) == "prod" and s["to"] not in prod_dep[s["from"]]:
            mech_sites.append(s)
        elif role(s) == "dev" and s["to"] not in (prod_dep[s["from"]] |
                                                  dev_dep[s["from"]]):
            mech_sites.append(s)
    unused = [k for k in declared if k not in edges]

    # Production runtime value-graph variant: prod-role, non-relative,
    # value-kind sites only (type-only imports vanish at runtime; dev-role
    # files are harness/config scaffolding)
    padj = defaultdict(set)
    for s in sites:
        if role(s) == "prod" and not s["relative"] and not s["type_only"]:
            padj[s["from"]].add(s["to"])
    p_edges = {(a, b) for a in padj for b in padj[a]}
    p_fi = defaultdict(int)
    p_fo = {n: len(padj.get(n, ())) for n in nodes_all}
    for a, b in p_edges:
        p_fi[b] += 1
    p_fi = {n: p_fi.get(n, 0) for n in nodes_all}
    p_sccs = [c for c in tarjan_scc(nodes_all, padj) if len(c) > 1]
    p_inst = [p_fo[n] / (p_fi[n] + p_fo[n])
              for n in nodes_all if p_fi[n] + p_fo[n] > 0]

    # ---- module graph metrics (unweighted) ----
    nodes = nodes_all
    adj = defaultdict(set)
    for a, b in edges:
        adj[a].add(b)
    fan_out = {n: len(adj.get(n, ())) for n in nodes}
    fan_in = defaultdict(int)
    for a, b in edges:
        fan_in[b] += 1
    fan_in = {n: fan_in.get(n, 0) for n in nodes}
    sccs = [c for c in tarjan_scc(nodes, adj) if len(c) > 1]
    inst = [fan_out[n] / (fan_in[n] + fan_out[n])
            for n in nodes if fan_in[n] + fan_out[n] > 0]
    med_fi = statistics.median(fan_in.values())
    med_fo = statistics.median(fan_out.values())
    god = sorted(n for n in nodes
                 if (med_fi >= 1 and fan_in[n] > 3 * med_fi) or
                    (med_fo >= 1 and fan_out[n] > 3 * med_fo))

    # ---- newman_q on the file-level graph ----
    fedges = [tuple(p) for p in g["file_edges"]
              if "/templates/" not in p[0] and "/templates/" not in p[1]
              and p[0] != p[1]]
    fedges = set(fedges)
    m = len(fedges)
    deg = defaultdict(int)
    intra = defaultdict(int)
    dsum = defaultdict(int)
    for a, b in fedges:
        ca, cb = owner(a), owner(b)
        deg[a] += 1
        deg[b] += 1
        dsum[ca] += 1
        dsum[cb] += 1
        if ca == cb:
            intra[ca] += 1
    q = sum(intra[c] / m - (dsum[c] / (2 * m)) ** 2 for c in dsum)

    # ---- surface / concentration ----
    surf = {n: v["exports"] for n, v in g["surface"].items()}
    with_reports = {n: s for n, s in surf.items()
                    if g["surface"][n]["reports"] > 0}
    cc = (max(with_reports.values()) /
          (sum(with_reports.values()) / len(with_reports)))
    cc_all = (max(surf.values()) / (sum(surf.values()) / len(surf)))

    total_sites = len(sites)
    public_sites = sum(1 for s in sites if s["public"])
    out = {
        "modules": len(nodes),
        "edges_declared_prod": len(declared),
        "edges_declared_dev": len(declared_dev),
        "edges_actual": len(edges),
        "sites_actual": total_sites,
        "dropped_template_sites": dropped_template_sites,
        "violation_edges_role_aware": len(viol_edges),
        "violation_sites_role_aware": sum(len(v) for v in viol_edges.values()),
        "violations_headline": len(strict_viol),
        "violations_waived_relative_only_edges": len(waived_only),
        "violations_mechanism_faithful_value_sites": len(mech_sites),
        "violations_mechanism_site_list": mech_sites,
        "type_only_edges": sum(
            1 for k in edges if all(s["type_only"] for s in edges[k])),
        "prod_value_variant": {
            "edges": len(p_edges),
            "cycles": len(p_sccs),
            "largest_cycle_size": max((len(c) for c in p_sccs), default=0),
            "cycle_list": sorted(sorted(c) for c in p_sccs),
            "fan_in_max": max(p_fi.values()),
            "fan_in_median": statistics.median(p_fi.values()),
            "fan_out_max": max(p_fo.values()),
            "fan_out_median": statistics.median(p_fo.values()),
            "dependency_attraction":
                round(max(p_fi.values()) / len(nodes_all), 4),
            "instability_mean": round(sum(p_inst) / len(p_inst), 4),
            "top_fan_in": sorted(p_fi.items(), key=lambda x: -x[1])[:5]},
        "violation_edges_strict_manifest": len(strict_viol),
        "violation_edge_list": sorted(map(list, viol_edges)),
        "violation_site_examples": [
            dict(s) for v in list(viol_edges.values())[:50] for s in v[:1]],
        "inline_edges": len(inline_edges),
        "inline_packages": sorted(inline),
        "declared_unused_edges": len(unused),
        "cycles": len(sccs),
        "largest_cycle_size": max((len(c) for c in sccs), default=0),
        "cycle_members_largest": sorted(max(sccs, key=len)) if sccs else [],
        "fan_in_max": max(fan_in.values()),
        "fan_in_median": med_fi,
        "fan_out_max": max(fan_out.values()),
        "fan_out_median": med_fo,
        "instability_mean": round(sum(inst) / len(inst), 4),
        "dependency_attraction": round(max(fan_in.values()) / len(nodes), 4),
        "god_modules": god,
        "newman_q": round(q, 4),
        "newman_detail": {"nodes": g["file_graph"]["nodes"],
                          "undirected_deduped_edges": m,
                          "intra_module_share":
                              round(sum(intra.values()) / m, 4)},
        "complexity_concentration": round(cc, 4),
        "complexity_concentration_detail": {
            "packages_with_api_reports": len(with_reports),
            "largest": max(with_reports, key=with_reports.get),
            "largest_exports": max(with_reports.values()),
            "mean_exports": round(sum(with_reports.values()) /
                                  len(with_reports), 1),
            "over_all_229_incl_zero_surface": round(cc_all, 4)},
        "api_boundary_ratio": round(public_sites / total_sites, 4),
        "api_boundary_detail": {
            "public_sites": public_sites,
            "deep_sites": total_sites - public_sites,
            "relative_escape_sites": sum(1 for s in sites if s["relative"]),
            "type_only_sites": sum(1 for s in sites if s["type_only"]),
            "dynamic_import_sites": sum(1 for s in sites if s["dynamic"])},
        "sites": sites,
        "fan_in": fan_in,
        "fan_out": fan_out,
    }
    json.dump(out, open(args.out, "w"), indent=1)
    for k in ("modules", "edges_declared_prod", "edges_actual",
              "violation_edges_role_aware", "violation_sites_role_aware",
              "violations_headline", "inline_edges",
              "declared_unused_edges", "cycles", "largest_cycle_size",
              "fan_in_max", "fan_in_median", "fan_out_max", "fan_out_median",
              "instability_mean", "dependency_attraction", "newman_q",
              "complexity_concentration", "api_boundary_ratio"):
        print(k, "=", out[k])
    print("god_modules:", god)


if __name__ == "__main__":
    main()
