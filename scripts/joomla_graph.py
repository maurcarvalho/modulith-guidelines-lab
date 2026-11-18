#!/usr/bin/env python3.13
"""joomla/joomla-cms actual module graph, graph health, giant sampling, ISI frame.

Repo: https://github.com/joomla/joomla-cms.git
Pinned SHA: 32122f5d747dcf485e6c4e944a426f18b44e1fc9 (clone date 2026-07-17)
Consumes the frozen module map data/module-maps/joomla.json (242 manifest
extensions, directory globs, longest-prefix-wins; residual joomla-framework-core
= every in-scope file outside the named globs).

No PHP toolchain exists on the measurement host, so the graph is a token scan
that reuses the lexer and reference patterns of scripts/moodle_graph.py
(comments, strings, heredocs and inline HTML blanked before matching):

SITES       (a) every top-level `use` import (kind "import"), (b) every class
            reference in code (new, static, extends/implements, instanceof,
            catch, types, trait use, attributes, backslash-qualified names),
            resolved with PHP name rules. Global function calls are not scanned
            (Joomla extensions define almost none).
RESOLUTION  1. class index: every class/interface/trait/enum defined in an
               in-scope .php file -> defining file -> module (frozen map);
               a name defined in more than one module is ambiguous and dropped.
            2. generated namespace map: Joomla builds its PSR-4 map at runtime
               from each manifest's <namespace path="src">; the same manifests
               are parsed here (prefix -> module of the manifest file, with
               \\Site / \\Administrator distinguishing same-named display
               modules). Used only when the class index has no entry.
            Joomla\\CMS and everything else in the residual resolves to the
            residual and is reported separately, never as a named edge.
DECLARED    none: manifests declare units, not edges (no-declared-graph).

Usage (lab root):
  python3.13 scripts/joomla_graph.py workdir/joomla data/raw/joomla
  python3.13 scripts/joomla_graph.py --selftest
"""
import json
import os
import random
import re
import subprocess
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from moodle_graph import (PhpFile, USE_RE, in_scope, median, newman_q,  # noqa: E402
                          references, strip_php, tarjan_scc)

SEED = 20261118
MAP_PATH = "data/module-maps/joomla.json"
RESIDUAL = "joomla-framework-core"
HEADER = {"repo": "joomla/joomla-cms", "url": "https://github.com/joomla/joomla-cms.git",
          "sha": "32122f5d747dcf485e6c4e944a426f18b44e1fc9", "clone_date": "2026-07-17"}
MULTI_NS = re.compile(r"^[ \t]*namespace\b[^;{(]*[;{]", re.M)
NS_TAG = re.compile(r"<namespace\b[^>]*>\s*([\w\\]+)\s*</namespace>")


def load_map():
    mm = json.load(open(MAP_PATH))
    assert mm["residual"] == RESIDUAL
    globs = [(g, n) for n, gs in mm["modules"].items() for g in gs]
    assert all(g.endswith("/**") for g, _ in globs), "frozen map is directory globs only"
    return mm, sorted(((g[:-2], n) for g, n in globs), key=lambda x: -len(x[0]))


def module_of(path, prefixes, cache={}):
    d = path.rsplit("/", 1)[0] + "/" if "/" in path else ""
    if d not in cache:
        cache[d] = next((n for p, n in prefixes if d.startswith(p)), RESIDUAL)
    return cache[d]


def scope_files(root, mm):
    tracked = subprocess.run(["git", "-C", root, "ls-files"], capture_output=True,
                             text=True, check=True).stdout.splitlines()
    return [f for f in tracked if in_scope(f, mm["exclude"])]


def stratum(name):
    for p, s in (("com_", "components"), ("site/mod_", "site_modules"), ("admin/mod_", "admin_modules"),
                 ("plg_", "plugins")):
        if name.startswith(p):
            return s
    return "templates"


