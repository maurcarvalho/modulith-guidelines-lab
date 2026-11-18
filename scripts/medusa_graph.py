#!/usr/bin/env python3.13
"""medusajs/medusa: module graph, declared graph, violations, graph metrics.

Repo: https://github.com/medusajs/medusa.git
Pinned SHA: b15b8522126f094eeb435a0c479d25837a63c260
Clone date: 2026-07-17

Held-out replication (analysis/EXTENSION-PLAN.md E1). Consumes the frozen map
data/module-maps/medusa.json exactly: 48 named modules (packages/modules/* and
packages/modules/providers/*) plus the residual framework-core (packages/**).

Reference discovery: tree-sitter syntax tree (import, export-from, import(),
require(), import = require()), so text in comments, strings, and template
literals cannot count as a reference. Computed specifiers are invisible.

Resolution (in order):
  1. relative specifier: lexical, against the in-scope file set
     (.ts/.tsx/.js/.jsx/.mjs/.cjs and /index.*);
  2. tsconfig `paths` alias of the importing package (exact and `/*` wildcard);
  3. workspace package name (exact, or name + '/subpath'), longest name first;
  4. anything else is an external npm/builtin specifier and is ignored.
Unresolved = relative or alias specifiers with no target on disk, plus
@medusajs/* specifiers that match no workspace package.

Declared graph: workspace package names in each package.json
(dependencies + devDependencies + peerDependencies + optionalDependencies),
collapsed to modules through the frozen map. Violation = actual module edge
absent from the DIRECT declared module graph. The stricter package-level count
(importing package does not declare the imported package) is reported next to it.

Public surface: package.json `exports` when present, else the bare package name
(`main`). A cross-module site respects the boundary when its specifier is the
bare name or an exports-declared subpath; other subpaths and relative reach-ins
bypass it.

File graph for newman_q: relative and alias edges go to the resolved file;
package-name edges go to the target package's source entry (the exports target
mapped dist -> src when that file exists, else src/index.*). Adapter delta, same
as the other workspace-monorepo subjects.

Usage (from the lab root):
  python3.13 scripts/medusa_graph.py --repo workdir/medusa \
      --map data/module-maps/medusa.json --out-dir data/raw/medusa
Writes graph.json, graph_sites.json, graph_metrics.json into --out-dir.
"""
import argparse
import fnmatch
import json
import os
import re
import statistics
from collections import Counter, defaultdict

import networkx as nx
from tree_sitter import Query, QueryCursor
from tree_sitter_language_pack import get_language, get_parser

HEADER = {"repo": "medusajs/medusa",
          "url": "https://github.com/medusajs/medusa.git",
          "sha": "b15b8522126f094eeb435a0c479d25837a63c260",
          "clone_date": "2026-07-17"}
GRAMMAR = {".ts": "typescript", ".mts": "typescript", ".cts": "typescript",
           ".tsx": "tsx", ".js": "javascript", ".jsx": "javascript",
           ".mjs": "javascript", ".cjs": "javascript"}
