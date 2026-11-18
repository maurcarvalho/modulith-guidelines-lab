#!/usr/bin/env python3.13
"""Declared + actual module graph for dnnsoftware/Dnn.Platform (held-out replication).

Repo: https://github.com/dnnsoftware/Dnn.Platform.git
SHA:  cd16387d02cbb224fd187f68efa034b352b09c8d (clone date 2026-07-17)

Declared graph: csproj/vbproj <ProjectReference> (compiler-enforced) collapsed to
modules through the frozen map data/module-maps/dnn.json, plus .dnn manifest
<dependency type="managedPackage"> entries naming a sibling first-party package.

Actual graph (no build): C# source scan. Comments and string literals are
stripped; a type-ownership table (namespace -> top-level type -> owning module,
visibility, file) is built from declarations; a reference site is a line where a
file names a type owned by another module (using-alias names resolve to their
alias target; using directives themselves are never sites), resolved either through an imported
namespace (using directive or enclosing namespace, innermost first) or through a
namespace-qualified name. A using directive alone creates no edge.

Canonical graph = the 31 named modules (residual dnn-core excluded, as in the
corpus .NET evaluations); the with-residual variant is recorded alongside.

Run from the lab root: python3.13 scripts/dnn_graph.py
"""
import fnmatch
import json
import random
import re
import statistics
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path

import networkx as nx

REPO = Path("workdir/dnn")
MAP = json.load(open("data/module-maps/dnn.json"))
MODULES = list(MAP["modules"])
RESIDUAL = MAP["residual"]
OUT = Path("data/raw/dnn")
SEED = 20261118


def module_of(rel, _cache={}):
    if rel in _cache:
        return _cache[rel]
    r = None
    if not any(fnmatch.fnmatch(rel, g) for g in MAP["exclude"]):
        for name, globs in MAP["modules"].items():
            if any(fnmatch.fnmatch(rel, g) for g in globs):
                r = name
                break
        else:
            if any(fnmatch.fnmatch(rel, g) for g in MAP["residual_globs"]):
                r = RESIDUAL
    _cache[rel] = r
    return r


def strip_cs(src):
    """Blank comments, string and char literals; keep newlines. Returns
    (code, [(line, literal_text)])."""
    out, strings = [], []
    i, n, line = 0, len(src), 1

    def blank(seg):
        return re.sub(r"[^\n]", " ", seg)

    while i < n:
        c = src[i]
        two = src[i:i + 2]
        if two == "//":
            j = src.find("\n", i)
            j = n if j < 0 else j
            out.append(" " * (j - i))
            i = j
        elif two == "/*":
            j = src.find("*/", i + 2)
            j = n if j < 0 else j + 2
            seg = src[i:j]
            out.append(blank(seg))
            line += seg.count("\n")
            i = j
        elif c == '"' or (c in "@$" and re.match(r'[@$]{1,3}"', src[i:i + 4])):
            m = re.match(r'[@$]*', src[i:])
            prefix = m.group(0)
            j = i + len(prefix)
            if src[j:j + 3] == '"""':  # raw string
                q = re.match(r'"+', src[j:]).group(0)
                k = src.find(q, j + len(q))
                k = n if k < 0 else k + len(q)
            elif "@" in prefix:  # verbatim: "" escapes
                k = j + 1
                while k < n:
                    if src[k] == '"':
                        if src[k + 1:k + 2] == '"':
                            k += 2
                            continue
                        break
                    k += 1
                k += 1
            else:
                k = j + 1
                while k < n and src[k] != '"' and src[k] != "\n":
                    k += 2 if src[k] == "\\" else 1
                k += 1
            seg = src[i:k]
            strings.append((line, seg))
            out.append('""' + blank(seg)[2:] if len(seg) >= 2 else blank(seg))
            line += seg.count("\n")
            i = k
        elif c == "'":
            m = re.match(r"'(\\.[^']*|[^'\\])'", src[i:])
            if m:
                out.append(" " * len(m.group(0)))
                i += len(m.group(0))
            else:
                out.append(c)
                i += 1
        else:
            if c == "\n":
                line += 1
            out.append(c)
            i += 1
    return "".join(out), strings


