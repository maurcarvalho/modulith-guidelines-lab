#!/usr/bin/env python3
"""grafana/grafana: actual module graph, declared graph, violations, graph health,
giant-repo sample, and ISI candidate sites (held-out replication, plan E1).

Repo: https://github.com/grafana/grafana.git
Pinned SHA: 5342253d0a4b144ab825c8ce055c7cff22fb105e
Clone date: 2026-07-17

Run from the lab root (stdlib only):
  python3.13 scripts/grafana_graph.py

Inputs
  workdir/grafana                         checkout at the pinned SHA
  data/module-maps/grafana.json           frozen map (consumed, never written)
  workdir/grafana-out/go_imports.tsv      output of scripts/grafana_goimports.go

Extractors (both collapsed through the one frozen map)
  Go:  import declarations parsed by go/parser (syntax tree, all build
       configurations); an import path under github.com/grafana/grafana/ maps
       to its repo-relative directory (exact under Go module semantics).
  TS:  import/export-from, side-effect import, dynamic import(), require()
       specifiers found by regex after comment stripping; resolved through
       relative paths, the root tsconfig `"*": ["./public/*"]` path, the
       `@grafana/schema/dist/esm/*` path, and workspace package names with
       their package.json `exports` maps (source condition).

Scope rule: a SOURCE file must be in the mapped scope (canonical exclusions
applied, so tests are out). A TARGET is assigned to the module that owns its
path; targets inside an excluded DIRECTORY tree (testdata, mocks, tooling
units, non-application trees) are dropped and counted; generated files that
live inside a module (file-suffix exclusions) stay valid targets.

Outputs (data/raw/grafana/): graph.json, declared.json, violations.json,
metrics_graph.json, sampled.json, isi_candidates.json
"""
import fnmatch
import json
import os
import random
import re
import statistics
import subprocess
import sys
from collections import Counter, defaultdict

REPO = "workdir/grafana"
OUT = "data/raw/grafana"
SEED = 20261118
GOPFX = "github.com/grafana/grafana"

mm = json.load(open("data/module-maps/grafana.json"))
MODULES, EXCLUDE, RESIDUAL = mm["modules"], mm["exclude"], mm["residual"]
SCOPE_DIRS = ["pkg", "apps", "public/app", "public/sass", "packages"]
EXTS = (".go", ".ts", ".tsx", ".js", ".jsx", ".scss", ".css", ".html")


def excluded(p):
    # verbatim semantics of scripts/grafana_module_map.py (the frozen map's rule)
    for g in EXCLUDE:
        if fnmatch.fnmatch(p, g):
            return True
        if g.endswith("/**") and (p.startswith(g[:-3] + "/") or p == g[:-3]):
            return True
        if g.startswith("**/") and g.endswith("/**"):
            seg = g[3:-3]
            if f"/{seg}/" in p or p.startswith(seg + "/"):
                return True
        if g.startswith("**/"):
            if fnmatch.fnmatch(os.path.basename(p), g[3:]):
                return True
    return False


DIR_EXCL = [g for g in EXCLUDE if g.endswith("/**")]


def excluded_dir(p):
    """True when p lies inside an excluded directory tree (file-suffix rules ignored)."""
    for g in DIR_EXCL:
        if g.startswith("**/"):
            seg = g[3:-3]
            if f"/{seg}/" in p or p.startswith(seg + "/"):
                return True
        elif p.startswith(g[:-3] + "/"):
            return True
    return False


PREFIX = sorted(((g[:-3] + "/", m) for m, gs in MODULES.items() for g in gs),
                key=lambda x: -len(x[0]))
_mcache = {}


def module_of(p):
    """Owning module of a repo-relative path (longest prefix), residual inside
    the mapped scope dirs, None outside."""
    if p in _mcache:
        return _mcache[p]
    r = None
    for pre, m in PREFIX:
        if p.startswith(pre):
            r = m
            break
    if r is None and any(p.startswith(d + "/") for d in SCOPE_DIRS):
        r = RESIDUAL
    _mcache[p] = r
    return r


def tier_of(m):
    if m == RESIDUAL:
        return "residual"
    for pre, t in (("app-", "1a"), ("lib-", "1b"), ("plugin-", "1c"),
                   ("fe-feature-", "2b"), ("fe-", "1d"), ("svc-", "2a")):
        if m.startswith(pre):
            return t
    raise SystemExit("unknown tier " + m)


