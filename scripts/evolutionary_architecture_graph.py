#!/usr/bin/env python3.13
"""Per-chapter module-graph extraction for evolutionary-architecture-by-example.

Repo: https://github.com/evolutionary-architecture/evolutionary-architecture-by-example
Pinned SHA: 04c3f717d96f505d8355fac517c780904982d5bd  (cloned 2026-07-17)

The repo implements ONE system (Fitnet) at four increasing designed-modularity
stages (Chapter-1..Chapter-4). Each chapter is measured as its own system with
its own module map (data/module-maps/evolutionary-architecture-ch<N>.json).

The SAME instrument runs on every chapter (monotonicity calibration requires an
identical instrument across stages):
  - actual graph: C# type-reference scan. Declared types are indexed per file
    (comments/strings stripped before reference matching); a reference site is a
    word-boundary occurrence of a type declared in another module's file.
    Ambiguous type names (declared in >1 module) are resolved via the referencing
    file's using directives + namespace prefix; unresolvable occurrences are
    dropped and counted.
  - declared graph: per-chapter constant below (Ch1: NetArchTest architecture
    tests; Ch2-4: csproj ProjectReference/PackageReference collapsed to module
    level). Justification in data/module-maps/evolutionary-architecture-ch<N>.md.
  - newman_q: file-level undirected deduped reference graph, module partition.
  - api_boundary_ratio: over domain-module pairs only (Common shared-kernel and
    Host composition-root edges excluded); declared surface = IntegrationEvents
    projects (Ch2-4) / types under */Events/* folders or *IntegrationEvent* in
    Ch1 (the events-only integration rule of the architecture tests).

Run from lab root:  python3.13 scripts/evolutionary_architecture_graph.py
Outputs: data/raw/evolutionary-architecture/chapter-<N>/graph.json
"""

from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import networkx as nx

REPO = Path("workdir/evolutionary-architecture")
MAPS = Path("data/module-maps")
OUT = Path("data/raw/evolutionary-architecture")

CHAPTERS = {
    1: {
        "map": "evolutionary-architecture-ch1.json",
        # Declared graph = NetArchTest rules in Fitnet.ArchitectureTests +
        # documented shared-kernel/composition-root conventions:
        #   Passes -> Contracts allowed events-only; Offers -> Passes events-only;
        #   Contracts and Reports -> no domain module; all -> Common; Host -> all.
        "declared_edges": [
            ["Passes", "Contracts"], ["Offers", "Passes"],
            ["Contracts", "Common"], ["Offers", "Common"], ["Passes", "Common"],
            ["Reports", "Common"],
            ["Host", "Contracts"], ["Host", "Offers"], ["Host", "Passes"],
            ["Host", "Reports"], ["Host", "Common"],
        ],
        # events-only refinement applies to these ordered pairs (Ch1 arch tests)
        "events_only_pairs": [["Passes", "Contracts"], ["Offers", "Passes"]],
    },
    2: {
        "map": "evolutionary-architecture-ch2.json",
        # Declared graph = csproj ProjectReference collapsed to module level
        # (parsed by this script; constant kept for the violation baseline).
        "declared_edges": None,  # derived from csproj parse
        "events_only_pairs": [],
    },
    3: {
        "map": "evolutionary-architecture-ch3.json",
        "declared_edges": None,
        "events_only_pairs": [],
    },
    4: {
        "map": "evolutionary-architecture-ch4.json",
        "declared_edges": None,
        "events_only_pairs": [],
    },
}

TYPE_DECL = re.compile(
    r"\b(?:class|interface|enum|struct|record(?:\s+(?:class|struct))?)\s+([A-Z]\w*)"
)
PUBLIC_TYPE = re.compile(
    r"\bpublic\s+(?:sealed\s+|abstract\s+|static\s+|partial\s+|readonly\s+)*"
    r"(?:class|interface|enum|struct|record(?:\s+(?:class|struct))?)\s+([A-Z]\w*)"
)
USING = re.compile(r"^\s*(?:global\s+)?using\s+(?:static\s+)?([\w.]+)\s*;", re.M)
NAMESPACE = re.compile(r"^\s*namespace\s+([\w.]+)", re.M)

