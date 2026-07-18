#!/usr/bin/env python3
"""magento/magento2 declared + actual module graph, graph health, ABR, channels.

Repo: https://github.com/magento/magento2.git
Pinned SHA: 515d3dd3f21d961885d965a4dbea36c818ef0779 (clone date 2026-07-17)
Consumes the frozen module map data/module-maps/magento2.json (222 named modules,
one glob each: app/code/Magento/<Dir>/**; residual magento-platform).

Graphs produced (all module names are the declared Magento_<Dir> identities):

DECLARED (hard):  per-module composer.json `require` entries naming another
                  in-repo magento/module-* package (package->module resolved via
                  each module's own composer.json `name`). This is the direct
                  declared graph used for violations.
DECLARED (soft):  etc/module.xml <sequence> entries + composer.json `suggest`
                  magento/module-* entries. Soft edges are load-order/optional
                  integrations: they mark a violation edge as GUARDED, they do
                  not legalize it against the hard graph.
ACTUAL (canonical): PHP `use` import statements in module .php/.phtml files
                  (tests excluded per map), resolved through the PSR-4 fact that
                  every module owns exactly the Magento\<Dir>\ namespace
                  (verified against per-module composer.json autoload).
                  Inline fully-qualified \\Magento\\X\\ occurrences are counted
                  separately (fqcn_inline_sites) and NOT merged into canonical
                  edges (merge rule logged in the module map). Framework
                  (Magento\Framework*) targets belong to the residual and are
                  counted but excluded from the named-module graph.
CHANNELS (counted, never merged into edges): di.xml type refs/plugins,
                  events.xml observers, layout XML block/vm refs, webapi.xml
                  service classes, GraphQL @resolver class refs, all counted
                  only when the referenced class lives in ANOTHER module.

Outputs data/raw/magento2/graph.json. Run from the lab root:
  python3 scripts/magento2_graph.py workdir/magento2 data/raw/magento2/graph.json
"""
import json
import os
import re
import sys
from collections import defaultdict

REPO = sys.argv[1] if len(sys.argv) > 1 else "workdir/magento2"
OUT = sys.argv[2] if len(sys.argv) > 2 else "data/raw/magento2/graph.json"
BASE = os.path.join(REPO, "app/code/Magento")

dirs = sorted(d for d in os.listdir(BASE) if os.path.isdir(os.path.join(BASE, d)))
mod_of_dir = {d: f"Magento_{d}" for d in dirs}
modules = set(mod_of_dir.values())

# ---- package name -> module (from each module's composer.json "name") -------
pkg2mod = {}
for d in dirs:
    cj = json.load(open(os.path.join(BASE, d, "composer.json")))
    pkg2mod[cj["name"]] = mod_of_dir[d]
    # verify the PSR-4 assumption the actual-graph resolver relies on
    psr = cj.get("autoload", {}).get("psr-4", {})
    assert list(psr.keys()) == [f"Magento\\{d}\\"], (d, psr)

# ---- declared graphs ---------------------------------------------------------
declared_hard = defaultdict(set)   # composer require
declared_soft = defaultdict(set)   # module.xml sequence + composer suggest
framework_requires = defaultdict(set)
for d in dirs:
    src = mod_of_dir[d]
    cj = json.load(open(os.path.join(BASE, d, "composer.json")))
    for pkg in cj.get("require", {}):
        if pkg in pkg2mod and pkg2mod[pkg] != src:
            declared_hard[src].add(pkg2mod[pkg])
        elif pkg.startswith("magento/framework"):
            framework_requires[src].add(pkg)
    for pkg in cj.get("suggest", {}):
        if pkg in pkg2mod and pkg2mod[pkg] != src:
            declared_soft[src].add(pkg2mod[pkg])
    xml = open(os.path.join(BASE, d, "etc/module.xml")).read()
    for m in re.finditer(r'<module\s+name="(Magento_\w+)"', xml):
        if m.group(1) != src and m.group(1) in modules:
            declared_soft[src].add(m.group(1))

# ---- actual graph: use-statement scan ---------------------------------------
USE_RE = re.compile(r'^use\s+\\?Magento\\([A-Za-z0-9_]+)\\([A-Za-z0-9_\\]+)'
                    r'(?:\s+as\s+\w+)?\s*;', re.M)
FQCN_RE = re.compile(r'\\Magento\\([A-Za-z0-9_]+)\\[A-Za-z0-9_\\]+')