allfiles = subprocess.run(["git", "ls-files"], cwd=REPO, capture_output=True,
                          text=True).stdout.splitlines()
ALL = set(allfiles)
mapped = [f for f in allfiles if f.endswith(EXTS) and not excluded(f)
          and any(f.startswith(d + "/") for d in SCOPE_DIRS)]
named_n = sum(1 for f in mapped if module_of(f) != RESIDUAL)
# self-check against the frozen screening numbers
assert (len(mapped), named_n) == (9336, 7679), (len(mapped), named_n)
MAPPED = set(mapped)
files_per_module = Counter(module_of(f) for f in mapped)

sites = []      # dicts: f, line, s, t, spec, lang, node (target node id), tfile
drops = Counter()

# ---------------- Go half ----------------
ALLDIRS = set()
for f in allfiles:
    d = os.path.dirname(f)
    while d and d not in ALLDIRS:
        ALLDIRS.add(d)
        d = os.path.dirname(d)

go_files = set()
for row in open("workdir/grafana-out/go_imports.tsv"):
    f, line, imp = row.rstrip("\n").split("\t")
    if f not in MAPPED:
        continue
    go_files.add(f)
    if not (imp == GOPFX or imp.startswith(GOPFX + "/")):
        continue
    tdir = imp[len(GOPFX) + 1:]
    if tdir not in ALLDIRS:
        drops["go-unresolved-dir"] += 1
        continue
    if excluded_dir(tdir + "/"):
        drops["go-target-excluded-tree"] += 1
        continue
    t = module_of(tdir + "/x")
    if t is None:
        drops["go-target-outside-scope"] += 1
        continue
    sites.append({"f": f, "line": int(line), "s": module_of(f), "t": t, "spec": imp,
                  "lang": "go", "node": "go:" + tdir, "snode": "go:" + os.path.dirname(f)})

# ---------------- TS half ----------------
PKGS = {}  # package name -> (dir, exports)
for pj in subprocess.run(["git", "ls-files", "packages/*/package.json"], cwd=REPO,
                         capture_output=True, text=True).stdout.splitlines():
    d = json.load(open(os.path.join(REPO, pj)))
    PKGS[d["name"]] = (os.path.dirname(pj), d.get("exports"), d)
CAND = ["", ".ts", ".tsx", ".d.ts", ".js", ".jsx", ".mjs", ".cjs", ".json",
        "/index.ts", "/index.tsx", "/index.js", "/index.jsx", "/index.d.ts"]


def resolve_file(base):
    for c in CAND:
        if base + c in ALL:
            return base + c
    return None


def export_target(entry):
    if isinstance(entry, str):
        return entry
    if isinstance(entry, dict):
        for k in ("@grafana-app/source", "import", "default", "require", "types"):
            if k in entry:
                return export_target(entry[k])
    return None


def resolve_pkg(spec):
    """-> (target file or None, public: True/False/None) for @scope/name[/sub]."""
    parts = spec.split("/")
    name = "/".join(parts[:2]) if spec.startswith("@") else parts[0]
    if name not in PKGS:
        return None, None
    pdir, exports, pj = PKGS[name]
    sub = "./" + "/".join(parts[2 if spec.startswith("@") else 1:]) if len(parts) > (
        2 if spec.startswith("@") else 1) else "."
    if isinstance(exports, dict):
        if sub in exports:
            tgt = export_target(exports[sub])
            if tgt:
                tf = resolve_file(os.path.normpath(os.path.join(pdir, tgt)))
                if tf is None and sub == ".":
                    tf = resolve_file(pdir + "/src/index")
                if tf is None:   # dist-only entry: map dist/esm/x -> src/x
                    m = re.match(r"\./dist/(?:esm|cjs|types)/(.*?)(?:\.d)?\.(?:m?js|cjs|ts)$", tgt)
                    if m:
                        tf = resolve_file(pdir + "/src/" + m.group(1))
                return tf or (pdir + "/package.json"), True
        for k, v in exports.items():
            if "*" in k:
                pre, post = k.split("*", 1)
                if sub.startswith(pre) and sub.endswith(post) and len(sub) >= len(pre) + len(post):
                    star = sub[len(pre):len(sub) - len(post)] if post else sub[len(pre):]
                    tgt = export_target(v)
                    tf = None
                    if tgt:
                        tf = resolve_file(os.path.normpath(os.path.join(pdir, tgt.replace("*", star))))
                    return tf or (pdir + "/package.json"), True
    elif sub == ".":
        tf = resolve_file(pdir + "/src/index") or resolve_file(pdir + "/index")
        return tf or (pdir + "/package.json"), True
    # not a declared entry: tsconfig path (@grafana/schema/dist/esm/* -> src/*), else deep path
    if spec.startswith("@grafana/schema/dist/esm/"):
        tf = resolve_file("packages/grafana-schema/src/" + spec[len("@grafana/schema/dist/esm/"):])
        if tf:
            return tf, False
    tf = resolve_file(os.path.normpath(os.path.join(pdir, sub)))
    return tf or (pdir + "/package.json"), False


