#!/usr/bin/env python3
"""Sylius/Sylius — Study B graph extraction (Phase 3).

Repo: https://github.com/Sylius/Sylius.git
Pinned SHA: 9ab28ca4b5ad5797216fe14e72e4d6cfe29c3fdb (clone date 2026-07-17)
Run from the lab root: python3 scripts/sylius_graph.py

Method
- Module map: data/module-maps/sylius.json (41 composer packages, frozen at screening).
- Declared graph: per-package composer.json `require` entries pointing at another of
  the 41 in-monorepo packages (external sylius/* packages such as sylius/resource-bundle,
  sylius/grid-bundle, sylius/twig-hooks live in other repos and are vendor deps, not edges).
- Actual graph: use-statement + inline-FQCN scan over non-test PHP files, resolved to
  modules through each package's PSR-4 prefix (scan-verified precision tier).
  Non-test = excludes /Tests/, /tests/, /spec/, /test/ dirs inside module globs.
- newman_q: file-level reference graph (undirected, deduped file pairs, intra- and
  inter-module) under the module partition; targets resolved to files via PSR-4.
- Public surface convention (adapter delta, logged in the module-map addendum):
  interfaces (declared `interface X` in non-test module files). api_boundary_ratio =
  cross-module reference sites whose target is an interface / all cross-module sites.
- complexity_concentration proxy: declared top-level types (class|interface|trait|enum)
  per module (all public in PHP); largest / average.
- String channels counted, never merged into edges:
  di_config_class_refs: Sylius FQCNs in non-ORM .xml/.yaml/.yml under module dirs
  resolving to a different module; doctrine_mapping_refs: same but in *.orm.xml;
  twig_template_refs: @Sylius<Bundle> template-path strings resolving to a different
  bundle, in .twig/.php/.yaml/.xml under module dirs.
- ISI frame: every cross-module reference site (file, line, snippet) is emitted;
  sampling done by scripts/sylius_isi_sample.py with a fixed seed.

Outputs: data/raw/sylius/graph.json (summary + edges), data/raw/sylius/sites.json
(all cross-module sites, the ISI sampling frame).
"""
import json
import os
import re
import sys
from collections import defaultdict

REPO = "workdir/sylius"
MAP = "data/module-maps/sylius.json"
OUT_DIR = "data/raw/sylius"

TEST_DIR_RE = re.compile(r"/(Tests|tests|spec|test)/")

mm = json.load(open(MAP))
modules = mm["modules"]

# ---- package manifests: name, dir, psr4 prefix, declared requires ----
pkg_by_dir = {}      # module_name -> composer package name
mod_of_pkg = {}      # composer package name -> module_name
psr4 = {}            # namespace prefix -> (module, base_dir_for_files)
declared = defaultdict(set)  # module -> set(module)
declared_dev = defaultdict(set)

for mod, globs in modules.items():
    d = globs[0].replace("/**", "")
    cj = json.load(open(os.path.join(REPO, d, "composer.json")))
    pkg_by_dir[mod] = cj["name"]
    mod_of_pkg[cj["name"]] = mod
    for prefix, sub in cj.get("autoload", {}).get("psr-4", {}).items():
        psr4[prefix] = (mod, os.path.join(d, sub).rstrip("/"))

for mod, globs in modules.items():
    d = globs[0].replace("/**", "")
    cj = json.load(open(os.path.join(REPO, d, "composer.json")))
    for req in cj.get("require", {}):
        if req in mod_of_pkg and mod_of_pkg[req] != mod:
            declared[mod].add(mod_of_pkg[req])
    for req in cj.get("require-dev", {}):
        if req in mod_of_pkg and mod_of_pkg[req] != mod:
            declared_dev[mod].add(mod_of_pkg[req])

prefixes = sorted(psr4.items(), key=lambda kv: -len(kv[0]))  # longest match first

def resolve_module(fqcn):
    for prefix, (mod, base) in prefixes:
        if fqcn.startswith(prefix):
            return mod, base, fqcn[len(prefix):]
    return None, None, None

def fqcn_to_file(fqcn):
    mod, base, rest = resolve_module(fqcn)
    if mod is None:
        return None, None
    return mod, os.path.join(base, rest.replace("\\", "/") + ".php")

def module_of_path(rel):
    for mod, globs in modules.items():
        base = globs[0].replace("/**", "") + "/"
        if rel.startswith(base):
            return mod
    return None