TOKEN = re.compile(
    r"(?P<ns>\bnamespace\s+(?P<nsname>[\w.]+)\s*(?P<nsend>[{;]))"
    r"|(?P<type>\b(?:(?P<vis>public|internal|private|protected)\s+)?"
    r"(?:(?:static|sealed|abstract|partial|readonly|ref|unsafe|new|file|internal|protected)\s+)*"
    r"(?:(?:class|interface|struct|enum|record(?:\s+(?:class|struct))?)\s+(?P<tname>[A-Za-z_]\w*)"
    r"|delegate\s+[\w<>\[\],.?\s]+?\s+(?P<dname>[A-Za-z_]\w*)\s*[<(]))"
    r"|(?P<open>\{)|(?P<close>\})")
USING = re.compile(r"^\s*(?:global\s+)?using\s+(?!static\b)(?:[A-Za-z_]\w*\s*=\s*)?([\w.]+)\s*;", re.M)
ALIAS = re.compile(r"^\s*(?:global\s+)?using\s+([A-Za-z_]\w*)\s*=\s*([\w.]+)\s*;", re.M)
USING_LINE = re.compile(r"^\s*(?:global\s+)?using\s+(?:static\s+)?(?:[A-Za-z_]\w*\s*=\s*)?[\w.]+\s*;", re.M)
IDENT = re.compile(r"(?<![\w.])(?:global::)?[A-Za-z_]\w*(?:\s*\.\s*[A-Za-z_]\w*)*")

# ---------------- pass 1: files, declarations ----------------
files = {}          # rel -> dict(module, code, strings, namespaces, usings)
ns_types = defaultdict(lambda: defaultdict(list))  # ns -> type -> [(module, vis, rel)]
for p in sorted(REPO.rglob("*.cs")):
    rel = str(p.relative_to(REPO))
    mod = module_of(rel)
    if mod is None:
        continue
    code, strings = strip_cs(p.read_text(encoding="utf-8-sig", errors="replace"))
    stack, file_ns, nss = [], None, set()
    for m in TOKEN.finditer(code):
        if m.group("ns"):
            if m.group("nsend") == "{":
                stack.append(m.group("nsname"))
            else:
                file_ns = m.group("nsname")
            cur = ".".join(([file_ns] if file_ns else []) + [s for s in stack if s])
            nss.add(cur)
        elif m.group("open"):
            stack.append(None)
        elif m.group("close"):
            if stack:
                stack.pop()
        else:
            if None in stack:
                continue  # nested type
            name = m.group("tname") or m.group("dname")
            cur = ".".join(([file_ns] if file_ns else []) + [s for s in stack if s])
            vis = "public" if m.group("vis") == "public" else "internal"
            ns_types[cur][name].append((mod, vis, rel))
    files[rel] = {"module": mod, "code": code, "strings": strings,
                  "namespaces": nss, "usings": set(USING.findall(code)),
                  "aliases": dict(ALIAS.findall(code))}

KNOWN_NS = set(ns_types)


def owners(ns, t):
    return ns_types[ns][t] if ns in ns_types and t in ns_types[ns] else []