RE_BLOCK = re.compile(r"/\*.*?\*/", re.S)
RE_LINEC = re.compile(r"^[ \t]*//.*$", re.M)
RE_FROM = re.compile(r"(?:^|[;\n}])\s*(import|export)\b([^'\";]*?)\bfrom\s*['\"]([^'\"\n]+)['\"]")
RE_BARE = re.compile(r"(?:^|[;\n])\s*import\s*['\"]([^'\"\n]+)['\"]")
RE_DYN = re.compile(r"\bimport\(\s*(?:/\*.*?\*/\s*)?['\"`]([^'\"`\n]+)['\"`]\s*\)")
RE_REQ = re.compile(r"(?<![.\w])require\(\s*['\"]([^'\"\n]+)['\"]\s*\)")


def blank(m):
    return re.sub(r"[^\n]", " ", m.group(0))


ts_files = [f for f in mapped if f.endswith((".ts", ".tsx", ".js", ".jsx"))]
ts_unresolved = Counter()
for f in ts_files:
    src = open(os.path.join(REPO, f), encoding="utf-8", errors="replace").read()
    raw_lines = src.split("\n")
    # dynamic imports are matched before comment stripping (webpackChunkName comments)
    code = RE_LINEC.sub(blank, RE_BLOCK.sub(blank, src))
    found = []
    for m in RE_FROM.finditer(code):
        kind = "type" if re.match(r"\s*type\b", m.group(2)) else m.group(1)
        found.append((m.start(3), m.group(3), kind))
    for m in RE_BARE.finditer(code):
        found.append((m.start(1), m.group(1), "side-effect"))
    for m in RE_DYN.finditer(src):
        found.append((m.start(1), m.group(1), "dynamic"))
    for m in RE_REQ.finditer(code):
        found.append((m.start(1), m.group(1), "require"))
    fdir = os.path.dirname(f)
    for pos, spec, kind in found:
        line = src.count("\n", 0, pos) + 1
        spec0 = spec.split("?")[0]
        public = None
        if spec0.startswith("."):
            tf = resolve_file(os.path.normpath(os.path.join(fdir, spec0)))
            if tf is None:
                ts_unresolved["relative"] += 1
                continue
        else:
            tf, public = resolve_pkg(spec0)
            if tf is None:
                tf = resolve_file("public/" + spec0)     # tsconfig "*": ["./public/*"]
                if tf is None:
                    continue                              # external npm package
        if excluded_dir(tf):
            drops["ts-target-excluded-tree"] += 1
            continue
        t = module_of(tf)
        if t is None:
            drops["ts-target-outside-scope"] += 1
            continue
        if tf.endswith((".scss", ".css", ".json", ".svg", ".png", ".html")):
            drops["ts-asset-target"] += 1
            continue
        sites.append({"f": f, "line": line, "s": module_of(f), "t": t, "spec": spec,
                      "lang": "ts", "node": "ts:" + tf, "snode": "ts:" + f, "tfile": tf,
                      "kind": kind, "public": public,
                      "text": raw_lines[line - 1].strip()[:200]})

# ---------------- module graph ----------------
NODES = sorted(MODULES) + [RESIDUAL]
weight = Counter()
for s in sites:
    if s["s"] != s["t"]:
        weight[(s["s"], s["t"])] += 1
edges = set(weight)
fo, fi = Counter(), Counter()
for a, b in edges:
    fo[a] += 1
    fi[b] += 1


