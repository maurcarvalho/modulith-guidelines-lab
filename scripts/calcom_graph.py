#!/usr/bin/env python3.13
"""calcom/cal.com: module graph, declared-vs-actual violations, graph health.

Repo: https://github.com/calcom/cal.com.git
Pinned SHA: f00434927386c9ecdcbd7e6c5f82d22044a245bc
Clone date: 2026-07-17

Discovery: tree-sitter syntax tree (import / export-from / require() /
import() with a literal specifier), reusing tree_specs from
scripts/ast_crosscheck_tsjs.py, so comments, strings, and template literals
cannot count as references. Computed dynamic specifiers are counted, not edged.

Resolution (no package install needed), in order:
  1. relative specifiers against the importing file
  2. tsconfig `paths` of every ancestor tsconfig.json, nearest first
  3. workspace package names (longest name prefix over ALL workspace manifests,
     including out-of-map ones), honoring `exports` / `main`
  4. anything else is an external npm specifier
A workspace specifier whose file is absent from git (Prisma codegen output,
dist-only entry points) keeps its package-directory path and is mapped to a
module by that path ("package-level" resolution, counted).

Scope and module assignment come from the frozen map JSON only: sources are
git-tracked JS/TS files not matching an exclude glob; a path belongs to the
module with the longest matching glob (the map's nested-glob precedence rule);
targets matching an exclude glob are dropped and counted.

Declared graph: workspace manifests (dependencies, devDependencies,
peerDependencies, optionalDependencies) restricted to mapped modules.

Usage (from the lab root):
  python3.13 scripts/calcom_graph.py
Writes data/raw/calcom/graph.json and data/raw/calcom/sites.jsonl.
"""
import fnmatch
import json
import os
import re
import statistics
import subprocess
import sys
from collections import Counter, defaultdict

import networkx as nx

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ast_crosscheck_tsjs import GRAMMAR, literal, tree_specs  # noqa: E402
from tree_sitter import Query, QueryCursor  # noqa: E402
from tree_sitter_language_pack import get_language, get_parser  # noqa: E402

DYN_Q = """
(call_expression function: (import) arguments: (arguments) @a)
(call_expression function: (identifier) @f arguments: (arguments) @a (#eq? @f "require"))
"""
_dyn = {}


def computed_calls(data, ext):
    """import()/require() calls whose first argument is not a plain literal."""
    name = GRAMMAR[ext]
    if name not in _dyn:
        _dyn[name] = (get_parser(name), Query(get_language(name), DYN_Q))
    parser, query = _dyn[name]
    n = 0
    for _pi, caps in QueryCursor(query).matches(parser.parse(data).root_node):
        args = [c for c in caps["a"][0].named_children if c.type != "comment"]
        n += bool(args) and literal(args[0]) is None
    return n