# ---------------- pass 2: reference sites ----------------
sites = []                      # cross-module (incl. residual endpoints)
file_edges = set()              # (src_file, dst_file) all resolved refs
ambiguous = Counter()
for rel, f in files.items():
    mod = f["module"]
    # using directives are not reference sites: blank them (aliases resolved below)
    code = USING_LINE.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), f["code"])
    aliases = f["aliases"]
    enclosing = []
    for ns in sorted(f["namespaces"], key=len, reverse=True):
        parts = ns.split(".") if ns else []
        for k in range(len(parts), 0, -1):
            pre = ".".join(parts[:k])
            if pre not in enclosing:
                enclosing.append(pre)
    imported = enclosing + [u for u in sorted(f["usings"]) if u not in enclosing]
    line_starts = [0] + [m.end() for m in re.finditer("\n", code)]
    seen = set()
    import bisect
    for m in IDENT.finditer(code):
        chain = [x.strip() for x in m.group(0).replace("global::", "").split(".")]
        via_alias = chain[0] in aliases
        if via_alias:  # using X = N.T;  ->  X resolves to N.T, never to a same-named type
            chain = aliases[chain[0]].split(".") + chain[1:]
        hit = None
        # (a) fully or partially namespace-qualified
        for k in range(len(chain) - 1, 0, -1):
            pre, t = ".".join(chain[:k]), chain[k]
            cands = [pre] + [n + "." + pre for n in imported]
            for ns in cands:
                o = owners(ns, t)
                if o:
                    hit = (ns, t, o, "qualified")
                    break
            if hit:
                break
        # (b) simple name through imported namespaces (innermost enclosing first)
        if not hit and via_alias:
            continue
        if not hit:
            t = chain[0]
            enc_hit = next(((ns, owners(ns, t)) for ns in enclosing if owners(ns, t)), None)
            if enc_hit:
                hit = (enc_hit[0], t, enc_hit[1], "enclosing")
            else:
                us = [(ns, owners(ns, t)) for ns in f["usings"] if owners(ns, t)]
                if us:
                    allo = [o for _, os_ in us for o in os_]
                    if any(o[0] == mod for o in allo):
                        allo = [o for o in allo if o[0] == mod]
                    elif len({o[0] for o in allo}) > 1:
                        ambiguous[t] += 1
                        continue
                    hit = (us[0][0], t, allo, "using")
        if not hit:
            continue
        ns, t, own, how = hit
        own_mods = {o[0] for o in own}
        for o in own:
            if o[2] != rel:
                file_edges.add((rel, o[2]))
        if mod in own_mods:
            continue
        line = bisect.bisect_right(line_starts, m.start())
        for dst in own_mods:
            key = (line, dst, t)
            if key in seen:
                continue
            seen.add(key)
            vis = "public" if any(o[1] == "public" for o in own if o[0] == dst) else "internal"
            sites.append({"file": rel, "line": line, "src": mod, "dst": dst,
                          "type": ns + "." + t, "visibility": vis, "resolved_by": how,
                          "dst_file": sorted(o[2] for o in own if o[0] == dst)[0]})

named_sites = [s for s in sites if s["src"] != RESIDUAL and s["dst"] != RESIDUAL]

# ---------------- declared graph ----------------
proj = {}  # csproj rel -> module
for p in list(REPO.rglob("*.csproj")) + list(REPO.rglob("*.vbproj")):
    rel = str(p.relative_to(REPO))
    mod = module_of(rel)
    if mod:
        proj[rel] = mod
declared_proj, declared_all = [], set()
for rel, mod in sorted(proj.items()):
    txt = (REPO / rel).read_text(encoding="utf-8-sig", errors="replace")
    for m in re.finditer(r'<ProjectReference\s+Include="([^"]+)"([^>]*)>', txt):
        if 'ReferenceOutputAssembly="false"' in m.group(2):
            continue  # analyzer / build-order only, no assembly reference
        target = (Path(rel).parent / m.group(1).replace("\\", "/"))
        parts = []
        for seg in target.parts:
            if seg == "..":
                parts.pop()
            elif seg != ".":
                parts.append(seg)
        trel = "/".join(parts)
        tmod = proj.get(trel)
        if tmod is None:
            continue
        declared_proj.append((rel, trel))
        if tmod != mod:
            declared_all.add((mod, tmod))
# manifest package dependencies on sibling first-party packages
pkg_owner, manifest_deps = {}, []
for p in REPO.rglob("*.dnn"):
    rel = str(p.relative_to(REPO))
    mod = module_of(rel)
    if not mod:
        continue
    txt = p.read_text(encoding="utf-8-sig", errors="replace")
    for name in re.findall(r'<package\s+name="([^"]+)"', txt):
        pkg_owner[name.lower()] = mod
    for dep in re.findall(r'<dependency\s+type="managedPackage"[^>]*>([^<]+)<', txt, re.I):
        manifest_deps.append((rel, mod, dep.strip()))