actual_sites = defaultdict(list)   # (src,tgt) -> [(relfile, imported FQ remainder)]
framework_use_sites = 0
fqcn_inline_sites = 0              # inline \Magento\X\ tokens, X a named module != owner
php_files_scanned = 0
for d in dirs:
    src = mod_of_dir[d]
    for root, subdirs, files in os.walk(os.path.join(BASE, d)):
        subdirs[:] = [s for s in subdirs if s not in ("Test", "i18n")]
        for f in files:
            if not (f.endswith(".php") or f.endswith(".phtml")):
                continue
            p = os.path.join(root, f)
            rel = os.path.relpath(p, REPO)
            try:
                text = open(p, encoding="utf-8", errors="replace").read()
            except OSError:
                continue
            php_files_scanned += 1
            for m in USE_RE.finditer(text):
                top, rest = m.group(1), m.group(2)
                if top == "Framework":
                    framework_use_sites += 1
                    continue
                tgt = f"Magento_{top}"
                if tgt in modules and tgt != src:
                    actual_sites[(src, tgt)].append((rel, f"{top}\\{rest}"))
            for m in FQCN_RE.finditer(text):
                tgt = f"Magento_{m.group(1)}"
                if tgt in modules and tgt != src:
                    fqcn_inline_sites += 1

actual = defaultdict(set)
for (s, t) in actual_sites:
    actual[s].add(t)

# ---- ABR: cross-module use sites whose target class is under Api\ -----------
api_sites = sum(1 for sites in actual_sites.values() for (_, cls) in sites
                if cls.split("\\", 1)[1].startswith(("Api\\",)) or
                cls.split("\\", 1)[1] == "Api")
all_sites = sum(len(v) for v in actual_sites.values())

# ---- violations vs DIRECT hard declared graph -------------------------------
edges_actual = sorted((s, t) for s in actual for t in actual[s])
edges_declared = sorted((s, t) for s in declared_hard for t in declared_hard[s])
violations = [(s, t) for (s, t) in edges_actual if t not in declared_hard.get(s, ())]
guarded = [(s, t) for (s, t) in violations if t in declared_soft.get(s, ())]
declared_unused = [(s, t) for (s, t) in edges_declared if t not in actual.get(s, ())]

# ---- graph health on the named-module actual graph --------------------------
fan_out = {m: len(actual.get(m, ())) for m in modules}
fan_in = defaultdict(int)
for s, t in edges_actual:
    fan_in[t] += 1
fan_in = {m: fan_in.get(m, 0) for m in modules}

