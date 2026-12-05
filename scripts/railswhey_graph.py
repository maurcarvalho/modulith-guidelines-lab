#!/usr/bin/env python3
"""Constant-resolution module graph for railswhey/app, one run per stage.

Consumes the frozen per-stage maps data/module-maps/railswhey-app-<stage>.json
EXACTLY (ordered globs, first match wins, residual `unnamespaced`) and the
extracted stage trees under workdir/railswhey-stages/<branch>/. Identical
instrument for all 28 stages. Stages whose map has fewer than 3 named modules
get a graph.json that records the fact and no graph.

Reference resolution (Ruby has no imports):
  * constant index = Zeitwerk path camelization of every mapped .rb file under
    its autoload root (app/<dir>/, app/<dir>/concerns/, engines/<e>/app/<dir>/,
    engines/<e>/lib/, lib/), with the stage's own inflection acronyms
    (config/initializers/inflections.rb); directories are implicit namespaces;
  * each reference is resolved with the lexical nesting actually opened at that
    line (module/class keywords tracked by indentation), innermost first, then
    top level: the first scope in which the reference's first segment is a known
    constant (file-defined or implicit namespace) wins, and the owner is the
    file defining the longest resolved prefix. Superclass-chain lookup is not
    modeled (declared precision limit);
  * comments and string literals are stripped before scanning; a file never
    references itself.
Channels invisible to the constant scan are counted, never merged into edges.

Usage (from the lab root):
  python3.13 scripts/railswhey_graph.py            # all stages
  python3.13 scripts/railswhey_graph.py 7D 6G      # selected stages
Writes data/raw/railswhey-app/<stage>/graph.json.
"""
import collections
import json
import os
import re
import statistics
import sys

import networkx as nx

STAGES_DIR = "workdir/railswhey-stages"
MAPS = "data/module-maps/railswhey-app-{}.json"
OUT = "data/raw/railswhey-app/{}/graph.json"
DOMAIN = {"account", "user", "task", "workspace"}
ENGINES = {"web", "api"}
P1_STAGES = {"7A", "7B", "7C", "7D"}   # "no model references another domain's classes"
P2_STAGES = {"7D"}                     # kernel -/-> engines, engines -/-> each other


def glob_re(g):
    out = ""
    i = 0
    while i < len(g):
        if g.startswith("**/", i):
            out += "(?:.*/)?"
            i += 3
        elif g.startswith("**", i):
            out += ".*"
            i += 2
        elif g[i] == "*":
            out += "[^/]*"
            i += 1
        else:
            out += re.escape(g[i])
            i += 1
    return re.compile("^" + out + "$")


def in_scope(rel):
    return bool(re.match(r"app/(?!views/|assets/|javascript/)", rel)
                or re.match(r"engines/[^/]+/(app/(?!views/|assets/|javascript/)|lib/)", rel)
                or rel.startswith("lib/"))


def autoload_relative(rel):
    """Path of the file relative to its Zeitwerk autoload root, or None."""
    m = re.match(r"(?:engines/[^/]+/)?app/[^/]+/concerns/(.+)\.rb$", rel)
    if m:
        return m.group(1)
    m = re.match(r"(?:engines/[^/]+/)?app/[^/]+/(.+)\.rb$", rel)
    if m:
        return m.group(1)
    m = re.match(r"(?:engines/[^/]+/)?lib/(.+)\.rb$", rel)
    if m and not m.group(1).startswith(("tasks/", "assets/")):
        return m.group(1)
    return None


def acronyms(stage_dir):
    acr = {}
    p = os.path.join(stage_dir, "config/initializers/inflections.rb")
    if os.path.exists(p):
        for line in open(p, encoding="utf-8"):
            if line.lstrip().startswith("#"):
                continue
            m = re.search(r"inflect\.acronym\s+[\"']([^\"']+)[\"']", line)
            if m:
                acr[m.group(1).lower()] = m.group(1)
    return acr


def camelize(seg, acr):
    return "".join(acr.get(w, w.capitalize()) for w in seg.split("_"))


