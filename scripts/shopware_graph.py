#!/usr/bin/env python3
"""shopware/shopware actual-graph extractor (PSR-4 use-statement scan).

Repo: https://github.com/shopware/shopware.git
Pinned SHA: c3c746c98dd61c81d43977866d6c3ed77521184c (clone date 2026-07-17)

Consumes the frozen module map (data/module-maps/shopware.json). Scans every
non-excluded PHP file under src/, extracts:
  - `use` statements (incl. group use, function/const use, aliases)
  - inline fully-qualified \Shopware\... references in code (string literals
    counted separately as a channel, never merged into edges)
and resolves each referenced Shopware FQCN to a module via the PSR-4 layout
(Shopware\Core\<Domain> -> Core.<Domain>, Shopware\<Bundle> -> <Bundle>,
Shopware\Core\Migration + Core root classes -> core-shared residual).

Also builds:
  - class-like declaration index (class/interface/trait/enum) with @internal
    flag from the docblock preceding the first declaration in the file
    (Shopware is one-class-per-file PSR-4; approximation logged)
  - file-level reference graph (undirected, deduped) for newman_q
  - module metrics: fan-in/out, instability, SCC cycles, dependency
    attraction, complexity concentration (public surface = non-@internal
    class-likes, the repo's own convention), god modules
  - violation classification against the two-tier declared graph:
      bundle-forbidden  : explicitly forbidden by RestrictNamespacesRule
      bundle-declared   : satellite -> Core.* (declared via composer require
                          shopware/core + PHPat complement)
      core-undeclared   : Core.<X> -> Core.<Y> (units declared as bundles,
                          no inter-domain edge declarations exist)
      residual          : edge involving core-shared residual on the Core side
                          (subset annotation of the above classes)
  - guarded sites: class_exists/interface_exists/container->has within +-2
    lines of the reference site
  - cross-module reference sites CSV for ISI sampling and ABR

Usage (from lab root):
  python3 scripts/shopware_graph.py --repo workdir/shopware \
      --map data/module-maps/shopware.json --out data/raw/shopware
"""
import argparse
import csv
import fnmatch
import json
import os
import re
import sys
from collections import defaultdict

USE_RE = re.compile(r'^\s*use\s+(function\s+|const\s+)?([A-Za-z_\\][A-Za-z0-9_\\]*)(?:\s+as\s+(\w+))?\s*;', re.M)
GROUP_USE_RE = re.compile(r'^\s*use\s+(function\s+|const\s+)?([A-Za-z_\\][A-Za-z0-9_\\]*)\\\{([^}]+)\}\s*;', re.M | re.S)
NS_RE = re.compile(r'^\s*namespace\s+([A-Za-z_\\][A-Za-z0-9_\\]*)\s*;', re.M)
DECL_RE = re.compile(r'^\s*(?:final\s+|abstract\s+|readonly\s+)*(class|interface|trait|enum)\s+(\w+)', re.M)
# inline FQCN in code, not inside a string literal (checked per-line below)
INLINE_RE = re.compile(r'\\(Shopware\\[A-Za-z0-9_\\]+)')
STRING_FQCN_RE = re.compile(r'''['"](Shopware\\\\?[A-Za-z0-9_\\\\]+)['"]''')
GUARD_RE = re.compile(r'class_exists|interface_exists|->has\(|function_exists')

CORE_DOMAINS = {"Framework", "Content", "Checkout", "System", "DevOps",
                "Service", "Installer", "Maintenance", "Profiling"}


def module_of_fqcn(fqcn):
    """Resolve a Shopware FQCN to a frozen-map module name, or None."""
    parts = fqcn.split("\\")
    if parts[0] != "Shopware" or len(parts) < 2:
        return None
    top = parts[1]
    if top in ("Administration", "Storefront", "Elasticsearch"):
        return top
    if top == "Core":
        if len(parts) == 2:
            return None
        sub = parts[2]
        if sub in CORE_DOMAINS:
            return "Core." + sub
        # Migration + root classes (Kernel, Defaults, PlatformRequest, ...)
        return "core-shared"
    return None  # Shopware\Tests, Shopware\WebInstaller etc. (excluded scopes)


