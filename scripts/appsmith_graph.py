#!/usr/bin/env python3.13
"""appsmithorg/appsmith: declared (Maven pom) + actual (source reference) module
graphs, graph health, public-surface proxies, and counted runtime channels.

Adaptation of scripts/keycloak_graph.py (same metric definitions). Deltas:

1. Reference discovery is a tree-sitter parse (java_refs / java_simple_names
   from scripts/ast_crosscheck_jvm.py): import declarations plus fully
   qualified names in code. Comments, strings, and text blocks never count.
2. Package ownership. All 25 plugin modules reuse the same packages
   (com.external.plugins, com.external.utils, ...) and six FQCNs exist in more
   than one plugin. Each plugin compiles against its own sources plus the
   declared classpath, so a name owned by the importing module resolves to the
   importing module (no edge). A name owned only by other modules resolves
   when exactly one module owns it; otherwise it is counted as ambiguous and
   dropped, never guessed.
3. Declared graph: <dependency> on the project's own groupIds (com.appsmith,
   com.external.plugins, ${project.groupId}) in each module pom AND in every
   ancestor pom reached through <parent> (the appsmith-plugins aggregator
   declares `interfaces` for all 25 plugins). <dependencyManagement> blocks and
   XML comments are not declarations. Test-scope edges are kept apart.
4. Same-package references (no import needed in Java): own-module siblings
   feed the file graph; a sibling owned ONLY by another module is recorded as
   a kind=same-package site for manual review.
5. Channels (Spring DI, pf4j, string class names) are counted and reported in
   `channels`; none is merged into the edge set.

Usage (from the lab root):
  python3.13 scripts/appsmith_graph.py --repo workdir/appsmith \
      --map data/module-maps/appsmith.json --out data/raw/appsmith/graph.json
"""
import argparse
import fnmatch
import json
import re
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

from tree_sitter import Query, QueryCursor

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ast_crosscheck_jvm import JAVA, JAVA_PARSER, java_refs, java_simple_names  # noqa: E402

OWN_GROUPS = ("com.appsmith", "com.external.plugins", "${project.groupId}")
CONTRACT_TIER = ("appsmith-interfaces",)   # adapter delta, see module docstring of metrics
STEREOTYPES = {"Component", "Service", "Repository", "Controller", "RestController",
               "Configuration", "ControllerAdvice", "RestControllerAdvice"}
Q_CHAN = Query(JAVA, """
(marker_annotation name: (_) @ann)
(annotation name: (_) @ann)
(string_literal) @str
(method_invocation name: (identifier) @call)
(superclass (_) @super)
(extends_interfaces (type_list (_) @super))
(super_interfaces (type_list (_) @super))
""")
PUB_RE = re.compile(rb"^public\s+(?:final\s+|abstract\s+|sealed\s+|non-sealed\s+|strictfp\s+)*"
                    rb"(?:class|interface|enum|record|@interface)\s", re.M)


def match_module(relpath, modules):
    for name, globs in modules.items():
        if any(fnmatch.fnmatch(relpath, g) for g in globs):
            return name
    return None


def blank_comments_strings(src):
    """Source bytes with comment and string nodes blanked (for PUB_RE only)."""
    out = bytearray(src)
    stack = [JAVA_PARSER.parse(src).root_node]
    while stack:
        n = stack.pop()
        if n.type in ("line_comment", "block_comment", "string_literal", "text_block"):
            out[n.start_byte:n.end_byte] = b" " * (n.end_byte - n.start_byte)
        else:
            stack.extend(n.children)
    return bytes(out)