def scc(nodes, edgeset):
    adj = defaultdict(list)
    for a, b in edgeset:
        adj[a].append(b)
    idx, low, on, st, out, n = {}, {}, set(), [], [], [0]
    for root in nodes:
        if root in idx:
            continue
        work = [(root, iter(adj[root]))]
        idx[root] = low[root] = n[0]; n[0] += 1; st.append(root); on.add(root)
        while work:
            v, it = work[-1]
            adv = False
            for w in it:
                if w not in idx:
                    idx[w] = low[w] = n[0]; n[0] += 1; st.append(w); on.add(w)
                    work.append((w, iter(adj[w]))); adv = True
                    break
                if w in on:
                    low[v] = min(low[v], idx[w])
            if adv:
                continue
            work.pop()
            if work:
                low[work[-1][0]] = min(low[work[-1][0]], low[v])
            if low[v] == idx[v]:
                comp = []
                while True:
                    w = st.pop(); on.discard(w); comp.append(w)
                    if w == v:
                        break
                out.append(comp)
    return out


def health(nodes, edgeset):
    fo_, fi_ = Counter(), Counter()
    for a, b in edgeset:
        fo_[a] += 1; fi_[b] += 1
    comps = [c for c in scc(nodes, edgeset) if len(c) > 1]
    inst = [fo_[m] / (fo_[m] + fi_[m]) for m in nodes if fo_[m] + fi_[m] > 0]
    mfi = statistics.median(fi_[m] for m in nodes)
    mfo = statistics.median(fo_[m] for m in nodes)
    top = max(nodes, key=lambda m: (fi_[m], m))
    gods = sorted((m for m in nodes if (mfi >= 1 and fi_[m] > 3 * mfi) or (mfo >= 1 and fo_[m] > 3 * mfo)),
                  key=lambda m: -(fi_[m] + fo_[m]))
    return {
        "nodes": len(nodes), "edges_actual": len(edgeset),
        "cycles": len(comps), "largest_cycle_size": max((len(c) for c in comps), default=0),
        "scc_sizes": sorted((len(c) for c in comps), reverse=True),
        "fan_in_max": max(fi_[m] for m in nodes), "fan_out_max": max(fo_[m] for m in nodes),
        "fan_in_median": mfi, "fan_out_median": mfo,
        "instability_mean": round(sum(inst) / len(inst), 4), "instability_modules_with_edges": len(inst),
        "dependency_attraction": round(fi_[top] / len(nodes), 4),
        "dependency_attraction_module": f"{top} (fan-in {fi_[top]})",
        "god_modules_rule": f"fan_in > 3*{mfi} or fan_out > 3*{mfo}",
        "god_modules": gods,
    }


full = health(NODES, edges)
named_nodes = sorted(MODULES)
named_edges = {e for e in edges if RESIDUAL not in e}
named_only = health(named_nodes, named_edges)
largest_scc = max(scc(NODES, edges), key=len)
scc_tiers = Counter(tier_of(m) for m in largest_scc)

# Newman Q on the file-level reference graph under the module partition.
# Node = TS file, or Go package directory (Go imports address packages, not files).
node_mod = {}
und = set()
for s in sites:
    a, b = s["snode"], s["node"]
    node_mod[a] = s["s"]; node_mod[b] = s["t"]
    if a != b:
        und.add((a, b) if a < b else (b, a))


def newman_q(und_edges, part):
    m = len(und_edges)
    deg, intra = Counter(), Counter()
    for a, b in und_edges:
        deg[part[a]] += 1; deg[part[b]] += 1
        if part[a] == part[b]:
            intra[part[a]] += 1
    return sum(intra[c] / m - (deg[c] / (2 * m)) ** 2 for c in deg)


q_all = newman_q(und, node_mod)
und_named = {(a, b) for a, b in und if node_mod[a] != RESIDUAL and node_mod[b] != RESIDUAL}
q_named = newman_q(und_named, node_mod)
und_go = {(a, b) for a, b in und if a.startswith("go:")}
und_ts = {(a, b) for a, b in und if a.startswith("ts:")}

# ---------------- declared graph (go.mod requires among workspace units) -------------
gomods = sorted(os.path.dirname(f) for f in allfiles
                if f.endswith("go.mod") and "/testdata/" not in f)