# generic identifiers that are also C# type names we might index; none expected,
# but guard against single-letter / framework-colliding names
STOPLIST = {"Task", "Action", "Func", "Module", "Program"}


def strip_code(text: str) -> str:
    """Remove comments and string literals (keeps line structure)."""
    # order matters: verbatim/raw strings, normal strings, chars, comments
    text = re.sub(r'@"(?:[^"]|"")*"', '""', text, flags=re.S)
    text = re.sub(r'"""[\s\S]*?"""', '""', text)
    text = re.sub(r'"(?:\\.|[^"\\\n])*"', '""', text)
    text = re.sub(r"'(?:\\.|[^'\\\n])'", "''", text)
    text = re.sub(r"//[^\n]*", "", text)
    text = re.sub(r"/\*[\s\S]*?\*/", lambda m: "\n" * m.group(0).count("\n"), text)
    return text


def match_glob(rel: str, pattern: str) -> bool:
    if pattern.endswith("/**"):
        return rel.startswith(pattern[:-3] + "/")
    if pattern.startswith("**/") and pattern.endswith("/**"):
        return f"/{pattern[3:-3]}/" in f"/{rel}"
    import fnmatch
    return fnmatch.fnmatch(rel, pattern)


def excluded(rel: str, excludes: list[str]) -> bool:
    for pat in excludes:
        if pat.startswith("**/") and pat.endswith("/**"):
            seg = pat[3:-3]
            parts = rel.split("/")
            if any(
                fnmatch_seg(p, seg) for p in parts[:-1]
            ):
                return True
        elif match_glob(rel, pat):
            return True
    return False


def fnmatch_seg(part: str, seg: str) -> bool:
    import fnmatch
    return fnmatch.fnmatch(part, seg)


def module_of(rel: str, modmap: dict) -> str | None:
    for mod, globs in modmap["modules"].items():
        for g in globs:
            if match_glob(rel, g):
                return mod
    return None


def parse_csproj_declared(chapter_dir: Path, modmap: dict) -> tuple[set, dict]:
    """Module-level declared edges from ProjectReference + internal PackageReference."""
    edges = set()
    proj_edges = defaultdict(set)
    for csproj in chapter_dir.rglob("*.csproj"):
        rel = csproj.relative_to(REPO).as_posix()
        if excluded(rel, modmap["exclude"]):
            continue
        src_mod = module_of(rel, modmap)
        if src_mod is None:
            continue
        text = csproj.read_text(encoding="utf-8-sig", errors="replace")
        for m in re.finditer(r'<ProjectReference\s+Include="([^"]+)"', text):
            target = (csproj.parent / m.group(1).replace("\\", "/")).resolve()
            try:
                trel = target.relative_to(REPO.resolve()).as_posix()
            except ValueError:
                continue
            dst_mod = module_of(trel, modmap)
            if dst_mod and dst_mod != src_mod:
                edges.add((src_mod, dst_mod))
                proj_edges[f"{src_mod}->{dst_mod}"].add(
                    f"{rel} -> {trel}"
                )
        # internal NuGet packages (Ch3/4): EvolutionaryArchitecture.Fitnet.* packages
        for m in re.finditer(
            r'<PackageReference\s+Include="(EvolutionaryArchitecture\.Fitnet\.[\w.]+)"', text,
            re.IGNORECASE,
        ):
            pkg = m.group(1).lower()
            dst_mod = None
            if ".common" in pkg:
                dst_mod = "Common"
            elif ".contracts" in pkg:
                dst_mod = "Contracts"
            elif ".passes" in pkg:
                dst_mod = "Passes"
            elif ".offers" in pkg:
                dst_mod = "Offers"
            if dst_mod and dst_mod != src_mod:
                edges.add((src_mod, dst_mod))
                proj_edges[f"{src_mod}->{dst_mod}"].add(f"{rel} -> pkg:{pkg}")
    return edges, {k: sorted(v) for k, v in proj_edges.items()}