def match_module(relpath, modules, excludes):
    for g in excludes:
        if fnmatch.fnmatch(relpath, g):
            return None
    for name, globs in modules.items():
        for g in globs:
            if fnmatch.fnmatch(relpath, g):
                return name
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--map", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    mm = json.load(open(args.map))
    modules, excludes = mm["modules"], mm["exclude"]

    # ---- pass 1: collect files, declarations, @internal flags -------------
    php_files = {}          # relpath -> module
    class_index = {}        # FQCN -> (relpath, internal_bool)
    per_module_files = defaultdict(int)
    for root, dirs, files in os.walk(os.path.join(args.repo, "src")):
        for fn in files:
            if not fn.endswith(".php"):
                continue
            ap_ = os.path.join(root, fn)
            rel = os.path.relpath(ap_, args.repo).replace(os.sep, "/")
            mod = match_module(rel, modules, excludes)
            if mod is None:
                continue
            php_files[rel] = mod
            per_module_files[mod] += 1
    for rel in php_files:
        try:
            text = open(os.path.join(args.repo, rel), encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        ns = NS_RE.search(text)
        nsname = ns.group(1) if ns else ""
        m = DECL_RE.search(text)
        if m:
            fqcn = (nsname + "\\" + m.group(2)) if nsname else m.group(2)
            head = text[:m.start()]
            internal = "@internal" in head
            class_index[fqcn] = (rel, internal)

    # ---- pass 2: references ----------------------------------------------
    edge_sites = defaultdict(int)           # (src_mod, dst_mod) -> site count
    edge_files = defaultdict(set)           # (src_mod, dst_mod) -> src files
    file_pairs = set()                      # undirected file-file edges (all, incl. intra)
    sites_rows = []                         # cross-module sites for ABR/ISI
    abr = {"public": 0, "internal": 0, "unresolved": 0}
    guarded_sites = defaultdict(int)        # (src,dst) -> guarded site count
    string_fqcn_cross = 0

    for rel, mod in sorted(php_files.items()):
        try:
            text = open(os.path.join(args.repo, rel), encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        lines = text.split("\n")
        refs = []  # (fqcn, line_no)

        for m in USE_RE.finditer(text):
            fq = m.group(2).lstrip("\\")
            refs.append((fq, text[:m.start()].count("\n") + 1))
        for m in GROUP_USE_RE.finditer(text):
            base = m.group(2).lstrip("\\")
            for item in m.group(3).split(","):
                item = item.strip()
                if not item:
                    continue
                item = re.split(r'\s+as\s+', item)[0].strip()
                item = re.sub(r'^(function|const)\s+', '', item)
                refs.append((base + "\\" + item, text[:m.start()].count("\n") + 1))
        # inline FQCNs, skipping string literals per line (rough: quote-stripped)
        for i, ln in enumerate(lines, 1):
            if ln.lstrip().startswith(("use ", "namespace ", "*", "//", "/*")):
                continue
            stripped = re.sub(r'''(['"]).*?\1''', "''", ln)  # remove literal contents
            for m in INLINE_RE.finditer(stripped):
                refs.append((m.group(1), i))
            for m in STRING_FQCN_RE.finditer(ln):
                fq = m.group(1).replace("\\\\", "\\")
                dm = module_of_fqcn(fq)
                if dm and dm != mod:
                    string_fqcn_cross += 1

        seen_site = set()
        for fq, lineno in refs:
            dm = module_of_fqcn(fq)
            # file graph (all resolved refs incl. intra-module)
            tgt = class_index.get(fq)
            if tgt is None and dm is None:
                continue
            if tgt is not None and tgt[0] != rel:
                file_pairs.add(frozenset((rel, tgt[0])))
            if dm is None or dm == mod:
                continue
            key = (fq, lineno)
            if key in seen_site:
                continue
            seen_site.add(key)
            edge_sites[(mod, dm)] += 1
            edge_files[(mod, dm)].add(rel)
            if tgt is not None:
                internal = tgt[1]
                abr["internal" if internal else "public"] += 1
                iflag = "internal" if internal else "public"
            else:
                abr["unresolved"] += 1
                iflag = "unresolved"
            ctx = "\n".join(lines[max(0, lineno - 3):lineno + 2])
            guarded = bool(GUARD_RE.search(ctx)) and lineno > 30  # guards live in code, not use-block
            if guarded:
                guarded_sites[(mod, dm)] += 1
            sites_rows.append([rel, lineno, mod, dm, fq, iflag, int(guarded)])

    # ---- declared graph & violations --------------------------------------
    SATELLITES = {"Administration", "Storefront", "Elasticsearch"}
    def core_side(m): return m.startswith("Core.") or m == "core-shared"
    def classify(s, d):
        if s in SATELLITES and core_side(d):
            return "bundle-declared"
        if s in SATELLITES and d in SATELLITES:
            return "violation-bundle-forbidden"
        if core_side(s) and d in SATELLITES:
            return "violation-bundle-forbidden"
        if core_side(s) and core_side(d):
            return "violation-core-undeclared"
        return "unclassified"

    edges = []
    for (s, d), n in sorted(edge_sites.items(), key=lambda kv: -kv[1]):
        edges.append({
            "from": s, "to": d, "sites": n, "files": len(edge_files[(s, d)]),
            "class": classify(s, d),
            "residual_involved": "core-shared" in (s, d),
            "guarded_sites": guarded_sites.get((s, d), 0),
        })

    # ---- module metrics ----------------------------------------------------
    mods = sorted(per_module_files)
    adj = defaultdict(set)
    for e in edges:
        adj[e["from"]].add(e["to"])
    fan_out = {m: len(adj[m]) for m in mods}
    fan_in = {m: sum(1 for s in mods if m in adj[s]) for m in mods}

    def median(xs):
        xs = sorted(xs); n = len(xs)
        return (xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2)

    inst = {}
    for m in mods:
        ce, ca = fan_out[m], fan_in[m]
        if ce + ca:
            inst[m] = ce / (ce + ca)
    # Tarjan SCC
    idx, low, onstk, stk, sccs, counter = {}, {}, set(), [], [], [0]
    sys.setrecursionlimit(10000)
    def strong(v):
        idx[v] = low[v] = counter[0]; counter[0] += 1
        stk.append(v); onstk.add(v)
        for w in adj[v]:
            if w not in idx:
                strong(w); low[v] = min(low[v], low[w])
            elif w in onstk:
                low[v] = min(low[v], idx[w])
        if low[v] == idx[v]:
            comp = []
            while True:
                w = stk.pop(); onstk.discard(w); comp.append(w)
                if w == v:
                    break
            if len(comp) > 1:
                sccs.append(sorted(comp))
    for v in mods:
        if v not in idx:
            strong(v)

    med_fi, med_fo = median(list(fan_in.values())), median(list(fan_out.values()))
    god = sorted(m for m in mods
                 if (med_fi > 0 and fan_in[m] > 3 * med_fi) or (med_fo > 0 and fan_out[m] > 3 * med_fo))

    # newman_q on file-level undirected deduped graph, module partition
    m_edges = len(file_pairs)
    deg = defaultdict(int); intra = defaultdict(int); degsum = defaultdict(int)
    for pair in file_pairs:
        a, b = tuple(pair)
        deg[a] += 1; deg[b] += 1
        if php_files[a] == php_files[b]:
            intra[php_files[a]] += 1
    for f, d in deg.items():
        degsum[php_files[f]] += d
    newman_q = sum(intra[c] / m_edges - (degsum[c] / (2 * m_edges)) ** 2
                   for c in mods) if m_edges else None

    # public surface (non-@internal class-likes) per module
    surface = defaultdict(int); total_classes = defaultdict(int)
    for fq, (rel, internal) in class_index.items():
        m = php_files.get(rel)
        if m is None:
            continue
        total_classes[m] += 1
        if not internal:
            surface[m] += 1

    named = [m for m in mods if m != mm.get("residual")]
    named_surface = {m: surface.get(m, 0) for m in named}
    avg_surf = sum(named_surface.values()) / len(named)
    cc = max(named_surface.values()) / avg_surf if avg_surf else None

    out = {
        "repo": "shopware/shopware",
        "url": "https://github.com/shopware/shopware.git",
        "sha": "c3c746c98dd61c81d43977866d6c3ed77521184c",
        "clone_date": "2026-07-17",
        "php_files_scanned": len(php_files),
        "per_module_php_files": dict(sorted(per_module_files.items())),
        "class_index_size": len(class_index),
        "edges": edges,
        "edge_summary": {
            "edges_actual": len(edges),
            "bundle_declared": sum(1 for e in edges if e["class"] == "bundle-declared"),
            "violation_bundle_forbidden": sum(1 for e in edges if e["class"] == "violation-bundle-forbidden"),
            "violation_core_undeclared": sum(1 for e in edges if e["class"] == "violation-core-undeclared"),
            "residual_involved_edges": sum(1 for e in edges if e["residual_involved"]),
        },
        "abr_sites": abr,
        "api_boundary_ratio": abr["public"] / (abr["public"] + abr["internal"]) if (abr["public"] + abr["internal"]) else None,
        "string_fqcn_cross_module_sites": string_fqcn_cross,
        "fan_in": fan_in, "fan_out": fan_out,
        "median_fan_in": med_fi, "median_fan_out": med_fo,
        "instability_mean": sum(inst.values()) / len(inst) if inst else None,
        "instability": inst,
        "cycles": len(sccs), "sccs": sccs,
        "largest_cycle_size": max((len(s) for s in sccs), default=0),
        "god_modules": god,
        "dependency_attraction": max(fan_in.values()) / len(mods),
        "newman_q": newman_q,
        "file_graph": {"nodes": len(deg), "undirected_deduped_edges": m_edges},
        "public_surface_per_module": dict(sorted(surface.items())),
        "total_classlikes_per_module": dict(sorted(total_classes.items())),
        "complexity_concentration_named": cc,
    }
    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, "graph.json"), "w") as f:
        json.dump(out, f, indent=1)
    with open(os.path.join(args.out, "cross_sites.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["file", "line", "src_module", "dst_module", "target_fqcn", "surface", "guarded"])
        w.writerows(sites_rows)
    print(json.dumps({k: out[k] for k in ("php_files_scanned", "edge_summary", "abr_sites",
                                          "api_boundary_ratio", "cycles", "largest_cycle_size",
                                          "median_fan_in", "median_fan_out", "instability_mean",
                                          "dependency_attraction", "newman_q",
                                          "complexity_concentration_named", "god_modules",
                                          "string_fqcn_cross_module_sites")}, indent=1))


if __name__ == "__main__":
    main()