UNIT_OF_DIR = sorted(((d + "/" if d else "", d or ".") for d in gomods), key=lambda x: -len(x[0]))


def go_unit(path):
    for pre, u in UNIT_OF_DIR:
        if path.startswith(pre):
            return u
    return "."


MAPPED_UNITS = {g[:-3]: m for m, gs in MODULES.items() if tier_of(m) in ("1a", "1b") for g in gs}
MAPPED_UNITS["."] = "(root go module)"
direct = {}
for d in gomods:
    u = d or "."
    if u not in MAPPED_UNITS:
        continue
    req = set()
    inblock = False
    for ln in open(os.path.join(REPO, d, "go.mod")):
        ln = ln.rstrip()
        if ln.startswith("require ("):
            inblock = True; continue
        if inblock and ln.startswith(")"):
            inblock = False; continue
        m = re.match(r"\s*(?:require\s+)?(github\.com/grafana/grafana(?:/\S+)?)\s+v\S+(.*)$", ln)
        if m and (inblock or ln.startswith("require ")) and "// indirect" not in m.group(2):
            tu = m.group(1)[len(GOPFX) + 1:] or "."
            if tu in MAPPED_UNITS and tu != u:
                req.add(tu)
    direct[u] = req
declared_pairs = sorted((u, t) for u, ts in direct.items() for t in ts)

# observed unit-level Go references (canonical non-test scope)
obs_units = set()
for s in sites:
    if s["lang"] == "go":
        obs_units.add((go_unit(s["f"]), go_unit(s["node"][3:] + "/x")))
# test-inclusive observation, only to qualify declared-unused edges
obs_units_test = set(obs_units)
for row in open("workdir/grafana-out/go_imports.tsv"):
    f, line, imp = row.rstrip("\n").split("\t")
    if imp.startswith(GOPFX + "/") and not excluded_dir(f):
        obs_units_test.add((go_unit(f), go_unit(imp[len(GOPFX) + 1:] + "/x")))
declared_unused = [p for p in declared_pairs if p not in obs_units]
declared_unused_even_with_tests = [p for p in declared_pairs if p not in obs_units_test]

# ---------------- declared constraints: depguard + ESLint zone ----------------
DEPGUARD = {  # .golangci.yml linters.settings.depguard.rules (transcribed; main rule is third-party only)
    "apimachinery": {"files": ["pkg/apimachinery/"], "mode": "lax",
                     "allow": ["pkg/apimachinery"], "deny": ["pkg"]},
    "apiserver": {"files": ["pkg/apiserver/"], "mode": "lax",
                  "allow": ["pkg/apimachinery", "pkg/apiserver"], "deny": ["pkg"]},
    "apps-playlist": {"files": ["apps/playlist/"], "mode": "lax", "allow": [], "deny": ["pkg"]},
    "apps-dashboard": {"files": ["apps/dashboard/"], "mode": "lax",
                       "allow": ["pkg/apimachinery"], "deny": ["pkg"]},
    "apps-secret": {"files": ["apps/secret/"], "mode": "lax", "allow": [], "deny": ["pkg"]},
    "coreplugins": {"files": ["pkg/tsdb/%s/" % n for n in (
        "grafana-postgresql-datasource", "grafana-testdata-datasource", "azuremonitor",
        "graphite", "mysql", "cloudwatch", "loki", "jaeger", "influxdb")],
        "mode": "original", "allow": [],
        "deny": ["pkg/" + n for n in (
            "api", "cmd", "cuectx", "extensions", "kinds", "middleware", "modules", "registry",
            "services", "build", "codegen", "events", "ifaces", "kindsysreport", "mocks",
            "plugins", "setting", "util", "bus", "components", "expr", "infra", "login",
            "models", "server", "tests", "web", "tsdb/intervalv2")]},
    "storage-unified-apistore": {"files": ["pkg/storage/unified/apistore/"], "mode": "lax",
                                 "allow": ["pkg/apimachinery", "pkg/apiserver", "pkg/unified/resource"],
                                 "deny": ["pkg"]},
    "storage-unified-resource": {"files": ["pkg/storage/unified/resource/"], "mode": "lax",
                                 "allow": ["pkg/apimachinery"], "deny": ["pkg"]},
}
ZONE_PLUGINS = ["azuremonitor", "cloudwatch", "grafana-postgresql-datasource",
                "grafana-testdata-datasource", "graphite", "influxdb", "jaeger", "loki", "mysql"]