manifest_edges = set()
for rel, mod, dep in manifest_deps:
    tmod = pkg_owner.get(dep.lower())
    if tmod and tmod != mod:
        manifest_edges.add((mod, tmod))
declared_all |= manifest_edges
declared = {e for e in declared_all if RESIDUAL not in e}


def graph_metrics(nodes, edges, declared_edges):
    G = nx.DiGraph()
    G.add_nodes_from(nodes)
    G.add_edges_from(edges)
    sccs = [sorted(c) for c in nx.strongly_connected_components(G) if len(c) > 1]
    fi = {n: G.in_degree(n) for n in nodes}
    fo = {n: G.out_degree(n) for n in nodes}
    inst = [fo[n] / (fi[n] + fo[n]) for n in nodes if fi[n] + fo[n]]
    DG = nx.DiGraph()
    DG.add_nodes_from(nodes)
    DG.add_edges_from(declared_edges)
    closure = {(a, b) for a in nodes for b in nx.descendants(DG, a)}
    viol = sorted(e for e in edges if e not in declared_edges)
    return {
        "nodes": len(nodes), "edges_declared": len(declared_edges),
        "edges_actual": len(edges),
        "violations": viol, "violation_count": len(viol),
        "violation_rate": round(len(viol) / len(edges), 4) if edges else None,
        "violations_vs_transitive_closure": len([e for e in edges if e not in closure]),
        "declared_unused": sorted(e for e in declared_edges if e not in edges),
        "sccs": sccs, "largest_cycle_size": max((len(c) for c in sccs), default=0),
        "fan_in": fi, "fan_out": fo,
        "median_fan_in": statistics.median(fi.values()),
        "median_fan_out": statistics.median(fo.values()),
        "max_fan_in": max(fi.values()), "max_fan_out": max(fo.values()),
        "instability_mean": round(sum(inst) / len(inst), 4) if inst else None,
        "instability_modules_with_edges": len(inst),
        "dependency_attraction": round(max(fi.values()) / len(nodes), 4),
    }


def newman_q(nodes_mods):
    FG = nx.Graph()
    for rel, f in files.items():
        if f["module"] in nodes_mods:
            FG.add_node(rel)
    for a, b in file_edges:
        if a in FG and b in FG and a != b:
            FG.add_edge(a, b)
    part = defaultdict(set)
    for n in FG.nodes:
        part[files[n]["module"]].add(n)
    if FG.number_of_edges() == 0:
        return None, 0, 0
    return (round(nx.community.modularity(FG, list(part.values())), 4),
            FG.number_of_nodes(), FG.number_of_edges())


actual_named = sorted({(s["src"], s["dst"]) for s in named_sites})
actual_all = sorted({(s["src"], s["dst"]) for s in sites})
gm_named = graph_metrics(MODULES, actual_named, declared)
gm_all = graph_metrics(MODULES + [RESIDUAL], actual_all, declared_all)
q_named, qn_nodes, qn_edges = newman_q(set(MODULES))
q_all, qa_nodes, qa_edges = newman_q(set(MODULES) | {RESIDUAL})

# public surface / complexity concentration (top-level public types per named module)
pub = Counter()
decl_total = Counter()
for ns, types in ns_types.items():
    for t, own in types.items():
        for mod in {o[0] for o in own}:
            decl_total[mod] += 1
            if any(o[1] == "public" for o in own if o[0] == mod):
                pub[mod] += 1
pub_named = {m: pub[m] for m in MODULES}
avg_pub = sum(pub_named.values()) / len(MODULES)

abr = (sum(s["visibility"] == "public" for s in named_sites) / len(named_sites)
       if named_sites else None)