# ---- collect non-test php files per module ----
files_of = defaultdict(list)
all_files = set()
for root, dirs, fnames in os.walk(os.path.join(REPO, "src/Sylius")):
    rel_root = os.path.relpath(root, REPO)
    for fn in fnames:
        if not fn.endswith(".php"):
            continue
        rel = os.path.join(rel_root, fn)
        if TEST_DIR_RE.search("/" + rel + "/"):
            continue
        mod = module_of_path(rel)
        if mod:
            files_of[mod].append(rel)
            all_files.add(rel)

USE_RE = re.compile(r"^use\s+(?:function\s+|const\s+)?([A-Za-z_][A-Za-z0-9_\\]*)(?:\s+as\s+\w+)?\s*(;|\{)", re.M)
GROUP_RE = re.compile(r"^use\s+([A-Za-z_][A-Za-z0-9_\\]*)\\\{([^}]+)\}", re.M)
FQCN_INLINE_RE = re.compile(r"[\(\s=,:\[!?>]\\?(Sylius\\(?:Component|Bundle|Abstraction)\\[A-Za-z0-9_\\]+)")

module_sites = defaultdict(int)          # (src_mod, dst_mod) -> site count
file_edges = set()                       # undirected file pairs (intra+inter)
sites = []                               # cross-module sites for ISI frame
iface_hits = defaultdict(int)            # (src,dst) -> sites targeting an interface

# public surface: declared types + interfaces per module
TYPE_RE = re.compile(r"^\s*(?:final\s+|abstract\s+|readonly\s+)*(class|interface|trait|enum)\s+([A-Za-z_][A-Za-z0-9_]*)", re.M)
types_of = defaultdict(int)
ifaces = set()                           # FQCN set of interfaces

for mod, flist in files_of.items():
    for rel in flist:
        text = open(os.path.join(REPO, rel), encoding="utf-8", errors="replace").read()
        # namespace of this file
        nsm = re.search(r"^namespace\s+([A-Za-z0-9_\\]+);", text, re.M)
        ns = nsm.group(1) if nsm else ""
        for m in TYPE_RE.finditer(text):
            types_of[mod] += 1
            if m.group(1) == "interface":
                ifaces.add(ns + "\\" + m.group(2))
        # collect referenced FQCNs with line numbers
        refs = []
        for m in USE_RE.finditer(text):
            if m.group(2) == "{":
                continue  # handled by GROUP_RE
            refs.append((m.group(1), text[:m.start()].count("\n") + 1))
        for m in GROUP_RE.finditer(text):
            base = m.group(1)
            line = text[:m.start()].count("\n") + 1
            for part in m.group(2).split(","):
                part = part.strip().split(" as ")[0].strip()
                if part:
                    refs.append((base + "\\" + part, line))
        for m in FQCN_INLINE_RE.finditer(text):
            ln = text[:m.start()].count("\n") + 1
            lstart = text.rfind("\n", 0, m.start()) + 1
            if text[lstart:lstart + 4] == "use ":
                continue  # already captured by USE_RE
            refs.append((m.group(1), ln))
        lines = text.split("\n")
        # dedupe (fqcn, line) and drop inline matches on use-statement or comment lines
        # (use lines are already captured by USE_RE; docblock @param refs are not code)
        clean = []
        seen = set()
        for fqcn, line in refs:
            lt = lines[line - 1].lstrip() if line - 1 < len(lines) else ""
            if (fqcn, line) in seen:
                continue
            seen.add((fqcn, line))
            if lt.startswith(("*", "//", "/*")):
                continue
            clean.append((fqcn, line))
        refs = clean
        for fqcn, line in refs:
            dst_mod, dst_file = fqcn_to_file(fqcn)
            if dst_mod is None:
                continue
            if dst_file in all_files and dst_file != rel:
                file_edges.add(tuple(sorted((rel, dst_file))))
            if dst_mod != mod:
                module_sites[(mod, dst_mod)] += 1
                if fqcn in ifaces or fqcn.endswith("Interface"):
                    iface_hits[(mod, dst_mod)] += 1
                snippet = lines[line - 1].strip() if line - 1 < len(lines) else ""
                sites.append({"src_module": mod, "dst_module": dst_mod,
                              "file": rel, "line": line, "fqcn": fqcn,
                              "snippet": snippet,
                              "is_interface": fqcn in ifaces or fqcn.endswith("Interface")})

# ---- module graph metrics ----
actual_edges = sorted(module_sites.keys())
edges_declared = sorted((a, sorted(bs)) for a, bs in declared.items())
n_declared = sum(len(b) for _, b in edges_declared)

violations = [e for e in actual_edges if e[1] not in declared[e[0]]]
declared_unused = [(a, b) for a, bs in declared.items() for b in bs
                   if (a, b) not in module_sites]