ZONE_PRE = tuple("public/app/plugins/datasource/%s/" % n for n in ZONE_PLUGINS)

_lines = {}


def src_line(f, n):
    if f not in _lines:
        _lines[f] = open(os.path.join(REPO, f), encoding="utf-8", errors="replace").read().split("\n")
    return _lines[f][n - 1] if 0 < n <= len(_lines[f]) else ""


breach_sites, allow_sites = [], []
checked_sources = set()     # modules whose outgoing edges are under a declaration
for m in MODULES:
    if tier_of(m) in ("1a", "1b"):
        checked_sources.add(m)
for n in ZONE_PLUGINS:
    checked_sources.add("plugin-datasource-" + n)
rule_site_counts = Counter()
for s in sites:
    f = s["f"]
    if s["lang"] == "go":
        su, tu = go_unit(f), go_unit(s["node"][3:] + "/x")
        reasons = []
        if su in direct and su != "." and tu != su and tu not in direct[su]:
            reasons.append("gomod-undeclared-require:%s->%s" % (su, tu))
        rel = s["spec"][len(GOPFX) + 1:]
        for rname, r in DEPGUARD.items():
            if not any(f.startswith(p) for p in r["files"]):
                continue
            rule_site_counts[rname] += 1
            dmatch = [d for d in r["deny"] if rel == d or rel.startswith(d + "/") or rel.startswith(d)]
            if not dmatch:
                continue
            amatch = [a for a in r["allow"] if rel.startswith(a)]
            if r["mode"] == "lax" and amatch and max(map(len, amatch)) > max(map(len, dmatch)):
                allow_sites.append({**{k: s[k] for k in ("f", "line", "s", "t", "spec")}, "rule": rname})
                continue
            reasons.append("depguard-deny:" + rname)
        if reasons:
            breach_sites.append({**{k: s[k] for k in ("f", "line", "s", "t", "spec")},
                                 "reasons": reasons,
                                 "nolint": "nolint" in src_line(f, s["line"])})
    elif f.startswith(ZONE_PRE) and f.endswith((".ts", ".tsx")):
        rule_site_counts["eslint-zone"] += 1
        tf = s["tfile"]
        if tf.startswith("public/") and not tf.startswith("public/app/plugins/"):
            prev = src_line(f, s["line"] - 1)
            breach_sites.append({**{k: s[k] for k in ("f", "line", "s", "t", "spec")},
                                 "reasons": ["eslint-zone"],
                                 "form": "relative" if s["spec"].startswith(".") else "alias",
                                 "eslint_disable": "eslint-disable" in prev or "eslint-disable" in src_line(f, s["line"])})

viol_edges = defaultdict(lambda: {"sites": 0, "reasons": set()})
for b in breach_sites:
    if b["s"] != b["t"]:
        v = viol_edges[(b["s"], b["t"])]
        v["sites"] += 1
        v["reasons"].update(r.split(":")[0] for r in b["reasons"])
allow_edges = Counter((a["s"], a["t"]) for a in allow_sites if a["s"] != a["t"])
# residual-sourced breaches (depguard rules on residual subtrees) extend the checked scope
residual_rule_sources = {b["s"] for b in breach_sites if b["s"] == RESIDUAL}
checked_edges = {e for e in edges if e[0] in checked_sources}
violations_named = {e: v for e, v in viol_edges.items() if e[0] in checked_sources}
violations_residual = {e: v for e, v in viol_edges.items() if e[0] not in checked_sources}

# ---------------- API boundary ratio ----------------
# Go: a package under internal/ is compiler-private to its parent tree; every other
# package is public. TS: tier 1d packages publish an `exports` map; a specifier that
# hits a declared entry is public, anything else (deep path, relative reach-in) leaks.
abr = Counter()
for s in sites:
    if s["s"] == s["t"]:
        continue
    if s["lang"] == "go":
        abr["go_total"] += 1
        if "/internal/" in s["spec"] + "/":
            abr["go_internal_reach"] += 1
    elif tier_of(s["t"]) == "1d":
        abr["ts_pkg_total"] += 1
        if s["public"] is True:
            abr["ts_pkg_declared_entry"] += 1
            if re.search(r"/internal(/|$)", s["spec"]):
                abr["ts_pkg_declared_internal_entry"] += 1
        else:
            abr["ts_pkg_leak"] += 1
    else:
        abr["ts_no_convention"] += 1