EXTS = [".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".cts"]
QUERY = """
(import_statement source: (string) @s)
(export_statement source: (string) @s)
(call_expression function: (import) arguments: (arguments) @a)
(call_expression function: (identifier) @f arguments: (arguments) @a
  (#eq? @f "require"))
"""
QUERY_TS = "(import_statement (import_require_clause source: (string) @s))"
KINDS = ["import", "export", "dynamic", "require", "import"]
DEP_FIELDS = ["dependencies", "devDependencies", "peerDependencies",
              "optionalDependencies"]
EXPORT_RE = re.compile(
    r"^export\s+(?:abstract\s+|declare\s+|default\s+|async\s+)?"
    r"(?:const|let|var|function|class|interface|type|enum)\b"
    r"|^export\s+default\b|^export\s*\{|^export\s*\*", re.M)
_ts = {}


def specs_of(data, ext):
    """[(specifier, line, kind, type_only)] from the syntax tree."""
    name = GRAMMAR[ext]
    if name not in _ts:
        q = QUERY + (QUERY_TS if name != "javascript" else "")
        _ts[name] = (get_parser(name), Query(get_language(name), q))
    parser, query = _ts[name]
    root = parser.parse(data).root_node
    out = []
    for pi, caps in QueryCursor(query).matches(root):
        if "s" in caps:
            node = caps["s"][0]
        else:  # first argument, comments skipped
            args = [c for c in caps["a"][0].named_children if c.type != "comment"]
            node = args[0] if args else None
        if node is None or node.type not in ("string", "template_string"):
            continue
        if any(c.type == "template_substitution" for c in node.children):
            continue
        stmt = node.parent
        while stmt is not None and stmt.type not in ("import_statement",
                                                     "export_statement"):
            stmt = stmt.parent
        head = stmt.text[:14].decode("utf-8", "replace") if stmt is not None else ""
        type_only = bool(re.match(r"(import|export)\s+type\b", head))
        out.append((node.text[1:-1].decode("utf-8", "replace"),
                    node.start_point[0] + 1, KINDS[pi], type_only))
    return out, root.has_error


def load_json_loose(path):
    text = open(path, encoding="utf-8").read()
    try:
        return json.loads(text)
    except ValueError:
        # JSONC: drop comments outside strings, then trailing commas
        text = re.sub(r'("(?:\\.|[^"\\])*")|//[^\n]*|/\*.*?\*/',
                      lambda m: m.group(1) or "", text, flags=re.S)
        return json.loads(re.sub(r",(\s*[}\]])", r"\1", text))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--map", required=True)
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args()
    repo = args.repo
    mm = json.load(open(args.map))
    modules, excludes, residual = mm["modules"], mm["exclude"], mm["residual"]
    nodes = list(modules)

    def module_of(rel):
        for name, globs in modules.items():  # first match wins; residual is last
            if any(fnmatch.fnmatch(rel, g) for g in globs):
                return name
        return None

    def excluded(rel):
        return any(fnmatch.fnmatch(rel, g) for g in excludes)

    # ---- file set and workspace packages -------------------------------
    files, pkgs = {}, {}  # rel -> module ; package dir -> manifest
    for root, dirs, fns in os.walk(os.path.join(repo, "packages")):
        dirs[:] = sorted(d for d in dirs if d not in ("node_modules", "dist", ".turbo"))
        rroot = os.path.relpath(root, repo)
        if "package.json" in fns:
            man = json.load(open(os.path.join(root, "package.json")))
            if man.get("name"):
                pkgs[rroot] = man
        for fn in sorted(fns):
            rel = rroot + "/" + fn
            if os.path.splitext(fn)[1] in GRAMMAR and not excluded(rel):
                mod = module_of(rel)
                if mod:
                    files[rel] = mod
    name_dir = {m["name"]: d for d, m in pkgs.items()}
    names_longest = sorted(name_dir, key=len, reverse=True)
    pkg_excluded = {d: excluded(d + "/x") for d in pkgs}
    pkg_module = {d: (None if pkg_excluded[d] else module_of(d + "/x")) for d in pkgs}
    pkg_dirs_longest = sorted(pkgs, key=len, reverse=True)

    def pkg_of(rel):
        return next((d for d in pkg_dirs_longest if rel.startswith(d + "/")), None)

    aliases = {}  # package dir -> [(pattern, target)]
    for d in pkgs:
        tp = os.path.join(repo, d, "tsconfig.json")
        if os.path.exists(tp):
            co = load_json_loose(tp).get("compilerOptions", {})
            base = os.path.normpath(os.path.join(d, co.get("baseUrl", ".")))
            aliases[d] = [(k, os.path.normpath(os.path.join(base, v[0])))
                          for k, v in (co.get("paths") or {}).items()]

    def to_file(path):
        """Lexical file resolution against the in-scope file set."""
        path = os.path.normpath(path)
        if path in files:
            return path
        stem = re.sub(r"\.(js|jsx|mjs|cjs)$", "", path)
        for cand in [path, stem]:
            for e in EXTS:
                if cand + e in files:
                    return cand + e
            for e in EXTS:
                if cand + "/index" + e in files:
                    return cand + "/index" + e
        return None

    def on_disk(path):
        full = os.path.join(repo, os.path.normpath(path))
        return (os.path.exists(full) or os.path.isdir(os.path.dirname(full)) and any(
            f.startswith(os.path.basename(full) + ".")
            for f in os.listdir(os.path.dirname(full))))

    def entry_of(pdir, sub):
        """Source file standing for a package-name import (file graph only)."""
        exp = pkgs[pdir].get("exports")
        target = None
        if isinstance(exp, dict):
            t = exp.get("./" + sub if sub else ".")
            while isinstance(t, dict):
                t = t.get("import") or t.get("default") or t.get("require") or t.get("types")
            target = t if isinstance(t, str) else None
        elif isinstance(exp, str) and not sub:
            target = exp
        if target is None and not sub:
            target = pkgs[pdir].get("main")
        cands = []
        if target:
            t = re.sub(r"\.d\.ts$|\.(js|mjs|cjs)$", "", target.lstrip("./"))
            cands.append(re.sub(r"^dist/(esm/|cjs/)?", "src/", t))
        if sub:
            cands.append("src/" + sub)
        cands.append("src/index")
        for c in cands:
            f = to_file(pdir + "/" + c)
            if f:
                return f
        return None

    def surface_ok(pdir, sub):
        if not sub:
            return True
        exp = pkgs[pdir].get("exports")
        if not isinstance(exp, dict):
            return False
        return any(fnmatch.fnmatchcase("./" + sub, k) for k in exp)

    # ---- discovery + resolution ----------------------------------------
    sites, file_edges = [], set()
    stats = Counter()
    unresolved, parse_errors = [], []
    for rel, mod in files.items():
        data = open(os.path.join(repo, rel), "rb").read()
        specs, err = specs_of(data, os.path.splitext(rel)[1])
        if err:
            parse_errors.append(rel)
        pdir = pkg_of(rel)
        for spec, line, kind, type_only in specs:
            stats["specifiers"] += 1
            target = tpkg = sub = None
            via = None
            if spec.startswith("."):
                via = "relative"
                target = to_file(os.path.join(os.path.dirname(rel), spec))
                if target is None:
                    if on_disk(os.path.join(os.path.dirname(rel), spec)):
                        stats["relative_out_of_scope"] += 1  # json, .d.ts, excluded
                    else:
                        stats["unresolved"] += 1
                        unresolved.append([rel, line, spec])
                    continue
            else:
                for pat, tgt in aliases.get(pdir, ()):
                    if pat == spec:
                        via, target = "alias", to_file(tgt)
                    elif pat.endswith("/*") and spec.startswith(pat[:-1]):
                        via, target = "alias", to_file(tgt[:-1] + spec[len(pat) - 1:])
                    if via:
                        break
                if via and target is None:
                    stats["unresolved"] += 1
                    unresolved.append([rel, line, spec])
                    continue
                if not via:
                    name = next((n for n in names_longest
                                 if spec == n or spec.startswith(n + "/")), None)
                    if name is None:
                        if spec.startswith("@medusajs/"):
                            stats["unresolved"] += 1
                            unresolved.append([rel, line, spec])
                        else:
                            stats["external"] += 1
                        continue
                    via, tpkg, sub = "package", name_dir[name], spec[len(name) + 1:]
                    if pkg_excluded[tpkg]:
                        stats["target_excluded_package"] += 1
                        continue
                    target = entry_of(tpkg, sub)
            stats["resolved_" + via] += 1
            dst = files[target] if target else pkg_module[tpkg]
            if target and target != rel:
                file_edges.add((min(rel, target), max(rel, target)))
            elif not target:
                stats["package_no_source_entry"] += 1
            if dst == mod:
                continue
            dpkg = tpkg or pkg_of(target)
            man = pkgs[pdir]
            dname = pkgs[dpkg]["name"]
            sites.append({
                "src": mod, "dst": dst, "src_file": rel, "line": line,
                "specifier": spec, "kind": kind, "type_only": type_only,
                "via": via, "src_package": man["name"], "dst_package": dname,
                "public": via == "package" and surface_ok(tpkg, sub),
                "declared_by_package": any(dname in man.get(f, {}) for f in DEP_FIELDS),
            })

    # ---- declared module graph -----------------------------------------
    def declared_edges(fields):
        out = set()
        for d, man in pkgs.items():
            a = pkg_module[d]
            if a is None:
                continue
            for f in fields:
                for dep in man.get(f, {}):
                    b = pkg_module.get(name_dir.get(dep))
                    if b and b != a:
                        out.add((a, b))
        return out

    declared = declared_edges(DEP_FIELDS)
    declared_runtime = declared_edges(["dependencies", "peerDependencies",
                                       "optionalDependencies"])
    edge_sites = Counter((s["src"], s["dst"]) for s in sites)
    actual = set(edge_sites)
    violations = sorted(actual - declared)
    closure = nx.transitive_closure(nx.DiGraph(sorted(declared)))
    viol_transitive = [e for e in violations if not closure.has_edge(*e)]

    # ---- graph metrics --------------------------------------------------
    def metrics(node_list, edges):
        g = nx.DiGraph()
        g.add_nodes_from(node_list)
        g.add_edges_from(sorted(edges))
        sccs = [sorted(c) for c in nx.strongly_connected_components(g) if len(c) > 1]
        fi, fo = dict(g.in_degree()), dict(g.out_degree())
        med_in, med_out = statistics.median(fi.values()), statistics.median(fo.values())
        inst = [fo[m] / (fi[m] + fo[m]) for m in node_list if fi[m] + fo[m]]
        if len(node_list) >= 8 and (med_in >= 1 or med_out >= 1):
            god = sorted(m for m in node_list
                         if (med_in > 0 and fi[m] > 3 * med_in)
                         or (med_out > 0 and fo[m] > 3 * med_out))
        else:
            god = {"nc": "metric-degenerate"}
        return {
            "nodes": len(node_list), "edges_actual": len(edges),
            "cycles": len(sccs),
            "largest_cycle_size": max(map(len, sccs), default=0),
            "cycle_members": sorted(sccs, key=len, reverse=True)[:5],
            "fan_in_max": max(fi.values()), "fan_in_median": med_in,
            "fan_out_max": max(fo.values()), "fan_out_median": med_out,
            "instability_mean": round(statistics.mean(inst), 4) if inst else None,
            "instability_n_connected": len(inst),
            "dependency_attraction": round(max(fi.values()) / len(node_list), 4),
            "top_fan_in": sorted(fi.items(), key=lambda x: (-x[1], x[0]))[:6],
            "top_fan_out": sorted(fo.items(), key=lambda x: (-x[1], x[0]))[:6],
            "god_modules": god,
        }

    def newman_q(fedges):
        g = nx.Graph()
        g.add_edges_from(sorted(fedges))
        part = defaultdict(set)
        for f in g.nodes:
            part[files[f]].add(f)
        return (round(nx.community.modularity(g, part.values()), 4),
                g.number_of_nodes(), g.number_of_edges())

    surface = Counter()
    for rel, mod in files.items():
        surface[mod] += len(EXPORT_RE.findall(
            open(os.path.join(repo, rel), encoding="utf-8", errors="replace").read()))
    named = [n for n in nodes if n != residual]
    q, qn, qe = newman_q(file_edges)
    named_fedges = {(a, b) for a, b in file_edges
                    if files[a] != residual and files[b] != residual}
    qnamed, qnn, qne = newman_q(named_fedges)
    cross = len(sites)
    public = sum(s["public"] for s in sites)
    named_sites = [s for s in sites if residual not in (s["src"], s["dst"])]
    file_count = Counter(files.values())

    gm = dict(HEADER)
    gm.update(metrics(nodes, actual))
    gm.update({
        "node_basis": "48 named modules + residual framework-core (frozen map)",
        "edges_declared": len(declared),
        "edges_declared_runtime_only": len(declared_runtime),
        "violations": len(violations),
        "violation_rate": round(len(violations) / len(actual), 4),
        "violation_edges": [{"edge": f"{a} -> {b}", "sites": edge_sites[(a, b)]}
                            for a, b in violations],
        "violations_transitive_variant": len(viol_transitive),
        "violations_vs_runtime_declared": len(actual - declared_runtime),
        "undeclared_package_sites": sum(not s["declared_by_package"] for s in sites),
        "undeclared_package_pairs": len({(s["src_package"], s["dst_package"])
                                         for s in sites if not s["declared_by_package"]}),
        "declared_unused_edges": len(declared - actual),
        "declared_unused_list": [f"{a}->{b}" for a, b in sorted(declared - actual)],
        "newman_q": q, "file_graph_nodes": qn, "file_graph_edges": qe,
        "cross_module_sites": cross,
        "type_only_sites": sum(s["type_only"] for s in sites),
        "type_only_share": round(sum(s["type_only"] for s in sites) / cross, 4),
        "api_boundary_ratio": round(public / cross, 4),
        "api_boundary_public_sites": public,
        "api_boundary_bypass_by_via": dict(Counter(
            s["via"] for s in sites if not s["public"])),
        "surface_proxy": dict(surface.most_common()),
        "complexity_concentration": round(
            max(surface.values()) / (sum(surface.values()) / len(nodes)), 4),
        "module_files": dict(file_count.most_common()),
        "module_map_coverage": round(
            sum(v for k, v in file_count.items() if k != residual) / len(files), 4),
        "named_only_variant": {
            **metrics(named, {e for e in actual if residual not in e}),
            "edges_declared": len({e for e in declared if residual not in e}),
            "violations": len([e for e in violations if residual not in e]),
            "newman_q": qnamed, "file_graph_nodes": qnn, "file_graph_edges": qne,
            "cross_module_sites": len(named_sites),
            "api_boundary_public_sites": sum(s["public"] for s in named_sites),
            "complexity_concentration": round(
                max(surface[n] for n in named)
                / (sum(surface[n] for n in named) / len(named)), 4),
            "largest_surface": max(named, key=lambda n: surface[n]),
        },
        "resolution": {**dict(stats), "files_scanned": len(files),
                       "files_with_parse_errors": len(parse_errors),
                       "unresolved_share": round(
                           stats["unresolved"] / stats["specifiers"], 6)},
    })
    graph = dict(HEADER)
    graph.update({
        "nodes": nodes, "residual": residual,
        "adjacency": sorted(map(list, actual)),
        "module_edges": [{"from": a, "to": b, "sites": n}
                         for (a, b), n in sorted(edge_sites.items())],
        "declared": sorted(map(list, declared)),
        "file_edges": sorted(map(list, file_edges)),
        "unresolved": unresolved, "parse_errors": parse_errors,
    })
    for name, obj in (("graph.json", graph), ("graph_sites.json", sites),
                      ("graph_metrics.json", gm)):
        with open(os.path.join(args.out_dir, name), "w") as fh:
            json.dump(obj, fh, indent=1)
    print(json.dumps({k: v for k, v in gm.items()
                      if k not in ("surface_proxy", "module_files",
                                   "declared_unused_list")}, indent=1))


if __name__ == "__main__":
    main()