def median(xs):
    xs = sorted(xs)
    n = len(xs)
    return (xs[n // 2 - 1] + xs[n // 2]) / 2 if n % 2 == 0 else xs[n // 2]

inst = [fan_out[m] / (fan_in[m] + fan_out[m]) for m in modules
        if fan_in[m] + fan_out[m] > 0]
med_fi, med_fo = median(list(fan_in.values())), median(list(fan_out.values()))
god = sorted([m for m in modules
              if (med_fi and fan_in[m] > 3 * med_fi) or
                 (med_fo and fan_out[m] > 3 * med_fo)],
             key=lambda m: -(fan_in[m] + fan_out[m]))

# Tarjan SCC
idx, low, onstk, stack, sccs = {}, {}, set(), [], []
counter = [0]
import sys as _s
_s.setrecursionlimit(100000)
def strong(v):
    idx[v] = low[v] = counter[0]; counter[0] += 1
    stack.append(v); onstk.add(v)
    for w in actual.get(v, ()):
        if w not in idx:
            strong(w); low[v] = min(low[v], low[w])
        elif w in onstk:
            low[v] = min(low[v], idx[w])
    if low[v] == idx[v]:
        comp = []
        while True:
            w = stack.pop(); onstk.discard(w); comp.append(w)
            if w == v:
                break
        if len(comp) > 1:
            sccs.append(comp)
for v in sorted(modules):
    if v not in idx:
        strong(v)

# ---- newman_q on the file-level reference graph (module partition) ----------
# nodes = files in named modules + residual (lib/internal framework files that
# are actually referenced); edges = deduped undirected file pairs from resolved
# use statements (PSR-4 class -> file path; edge kept only if target file exists)
def class_to_file(top, rest):
    if top == "Framework":
        cand = os.path.join(REPO, "lib/internal/Magento/Framework",
                            rest.replace("\\", "/") + ".php")
    else:
        cand = os.path.join(BASE, top, rest.replace("\\", "/") + ".php")
    return cand if os.path.isfile(cand) else None

file_edges = set()
file_part = {}
for d in dirs:
    src = mod_of_dir[d]
    for root, subdirs, files in os.walk(os.path.join(BASE, d)):
        subdirs[:] = [s for s in subdirs if s not in ("Test", "i18n")]
        for f in files:
            if not f.endswith(".php"):
                continue
            p = os.path.join(root, f)
            rel = os.path.relpath(p, REPO)
            file_part[rel] = src
            try:
                text = open(p, encoding="utf-8", errors="replace").read()
            except OSError:
                continue
            for m in USE_RE.finditer(text):
                top, rest = m.group(1), m.group(2)
                # intra-module edges matter for Q too; resolve all Magento\* targets
                tf = class_to_file(top, rest)
                if tf:
                    trel = os.path.relpath(tf, REPO)
                    if top == "Framework":
                        file_part[trel] = "magento-platform"
                    else:
                        file_part[trel] = f"Magento_{top}"
                    if trel != rel:
                        file_edges.add(tuple(sorted((rel, trel))))

m_edges = len(file_edges)
deg_by_comm = defaultdict(int)
in_by_comm = defaultdict(int)
for a, b in file_edges:
    ca, cb = file_part[a], file_part[b]
    deg_by_comm[ca] += 1
    deg_by_comm[cb] += 1
    if ca == cb:
        in_by_comm[ca] += 1
newman_q = sum(in_by_comm[c] / m_edges - (deg_by_comm[c] / (2 * m_edges)) ** 2
               for c in deg_by_comm)

# ---- string/config reference channels (counted, not merged) -----------------
CLS = re.compile(r'Magento\\([A-Za-z0-9_]+)\\[A-Za-z0-9_\\]+')
channels = {"di_xml_cross_module_type_refs": 0, "di_xml_plugins_total": 0,
            "events_xml_cross_module_observers": 0,
            "layout_xml_cross_module_class_refs": 0,
            "webapi_xml_cross_module_service_refs": 0,
            "graphql_cross_module_resolver_refs": 0,
            "fqcn_inline_sites_cross_module": 0}
for d in dirs:
    src_top = d
    for root, subdirs, files in os.walk(os.path.join(BASE, d)):
        subdirs[:] = [s for s in subdirs if s not in ("Test", "i18n")]
        for f in files:
            p = os.path.join(root, f)
            rp = p.replace("\\", "/")
            def cross(text):
                return sum(1 for m in CLS.finditer(text)
                           if m.group(1) not in (src_top, "Framework"))
            if f == "di.xml":
                t = open(p, errors="replace").read()
                channels["di_xml_cross_module_type_refs"] += cross(t)
                channels["di_xml_plugins_total"] += t.count("<plugin ")
            elif f == "events.xml":
                channels["events_xml_cross_module_observers"] += cross(open(p, errors="replace").read())
            elif f == "webapi.xml":
                channels["webapi_xml_cross_module_service_refs"] += cross(open(p, errors="replace").read())
            elif f.endswith(".graphqls"):
                channels["graphql_cross_module_resolver_refs"] += cross(open(p, errors="replace").read())
            elif f.endswith(".xml") and "/layout/" in rp:
                channels["layout_xml_cross_module_class_refs"] += cross(open(p, errors="replace").read())
channels["fqcn_inline_sites_cross_module"] = fqcn_inline_sites

# ---- emit -------------------------------------------------------------------
out = {
    "modules": len(modules),
    "php_files_scanned": php_files_scanned,
    "edges_declared_hard": len(edges_declared),
    "edges_declared_soft": sum(len(v) for v in declared_soft.values()),
    "edges_actual": len(edges_actual),
    "reference_sites_total": all_sites,
    "framework_use_sites": framework_use_sites,
    "violations": len(violations),
    "violation_rate": round(len(violations) / len(edges_actual), 4),
    "guarded_violations": len(guarded),
    "declared_unused_edges": len(declared_unused),
    "cycles": len(sccs),
    "largest_cycle_size": max((len(c) for c in sccs), default=0),
    "scc_list": sorted(sccs, key=len, reverse=True)[:10],
    "median_fan_in": med_fi, "median_fan_out": med_fo,
    "fan_in_max": max(fan_in.values()), "fan_out_max": max(fan_out.values()),
    "instability_mean": round(sum(inst) / len(inst), 4),
    "dependency_attraction": round(max(fan_in.values()) / len(modules), 4),
    "newman_q": round(newman_q, 4),
    "newman_q_file_nodes": len(file_part), "newman_q_file_edges": m_edges,
    "api_boundary_ratio": round(api_sites / all_sites, 4),
    "api_sites": api_sites,
    "god_modules": [{"module": m, "fan_in": fan_in[m], "fan_out": fan_out[m]}
                    for m in god],
    "string_reference_channels": channels,
    "top_by_degree": sorted(({"module": m, "fan_in": fan_in[m],
                              "fan_out": fan_out[m]} for m in modules),
                            key=lambda x: -(x["fan_in"] + x["fan_out"]))[:15],
    "violation_edges_sample": violations[:40],
    "declared_unused_sample": declared_unused[:40],
    "framework_requiring_modules": len(framework_requires),
}
json.dump(out, open(OUT, "w"), indent=1)
# site index for ISI sampling (pair -> sites)
sites_out = {f"{s}->{t}": v for (s, t), v in actual_sites.items()}
json.dump(sites_out, open(OUT.replace("graph.json", "sites.json"), "w"))
print(json.dumps({k: out[k] for k in out if k not in
                  ("scc_list", "god_modules", "top_by_degree",
                   "violation_edges_sample", "declared_unused_sample")}, indent=1))