CONST_RE = re.compile(r"(?<![A-Za-z0-9_.])(::)?([A-Z][A-Za-z0-9_]*(?:::[A-Z][A-Za-z0-9_]*)*)")
COMMENT_RE = re.compile(r"(^|\s)#(?!\{).*$")
STRING_RE = re.compile(r"'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\"")
OPEN_RE = re.compile(r"^(\s*)(module|class)\s+((?:::)?[A-Z][A-Za-z0-9_]*(?:::[A-Z][A-Za-z0-9_]*)*)")
END_RE = re.compile(r"^(\s*)end\b")
CLASSNAME_RE = re.compile(r"(?:class_name|source_type):\s*[\"']([A-Za-z0-9:]+)[\"']")
CONSTANTIZE_RE = re.compile(r"\b(?:safe_)?constantize\b|\bconst_get\b")
INCLUDE_RE = re.compile(r"^\s*(?:include|extend|prepend)\s+((?:::)?[A-Z][A-Za-z0-9_:]*)")
DEFINED_RE = re.compile(r"defined\?\(?\s*((?:::)?[A-Z][A-Za-z0-9_:]*)")


def analyze(branch):
    code = branch.split("-")[0]
    stage_dir = os.path.join(STAGES_DIR, branch)
    mm = json.load(open(MAPS.format(code)))
    result = {"stage": branch, "stage_code": code, "named_modules": mm["named_modules"],
              "qualifies": mm["qualifies"]}
    modules = [(n, [glob_re(g) for g in gs]) for n, gs in mm["modules"].items()]
    residual = mm["residual"]

    files = {}
    for base, dirs, fs in os.walk(stage_dir):
        dirs.sort()
        for f in sorted(fs):
            if not f.endswith(".rb"):
                continue
            rel = os.path.relpath(os.path.join(base, f), stage_dir)
            if not in_scope(rel):
                continue
            mod = next((n for n, gs in modules if any(g.match(rel) for g in gs)), residual)
            files[rel] = mod
    result["mapped_files"] = len(files)
    named_files = sum(1 for m in files.values() if m != residual)
    result["module_map_coverage"] = round(named_files / len(files), 4) if files else 0.0
    result["files_per_module"] = dict(sorted(collections.Counter(files.values()).items()))
    # schema-level foreign keys (channel count, independent of the map)
    fk = 0
    dbdir = os.path.join(stage_dir, "db")
    if os.path.isdir(dbdir):
        for f in sorted(os.listdir(dbdir)):
            if f.endswith("schema.rb"):
                fk += len(re.findall(r"^\s*add_foreign_key\b", open(os.path.join(dbdir, f)).read(), re.M))
    result["schema_files"] = sorted(f for f in os.listdir(dbdir) if f.endswith("schema.rb")) if os.path.isdir(dbdir) else []
    result["schema_foreign_keys"] = fk
    if not mm["qualifies"]:
        result["note"] = "fewer than 3 named modules: no module map, no graph (pre-modular stage)"
        return result

    acr = acronyms(stage_dir)
    file_const = {}          # constant -> (file, module)
    implicit = set()         # namespace constants (file-defined or directory)
    own_const = {}
    for rel, mod in sorted(files.items()):
        ar = autoload_relative(rel)
        if ar is None:
            continue
        parts = [camelize(s, acr) for s in ar.split("/")]
        full = "::".join(parts)
        file_const.setdefault(full, (rel, mod))
        own_const[rel] = full
        for i in range(1, len(parts)):
            implicit.add("::".join(parts[:i]))
    known = set(file_const) | implicit

    def resolve(name, absolute, crefs):
        parts = name.split("::")
        scopes = [] if absolute else list(reversed(crefs))
        scopes.append("")
        for sc in scopes:
            first = (sc + "::" if sc else "") + parts[0]
            if first not in known:
                continue
            owner = None
            cur = sc
            for p in parts:
                cur = (cur + "::" if cur else "") + p
                if cur in file_const:
                    owner = file_const[cur]
                elif cur not in known:
                    break
            return owner
        return None

    mod_sites = collections.defaultdict(list)
    file_edges = set()
    total_sites = 0
    unresolved = collections.Counter()
    ch = {"class_name_assoc_total": 0, "class_name_assoc_cross_module": 0,
          "constantize_const_get_sites": 0, "cross_module_concern_includes": 0,
          "activesupport_notifications_sites": 0, "schema_foreign_keys": fk}
    guarded = []

    for rel, mod in sorted(files.items()):
        raw_lines = open(os.path.join(stage_dir, rel), encoding="utf-8", errors="replace").read().splitlines()
        stack = []   # (indent, full_constant)
        for ln, raw in enumerate(raw_lines, 1):
            crefs = [c for _, c in stack]
            for m in CLASSNAME_RE.finditer(raw):
                ch["class_name_assoc_total"] += 1
                hit = resolve(m.group(1), False, crefs)
                if hit and hit[1] != mod:
                    ch["class_name_assoc_cross_module"] += 1
            ch["constantize_const_get_sites"] += len(CONSTANTIZE_RE.findall(COMMENT_RE.sub("", raw)))
            line = STRING_RE.sub("''", COMMENT_RE.sub("", raw))
            if "ActiveSupport::Notifications" in line:
                ch["activesupport_notifications_sites"] += 1
            em = END_RE.match(line)
            if em and stack and len(em.group(1)) == stack[-1][0]:
                stack.pop()
                continue
            om = OPEN_RE.match(line)
            opened = None
            if om:
                nm = om.group(3)
                if nm.startswith("::"):
                    full = nm[2:]
                else:
                    # a compact name resolves its first segment through the nesting
                    full = None
                    first = nm.split("::")[0]
                    for sc in reversed(crefs):
                        if sc + "::" + first in known:
                            full = sc + "::" + nm
                            break
                    if full is None:
                        full = nm if (first in known or not crefs) else crefs[-1] + "::" + nm
                opened = (len(om.group(1)), full)
            inc = INCLUDE_RE.match(line)
            dfn = {d.lstrip(":") for d in DEFINED_RE.findall(line)}
            scan_from = om.end() if om else 0
            for m in CONST_RE.finditer(line, scan_from):
                name = m.group(2)
                hit = resolve(name, bool(m.group(1)), crefs + ([opened[1]] if opened else []))
                if not hit:
                    if name.split("::")[0] in known:
                        unresolved[name] += 1
                    continue
                ownerf, tmod = hit
                if ownerf == rel:
                    continue
                total_sites += 1
                file_edges.add(tuple(sorted((rel, ownerf))))
                if tmod != mod:
                    mod_sites[(mod, tmod)].append({"file": rel, "line": ln, "ref": name,
                                                   "target_file": ownerf, "text": raw.strip()[:220]})
                    if inc and inc.group(1).lstrip(":") == name:
                        ch["cross_module_concern_includes"] += 1
                    if name in dfn:
                        guarded.append({"file": rel, "line": ln, "ref": name})
            if opened and not re.search(r";\s*end\s*$", line):
                stack.append(opened)

    nodes = sorted(set(files.values()))
    named = [n for n in nodes if n != residual]
    E = sorted(mod_sites)
    fan_in = {n: sum(1 for a, b in E if b == n) for n in nodes}
    fan_out = {n: sum(1 for a, b in E if a == n) for n in nodes}
    inst = {n: round(fan_out[n] / (fan_in[n] + fan_out[n]), 4)
            for n in nodes if fan_in[n] + fan_out[n] > 0}
    G = nx.DiGraph()
    G.add_nodes_from(nodes)
    G.add_edges_from(E)
    sccs = [sorted(c) for c in nx.strongly_connected_components(G) if len(c) > 1]

    FG = nx.Graph()
    FG.add_edges_from(file_edges)
    def q(graph):
        if graph.number_of_edges() == 0:
            return None
        part = collections.defaultdict(set)
        for f in graph.nodes:
            part[files[f]].add(f)
        return round(nx.community.modularity(graph, list(part.values())), 4)
    newman_q = q(FG)
    NFG = FG.subgraph([f for f in FG.nodes if files[f] != residual]).copy()
    newman_q_named = q(NFG)

    surface = collections.Counter(mod for _, mod in file_const.values())
    named_surface = {n: surface.get(n, 0) for n in named}
    conc = (max(named_surface.values()) / statistics.mean(named_surface.values())
            if named_surface and statistics.mean(named_surface.values()) > 0 else None)

    # documented prohibitions -> forbidden ordered pairs among named modules
    forbidden = set()
    declared = code in P1_STAGES
    if code in P1_STAGES:
        ds = [n for n in named if n in DOMAIN]
        forbidden |= {(a, b) for a in ds for b in ds if a != b}
    if code in P2_STAGES:
        eng = [n for n in named if n in ENGINES]
        forbidden |= {(a, b) for a in eng for b in eng if a != b}
        forbidden |= {(a, b) for a in named if a not in ENGINES for b in eng}
    named_pairs = {(a, b) for a in named for b in named if a != b}
    permitted = named_pairs - forbidden
    violation_edges = [list(e) for e in E if e in forbidden]
    named_edges = [e for e in E if e[0] != residual and e[1] != residual]
    domain_edges = [e for e in E if e[0] in DOMAIN and e[1] in DOMAIN]

    result.update({
        "acronyms": sorted(acr.values()),
        "nodes": nodes,
        "named": named,
        "edges_actual": [list(e) for e in E],
        "edge_site_counts": {f"{a}->{b}": len(v) for (a, b), v in sorted(mod_sites.items())},
        "edges_actual_count": len(E),
        "edges_among_named": len(named_edges),
        "edges_involving_residual": len(E) - len(named_edges),
        "declared": declared,
        "forbidden_pairs": sorted(list(p) for p in forbidden),
        "edges_declared": len(permitted) if declared else None,
        "violation_edges": violation_edges if declared else None,
        "violations": len(violation_edges) if declared else None,
        "violation_rate": (round(len(violation_edges) / len(E), 4) if E else 0.0) if declared else None,
        "declared_unused_edges": (len(permitted - set(named_edges))) if declared else None,
        "guarded_sites": guarded,
        "cycles": len(sccs),
        "cycle_members": sccs,
        "largest_cycle_size": max((len(c) for c in sccs), default=0),
        "fan_in": fan_in, "fan_out": fan_out,
        "fan_in_max": max(fan_in.values()), "fan_out_max": max(fan_out.values()),
        "median_fan_in": statistics.median(fan_in.values()),
        "median_fan_out": statistics.median(fan_out.values()),
        "instability": inst,
        "instability_mean": round(statistics.mean(inst.values()), 4) if inst else None,
        "dependency_attraction": round(max(fan_in.values()) / len(nodes), 4),
        "newman_q": newman_q,
        "newman_q_named_only": newman_q_named,
        "file_graph": {"nodes": FG.number_of_nodes(), "edges": FG.number_of_edges()},
        "public_surface_proxy": named_surface,
        "complexity_concentration": round(conc, 4) if conc else None,
        "reference_sites_total": total_sites,
        "cross_module_sites": sum(len(v) for v in mod_sites.values()),
        "cross_module_site_share": round(sum(len(v) for v in mod_sites.values()) / total_sites, 4) if total_sites else None,
        "domain_cross_edges": [list(e) for e in domain_edges],
        "domain_cross_edge_count": len(domain_edges),
        "domain_cross_sites": sum(len(mod_sites[e]) for e in domain_edges),
        "string_reference_channels": ch,
        "unresolved_known_prefix": dict(unresolved.most_common(20)),
        "sites": {f"{a}->{b}": v for (a, b), v in sorted(mod_sites.items())},
    })
    return result


def main():
    want = set(sys.argv[1:])
    for branch in sorted(os.listdir(STAGES_DIR)):
        code = branch.split("-")[0]
        if want and code not in want:
            continue
        r = analyze(branch)
        os.makedirs(os.path.dirname(OUT.format(code)), exist_ok=True)
        with open(OUT.format(code), "w") as fh:
            json.dump(r, fh, indent=1, sort_keys=False)
            fh.write("\n")
        if r["qualifies"]:
            print(code, "mods", len(r["named"]), "cov", r["module_map_coverage"],
                  "E", r["edges_actual_count"], "viol", r["violations"], "cyc", r["cycles"],
                  "Q", r["newman_q"], "dom", r["domain_cross_edge_count"], r["domain_cross_sites"],
                  "inst", r["instability_mean"], "attr", r["dependency_attraction"], file=sys.stderr)
        else:
            print(code, "no-map", file=sys.stderr)


if __name__ == "__main__":
    main()