abr_den = abr["go_total"] + abr["ts_pkg_total"]
abr_num = abr["go_total"] - abr["go_internal_reach"] + abr["ts_pkg_declared_entry"]

# ---------------- giant-repo sample ----------------
central = sorted(named_nodes, key=lambda m: (-(fi[m] + fo[m]), m))[:10]
tiers = Counter(tier_of(m) for m in named_nodes)
quota = {t: 10 * n / len(named_nodes) for t, n in tiers.items()}
alloc = {t: int(q) for t, q in quota.items()}
for t in sorted(quota, key=lambda t: (-(quota[t] - alloc[t]), t))[:10 - sum(alloc.values())]:
    alloc[t] += 1
rng = random.Random(SEED)
rand = []
for t in sorted(alloc):
    pool = sorted(m for m in named_nodes if tier_of(m) == t and m not in central)
    rand += rng.sample(pool, alloc[t])
sampled = central + rand
sampled_set = set(sampled)

# ---------------- ISI candidates (two-stage, seed SEED) ----------------
by_pair = defaultdict(list)
for s in sites:
    if s["s"] != s["t"] and (s["s"] in sampled_set or s["t"] in sampled_set):
        by_pair[(s["s"], s["t"])].append(s)
pairs = sorted(by_pair)
weights = [len(by_pair[p]) for p in pairs]
rng2 = random.Random(SEED)
chosen, seen = [], set()
while len(chosen) < 20:
    p = rng2.choices(pairs, weights=weights, k=1)[0]
    s = rng2.choice(by_pair[p])
    key = (s["f"], s["line"], s["spec"])
    if key in seen:
        continue
    seen.add(key)
    chosen.append({"n": len(chosen), "src": s["s"], "dst": s["t"], "file": s["f"], "line": s["line"],
                   "spec": s["spec"], "lang": s["lang"], "pair_weight": len(by_pair[p]),
                   "target": s.get("tfile") or s["node"][3:]})

# ---------------- write ----------------
HDR = {"repo": "grafana/grafana", "url": "https://github.com/grafana/grafana.git",
       "sha": "5342253d0a4b144ab825c8ce055c7cff22fb105e", "clone_date": "2026-07-17"}


def dump(name, obj):
    with open(os.path.join(OUT, name), "w") as fh:
        json.dump({**HDR, **obj}, fh, indent=1, sort_keys=False)
        fh.write("\n")


