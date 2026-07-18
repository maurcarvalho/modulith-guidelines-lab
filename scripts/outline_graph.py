#!/usr/bin/env python3
"""outline/outline import-graph extractor + module-graph metrics.

Scope per the frozen module map (data/module-maps/outline.json): server/**,
shared/** (residual core) + plugins/<name>/** (23 named modules); app/ React SPA
is out of map scope. Import specifiers are resolved through the tsconfig.json
path aliases (@server/* -> server/*, @shared/* -> shared/*, plugins/* ->
plugins/*, ~/* -> app/* = out of scope) plus relative resolution with the
standard extension/index probing order. Type-only imports count as edges; the
type-only share is reported. Dynamic import()/require() with literal specifiers
are captured; computed specifiers are invisible (caveat).

Outputs:
  graph.json  - file/module graphs, degrees, SCCs, instability, newman_q,
                export-surface per module, unresolved diagnostics
  sites.jsonl - one line per cross-module import site (ISI sampling frame)

Usage:
  python3 scripts/outline_graph.py --repo workdir/outline \
      --map data/module-maps/outline.json \
      --out data/raw/outline/graph.json --sites data/raw/outline/sites.jsonl
"""
import argparse
import fnmatch
import json
import os
import re
from collections import defaultdict

EXTS = [".ts", ".tsx", ".js", ".jsx"]
PROBES = [""] + EXTS + ["/index" + e for e in EXTS] + [".json"]

IMPORT_RE = re.compile(
    r"""(?:^|\s)(?:import|export)\s+(?P<type1>type\s+)?(?:[\w*{}\s,$]+?\s+from\s+)?["'](?P<spec1>[^"']+)["']"""
    r"""|(?:require|import)\(\s*["'](?P<spec2>[^"']+)["']\s*\)""",
    re.M,
)


def load_map(path):
    mm = json.load(open(path))
    return mm["modules"], mm["exclude"]


def excluded(rel, excludes):
    return any(fnmatch.fnmatch(rel, g) for g in excludes)


def module_of(rel, modules):
    for name, globs in modules.items():
        for g in globs:
            if fnmatch.fnmatch(rel, g):
                return name
    return None


def collect_files(root, modules, excludes):
    files = []
    for base in ("server", "shared", "plugins"):
        for dirpath, dirnames, filenames in os.walk(os.path.join(root, base)):
            dirnames[:] = [d for d in dirnames if d != "node_modules"]
            for fn in filenames:
                if os.path.splitext(fn)[1] not in EXTS:
                    continue
                rel = os.path.relpath(os.path.join(dirpath, fn), root)
                if excluded(rel, excludes):
                    continue
                mod = module_of(rel, modules)
                if mod:
                    files.append((rel, mod))
    return files


def resolve(spec, src_rel, root, known):
    """Return (kind, target_rel). kind in scoped|out-of-scope|external|unresolved."""
    if spec.startswith("@server/"):
        cand = "server/" + spec[len("@server/"):]
    elif spec.startswith("@shared/"):
        cand = "shared/" + spec[len("@shared/"):]
    elif spec.startswith("plugins/"):
        cand = spec
    elif spec.startswith("~/"):
        return ("out-of-scope", None)  # app/ SPA, outside the module map
    elif spec.startswith("."):
        cand = os.path.normpath(os.path.join(os.path.dirname(src_rel), spec))
    else:
        return ("external", None)
    if cand.startswith("app/"):
        return ("out-of-scope", None)
    for probe in PROBES:
        t = cand + probe
        if t in known:
            return ("scoped", t)
        if os.path.isfile(os.path.join(root, t)):
            # exists on disk but not a mapped module file (excluded test, json, ...)
            return ("out-of-scope", t)
    return ("unresolved", cand)