def analyze(ch: int, cfg: dict) -> dict:
    modmap = json.loads((MAPS / cfg["map"]).read_text())
    chapter_prefix = next(iter(modmap["modules"].values()))[0].split("/")[0]
    chapter_dir = REPO / chapter_prefix

    # ---- collect files
    files: dict[str, str] = {}
    for f in chapter_dir.rglob("*.cs"):
        rel = f.relative_to(REPO).as_posix()
        if excluded(rel, modmap["exclude"]):
            continue
        mod = module_of(rel, modmap)
        if mod is None:
            continue
        files[rel] = mod

    # ---- index declared types per file
    decl_by_type: dict[str, set[tuple[str, str]]] = defaultdict(set)  # type -> {(file, ns)}
    file_ns: dict[str, str] = {}
    public_types: dict[str, set[str]] = defaultdict(set)  # module -> public type names
    stripped: dict[str, str] = {}
    for rel, mod in files.items():
        text = (REPO / rel).read_text(encoding="utf-8-sig", errors="replace")
        code = strip_code(text)
        stripped[rel] = code
        ns = NAMESPACE.search(code)
        file_ns[rel] = ns.group(1) if ns else ""
        for t in TYPE_DECL.findall(code):
            if t not in STOPLIST:
                decl_by_type[t].add((rel, file_ns[rel]))
        for t in PUBLIC_TYPE.findall(code):
            if t not in STOPLIST:
                public_types[mod].add(t)

    # ---- reference sites
    sites = []           # dicts: file,line,src,dst,type,target_file (kind=type)
    usings_by_file: dict[str, set[str]] = {}
    ambiguous_dropped = 0
    file_edges = set()   # undirected file pairs (all, incl. intra-module)
    for rel, mod in files.items():
        code = stripped[rel]
        usings = set(USING.findall((REPO / rel).read_text(encoding="utf-8-sig", errors="replace")))
        usings_by_file[rel] = usings
        own_ns = file_ns[rel]
        lines = code.split("\n")
        seen_types = set()
        for t, declsites in decl_by_type.items():
            # skip types declared in this same file only
            ext = {(f2, ns2) for (f2, ns2) in declsites if f2 != rel}
            if not ext:
                continue
            pat = re.compile(r"\b" + re.escape(t) + r"\b")
            for ln, line in enumerate(lines, 1):
                if not pat.search(line):
                    continue
                # skip the declaration line of the type itself
                if TYPE_DECL.search(line) and t in TYPE_DECL.findall(line):
                    continue
                # resolve target
                cands = ext
                if len({f2 for f2, _ in cands}) > 1:
                    # prefer same-namespace-prefix or imported namespaces
                    pref = {
                        (f2, ns2) for (f2, ns2) in cands
                        if ns2 == own_ns or ns2 in usings
                        or any(u.startswith(ns2 + ".") or ns2.startswith(u) for u in usings | {own_ns})
                    }
                    if pref:
                        cands = pref
                mods_c = {files[f2] for f2, _ in cands}
                if len(mods_c) > 1:
                    # still ambiguous across modules -> prefer own module, else drop
                    own = {(f2, ns2) for (f2, ns2) in cands if files[f2] == mod}
                    if own:
                        cands = own
                        mods_c = {mod}
                    else:
                        ambiguous_dropped += 1
                        continue
                tf, _ = sorted(cands)[0]
                dst = files[tf]
                file_edges.add(tuple(sorted((rel, tf))))
                if dst != mod:
                    key = (rel, t, dst)
                    if key in seen_types:
                        continue  # one site per (file,type,dst-module): dedupe noise
                    seen_types.add(key)
                    sites.append({
                        "file": rel, "line": ln, "src": mod, "dst": dst,
                        "type": t, "target_file": tf,
                    })
                break  # first occurrence per type per file is enough for a site

    # ---- using-directive edges (composition-root wiring via extension methods
    # is invisible to the type scan; a using of another module's namespace is a
    # compile-checked reference). kind=using sites are module-level evidence only:
    # excluded from the file graph, ABR and ISI pools.
    ns_exact: dict[str, set[str]] = defaultdict(set)   # namespace -> modules declaring it
    ns_desc: dict[str, set[str]] = defaultdict(set)    # namespace prefix -> modules below it
    for f2, ns in file_ns.items():
        if not ns:
            continue
        ns_exact[ns].add(files[f2])
        parts = ns.split(".")
        for i in range(1, len(parts) + 1):
            ns_desc[".".join(parts[:i])].add(files[f2])

    def resolve_using(u: str, own_ns: str) -> set[str] | None:
        """C#-style: absolute first, then relative against enclosing namespace
        ancestors (innermost first). Exact namespace match preferred; descendant
        namespaces accepted as weaker evidence."""
        candidates = [u]
        anc = own_ns.split(".") if own_ns else []
        for i in range(len(anc), 0, -1):
            candidates.append(".".join(anc[:i]) + "." + u)
        # exact pass
        for c in candidates:
            if c in ns_exact:
                return ns_exact[c]
        # descendant pass
        for c in candidates:
            if c in ns_desc:
                return ns_desc[c]
        return None

    using_sites = []
    for rel, mod in files.items():
        for u in usings_by_file.get(rel, ()):
            mods = resolve_using(u, file_ns.get(rel, ""))
            if mods is None:
                continue
            for m2 in sorted(mods):
                if m2 != mod:
                    using_sites.append(
                        {"file": rel, "src": mod, "dst": m2, "using": u}
                    )

    # ---- module graph (type-resolved + using-directive edges)
    medges = sorted(
        {(s["src"], s["dst"]) for s in sites}
        | {(s["src"], s["dst"]) for s in using_sites}
    )
    G = nx.DiGraph()
    G.add_nodes_from(modmap["modules"].keys())
    G.add_edges_from(medges)

    # declared graph
    if cfg["declared_edges"] is None:
        declared, proj_evidence = parse_csproj_declared(chapter_dir, modmap)
    else:
        declared = {tuple(e) for e in cfg["declared_edges"]}
        proj_evidence = {}
    violations = [e for e in medges if e not in declared]
    unused = [e for e in sorted(declared) if e not in set(medges)]

    # events-only refinement (Ch1): sites on allowed pairs whose target type is
    # not an integration-event type
    def is_event_type(t: str, tf: str) -> bool:
        return t.endswith("Event") or "/Events/" in tf or "IntegrationEvents" in tf

    eventsonly_breaches = [
        s for s in sites
        if [s["src"], s["dst"]] in cfg["events_only_pairs"]
        and not is_event_type(s["type"], s["target_file"])
    ]

    # ---- graph health
    sccs = [c for c in nx.strongly_connected_components(G) if len(c) > 1]
    fan_in = {m: G.in_degree(m) for m in G.nodes}
    fan_out = {m: G.out_degree(m) for m in G.nodes}
    import statistics
    inst = []
    for m in G.nodes:
        ca, ce = fan_in[m], fan_out[m]
        if ca + ce:
            inst.append(ce / (ca + ce))
    n_mod = len(G.nodes)
    attraction = max(fan_in.values()) / n_mod if n_mod else 0.0

    # newman q on file graph
    FG = nx.Graph()
    FG.add_nodes_from(files.keys())
    FG.add_edges_from(file_edges)
    partition = defaultdict(set)
    for f2, m in files.items():
        partition[m].add(f2)
    newman_q = nx.community.modularity(FG, partition.values()) if FG.number_of_edges() else None

    # sensitivity: Q on domain modules only (shared kernel Common and Host
    # composition root excluded; base-class coupling to Common otherwise
    # dominates the partition quality in the DDD chapter)
    domain_mods = [m for m in modmap["modules"] if m not in ("Common", modmap.get("residual"))]
    dfiles = {f2 for f2, m in files.items() if m in domain_mods}
    DFG = nx.Graph()
    DFG.add_nodes_from(dfiles)
    DFG.add_edges_from([e for e in file_edges if e[0] in dfiles and e[1] in dfiles])
    dpartition = [set(p) & dfiles for p in partition.values()]
    dpartition = [p for p in dpartition if p]
    newman_q_domain = (
        nx.community.modularity(DFG, dpartition) if DFG.number_of_edges() else None
    )

    # complexity concentration (public surface per module, named modules only)
    named = [m for m in modmap["modules"] if m != modmap.get("residual")]
    surf = {m: len(public_types.get(m, set())) for m in named}
    avg_surf = sum(surf.values()) / len(surf) if surf else 0
    conc = (max(surf.values()) / avg_surf) if avg_surf else None

    # API boundary ratio over domain-module pairs (exclude Common as dst, Host as src)
    domain_sites = [
        s for s in sites
        if s["src"] not in ("Host",) and s["dst"] not in ("Common", "Host")
    ]
    surface_hits = [s for s in domain_sites if is_event_type(s["type"], s["target_file"])]
    abr = (len(surface_hits) / len(domain_sites)) if domain_sites else None

    # string-reference / runtime channels (counted, never merged into edges)
    def count(pattern: str, flags=0) -> int:
        c = 0
        for rel in files:
            c += len(re.findall(pattern, stripped[rel], flags))
        return c

    raw_texts = {rel: (REPO / rel).read_text(encoding="utf-8-sig", errors="replace") for rel in files}
    channels = {
        "di_registrations": count(r"\.Add(?:Scoped|Singleton|Transient)\b"),
        "event_publish_sites": count(r"\.(?:Publish|PublishAsync)\s*[<(]"),
        "event_handler_impls": count(r":\s*I(?:IntegrationEventHandler|Consumer)\s*<"),
        "cross_schema_sql": sum(
            len(re.findall(r'FROM\s+""(\w+)""\.', raw_texts[rel]))
            for rel in files
            for _ in [0]
            if any(
                f'FROM ""{schema}""' in raw_texts[rel]
                for schema in ("Passes", "Contracts", "Offers")
                if files[rel] != schema
            )
        ),
        "internals_visible_to": sum(
            len(re.findall(r"InternalsVisibleTo", raw_texts[rel])) for rel in files
        ) + sum(
            len(re.findall(r"InternalsVisibleTo", p.read_text(encoding="utf-8-sig", errors="replace")))
            for p in chapter_dir.rglob("*.csproj")
            if not excluded(p.relative_to(REPO).as_posix(), modmap["exclude"])
        ),
    }

    coverage = (
        sum(1 for m in files.values() if m != modmap.get("residual")) / len(files)
        if files else None
    )

    return {
        "chapter": ch,
        "files_mapped": len(files),
        "module_map_coverage": round(coverage, 4),
        "modules": sorted(modmap["modules"].keys()),
        "declared_edges": sorted(f"{a}->{b}" for a, b in declared),
        "declared_evidence": proj_evidence,
        "actual_edges": [f"{a}->{b}" for a, b in medges],
        "violations": [f"{a}->{b}" for a, b in violations],
        "declared_unused_edges": [f"{a}->{b}" for a, b in unused],
        "events_only_breaches": eventsonly_breaches,
        "cycles": [sorted(c) for c in sccs],
        "fan_in": fan_in,
        "fan_out": fan_out,
        "instability_mean": round(statistics.mean(inst), 4) if inst else None,
        "dependency_attraction": round(attraction, 4),
        "newman_q": round(newman_q, 4) if newman_q is not None else None,
        "newman_q_domain_only": round(newman_q_domain, 4) if newman_q_domain is not None else None,
        "file_graph": {"nodes": FG.number_of_nodes(), "edges": FG.number_of_edges()},
        "file_edge_mass": {
            "intra": {
                m: sum(1 for a, b in file_edges if files[a] == m and files[b] == m)
                for m in modmap["modules"]
            },
            "inter": sum(1 for a, b in file_edges if files[a] != files[b]),
        },
        "public_surface": surf,
        "complexity_concentration": round(conc, 4) if conc else None,
        "api_boundary_ratio": round(abr, 4) if abr is not None else None,
        "cross_module_sites": sites,
        "using_sites": using_sites,
        "domain_pair_sites": len(domain_sites),
        "surface_hits": len(surface_hits),
        "ambiguous_dropped": ambiguous_dropped,
        "string_reference_channels": channels,
    }


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for ch, cfg in CHAPTERS.items():
        res = analyze(ch, cfg)
        d = OUT / f"chapter-{ch}"
        d.mkdir(exist_ok=True)
        (d / "graph.json").write_text(json.dumps(res, indent=2))
        print(
            f"ch{ch}: files={res['files_mapped']} edges={len(res['actual_edges'])} "
            f"viol={len(res['violations'])} cycles={len(res['cycles'])} "
            f"Q={res['newman_q']} ABR={res['api_boundary_ratio']} "
            f"sites={len(res['cross_module_sites'])} ambig={res['ambiguous_dropped']}"
        )


if __name__ == "__main__":
    sys.exit(main())
