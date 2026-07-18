#!/usr/bin/env python3
"""keycloak/keycloak: declared (Maven pom) + actual (source import) module graphs.

Adaptation of scripts/jvm_import_graph.py for Keycloak's layout, where every
Maven module tree has its own nested `src/main/java` root and Java packages
(e.g. org.keycloak.models) are deliberately SPLIT ACROSS module trees
(server-spi / server-spi-private / model). Deltas from jvm_import_graph.py,
all logged here:

1. Source roots: any path segment `/src/main/java/`; FQCN derived from the
   path suffix after it. Exclude globs from the module map are applied.
2. Declared graph: every mapped pom.xml's <dependency> entries on
   groupId org.keycloak (incl. ${project.groupId}), collapsed from leaf
   artifactId to the 19 top-level module trees; <scope>test</scope> edges
   are kept OUT of the main declared graph (recorded separately) because
   they are not on the main compile classpath.
3. SPI channel: META-INF/services/* files under src/main/resources are
   parsed as declared SPI edges (provider module -> module owning the
   service interface FQCN). Reported as a separate channel, never merged
   into the declared or actual edge sets.
4. Same-package cross-module references: Java needs no import inside a
   package, and Keycloak splits packages across modules, so a word-boundary
   scan over same-package siblings CAN create inter-module edges here
   (unlike the jvm_import_graph.py assumption). They are added to the
   actual graph as reference sites tagged kind=same-package.
5. Wildcard imports (import org.keycloak.x.*): resolved at package level;
   if the package maps to exactly one module, a module edge site is added
   (kind=wildcard); ambiguous packages are counted, not guessed.
6. Duplicate FQCNs across modules are counted and dropped from resolution
   (ambiguous), never guessed.

Usage:
  python3 scripts/keycloak_graph.py --repo workdir/keycloak \
      --map data/module-maps/keycloak.json --out data/raw/keycloak/graph.json
"""
import argparse
import fnmatch
import json
import re
import statistics
import sys
from collections import defaultdict
from pathlib import Path

IMPORT_RE = re.compile(r"^\s*import\s+(?:static\s+)?([\w.]+(?:\.\*)?)\s*;", re.M)
BASE = "org.keycloak"


def match_module(relpath, modules):
    for name, globs in modules.items():
        for g in globs:
            if fnmatch.fnmatch(relpath, g):
                return name
    return None


def excluded(relpath, ex_globs):
    for g in ex_globs:
        if fnmatch.fnmatch(relpath, g):
            return True
    return False