EXPORT_RE = re.compile(
    r"^export\s+(?:default\s+)?(?:declare\s+)?(?:abstract\s+)?"
    r"(?:async\s+)?(?:function\*?|class|const|let|var|enum|interface|type|namespace)\b"
    r"|^export\s+(?:default\b|\{)",
    re.M,
)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--map", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--sites", required=True)
    args = ap.parse_args()

    modules, excludes = load_map(args.map)
    files = collect_files(args.repo, modules, excludes)
    known = {rel for rel, _ in files}
    file_mod = dict(files)

    file_edges = set()          # (src, dst) directed, deduped
    mod_edges = defaultdict(int)  # (m1, m2) -> site count
    sites = []
    type_only_cross = 0
    cross_total = 0
    unresolved = []
    out_of_scope = 0
    external = 0

    for rel, mod in files:
        text = open(os.path.join(args.repo, rel), encoding="utf-8", errors="replace").read()
        for m in IMPORT_RE.finditer(text):
            spec = m.group("spec1") or m.group("spec2")
            is_type = bool(m.group("type1"))
            kind, target = resolve(spec, rel, args.repo, known)
            if kind == "external":
                external += 1
                continue
            if kind == "out-of-scope":
                out_of_scope += 1
                continue
            if kind == "unresolved":
                unresolved.append({"file": rel, "spec": spec})
                continue
            tmod = file_mod[target]
            file_edges.add((rel, target))
            if tmod != mod:
                cross_total += 1
                if is_type:
                    type_only_cross += 1
                pos = m.start("spec1") if m.group("spec1") else m.start("spec2")
                line = text[:pos].count("\n") + 1
                mod_edges[(mod, tmod)] += 1
                sites.append({"file": rel, "line": line, "spec": spec,
                              "target": target, "from": mod, "to": tmod,
                              "type_only": is_type})

    # module graph (unweighted)
    medges = sorted(mod_edges.keys())
    fan_out = defaultdict(set)
    fan_in = defaultdict(set)
    for a, b in medges:
        fan_out[a].add(b)
        fan_in[b].add(a)

    names = list(modules.keys())
    deg = {n: {"fan_in": len(fan_in[n]), "fan_out": len(fan_out[n])} for n in names}

    # SCC (Tarjan, iterative)
    adj = {n: sorted(fan_out[n]) for n in names}
    index = {}
    low = {}
    onstack = set()
    stack = []
    sccs = []
    counter = [0]

    def strongconnect(v0):
        work = [(v0, 0)]
        while work:
            v, pi = work[-1]
            if pi == 0:
                index[v] = low[v] = counter[0]
                counter[0] += 1
                stack.append(v)
                onstack.add(v)
            recurse = False
            for i in range(pi, len(adj[v])):
                w = adj[v][i]
                if w not in index:
                    work[-1] = (v, i + 1)
                    work.append((w, 0))
                    recurse = True
                    break
                elif w in onstack:
                    low[v] = min(low[v], index[w])
            if recurse:
                continue
            if low[v] == index[v]:
                comp = []
                while True:
                    w = stack.pop()
                    onstack.discard(w)
                    comp.append(w)
                    if w == v:
                        break
                sccs.append(comp)
            work.pop()
            if work:
                w, _ = work[-1]
                low[w] = min(low[w], low[v])

    for n in names:
        if n not in index:
            strongconnect(n)
    cycles = [c for c in sccs if len(c) > 1]

    # instability over modules with degree > 0
    inst = {}
    for n in names:
        ca, ce = deg[n]["fan_in"], deg[n]["fan_out"]
        if ca + ce:
            inst[n] = ce / (ca + ce)

    # newman_q on the file-level undirected deduped graph under the partition
    und = set()
    for a, b in file_edges:
        und.add((a, b) if a < b else (b, a))
    m2 = len(und)
    e_c = defaultdict(int)
    d_c = defaultdict(int)
    for a, b in und:
        ma, mb = file_mod[a], file_mod[b]
        d_c[ma] += 1
        d_c[mb] += 1
        if ma == mb:
            e_c[ma] += 1
    q = sum(e_c[c] / m2 - (d_c[c] / (2 * m2)) ** 2 for c in names) if m2 else None

    # export surface per module (path-derived proxy)
    surface = defaultdict(int)
    for rel, mod in files:
        text = open(os.path.join(args.repo, rel), encoding="utf-8", errors="replace").read()
        surface[mod] += len(EXPORT_RE.findall(text))

    out = {
        "repo": "outline/outline",
        "files_mapped": len(files),
        "file_edges": len(file_edges),
        "file_edges_undirected": m2,
        "module_edges": [{"from": a, "to": b, "sites": mod_edges[(a, b)]} for a, b in medges],
        "edges_actual": len(medges),
        "degrees": deg,
        "sccs_gt1": cycles,
        "instability": {k: round(v, 4) for k, v in inst.items()},
        "instability_mean": round(sum(inst.values()) / len(inst), 4) if inst else None,
        "newman_q": round(q, 4) if q is not None else None,
        "surface": dict(sorted(surface.items(), key=lambda kv: -kv[1])),
        "cross_module_sites": cross_total,
        "type_only_cross_sites": type_only_cross,
        "external_specifiers": external,
        "out_of_scope_specifiers": out_of_scope,
        "unresolved": unresolved,
    }
    with open(args.out, "w") as f:
        json.dump(out, f, indent=2)
    with open(args.sites, "w") as f:
        for s in sites:
            f.write(json.dumps(s) + "\n")
    print(json.dumps({k: out[k] for k in
                      ("files_mapped", "file_edges", "edges_actual", "cross_module_sites",
                       "type_only_cross_sites", "newman_q", "instability_mean")}, indent=2))
    print("unresolved:", len(unresolved), "out_of_scope:", out_of_scope)


if __name__ == "__main__":
    main()