def pom_info(path):
    blob = re.sub(r"<!--.*?-->", "", path.read_text(errors="replace"), flags=re.S)
    tag = lambda t, b: (re.search(r"<%s>([^<]+)</%s>" % (t, t), b) or [None, None])[1]
    parent = re.search(r"<parent>(.*?)</parent>", blob, re.S)
    body = re.sub(r"<parent>.*?</parent>", "", blob, flags=re.S)
    own = tag("artifactId", body)
    body = re.sub(r"<dependencyManagement>.*?</dependencyManagement>", "", body, flags=re.S)
    body = re.sub(r"<(build|profiles|reporting)>.*?</\1>", "", body, flags=re.S)
    deps = []
    for d in re.findall(r"<dependency>(.*?)</dependency>", body, re.S):
        d = re.sub(r"<exclusions>.*?</exclusions>", "", d, flags=re.S)
        if tag("groupId", d) in OWN_GROUPS:
            deps.append((tag("artifactId", d), tag("scope", d) or "compile"))
    return own, (tag("artifactId", parent.group(1)) if parent else None), deps


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--map", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    repo = Path(args.repo)
    mm = json.loads(Path(args.map).read_text())
    modules, ex_globs = mm["modules"], mm.get("exclude", [])
    excluded = lambda rel: any(fnmatch.fnmatch(rel, g) for g in ex_globs)

    # ---------- mapped main-source files, FQCN ownership ----------
    files = {}
    for p in sorted(repo.rglob("*.java")):
        rel = p.relative_to(repo).as_posix()
        if "/src/main/java/" not in rel or excluded(rel):
            continue
        mod = match_module(rel, modules)
        if mod is not None:
            files[rel] = mod
    owners = defaultdict(dict)        # fqcn -> {module: relpath}
    pkg_of, pkg_files = {}, defaultdict(list)
    for rel, mod in files.items():
        dotted = rel.split("/src/main/java/", 1)[1][:-len(".java")].replace("/", ".")
        owners[dotted][mod] = rel
        pkg_of[rel] = dotted.rsplit(".", 1)[0]
        pkg_files[pkg_of[rel]].append(rel)
    pkg_modules = {p: {files[f] for f in fs} for p, fs in pkg_files.items()}
    dup_fqcn = {k: sorted(v) for k, v in owners.items() if len(v) > 1}

    def resolve(name, smod):
        parts = name.split(".")
        for i in range(len(parts), 1, -1):
            own = owners.get(".".join(parts[:i]))
            if own:
                if smod in own:
                    return own[smod]
                return next(iter(own.values())) if len(own) == 1 else "AMBIG"
        return None

    # ---------- actual graph + channels in one parse pass ----------
    file_edges, sites = set(), []
    ambig_sites = wildcard_ambiguous = parse_errors = 0
    chan = Counter()
    stereo_files, plugin_ids = set(), {}
    str_fqcn_hits, forname_hits = [], []
    surface = Counter()
    for p in sorted(repo.rglob("plugin.properties")):
        rel = p.relative_to(repo).as_posix()
        mod = match_module(rel, modules)
        if mod and "/src/main/resources/" in rel:
            props = dict(l.split("=", 1) for l in p.read_text().splitlines() if "=" in l)
            plugin_ids[props["plugin.id"].strip()] = mod
            chan["pf4j_plugin_properties_files"] += 1
            chan["pf4j_plugin_class_strings"] += "plugin.class" in props

    for rel, smod in files.items():
        src = (repo / rel).read_bytes()
        refs, had_err = java_refs(src, "com")
        parse_errors += had_err
        imported_simple = set()
        for static, name, kind, line in refs:
            if kind == "import" and not name.endswith(".*"):
                segs = name.split(".")
                imported_simple.add(segs[-1])
                if static:
                    imported_simple.add(segs[-2])
            if name.endswith(".*"):
                mods = pkg_modules.get(name[:-2])
                if mods is None:      # static wildcard on a type, or a foreign package
                    dst = resolve(name[:-2], smod)
                    if dst == "AMBIG":
                        ambig_sites += 1
                    elif dst and dst != rel:
                        file_edges.add(tuple(sorted((rel, dst))))
                        if files[dst] != smod:
                            sites.append(dict(src_file=rel, src_mod=smod, dst_mod=files[dst],
                                              ref=name, kind="wildcard", dst_file=dst, line=line))
                elif smod not in mods:
                    if len(mods) == 1:
                        sites.append(dict(src_file=rel, src_mod=smod, dst_mod=next(iter(mods)),
                                          ref=name, kind="wildcard", dst_file=None, line=line))
                    else:
                        wildcard_ambiguous += 1
                continue
            dst = resolve(name, smod)
            if dst == "AMBIG":
                ambig_sites += 1
            elif dst and dst != rel:
                file_edges.add(tuple(sorted((rel, dst))))
                if files[dst] != smod:
                    sites.append(dict(src_file=rel, src_mod=smod, dst_mod=files[dst],
                                      ref=name, kind=kind, dst_file=dst, line=line))
        # same-package siblings
        names = java_simple_names(src)
        own_stems = {Path(f).stem for f in pkg_files[pkg_of[rel]] if files[f] == smod}
        for other in pkg_files[pkg_of[rel]]:
            stem = Path(other).stem
            if other == rel or stem not in names or stem in imported_simple:
                continue
            if files[other] == smod:
                file_edges.add(tuple(sorted((rel, other))))
            elif stem not in own_stems and len(owners[pkg_of[rel] + "." + stem]) == 1:
                sites.append(dict(src_file=rel, src_mod=smod, dst_mod=files[other],
                                  ref=pkg_of[rel] + "." + stem, kind="same-package",
                                  dst_file=other, line=names[stem]))

        # channels
        caps = QueryCursor(Q_CHAN).captures(JAVA_PARSER.parse(src).root_node)
        anns = [n.text.decode().rsplit(".", 1)[-1] for n in caps.get("ann", [])]
        for a in anns:
            if a == "Autowired":
                chan["spring_autowired_sites"] += 1
            elif a in ("Qualifier", "Resource", "Named"):
                chan["spring_by_name_qualifier_sites"] += 1
            elif a == "Bean":
                chan["spring_bean_methods"] += 1
            elif a == "Value":
                chan["spring_value_sites"] += 1
            elif a == "Extension":
                chan["pf4j_extension_annotations"] += 1
        if STEREOTYPES & set(anns):
            stereo_files.add(rel)
            chan["spring_stereotype_classes"] += 1
        for n in caps.get("call", []):
            t = n.text
            if t == b"getBean":
                chan["spring_getbean_sites"] += 1
            elif t in (b"getExtensions", b"getExtensionClasses"):
                chan["pf4j_host_extension_lookup_sites"] += 1
            elif t in (b"forName", b"loadClass"):
                chan["class_forname_loadclass_sites"] += 1
                forname_hits.append("%s:%d" % (rel, n.start_point[0] + 1))
        for n in caps.get("super", []):
            t = n.text.decode().split("<")[0].rsplit(".", 1)[-1]
            if t in ("BasePlugin", "Plugin"):
                chan["pf4j_plugin_classes"] += 1
            elif t == "ExtensionPoint":
                chan["pf4j_extension_point_interfaces"] += 1
        for n in caps.get("str", []):
            s = n.text.decode(errors="replace").strip('"')
            if s in plugin_ids:
                chan["plugin_id_string_literals"] += 1
                if plugin_ids[s] != smod:
                    chan["plugin_id_string_literals_cross_module"] += 1
            if re.fullmatch(r"com\.(appsmith|external)(\.\w+)+", s):
                own = owners.get(s)
                chan["string_class_name_literals" if own else "string_package_name_literals"] += 1
                str_fqcn_hits.append("%s:%d %s" % (rel, n.start_point[0] + 1, s))
                if own and smod not in own:
                    chan["string_class_name_literals_cross_module"] += 1
        surface[smod] += len(PUB_RE.findall(blank_comments_strings(src)))

    # non-Java resources naming project classes or packages
    res_hits = []
    for p in sorted(repo.rglob("*")):
        rel = p.relative_to(repo).as_posix()
        if "/src/main/resources/" not in rel or not p.is_file() or excluded(rel):
            continue
        if match_module(rel, modules) is None:
            continue
        if "/META-INF/services/" in rel:
            chan["meta_inf_services_files"] += 1
        if rel.endswith(("spring.factories", ".imports")):
            chan["spring_factories_or_imports_files"] += 1
        if p.suffix in (".properties", ".xml", ".yml", ".yaml", ".factories", ".imports"):
            n = len(re.findall(r"com\.(?:appsmith|external)(?:\.\w+)+", p.read_text(errors="replace")))
            if n and p.name != "plugin.properties":
                res_hits.append((rel, n))
                chan["resource_class_or_package_name_strings"] += n
    for k in ("spring_autowired_sites", "spring_by_name_qualifier_sites", "spring_bean_methods",
              "spring_value_sites", "spring_stereotype_classes", "spring_getbean_sites",
              "pf4j_extension_annotations", "pf4j_plugin_classes", "pf4j_plugin_properties_files",
              "pf4j_plugin_class_strings", "pf4j_extension_point_interfaces",
              "pf4j_host_extension_lookup_sites", "class_forname_loadclass_sites",
              "string_class_name_literals", "string_class_name_literals_cross_module",
              "string_package_name_literals", "plugin_id_string_literals",
              "plugin_id_string_literals_cross_module", "meta_inf_services_files",
              "spring_factories_or_imports_files", "resource_class_or_package_name_strings"):
        chan.setdefault(k, 0)          # zero is a value
    chan["spring_di_by_type_cross_module_sites"] = sum(
        1 for s in sites if s["dst_file"] in stereo_files)

    medges = Counter((s["src_mod"], s["dst_mod"]) for s in sites)
    edge_set = set(medges)
    mods = sorted(modules)

    # ---------- declared graph (poms, with <parent> inheritance) ----------
    poms = {}
    for p in sorted(repo.rglob("pom.xml")):
        rel = p.relative_to(repo).as_posix()
        if rel.startswith("app/server/") and not excluded(rel):
            own, parent, deps = pom_info(p)
            poms[own] = dict(path=rel, parent=parent, deps=deps,
                             module=match_module(rel, modules))
    art_to_mod = {a: i["module"] for a, i in poms.items() if i["module"]}
    declared, declared_test, unresolved = set(), set(), set()
    for art, info in poms.items():
        if not info["module"]:
            continue
        chain, cur = [], art
        while cur in poms:
            chain.append(cur)
            cur = poms[cur]["parent"]
        for a in chain:
            for dep, scope in poms[a]["deps"]:
                dmod = art_to_mod.get(dep)
                if dmod is None:
                    unresolved.add(dep)
                elif dmod != info["module"]:
                    (declared_test if scope == "test" else declared).add((info["module"], dmod))
    declared_test -= declared

    # ---------- graph health (definitions as in keycloak_graph.py) ----------
    fan_out = {m: len({d for (s, d) in edge_set if s == m}) for m in mods}
    fan_in = {m: len({s for (s, d) in edge_set if d == m}) for m in mods}
    adj = defaultdict(set)
    for s, d in edge_set:
        adj[s].add(d)
    reach = {m: set() for m in mods}
    for m in mods:                    # 29 nodes: plain DFS reachability
        stack = list(adj[m])
        while stack:
            v = stack.pop()
            if v not in reach[m]:
                reach[m].add(v)
                stack.extend(adj[v])
    cycles = sorted({tuple(sorted({m} | {v for v in reach[m] if m in reach[v]}))
                     for m in mods if m in reach[m]})
    q = None
    if file_edges:
        deg = Counter()
        for a, b in file_edges:
            deg[a] += 1
            deg[b] += 1
        e_in, d_c = Counter(), Counter()
        for a, b in file_edges:
            if files[a] == files[b]:
                e_in[files[a]] += 1
        for f, n in deg.items():
            d_c[files[f]] += n
        m_e = len(file_edges)
        q = round(sum(e_in[m] / m_e - (d_c[m] / (2 * m_e)) ** 2 for m in mods), 4)
    inst = {m: (round(fan_out[m] / (fan_in[m] + fan_out[m]), 4)
                if fan_in[m] + fan_out[m] else None) for m in mods}
    inst_vals = [v for v in inst.values() if v is not None]

    violations = sorted(edge_set - declared)
    closure = {m: {d for (s, d) in declared if s == m} for m in mods}
    changed = True
    while changed:
        changed = False
        for s in mods:
            new = set().union(*(closure[d] for d in closure[s])) - closure[s] - {s} if closure[s] else set()
            if new:
                closure[s] |= new
                changed = True
    surf_vals = [surface[m] for m in mods]
    contract_sites = sum(1 for s in sites if s["dst_mod"] in CONTRACT_TIER)

    report = {
        "repo": "appsmithorg/appsmith",
        "url": "https://github.com/appsmithorg/appsmith.git",
        "sha": mm["sha"], "clone_date": mm["clone_date"],
        "parser": "tree-sitter 0.26.1, tree-sitter-language-pack 1.25.2 (java)",
        "files_mapped": len(files),
        "files_with_parse_errors": parse_errors,
        "modules": mods,
        "poms_parsed": len(poms),
        "declared_edges": sorted(declared),
        "declared_test_only_edges": sorted(declared_test),
        "declared_unresolved_artifacts": sorted(unresolved),
        "actual_edges": [{"from": s, "to": d, "sites": n} for (s, d), n in sorted(medges.items())],
        "violations": violations,
        "violations_transitive_variant": sorted((s, d) for (s, d) in violations if d not in closure[s]),
        "declared_unused_edges": sorted(declared - edge_set),
        "fan_in": fan_in, "fan_out": fan_out,
        "fan_in_median": statistics.median(fan_in.values()),
        "fan_out_median": statistics.median(fan_out.values()),
        "fan_in_max": max(fan_in.values()), "fan_out_max": max(fan_out.values()),
        "instability": inst,
        "instability_mean": round(sum(inst_vals) / len(inst_vals), 4) if inst_vals else None,
        "cycles": [list(c) for c in cycles],
        "newman_q": q,
        "file_graph_edges_undirected": len(file_edges),
        "dependency_attraction": round(max(fan_in.values()) / len(mods), 4),
        "public_surface": dict(sorted(surface.items())),
        "complexity_concentration": round(max(surf_vals) / (sum(surf_vals) / len(mods)), 4),
        "contract_tier": list(CONTRACT_TIER),
        "cross_module_sites_total": len(sites),
        "cross_module_sites_into_contract_tier": contract_sites,
        "api_boundary_ratio": round(contract_sites / len(sites), 4) if sites else None,
        "duplicate_fqcn_across_modules": dup_fqcn,
        "ambiguous_sites_dropped": ambig_sites,
        "wildcard_ambiguous_sites_dropped": wildcard_ambiguous,
        "site_kind_counts": dict(Counter(s["kind"] for s in sites)),
        "channels": dict(sorted(chan.items())),
        "channel_evidence": {"string_literals": str_fqcn_hits, "forname_loadclass": forname_hits,
                             "resources": res_hits, "plugin_ids": plugin_ids},
        "cross_module_sites": sites,
    }
    Path(args.out).write_text(json.dumps(report, indent=1))
    skip = ("cross_module_sites", "channel_evidence", "fan_in", "fan_out", "instability",
            "modules", "declared_edges", "public_surface")
    print(json.dumps({k: v for k, v in report.items() if k not in skip}, indent=1))
    print("declared:", len(declared), "actual:", len(edge_set), "violations:", len(violations),
          "unused:", len(declared - edge_set))


if __name__ == "__main__":
    main()