# transitive variant (caveat per playbook: DIRECT graph is canonical)
trans = {m: set(declared[m]) for m in modules}
changed = True
while changed:
    changed = False
    for m in modules:
        add = set()
        for d in trans[m]:
            add |= trans.get(d, set())
        if not add <= trans[m]:
            trans[m] |= add
            changed = True
violations_transitive = [e for e in actual_edges if e[1] not in trans[e[0]]]

# phparkitect-rule violations (the repo's own declared constraints)
STANDALONE_EXEMPT = {"Bundle/AdminBundle", "Bundle/ApiBundle", "Bundle/CoreBundle",
                     "Bundle/PayumBundle", "Bundle/ShopBundle"}
arki_viol = []
for a, b in actual_edges:
    if a.startswith("Component/") and b.startswith("Bundle/"):
        arki_viol.append((a, b, "component-depends-on-bundle"))
    if a.startswith("Component/") and a != "Component/Core" and b == "Component/Core":
        arki_viol.append((a, b, "standalone-component-depends-on-core"))
    if a.startswith("Bundle/") and a not in STANDALONE_EXEMPT and b in ("Component/Core", "Bundle/CoreBundle"):
        arki_viol.append((a, b, "standalone-bundle-depends-on-core"))
    if a in ("Bundle/ShopBundle", "Bundle/AdminBundle", "Bundle/ApiBundle") and \
       b in ("Bundle/ShopBundle", "Bundle/AdminBundle", "Bundle/ApiBundle") and a != b:
        arki_viol.append((a, b, "shop-admin-api-isolation"))

# guarded: violation edges permitted by phparkitect except() aggregation allowances
ARKI_EXEMPT = {"Bundle/AdminBundle", "Bundle/ApiBundle", "Bundle/CoreBundle",
               "Bundle/PayumBundle", "Bundle/ShopBundle", "Component/Core"}
guarded = [e for e in violations if e[0] in ARKI_EXEMPT]

# cycles: Tarjan SCC on module graph
adj = defaultdict(list)
for a, b in actual_edges:
    adj[a].append(b)
index_counter = [0]; stack = []; lowlink = {}; index = {}; on_stack = {}; sccs = []
sys.setrecursionlimit(10000)
def strongconnect(v):
    index[v] = lowlink[v] = index_counter[0]; index_counter[0] += 1
    stack.append(v); on_stack[v] = True
    for w in adj[v]:
        if w not in index:
            strongconnect(w); lowlink[v] = min(lowlink[v], lowlink[w])
        elif on_stack.get(w):
            lowlink[v] = min(lowlink[v], index[w])
    if lowlink[v] == index[v]:
        scc = []
        while True:
            w = stack.pop(); on_stack[w] = False; scc.append(w)
            if w == v: break
        sccs.append(scc)
for v in list(modules):
    if v not in index:
        strongconnect(v)
multi_sccs = [s for s in sccs if len(s) > 1]

fan_in = {m: 0 for m in modules}; fan_out = {m: 0 for m in modules}
for a, b in actual_edges:
    fan_out[a] += 1; fan_in[b] += 1