REPO = "workdir/calcom"
RAW = "data/raw/calcom"
MM = json.load(open("data/module-maps/calcom.json"))
MODULES, EXCLUDE = MM["modules"], MM["exclude"]
EXTS = [".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".cts", ".d.ts", ".json"]
GLOBS = sorted(((g, m) for m, gs in MODULES.items() for g in gs),
               key=lambda x: -len(x[0]))  # most specific first
TYPE_RE = re.compile(r"^\s*(import|export)\s+type\b")

tracked = set(subprocess.run(["git", "ls-files"], cwd=REPO, capture_output=True,
                             text=True, check=True).stdout.split("\n")) - {""}
_ex, _mod = {}, {}


def excluded(p):
    if p not in _ex:
        _ex[p] = any(fnmatch.fnmatch(p, g) for g in EXCLUDE)
    return _ex[p]


def module_of(p):
    if p not in _mod:
        _mod[p] = next((m for g, m in GLOBS if fnmatch.fnmatch(p, g)), None)
    return _mod[p]


def try_file(p):
    """Tracked file for an extensionless path, else None."""
    if p in tracked:
        return p
    base = re.sub(r"\.(js|mjs|cjs|jsx)$", "", p)  # ESM-style './x.js' -> x.ts
    for b in (p, base):
        for e in EXTS:
            if b + e in tracked:
                return b + e
        for e in EXTS:
            if b + "/index" + e in tracked:
                return b + "/index" + e
    return None


def strip_jsonc(t):
    """Drop // and /* */ comments and trailing commas, leaving strings intact."""
    t = re.sub(r'"(?:\\.|[^"\\])*"|//[^\n]*|/\*.*?\*/',
               lambda m: m.group(0) if m.group(0).startswith('"') else "", t, flags=re.S)
    return re.sub(r",(\s*[}\]])", r"\1", t)


# ---- tsconfig aliases: dir -> [(pattern, [targets relative to repo root])]
ALIASES = {}
for f in tracked:
    if os.path.basename(f) != "tsconfig.json":
        continue
    try:
        co = json.loads(strip_jsonc(open(os.path.join(REPO, f)).read())).get("compilerOptions", {})
    except ValueError:
        print("tsconfig parse failed:", f, file=sys.stderr)
        continue
    if not co.get("paths"):
        continue
    d = os.path.dirname(f)
    base = os.path.normpath(os.path.join(d, co.get("baseUrl", ".")))
    ALIASES[d] = sorted(
        ((k, [t if t.startswith("@") else os.path.normpath(os.path.join(base, t)) for t in v])
         for k, v in co["paths"].items()), key=lambda x: -len(x[0]))

# ---- workspace packages: name -> (dir, manifest)
PKGS = {}
for f in tracked:
    if os.path.basename(f) == "package.json" and f != "package.json":
        man = json.load(open(os.path.join(REPO, f)))
        if man.get("name"):
            PKGS[man["name"]] = (os.path.dirname(f), man)
PKG_NAMES = sorted(PKGS, key=len, reverse=True)
MOD_DIR = {m: gs[0][:-3] for m, gs in MODULES.items()}
assert all(PKGS[m][0] == MOD_DIR[m] for m in MODULES), "map keys must be manifest names"


def split_pkg(spec):
    for n in PKG_NAMES:
        if spec == n or spec.startswith(n + "/"):
            return n, spec[len(n) + 1:]
    return None, None


def export_target(man, sub):
    """(declared-entry?, target path relative to the package dir or None)."""
    exp = man.get("exports")
    key = "./" + sub if sub else "."
    if isinstance(exp, str):
        exp = {".": exp}
    if isinstance(exp, dict):
        for k, v in exp.items():
            if "*" in k:
                pre, post = k.split("*", 1)
                if key.startswith(pre) and key.endswith(post) and len(key) >= len(k) - 1:
                    star = key[len(pre):len(key) - len(post)]
                    return True, [x.replace("*", star) for x in _leaves(v)]
            elif k == key:
                return True, _leaves(v)
    if not sub and man.get("main"):
        return True, [man["main"]]
    return False, []


def _leaves(v):
    if isinstance(v, str):
        return [v]
    if isinstance(v, dict):
        return [x for vv in v.values() for x in _leaves(vv)]
    return []


def resolve_pkg(spec):
    """-> (path, file_resolved, pkg name, hits declared entry point)."""
    name, sub = split_pkg(spec)
    if name is None:
        return None
    d, man = PKGS[name]
    entry, targets = export_target(man, sub)
    cands = [os.path.normpath(os.path.join(d, t)) for t in targets]
    cands.append(os.path.join(d, sub) if sub else d)
    if sub:
        cands.append(os.path.join(d, "src", sub))
    else:
        cands.append(os.path.join(d, "src"))
    for c in cands:
        hit = try_file(c)
        if hit:
            return hit, True, name, entry
    return (os.path.join(d, sub) if sub else d), False, name, entry


def resolve(src, spec):
    """-> (path, route, file_resolved, spec_pkg, entry) or None for external."""
    pk = split_pkg(spec)[0]
    entry = False
    if pk:
        entry = export_target(PKGS[pk][1], split_pkg(spec)[1])[0]
    if spec.startswith("."):
        p = os.path.normpath(os.path.join(os.path.dirname(src), spec))
        hit = try_file(p)
        return (hit or p, "relative", bool(hit), None, False)
    d = os.path.dirname(src)
    while True:
        for pat, targets in ALIASES.get(d, ()):
            if "*" in pat:
                pre = pat[:-1]
                if not spec.startswith(pre):
                    continue
                star = spec[len(pre):]
            elif spec == pat:
                star = ""
            else:
                continue
            for t in targets:
                t = t.replace("*", star)
                if t.startswith("@"):
                    r = resolve_pkg(t)
                    if r and r[1]:
                        return (r[0], "alias", True, pk or r[2], entry)
                else:
                    hit = try_file(t)
                    if hit:
                        return (hit, "alias", True, pk, entry)
        if not d:
            break
        d = os.path.dirname(d)
    r = resolve_pkg(spec)
    if r:
        return (r[0], "package" if r[1] else "package-level", r[1], r[2], r[3])
    return None


# ---- discovery + resolution -------------------------------------------------
sources = sorted(f for f in tracked
                 if os.path.splitext(f)[1] in GRAMMAR and not excluded(f) and module_of(f))
stats = Counter()
sites = []                      # cross-module sites
file_edges = set()              # undirected file pairs, all in-scope (intra + cross)
unresolved_rel, unresolved_internal, excl_targets = [], Counter(), Counter()
parse_errors = 0
computed = Counter()
xedges = Counter()              # cross-module references whose target file is excluded
sm_of = module_of
for src in sources:
    data = open(os.path.join(REPO, src), "rb").read()
    specs, err = tree_specs(data, os.path.splitext(src)[1])
    parse_errors += bool(err)
    c = computed_calls(data, os.path.splitext(src)[1])
    if c:
        computed[sm_of(src)] += c
    lines = data.decode("utf-8", "replace").split("\n")
    sm = module_of(src)
    for spec, line, kind in specs:
        if kind == "require_resolve":
            continue
        stats["specifiers"] += 1
        r = resolve(src, spec)
        if r is None:
            if spec.startswith(("@calcom/", "@coss/", "~/", "@/", "@lib/", "@components/",
                                "@server/", "@pages/")):
                stats["unresolved_internal"] += 1
                unresolved_internal[spec.split("/")[0] + "/" + spec.split("/")[1]
                                    if "/" in spec else spec] += 1
            else:
                stats["external"] += 1
            continue
        path, route, file_ok, spec_pkg, entry = r
        if not file_ok and route == "relative":
            stats["unresolved_relative"] += 1
            unresolved_rel.append([src, spec])
            continue
        stats["resolved_" + route] += 1
        if excluded(path) or (not file_ok and excluded(path + "/x")):
            stats["target_excluded"] += 1
            excl_targets["/".join(path.split("/")[:3])] += 1
            xm = module_of(path if file_ok else path + "/x")
            if xm and xm != sm:
                xedges[(sm, xm)] += 1
            continue
        tm = module_of(path if file_ok else path + "/x")
        if tm is None:
            stats["target_unmapped"] += 1
            continue
        if file_ok and path != src:
            file_edges.add((min(src, path), max(src, path)))
        if tm == sm:
            stats["intra_module"] += 1
            continue
        stats["cross_module"] += 1
        tpkg = tm
        sites.append({
            "src": src, "line": line, "spec": spec, "kind": kind,
            "type_only": bool(TYPE_RE.match(lines[line - 1])) if line <= len(lines) else False,
            "from": sm, "to": tm, "target": path, "route": route,
            "spec_pkg": spec_pkg, "entry": bool(entry and spec_pkg == tpkg)})

# computed dynamic specifiers (invisible to the graph): import()/require() calls
# whose first argument is not a plain literal, counted on the syntax tree
computed_dynamic = sum(computed.values())

# ---- declared graph ---------------------------------------------------------
FIELDS = ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies")
declared, declared_by_field = set(), Counter()
decl_pkgs = defaultdict(set)    # module -> every workspace package it declares
for m in MODULES:
    man = PKGS[m][1]
    for fld in FIELDS:
        for dep in man.get(fld, {}):
            if dep in PKGS:
                decl_pkgs[m].add(dep)
            if dep in MODULES and dep != m:
                if (m, dep) not in declared:
                    declared_by_field[fld] += 1
                declared.add((m, dep))

# ---- module graph + metrics -------------------------------------------------
edge_sites = Counter((s["from"], s["to"]) for s in sites)
actual = set(edge_sites)
violations = sorted(actual - declared)
unused = sorted(declared - actual)
mods = sorted(MODULES)
G = nx.DiGraph()
G.add_nodes_from(mods)
G.add_edges_from(actual)
D = nx.DiGraph()
D.add_nodes_from(mods)
D.add_edges_from(declared)
closure = set(nx.transitive_closure(D).edges())
fan_in = {m: G.in_degree(m) for m in mods}
fan_out = {m: G.out_degree(m) for m in mods}
instab = [fan_out[m] / (fan_in[m] + fan_out[m]) for m in mods if fan_in[m] + fan_out[m]]
sccs = sorted((sorted(c) for c in nx.strongly_connected_components(G) if len(c) > 1),
              key=len, reverse=True)
decl_sccs = [c for c in nx.strongly_connected_components(D) if len(c) > 1]

FG = nx.Graph()
FG.add_edges_from(file_edges)
parts = defaultdict(set)
for f in FG.nodes:
    parts[module_of(f)].add(f)
newman_q = nx.community.modularity(FG, list(parts.values()))

inbound_files = defaultdict(set)
for s in sites:
    inbound_files[s["to"]].add(s["target"])
surface = {m: len(inbound_files[m]) for m in mods}
concentration = max(surface.values()) / (sum(surface.values()) / len(surface))

med_in, med_out = statistics.median(fan_in.values()), statistics.median(fan_out.values())
if len(mods) >= 8 and min(med_in, med_out) >= 1:
    god = sorted(m for m in mods if fan_in[m] > 3 * med_in or fan_out[m] > 3 * med_out)
else:
    god = {"nc": "metric-degenerate"}
# reported for transparency whichever median is >= 1
god_by_side = {
    "fan_in": sorted(m for m in mods if fan_in[m] > 3 * med_in) if med_in >= 1 else None,
    "fan_out": sorted(m for m in mods if fan_out[m] > 3 * med_out) if med_out >= 1 else None}

n_sites = len(sites)
entry_sites = sum(s["entry"] for s in sites)
has_entry = {m for m in MODULES if PKGS[m][1].get("main") or PKGS[m][1].get("exports")}
sites_to_entry_mods = [s for s in sites if s["to"] in has_entry]
# specifier-package variant: the importer's manifest does not declare the package
# NAMED in the specifier (aliases and relative paths have no named package)
named = [s for s in sites if s["spec_pkg"]]
undeclared_named = [s for s in named if s["spec_pkg"] not in decl_pkgs[s["from"]]
                    and s["spec_pkg"] != s["from"]]
viol_set = set(violations)
viol_sites = [s for s in sites if (s["from"], s["to"]) in viol_set]
by_edge_kinds = defaultdict(set)
for s in viol_sites:
    by_edge_kinds[(s["from"], s["to"])].add(s["kind"])
guarded = sorted(e for e, k in by_edge_kinds.items() if k == {"dynamic"})

# screening-recorded biome directional rules, evaluated at module-edge level
APPS = {m for m in mods if MOD_DIR[m].startswith("packages/app-store/")} | {"@calcom/app-store"}
FEAT = {"@calcom/features", "@calcom/feature-auth"}
PLATFORM_OK = {"@calcom/platform-constants", "@calcom/platform-enums", "@calcom/platform-libraries",
               "@calcom/platform-types", "@calcom/platform-utils", "@calcom/prisma"}
RULES = {
    "lib!->app-store|features|trpc": lambda a, b: a == "@calcom/lib" and b in APPS | FEAT | {"@calcom/trpc"},
    "app-store!->features|trpc": lambda a, b: a in APPS and b in FEAT | {"@calcom/trpc"},
    "features!->trpc|web": lambda a, b: a in FEAT and b in {"@calcom/trpc", "@calcom/web"},
    "trpc!->web": lambda a, b: a == "@calcom/trpc" and b == "@calcom/web",
    "atoms!->trpc": lambda a, b: a == "@calcom/atoms" and b == "@calcom/trpc",
    "api-v2 allowlist": lambda a, b: a == "@calcom/api-v2" and b not in PLATFORM_OK,
}
biome = {}
for name, pred in RULES.items():
    hit = [s for s in sites if pred(s["from"], s["to"])]
    biome[name] = {"module_edges": len({(s["from"], s["to"]) for s in hit}), "sites": len(hit),
                   "type_only_sites": sum(s["type_only"] for s in hit)}

out = {
    "repo": "calcom/cal.com", "url": "https://github.com/calcom/cal.com.git",
    "sha": "f00434927386c9ecdcbd7e6c5f82d22044a245bc", "clone_date": "2026-07-17",
    "extractor": "tree-sitter 0.26.1 + tree-sitter-language-pack 1.25.2 discovery; "
                 "relative / tsconfig-paths / workspace-manifest resolution (scripts/calcom_graph.py)",
    "source_files": len(sources), "files_with_parse_errors": parse_errors,
    "resolution": dict(stats),
    "unresolved_relative_examples": unresolved_rel[:15],
    "unresolved_internal_by_prefix": dict(unresolved_internal.most_common(15)),
    "target_excluded_top": dict(excl_targets.most_common(12)),
    "computed_dynamic_specifier_sites": computed_dynamic,
    "computed_dynamic_by_module": dict(computed.most_common(10)),
    "modules_detected": len(mods),
    "modules_with_declared_entrypoint": len(has_entry),
    "edges_declared": len(declared), "declared_first_seen_by_field": dict(declared_by_field),
    "declared_cycles": len(decl_sccs),
    "edges_actual": len(actual), "cross_module_sites": n_sites,
    "violations": len(violations),
    "violation_rate": round(len(violations) / len(actual), 4),
    "violations_transitive_variant": len(actual - closure),
    "violation_sites": len(viol_sites),
    "violation_site_share": round(len(viol_sites) / n_sites, 4),
    "violations_specifier_package_variant": {
        "sites_with_named_package": len(named),
        "undeclared_sites": len(undeclared_named),
        "undeclared_site_share": round(len(undeclared_named) / len(named), 4),
        "undeclared_package_edges": len({(s["from"], s["spec_pkg"]) for s in undeclared_named}),
        "named_package_edges": len({(s["from"], s["spec_pkg"]) for s in named})},
    "violations_whose_target_is_nested_in_a_declared_parent": sum(
        1 for a, b in violations
        if any(p in decl_pkgs[a] and MOD_DIR[b].startswith(PKGS[p][0] + "/") for p in PKGS)),
    "variant_excluded_targets_kept": (lambda act: {
        "note": "module edges when references to excluded target files (mostly the "
                "hand-written packages/types/*.d.ts) are kept; canonical values drop them",
        "extra_sites": sum(xedges.values()),
        "edges_actual": len(act), "violations": len(act - declared),
        "violation_rate": round(len(act - declared) / len(act), 4),
        "declared_unused_edges": len(declared - act),
        "dependency_attraction": round(max(Counter(b for _a, b in act).values()) / len(mods), 4),
        "median_fan_in": statistics.median(
            [sum(1 for _a, b in act if b == m) for m in mods]),
        "types_fan_in": sum(1 for _a, b in act if b == "@calcom/types")})(actual | set(xedges)),
    "guarded_violations": len(guarded),
    "guarded_violation_edges": ["%s->%s" % e for e in guarded],
    "declared_unused_edges": len(unused),
    "biome_rule_hits": biome,
    "cycles": len(sccs), "largest_cycle_size": len(sccs[0]) if sccs else 0,
    "cycle_members": sccs,
    "median_fan_in": med_in, "median_fan_out": med_out,
    "fan_in_max": max(fan_in.values()), "fan_out_max": max(fan_out.values()),
    "instability_mean": round(sum(instab) / len(instab), 4),
    "isolated_modules": sorted(m for m in mods if fan_in[m] + fan_out[m] == 0),
    "newman_q": round(newman_q, 4),
    "file_nodes": FG.number_of_nodes(), "file_edges": FG.number_of_edges(),
    "dependency_attraction": round(max(fan_in.values()) / len(mods), 4),
    "attractor": max(fan_in, key=fan_in.get),
    "complexity_concentration": round(concentration, 4),
    "surface_proxy": "distinct files of a module referenced from other modules",
    "largest_surface": max(surface, key=surface.get),
    "api_boundary_ratio": round(entry_sites / n_sites, 4),
    "api_boundary_ratio_targets_with_entrypoint_only": round(
        sum(s["entry"] for s in sites_to_entry_mods) / len(sites_to_entry_mods), 4),
    "entry_sites": entry_sites,
    "type_only_share_cross_module": round(sum(s["type_only"] for s in sites) / n_sites, 4),
    "sites_by_kind": dict(Counter(s["kind"] for s in sites)),
    "sites_by_route": dict(Counter(s["route"] for s in sites)),
    "god_modules": god, "god_modules_by_side": god_by_side,
    "fan_in": fan_in, "fan_out": fan_out, "surface_files": surface,
    "declared_edges": sorted("%s->%s" % e for e in declared),
    "actual_edges": {"%s->%s" % k: v for k, v in sorted(edge_sites.items())},
    "violation_edges": {"%s->%s" % v: edge_sites[v] for v in violations},
    "declared_unused": ["%s->%s" % u for u in unused],
}
json.dump(out, open(RAW + "/graph.json", "w"), indent=1)
with open(RAW + "/sites.jsonl", "w") as fh:
    for s in sites:
        fh.write(json.dumps(s) + "\n")
print(json.dumps({k: v for k, v in out.items() if k not in (
    "fan_in", "fan_out", "surface_files", "declared_edges", "actual_edges",
    "violation_edges", "declared_unused", "cycle_members", "guarded_violation_edges")}, indent=1))