def strip_comments(src):
    src = re.sub(r"/\*.*?\*/", " ", src, flags=re.S)
    src = re.sub(r"//[^\n]*", " ", src)
    src = re.sub(r'"(?:\\.|[^"\\])*"', '""', src)
    return src


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--map", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    repo = Path(args.repo)
    mm = json.loads(Path(args.map).read_text())
    modules = mm["modules"]
    ex_globs = mm.get("exclude", [])

    # ---------- collect mapped main-source files ----------
    files = {}   # relpath -> module
    for p in sorted(repo.rglob("*.java")):
        rel = p.relative_to(repo).as_posix()
        if "/src/main/java/" not in rel:
            continue
        if excluded(rel, ex_globs):
            continue
        mod = match_module(rel, modules)
        if mod is not None:
            files[rel] = mod

    # FQCN map (top-level type name == file name in Java)
    fqcn = {}          # dotted -> relpath (unambiguous only)
    dup_fqcn = defaultdict(list)
    pkg_of = {}        # relpath -> package
    pkg_modules = defaultdict(set)  # package -> set(modules)
    pkg_files = defaultdict(list)   # package -> [relpath]
    for rel in files:
        suffix = rel.split("/src/main/java/", 1)[1]
        dotted = suffix[:-len(".java")].replace("/", ".")
        dup_fqcn[dotted].append(rel)
        pkg = dotted.rsplit(".", 1)[0]
        pkg_of[rel] = pkg
        pkg_modules[pkg].add(files[rel])
        pkg_files[pkg].append(rel)
    ambiguous_fqcn = {k: v for k, v in dup_fqcn.items() if len(v) > 1}
    for k, v in dup_fqcn.items():
        if len(v) == 1:
            fqcn[k] = v[0]

    def resolve(imp):
        parts = imp.split(".")
        for i in range(len(parts), 1, -1):
            cand = ".".join(parts[:i])
            if cand.endswith(".*"):
                continue
            if cand in fqcn:
                return fqcn[cand]
            if cand in ambiguous_fqcn:
                return "AMBIG"
        return None

    # ---------- actual graph ----------
    file_edges = set()          # undirected file pairs for newman_q
    sites = []                  # dicts: src_file, src_mod, dst_mod, ref, kind, dst_file
    ambig_import_sites = 0
    wildcard_ambiguous = 0
    for rel in files:
        text = (repo / rel).read_text(errors="replace")
        smod = files[rel]
        for imp in IMPORT_RE.findall(text):
            if not (imp == BASE or imp.startswith(BASE + ".")):
                continue
            if imp.endswith(".*"):
                pkg = imp[:-2]
                mods = pkg_modules.get(pkg, set())
                if len(mods) == 1:
                    dmod = next(iter(mods))
                    if dmod != smod:
                        sites.append(dict(src_file=rel, src_mod=smod, dst_mod=dmod,
                                          ref=imp, kind="wildcard", dst_file=None))
                elif len(mods) > 1:
                    wildcard_ambiguous += 1
                continue
            dst = resolve(imp)
            if dst == "AMBIG":
                ambig_import_sites += 1
                continue
            if dst and dst != rel:
                file_edges.add(tuple(sorted((rel, dst))))
                if files[dst] != smod:
                    sites.append(dict(src_file=rel, src_mod=smod, dst_mod=files[dst],
                                      ref=imp, kind="import", dst_file=dst))
        # same-package sibling references (no import needed in Java);
        # packages are split across modules in Keycloak, so this CAN create
        # inter-module edges. Guard (JLS 7.5.1): an explicit single-type
        # import of a DIFFERENT FQCN with the same simple name shadows the
        # package member, so such sibling names are skipped.
        imported_simple = {imp.rsplit(".", 1)[1] for imp in
                           re.findall(r"^\s*import\s+(?:static\s+)?([\w.]+)\s*;", text, re.M)
                           if "." in imp}
        body = None
        mypkg = pkg_of[rel]
        for other in pkg_files[mypkg]:
            if other == rel:
                continue
            if body is None:
                body = strip_comments(text)
            cname = Path(other).stem
            if cname == "package-info" or cname not in body:
                continue
            if cname in imported_simple:
                # a same-named type was explicitly imported; unless that
                # import is the sibling's own FQCN (redundant same-package
                # import), the sibling is shadowed -> skip
                imp_match = [i for i in re.findall(r"^\s*import\s+(?:static\s+)?([\w.]+)\s*;", text, re.M)
                             if i.rsplit(".", 1)[1] == cname]
                if not any(i == mypkg + "." + cname for i in imp_match):
                    continue
            if re.search(r"\b%s\b" % re.escape(cname), body):
                file_edges.add(tuple(sorted((rel, other))))
                if files[other] != smod:
                    sites.append(dict(src_file=rel, src_mod=smod, dst_mod=files[other],
                                      ref=mypkg + "." + cname, kind="same-package",
                                      dst_file=other))

    medges = defaultdict(int)   # (src_mod, dst_mod) -> site count
    for s in sites:
        medges[(s["src_mod"], s["dst_mod"])] += 1

    # ---------- declared graph from poms ----------
    art_to_tree = {}
    pom_deps = []               # (tree, dep_artifactId, scope)
    dep_re = re.compile(r"<dependency>(.*?)</dependency>", re.S)
    tag = lambda t, blob: (re.search(r"<%s>([^<]+)</%s>" % (t, t), blob) or [None, None])[1]
    poms = []
    for p in sorted(repo.rglob("pom.xml")):
        rel = p.relative_to(repo).as_posix()
        if excluded(rel, ex_globs):
            continue
        tree = match_module(rel, modules)
        if tree is None:
            continue
        poms.append(rel)
        blob = p.read_text(errors="replace")
        # own artifactId = first <artifactId> outside <parent>
        noparent = re.sub(r"<parent>.*?</parent>", "", blob, flags=re.S)
        own = tag("artifactId", noparent)
        if own:
            art_to_tree[own] = tree
        for dblob in dep_re.findall(blob):
            gid = tag("groupId", dblob)
            if gid not in ("org.keycloak", "${project.groupId}"):
                continue
            aid = tag("artifactId", dblob)
            scope = tag("scope", dblob) or "compile"
            pom_deps.append((tree, aid, scope))

    # profile-selected crypto artifact property (root pom lines 1861/1873):
    # ${keycloak.crypto.artifactId} -> keycloak-crypto-default | -fips1402,
    # both leaves of the crypto tree.
    art_to_tree["${keycloak.crypto.artifactId}"] = "crypto"
    declared = set()            # tree-level, main (non-test) scope
    declared_test = set()
    declared_unresolved = sorted({a for (_, a, _) in pom_deps if a not in art_to_tree})
    for tree, aid, scope in pom_deps:
        dtree = art_to_tree.get(aid)
        if dtree is None or dtree == tree:
            continue
        (declared_test if scope == "test" else declared).add((tree, dtree))
    declared_test -= declared

    # ---------- SPI services channel ----------
    spi_edges = defaultdict(int)      # (provider_mod, iface_mod) -> registration lines
    spi_files = 0
    spi_lines = 0
    spi_iface_unmapped = 0
    for p in sorted(repo.rglob("*")):
        rel = p.relative_to(repo).as_posix()
        if "/src/main/resources/META-INF/services/" not in rel or not p.is_file():
            continue
        if excluded(rel, ex_globs):
            continue
        pmod = match_module(rel, modules)
        if pmod is None:
            continue
        spi_files += 1
        iface = rel.rsplit("/", 1)[1]
        target = fqcn.get(iface)
        imod = files[target] if target else None
        n = 0
        for line in p.read_text(errors="replace").splitlines():
            line = line.split("#", 1)[0].strip()
            if line:
                n += 1
        spi_lines += n
        if imod is None:
            spi_iface_unmapped += 1
        elif imod != pmod:
            spi_edges[(pmod, imod)] += n

    # ---------- graph health ----------
    mods = sorted(modules.keys())
    edge_set = set(medges.keys())
    fan_out = {m: len({d for (s, d) in edge_set if s == m}) for m in mods}
    fan_in = {m: len({s for (s, d) in edge_set if d == m}) for m in mods}

    adj = defaultdict(set)
    for (s, d) in edge_set:
        adj[s].add(d)
    index, low, onstk, stk, sccs = {}, {}, set(), [], []
    counter = [0]

    def tarjan(v):
        index[v] = low[v] = counter[0]
        counter[0] += 1
        stk.append(v)
        onstk.add(v)
        for w in adj[v]:
            if w not in index:
                tarjan(w)
                low[v] = min(low[v], low[w])
            elif w in onstk:
                low[v] = min(low[v], index[w])
        if low[v] == index[v]:
            comp = []
            while True:
                w = stk.pop()
                onstk.discard(w)
                comp.append(w)
                if w == v:
                    break
            sccs.append(comp)

    sys.setrecursionlimit(10000)
    for v in mods:
        if v not in index:
            tarjan(v)
    cycles = [sorted(c) for c in sccs if len(c) > 1]

    # newman_q on undirected file graph under module partition
    m_edges = len(file_edges)
    q = None
    if m_edges:
        deg = defaultdict(int)
        for a, b in file_edges:
            deg[a] += 1
            deg[b] += 1
        q = 0.0
        for mod in mods:
            e_in = sum(1 for a, b in file_edges if files[a] == mod and files[b] == mod)
            d_c = sum(deg[f] for f, fm in files.items() if fm == mod)
            q += e_in / m_edges - (d_c / (2 * m_edges)) ** 2
        q = round(q, 4)

    inst = {}
    for m in mods:
        ce, ca = fan_out[m], fan_in[m]
        inst[m] = round(ce / (ca + ce), 4) if (ca + ce) else None
    inst_vals = [v for v in inst.values() if v is not None]

    # violations vs DIRECT declared graph (+ transitive variant for caveats)
    violations = sorted(edge_set - declared)
    closure = {m: set() for m in mods}
    for (s, d) in declared:
        closure[s].add(d)
    changed = True
    while changed:
        changed = False
        for s in mods:
            for d in list(closure[s]):
                new = closure[d] - closure[s] - {s}
                if new:
                    closure[s] |= new
                    changed = True
    violations_transitive = sorted((s, d) for (s, d) in violations if d not in closure[s])
    declared_unused = sorted(declared - edge_set)

    # public surface: public top-level types per module (Java visibility)
    PUB_RE = re.compile(r"^public\s+(?:final\s+|abstract\s+|sealed\s+|non-sealed\s+|strictfp\s+)*(?:class|interface|enum|record|@interface)\s", re.M)
    surface = defaultdict(int)
    for rel, mod in files.items():
        text = strip_comments((repo / rel).read_text(errors="replace"))
        surface[mod] += len(PUB_RE.findall(text))

    report = {
        "files_mapped": len(files),
        "modules": mods,
        "declared_edges": sorted(declared),
        "declared_test_only_edges": sorted(declared_test),
        "declared_unresolved_artifacts": declared_unresolved,
        "poms_parsed": len(poms),
        "actual_edges": [
            {"from": s, "to": d, "sites": n} for (s, d), n in sorted(medges.items())
        ],
        "violations": violations,
        "violations_transitive_variant": violations_transitive,
        "declared_unused_edges": declared_unused,
        "spi_channel": {
            "files": spi_files,
            "registration_lines": spi_lines,
            "iface_unmapped_files": spi_iface_unmapped,
            "edges": [{"from": s, "to": d, "registrations": n}
                      for (s, d), n in sorted(spi_edges.items())],
        },
        "fan_in": fan_in,
        "fan_out": fan_out,
        "fan_in_median": statistics.median([fan_in[m] for m in mods]),
        "fan_out_median": statistics.median([fan_out[m] for m in mods]),
        "fan_in_max": max(fan_in.values()),
        "fan_out_max": max(fan_out.values()),
        "instability": inst,
        "instability_mean": round(sum(inst_vals) / len(inst_vals), 4) if inst_vals else None,
        "cycles": cycles,
        "newman_q": q,
        "file_graph_edges_undirected": m_edges,
        "public_surface": dict(sorted(surface.items())),
        "ambiguous_fqcn_count": len(ambiguous_fqcn),
        "ambiguous_import_sites_dropped": ambig_import_sites,
        "wildcard_ambiguous_sites_dropped": wildcard_ambiguous,
        "site_kind_counts": {
            k: sum(1 for s in sites if s["kind"] == k)
            for k in ("import", "same-package", "wildcard")
        },
        "cross_module_sites": sites,
    }
    Path(args.out).write_text(json.dumps(report, indent=1))
    # console summary
    print(json.dumps({k: report[k] for k in (
        "files_mapped", "poms_parsed", "fan_in_median", "fan_out_median",
        "instability_mean", "newman_q", "ambiguous_fqcn_count",
        "site_kind_counts")}, indent=1))
    print("declared:", len(declared), "actual:", len(edge_set),
          "violations:", len(violations), "(transitive-variant:",
          len(violations_transitive), ") unused:", len(declared_unused),
          "cycles:", len(cycles))


if __name__ == "__main__":
    main()