def namespace_map(root, scope, prefixes):
    """Manifest <namespace> -> module, as Joomla's generated PSR-4 map does."""
    ns = {}
    for f in scope:
        if not f.endswith(".xml") or module_of(f, prefixes) == RESIDUAL:
            continue
        m = NS_TAG.search(open(os.path.join(root, f), encoding="utf-8", errors="replace").read())
        if not m:
            continue
        mod, base = module_of(f, prefixes), m.group(1).strip("\\").lower()
        if mod.startswith("site/mod_"):
            base += "\\site"
        elif mod.startswith("admin/mod_"):
            base += "\\administrator"
        ns[base] = mod
    return ns


def imports(text):
    """(pos, fq_name) for each top-level `use` class import in stripped code."""
    for m in USE_RE.finditer(text):
        if m.group(1):
            continue
        body = m.group(2).strip()
        g = re.match(r"\\?([\w\\]+)\\\s*\{(.*)\}$", body, re.S)
        items = ([g.group(1) + "\\" + i.strip() for i in g.group(2).split(",")]
                 if g else [i.strip() for i in body.split(",")])
        for it in items:
            mm = re.match(r"\\?([\w\\]+)", it)
            if mm:
                yield m.start(), mm.group(1).lower()


def build(root):
    mm, prefixes = load_map()
    scope = scope_files(root, mm)
    files = sorted(f for f in scope if f.endswith(".php"))
    nsmap = namespace_map(root, scope, prefixes)
    ns_sorted = sorted(nsmap, key=len, reverse=True)
    parsed, stripped, defs, shim_files = {}, {}, defaultdict(set), []
    for f in files:
        text = open(os.path.join(root, f), encoding="utf-8", errors="replace").read()
        parsed[f], stripped[f] = PhpFile(text), strip_php(text)
        if len(MULTI_NS.findall(stripped[f])) > 1:     # standalone script shadowing vendor/framework
            shim_files.append(f)                        # classes with shims: never an autoload target
            continue
        for name, _ in parsed[f].classes:
            defs[name].add(f)
    cls_ix, ambiguous = {}, 0
    for name, fs in defs.items():
        if len({module_of(f, prefixes) for f in fs}) > 1:
            ambiguous += 1
        else:
            cls_ix[name] = sorted(fs)[0]

    def resolve(fq):
        """-> (module, target_file or None, how) or None."""
        if fq in cls_ix:
            return module_of(cls_ix[fq], prefixes), cls_ix[fq], "class-index"
        if fq in defs:
            return None
        for p in ns_sorted:
            if fq.startswith(p + "\\"):
                return nsmap[p], None, "namespace-map"
        return None

    sites, file_edges, tally = defaultdict(list), set(), Counter()
    for f in files:
        pf, src = parsed[f], module_of(f, prefixes)
        cands = [(stripped[f].count("\n", 0, pos) + 1, "import", fq) for pos, fq in imports(stripped[f])]
        cands += [(pf.line(pos), kind, pf.fq_class(name)) for pos, kind, name, _ in references(pf)
                  if not (kind == "call" and "\\" not in name)]
        for line, kind, fq in cands:
            r = resolve(fq)
            if not r:
                continue
            dst, target, how = r
            tally["resolved_" + how] += 1
            if target and target != f:
                file_edges.add((f, target) if f < target else (target, f))
            if dst != src:
                sites[(src, dst)].append([f, line, kind, fq, target])
    return {"mm": mm, "prefixes": prefixes, "scope": scope, "files": files, "parsed": parsed,
            "cls_ix": cls_ix, "ambiguous": ambiguous, "nsmap": nsmap, "sites": sites,
            "file_edges": file_edges, "tally": tally, "shim_files": shim_files}