dump("graph.json", {
    "nodes": NODES, "residual": RESIDUAL,
    "tiers": {m: tier_of(m) for m in NODES},
    "files_per_module": dict(sorted(files_per_module.items())),
    "edges": [[a, b, weight[(a, b)]] for a, b in sorted(edges)],
    "fan_in": {m: fi[m] for m in NODES}, "fan_out": {m: fo[m] for m in NODES},
})
dump("declared.json", {
    "source": "direct (non-indirect) go.mod require lines among the 28 mapped workspace units + the root Go module",
    "units": MAPPED_UNITS, "direct_requires": {u: sorted(v) for u, v in sorted(direct.items())},
    "declared_pairs": declared_pairs,
    "declared_unused": declared_unused,
    "declared_unused_even_counting_test_files": declared_unused_even_with_tests,
    "plugin_json": "44 manifests declare identity only (dependencies.plugins is [] or absent in all): no plugin-tier edges",
    "constraints": {"depguard": DEPGUARD, "eslint_zone": {"target_plugins": ZONE_PLUGINS,
                    "from": "public/", "except": "public/app/plugins/"}},
})
dump("violations.json", {
    "checked_source_modules": sorted(checked_sources),
    "checked_edges": len(checked_edges),
    "violation_edges": [{"src": a, "dst": b, "sites": v["sites"], "reasons": sorted(v["reasons"])}
                        for (a, b), v in sorted(violations_named.items())],
    "violation_edges_residual_sourced": [
        {"src": a, "dst": b, "sites": v["sites"], "reasons": sorted(v["reasons"])}
        for (a, b), v in sorted(violations_residual.items())],
    "breach_sites": breach_sites,
    "depguard_allowlisted_edges": [[a, b, n] for (a, b), n in sorted(allow_edges.items())],
    "depguard_allowlisted_sites": len(allow_sites),
    "rule_site_counts": dict(rule_site_counts),
})
sample_viol = {e for e in violations_named if e[0] in sampled_set}
dump("metrics_graph.json", {
    "mapped_files": len(mapped), "named_files": named_n,
    "go_source_files": len(go_files), "ts_source_files": len(ts_files),
    "reference_sites_total": len(sites),
    "reference_sites_cross_module": sum(weight.values()),
    "reference_sites_cross_module_by_lang": dict(Counter(s["lang"] for s in sites if s["s"] != s["t"])),
    "dropped_targets": dict(drops), "ts_unresolved": dict(ts_unresolved),
    "full_graph_with_residual": full,
    "named_only_graph": named_only,
    "largest_scc_tier_composition": dict(scc_tiers),
    "edges_by_source_tier": dict(Counter(tier_of(a) for a, b in edges)),
    "edges_by_tier_pair": {f"{a}->{b}": n for (a, b), n in sorted(
        Counter((tier_of(a), tier_of(b)) for a, b in edges).items())},
    "cross_language_edges": 0,
    "newman_q": round(q_all, 4), "newman_q_named_only": round(q_named, 4),
    "newman_q_go_only": round(newman_q(und_go, node_mod), 4),
    "newman_q_ts_only": round(newman_q(und_ts, node_mod), 4),
    "newman_q_graph": {"nodes": len(node_mod), "undirected_edges": len(und),
                       "go_package_nodes": sum(1 for n in node_mod if n.startswith("go:")),
                       "ts_file_nodes": sum(1 for n in node_mod if n.startswith("ts:"))},
    "edges_declared": len(declared_pairs),
    "declared_unused_edges": len(declared_unused),
    "declared_unused_even_counting_test_files": len(declared_unused_even_with_tests),
    "violations": len(violations_named), "violations_checked_edges": len(checked_edges),
    "violation_rate": round(len(violations_named) / len(checked_edges), 4) if checked_edges else None,
    "violation_sites": sum(v["sites"] for v in violations_named.values()),
    "violations_by_reason": dict(Counter(r for v in violations_named.values() for r in v["reasons"])),
    "violations_by_source_tier": dict(Counter(tier_of(a) for a, b in violations_named)),
    "checked_edges_by_source_tier": dict(Counter(tier_of(a) for a, b in checked_edges)),
    "violations_residual_sourced": len(violations_residual),
    "violations_sampled_scope": len(sample_viol),
    "violations_sampled_checked_edges": len({e for e in checked_edges if e[0] in sampled_set}),
    "depguard_allowlisted_edges": len(allow_edges),
    "api_boundary": {**dict(abr), "numerator": abr_num, "denominator": abr_den,
                     "ratio": round(abr_num / abr_den, 4)},
})
dump("sampled.json", {
    "seed": SEED, "rule": "protocol step 10: module count 214 > 200",
    "central_10": [{"module": m, "degree": fi[m] + fo[m], "fan_in": fi[m], "fan_out": fo[m]} for m in central],
    "random_10_stratified": rand, "strata_allocation": alloc,
    "strata_population": dict(tiers), "sampled": sampled,
})
dump("isi_candidates.json", {"seed": SEED, "frame_pairs": len(pairs), "frame_sites": sum(weights),
                              "sites": chosen})
rng3 = random.Random(SEED + 2)
ts_cross = [x for x in sites if x["lang"] == "ts" and x["s"] != x["t"]]
dump("spotcheck.json", {"purpose": "15 seeded TS cross-module sites for manual resolution check (seed SEED+2)",
                        "sites": [{k: x[k] for k in ("f", "line", "spec", "tfile", "s", "t", "kind", "text")}
                                  for x in rng3.sample(ts_cross, 15)]})
print(json.dumps({"sites": len(sites), "cross": sum(weight.values()), "edges": len(edges),
                  "full": {k: v for k, v in full.items() if k != "god_modules"},
                  "q": round(q_all, 4), "violations": len(violations_named),
                  "checked_edges": len(checked_edges), "declared": len(declared_pairs),
                  "unused": len(declared_unused), "abr": round(abr_num / abr_den, 4),
                  "drops": dict(drops), "unres": dict(ts_unresolved), "sampled": sampled}, indent=1))