def median(xs):
    xs = sorted(xs); n = len(xs)
    return (xs[n//2] if n % 2 else (xs[n//2-1] + xs[n//2]) / 2)
med_in = median(fan_in.values()); med_out = median(fan_out.values())
inst = [fan_out[m] / (fan_in[m] + fan_out[m]) for m in modules if fan_in[m] + fan_out[m] > 0]
instability_mean = sum(inst) / len(inst)
dependency_attraction = max(fan_in.values()) / len(modules)
god = sorted([m for m in modules
              if (med_in and fan_in[m] > 3 * med_in) or (med_out and fan_out[m] > 3 * med_out)])

# newman_q on file-level graph
mfile = {}
for mod, fl in files_of.items():
    for f in fl:
        mfile[f] = mod
m_edges = len(file_edges)
deg = defaultdict(int); intra = defaultdict(int)
for u, v in file_edges:
    deg[u] += 1; deg[v] += 1
    if mfile[u] == mfile[v]:
        intra[mfile[u]] += 1
dsum = defaultdict(int)
for f, d in deg.items():
    dsum[mfile[f]] += d
newman_q = sum(intra[c] / m_edges - (dsum[c] / (2 * m_edges)) ** 2 for c in modules)

# complexity concentration + api boundary ratio
surface = types_of
cc = max(surface.values()) / (sum(surface.values()) / len(surface))
total_cross = sum(module_sites.values())
abr = sum(iface_hits.values()) / total_cross

# ---- string channels ----
CLASS_IN_CONFIG_RE = re.compile(r"(Sylius\\(?:Component|Bundle|Abstraction)\\[A-Za-z0-9_\\]+)")
TWIG_NS_RE = re.compile(r"@Sylius([A-Za-z]+)/")
bundle_ns = {}  # twig namespace -> module, e.g. Admin -> Bundle/AdminBundle
for mod in modules:
    if mod.startswith("Bundle/"):
        short = mod.split("/")[1].replace("Bundle", "")
        bundle_ns[short] = mod
channels = {"di_config_class_refs": 0, "doctrine_mapping_refs": 0, "twig_template_refs": 0}
for mod, globs in modules.items():
    d = globs[0].replace("/**", "")
    for root, dirs, fnames in os.walk(os.path.join(REPO, d)):
        rel_root = os.path.relpath(root, REPO)
        if TEST_DIR_RE.search("/" + rel_root + "/"):
            continue
        for fn in fnames:
            rel = os.path.join(rel_root, fn)
            low = fn.lower()
            is_cfg = low.endswith((".xml", ".yaml", ".yml"))
            is_twigish = low.endswith((".twig", ".php", ".yaml", ".yml", ".xml"))
            if not (is_cfg or is_twigish):
                continue
            try:
                text = open(os.path.join(REPO, rel), encoding="utf-8", errors="replace").read()
            except OSError:
                continue
            if is_cfg:
                key = "doctrine_mapping_refs" if low.endswith(".orm.xml") else "di_config_class_refs"
                for m in CLASS_IN_CONFIG_RE.finditer(text):
                    dst, _, _ = resolve_module(m.group(1) + "\\")
                    if dst is None:
                        dst, _, _ = resolve_module(m.group(1))
                    if dst and dst != mod:
                        channels[key] += 1
            if is_twigish:
                for m in TWIG_NS_RE.finditer(text):
                    dst = bundle_ns.get(m.group(1))
                    if dst and dst != mod:
                        channels["twig_template_refs"] += 1

out = {
    "repo": "Sylius/Sylius",
    "sha": "9ab28ca4b5ad5797216fe14e72e4d6cfe29c3fdb",
    "modules": len(modules),
    "files_scanned": sum(len(v) for v in files_of.values()),
    "edges_declared": n_declared,
    "declared_edges": {a: sorted(bs) for a, bs in sorted(declared.items())},
    "declared_dev_edges": {a: sorted(bs) for a, bs in sorted(declared_dev.items()) if bs},
    "edges_actual": len(actual_edges),
    "actual_edges_weighted": {f"{a} -> {b}": module_sites[(a, b)] for a, b in actual_edges},
    "violations": len(violations),
    "violation_edges": [f"{a} -> {b} ({module_sites[(a,b)]} sites)" for a, b in violations],
    "violation_rate": len(violations) / len(actual_edges),
    "guarded_violations": len(guarded),
    "guarded_violation_edges": [f"{a} -> {b}" for a, b in guarded],
    "declared_unused_edges": len(declared_unused),
    "declared_unused_list": [f"{a} -> {b}" for a, b in sorted(declared_unused)],
    "violations_transitive_variant": len(violations_transitive),
    "violation_edges_transitive": [f"{a} -> {b}" for a, b in violations_transitive],
    "phparkitect_rule_violations": [f"{a} -> {b} [{r}] ({module_sites[(a,b)]} sites)" for a, b, r in arki_viol],
    "cycles": len(multi_sccs),
    "largest_cycle_size": max([len(s) for s in multi_sccs], default=0),
    "cycle_members": [sorted(s) for s in multi_sccs],
    "fan_in_max": max(fan_in.values()), "fan_in_median": med_in,
    "fan_out_max": max(fan_out.values()), "fan_out_median": med_out,
    "instability_mean": round(instability_mean, 4),
    "dependency_attraction": round(dependency_attraction, 4),
    "newman_q": round(newman_q, 4),
    "newman_file_nodes": len(mfile), "newman_file_edges": m_edges,
    "complexity_concentration": round(cc, 4),
    "surface_by_module": dict(sorted(surface.items(), key=lambda kv: -kv[1])),
    "api_boundary_ratio": round(abr, 4),
    "cross_module_sites_total": total_cross,
    "cross_module_iface_sites": sum(iface_hits.values()),
    "god_modules": god,
    "string_reference_channels": channels,
}
os.makedirs(OUT_DIR, exist_ok=True)
json.dump(out, open(os.path.join(OUT_DIR, "graph.json"), "w"), indent=1)
json.dump(sites, open(os.path.join(OUT_DIR, "sites.json"), "w"))
print(json.dumps({k: v for k, v in out.items()
                  if k not in ("actual_edges_weighted", "declared_edges", "declared_dev_edges",
                               "surface_by_module", "violation_edges", "declared_unused_list",
                               "cycle_members", "guarded_violation_edges")}, indent=1))