def main():
    root, out = sys.argv[1], sys.argv[2]
    g = build(root)
    mm, prefixes, files, parsed, sites = g["mm"], g["prefixes"], g["files"], g["parsed"], g["sites"]
    named = sorted(mm["modules"])
    nn = {p: s for p, s in sites.items() if RESIDUAL not in p}
    edges = sorted(nn)
    adj, fi, fo = defaultdict(set), Counter({m: 0 for m in named}), Counter({m: 0 for m in named})
    for s, t in edges:
        adj[s].add(t); fo[s] += 1; fi[t] += 1
    inst = [fo[m] / (fi[m] + fo[m]) for m in named if fi[m] + fo[m]]
    sccs = sorted((sorted(c) for c in tarjan_scc(named, adj) if len(c) > 1), key=len, reverse=True)
    comm = {f: module_of(f, prefixes) for f in files}
    q = newman_q(g["file_edges"], comm)
    q_named = newman_q({e for e in g["file_edges"] if RESIDUAL not in (comm[e[0]], comm[e[1]])}, comm)

    surface = Counter({m: 0 for m in named})          # defined-symbol proxy (adapter delta)
    for f in files:
        m = module_of(f, prefixes)
        if m != RESIDUAL:
            surface[m] += len(parsed[f].classes)

    # giant sampling: 10 most central + 10 random stratified by extension type
    degree = {m: fi[m] + fo[m] for m in named}
    central = sorted(named, key=lambda m: (-degree[m], m))[:10]
    strata = defaultdict(list)
    for m in named:
        if m not in central:
            strata[stratum(m)].append(m)
    rest = sum(len(v) for v in strata.values())
    quota = {k: 10 * len(v) / rest for k, v in strata.items()}
    alloc = {k: int(v) for k, v in quota.items()}
    for k in sorted(quota, key=lambda k: (-(quota[k] - alloc[k]), k))[:10 - sum(alloc.values())]:
        alloc[k] += 1
    rng = random.Random(SEED)
    rand = [m for k in sorted(strata) for m in rng.sample(sorted(strata[k]), alloc[k])]
    sampled = central + rand

    # ISI frame: two-stage, pair weight = site count, pairs without replacement
    rng2 = random.Random(SEED)
    avail, picks = [(p, len(nn[p])) for p in edges], []
    while avail and len(picks) < 20:
        r, acc = rng2.uniform(0, sum(w for _, w in avail)), 0
        for i, (p, w) in enumerate(avail):
            acc += w
            if r <= acc:
                break
        p, w = avail.pop(i)
        site = rng2.choice(sorted(map(tuple, nn[p]), key=lambda s: (s[0], s[1], s[2], s[3])))
        picks.append({"src": p[0], "dst": p[1], "pair_sites": w, "file": site[0], "line": site[1],
                      "kind": site[2], "symbol": site[3], "target_file": site[4]})

    med_in, med_out = median(fi.values()), median(fo.values())
    nc = {"nc": "no-declared-graph"}
    metrics = {
        **HEADER,
        "scope": {"php_files_scanned": len(files), "app_scope_files": len(g["scope"]),
                  "graph_languages": "PHP only (form/manifest XML references are counted as channels)"},
        "symbol_index": {"classes": len(g["cls_ix"]), "ambiguous_class_names_dropped": g["ambiguous"],
                         "namespace_map_prefixes": len(g["nsmap"]),
                         "multi_namespace_shim_files_not_indexed": g["shim_files"]},
        "sites": {"resolved_by_class_index": g["tally"]["resolved_class-index"],
                  "resolved_by_namespace_map_only": g["tally"]["resolved_namespace-map"],
                  "named_to_named": sum(len(v) for v in nn.values()),
                  "named_to_named_by_kind": dict(Counter(s[2] for v in nn.values() for s in v).most_common()),
                  "named_to_residual": sum(len(v) for p, v in sites.items() if p[1] == RESIDUAL),
                  "residual_to_named": sum(len(v) for p, v in sites.items() if p[0] == RESIDUAL),
                  "residual_to_named_edges": sum(1 for p in sites if p[0] == RESIDUAL)},
        "modules_detected": len(named),
        "edges_actual": len(edges),
        "edges_declared": nc, "violations": nc, "violation_rate": nc,
        "declared_unused_edges": nc, "guarded_violations": nc,
        "cycles": len(sccs), "largest_cycle_size": len(sccs[0]) if sccs else 0,
        "scc_sizes": [len(c) for c in sccs],
        "fan_in_max": max(fi.values()), "fan_in_max_module": max(named, key=lambda m: fi[m]),
        "fan_out_max": max(fo.values()), "fan_out_max_module": max(named, key=lambda m: fo[m]),
        "median_fan_in": med_in, "median_fan_out": med_out,
        "instability_mean": round(sum(inst) / len(inst), 4),
        "instability_modules_with_edges": len(inst),
        "modules_without_any_named_edge": len(named) - len(inst),
        "dependency_attraction": round(max(fi.values()) / len(named), 4),
        "newman_q": round(q, 4), "newman_q_file_edges": len(g["file_edges"]),
        "newman_q_named_files_only": round(q_named, 4),
        "complexity_concentration": round(max(surface.values()) / (sum(surface.values()) / len(named)), 4),
        "complexity_concentration_sampled20": round(
            max(surface[m] for m in sampled) / (sum(surface[m] for m in sampled) / 20), 4),
        "surface_max_module": max(named, key=lambda m: surface[m]),
        "surface_max": max(surface.values()),
        "surface_mean": round(sum(surface.values()) / len(named), 2),
        "god_modules": (sorted(m for m in named if fi[m] > 3 * med_in or fo[m] > 3 * med_out)
                        if med_in >= 1 and med_out >= 1 else {"nc": "metric-degenerate"}),
        "sampling": {"seed": SEED, "central10": central, "random10": rand,
                     "strata_sizes_after_central": {k: len(v) for k, v in sorted(strata.items())},
                     "allocation": alloc},
    }
    dump = lambda name, obj: json.dump(obj, open(os.path.join(out, name), "w"), indent=1)
    dump("metrics_graph.json", metrics)
    dump("graph.json", {**HEADER, "edges": [{"src": s, "dst": t, "sites": len(nn[(s, t)])} for s, t in edges],
                        "fan_in": dict(fi), "fan_out": dict(fo), "surface": dict(surface), "sccs": sccs})
    dump("sites.json", {**HEADER, "sites": {f"{s}->{t}": v for (s, t), v in sorted(nn.items())}})
    dump("isi_candidates.json", {**HEADER, "seed": SEED, "frame_pairs": len(edges),
                                 "frame_sites": sum(len(v) for v in nn.values()), "picks": picks})
    dump("sampled.json", {**HEADER, **metrics["sampling"], "sampled": sampled})
    print(json.dumps({k: metrics[k] for k in (
        "edges_actual", "cycles", "largest_cycle_size", "median_fan_in", "median_fan_out", "fan_in_max",
        "fan_in_max_module", "fan_out_max", "instability_mean", "dependency_attraction", "newman_q",
        "complexity_concentration", "newman_q_named_files_only", "sites", "symbol_index", "sampling")}, indent=1))


def selftest():
    src = """<?php
namespace Joomla\\Module\\A\\Site;
use Joomla\\Component\\Content\\Site\\Helper\\RouteHelper;
use Joomla\\CMS\\{Factory, Uri\\Uri};
// use Joomla\\Component\\Ghost\\X;
$s = 'Joomla\\Component\\Ghost\\Y';
class H extends \\Joomla\\Component\\Tags\\Site\\Base { }
"""
    got = {fq for _, fq in imports(strip_php(src))}
    assert got == {"joomla\\component\\content\\site\\helper\\routehelper", "joomla\\cms\\factory",
                   "joomla\\cms\\uri\\uri"}, got
    pf = PhpFile(src)
    refs = {pf.fq_class(n) for _, k, n, _ in references(pf)}
    assert "joomla\\component\\tags\\site\\base" in refs and not any("ghost" in r for r in refs), refs
    assert stratum("site/mod_x") == "site_modules" and stratum("admin/atum") == "templates"
    assert module_of("index.php", [("components/com_x/", "com_x")]) == RESIDUAL
    print("selftest ok")


if __name__ == "__main__":
    selftest() if sys.argv[1:] == ["--selftest"] else main()