sites_from_named = [s for s in sites if s["src"] != RESIDUAL]
abr_incl_core = sum(s["visibility"] == "public" for s in sites_from_named) / len(sites_from_named)

# ---------------- ISI two-stage draw ----------------
rng = random.Random(SEED)
pair_sites = defaultdict(list)
for s in sorted(named_sites, key=lambda s: (s["file"], s["line"], s["type"])):
    pair_sites[(s["src"], s["dst"])].append(s)
pairs = sorted(pair_sites)
weights = [len(pair_sites[p]) for p in pairs]
target = min(20, len(named_sites))
drawn, used = [], set()
while len(drawn) < target:
    pr = rng.choices(pairs, weights=weights)[0]
    s = rng.choice(pair_sites[pr])
    key = (s["file"], s["line"], s["type"])
    if key in used:
        continue  # redraw: distinct sites
    used.add(key)
    drawn.append(s)

result = {
    "_meta": {"repo": "dnnsoftware/Dnn.Platform",
              "url": "https://github.com/dnnsoftware/Dnn.Platform.git",
              "sha": "cd16387d02cbb224fd187f68efa034b352b09c8d",
              "clone_date": "2026-07-17", "script": "scripts/dnn_graph.py"},
    "cs_files_scanned": len(files),
    "cs_files_by_scope": {"named": sum(f["module"] != RESIDUAL for f in files.values()),
                          "residual": sum(f["module"] == RESIDUAL for f in files.values())},
    "namespaces_declared": len(KNOWN_NS),
    "types_declared": sum(decl_total.values()),
    "projects_mapped": proj,
    "declared_project_references": len(declared_proj),
    "declared_edges_named": sorted(declared),
    "declared_edges_incl_residual": sorted(declared_all),
    "manifest_managed_package_deps": manifest_deps,
    "manifest_edges": sorted(manifest_edges),
    "actual_edges_named": actual_named,
    "actual_edges_incl_residual": actual_all,
    "site_counts": {"all_cross_module": len(sites), "named_to_named": len(named_sites),
                    "named_to_residual": sum(s["dst"] == RESIDUAL for s in sites),
                    "residual_to_named": sum(s["src"] == RESIDUAL for s in sites)},
    "pair_weights_named": {f"{a}->{b}": len(v) for (a, b), v in sorted(pair_sites.items())},
    "resolved_by": dict(Counter(s["resolved_by"] for s in named_sites)),
    "ambiguous_simple_names_skipped": sum(ambiguous.values()),
    "ambiguous_top": ambiguous.most_common(10),
    "named": gm_named, "with_residual": gm_all,
    "newman_q_named": q_named, "newman_q_named_graph": [qn_nodes, qn_edges],
    "newman_q_with_residual": q_all, "newman_q_with_residual_graph": [qa_nodes, qa_edges],
    "public_types_per_module": pub_named,
    "complexity_concentration": round(max(pub_named.values()) / avg_pub, 4),
    "api_boundary_ratio_named": round(abr, 4) if abr is not None else None,
    "api_boundary_ratio_named_to_any": round(abr_incl_core, 4),
    "internal_visibility_sites_named": [s for s in named_sites if s["visibility"] == "internal"],
    "isi_seed": SEED, "isi_draw": drawn,
}
json.dump(result, open(OUT / "graph.json", "w"), indent=1)
json.dump(sites, open(OUT / "cross_module_sites.json", "w"), indent=0)
# string literals for the channel pass (scripts/dnn_channels.py)
fq = {ns + "." + t: sorted({o[0] for o in own})
      for ns, types in ns_types.items() if ns for t, own in types.items()}
json.dump(fq, open(OUT / "type_owners.json", "w"), indent=0, sort_keys=True)

show = {k: v for k, v in result.items() if k not in (
    "projects_mapped", "isi_draw", "internal_visibility_sites_named", "_meta")}
for g in ("named", "with_residual"):
    show[g] = {k: v for k, v in show[g].items() if k not in ("fan_in", "fan_out")}
print(json.dumps(show, indent=1))
