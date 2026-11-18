#!/usr/bin/env python3
"""Declared-vs-actual module graph for metabase/metabase (Clojure backend).

Declared graph: the :uses sets of .clj-kondo/config/modules/config.edn
(:metabase/modules); public surface: the per-module :api namespace sets.
Actual graph: the ns form (:require, :use, :require-macros, :import) of every
backend source file, each required namespace resolved to its defining file and
then to a module through the frozen map (data/module-maps/metabase.json).

Precision limits (stated, not hidden): only ns-form references are edges.
requiring-resolve, body-level (require ...), defenterprise namespace symbols,
defmethod extension of foreign multimethods, Toucan :model/X keywords, event
topics and the settings registry are counted as channels, never merged into
edges. Reader conditionals contribute every branch (:clj and :cljs).

Usage (from the lab root; python3.13 + networkx 3.6.1 for Newman Q):
  python3.13 scripts/metabase_graph.py --repo workdir/metabase \
      --map data/module-maps/metabase.json --out data/raw/metabase
"""
import argparse
import json
import os
import re
import statistics
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from git_cci import match_module  # same glob semantics as the CCI consumer

CONFIG = ".clj-kondo/config/modules/config.edn"
SRC_ROOTS = ["src/metabase", "enterprise/backend/src/metabase_enterprise"]
EXTS = (".clj", ".cljc", ".cljs")
IGNORE_KEY = ":clj-kondo/ignore"
LINTER = ":metabase/modules"


# --------------------------------------------------------------------------
# Minimal Clojure/EDN reader: enough for EDN config and ns forms.
# --------------------------------------------------------------------------
class Sym(str):
    """Symbol or keyword token; .pos = char offset, .ign = kondo-ignore marker."""
    pos = -1
    ign = False


class Str(str):
    pass


class Seq(list):
    kind = "list"   # list | vector | cond (reader conditional)
    pos = -1
    ign = False


DELIM = set(" \t\r\n,()[]{}\";")
CLOSE = {"(": ")", "[": "]", "{": "}"}


def _ignores(form):
    """True when a discarded/metadata form suppresses the modules linter."""
    if isinstance(form, dict) and IGNORE_KEY in form:
        v = form[IGNORE_KEY]
        return v is True or v == "true" or (isinstance(v, (list, set, frozenset)) and LINTER in v)
    return form == IGNORE_KEY


class Reader:
    def __init__(self, text, pos=0):
        self.t, self.i, self.n = text, pos, len(text)
        self.pending_ign = False

    def ws(self):
        t = self.t
        while self.i < self.n:
            c = t[self.i]
            if c in " \t\r\n,":
                self.i += 1
            elif c == ";":
                j = t.find("\n", self.i)
                self.i = self.n if j < 0 else j
            else:
                return

    def seq(self, close, kind, pos):
        out = Seq()
        out.kind, out.pos = kind, pos
        while True:
            self.ws()
            if self.i >= self.n:
                raise EOFError("unterminated collection")
            if self.t[self.i] == close:
                self.i += 1
                return out
            v = self.read()
            if v is not SKIP:
                out.append(v)

    def read(self):
        self.ws()
        if self.i >= self.n:
            raise EOFError
        t, pos = self.t, self.i
        c = t[pos]
        ign, self.pending_ign = self.pending_ign, False

        def mark(v):
            if ign and isinstance(v, (Sym, Seq)):
                v.ign = True
            return v

        if c in "([":
            self.i += 1
            return mark(self.seq(CLOSE[c], "list" if c == "(" else "vector", pos))
        if c == "{":
            self.i += 1
            items = self.seq("}", "map", pos)
            d = {}
            for k, v in zip(items[0::2], items[1::2]):
                try:
                    d[k] = v
                except TypeError:
                    pass
            return d
        if c == '"':
            j = pos + 1
            while t[j] != '"':
                j += 2 if t[j] == "\\" else 1
            self.i = j + 1
            return Str(t[pos + 1:j])
        if c == "\\":
            j = pos + 2
            while j < self.n and t[j] not in DELIM:
                j += 1
            self.i = j
            return Str(t[pos:j])
        if c == "^":
            self.i += 1
            meta = self.read()
            self.pending_ign = ign or _ignores(meta)
            return self.read()
        if c in "'`@~":
            self.i += 2 if t[pos:pos + 2] == "~@" else 1
            self.pending_ign = ign
            return self.read()
        if c == "#":
            d = t[pos + 1] if pos + 1 < self.n else ""
            if d == "{":
                self.i += 2
                items = self.seq("}", "set", pos)
                try:
                    return frozenset(items)
                except TypeError:
                    return list(items)
            if d == "_":
                self.i += 2
                dropped = self.read()
                self.pending_ign = ign or _ignores(dropped)
                return SKIP
            if d == "?":
                self.i += 3 if t[pos + 2] == "@" else 2
                self.ws()
                self.i += 1  # opening paren
                return mark(self.seq(")", "cond", pos))
            if d == '"':
                self.i += 1
                return self.read()
            if d in "('":
                self.i += 1
                return self.read()
            if d == "#":
                self.i += 2
                return self.read()
            # tagged literal / namespaced map: skip the tag, read the value
            j = pos + 1
            while j < self.n and t[j] not in DELIM:
                j += 1
            self.i = j
            return self.read()
        j = pos
        while j < self.n and t[j] not in DELIM:
            j += 1
        if j == pos:
            raise ValueError("unexpected %r at %d" % (c, pos))
        self.i = j
        s = Sym(t[pos:j])
        s.pos = pos
        return mark(s)


SKIP = object()


def read_all(text):
    r, out = Reader(text), []
    while True:
        r.ws()
        if r.i >= r.n:
            return out
        v = r.read()
        if v is not SKIP:
            out.append(v)


def read_ns_form(text):
    """First top-level (ns ...) form and the offset where it ends."""
    r = Reader(text)
    while True:
        r.ws()
        if r.i >= r.n:
            return None, 0
        v = r.read()
        if isinstance(v, Seq) and v.kind == "list" and v and v[0] == "ns":
            return v, r.i


def _self_check():
    f, _ = read_ns_form('(ns ^{:doc "x ; (not a comment)"} a.b "doc \\" q"\n'
                        ' (:require [a.c :as c] ; note\n'
                        '  #_{:clj-kondo/ignore [:metabase/modules]} [a.d :as d]\n'
                        '  ^{:clj-kondo/ignore [:metabase/modules]} [a.g :as g]\n'
                        '  #?(:clj [a.e :as e] :cljs [a.f :refer [x]]) [a [h :as h] i]))\n(def z 1)')
    refs = ns_refs(f)
    got = {(r["ns"], r["alias"], r["ign"]) for r in refs}
    assert got == {("a.c", "c", False), ("a.d", "d", True), ("a.g", "g", True),
                   ("a.e", "e", False), ("a.f", None, False),
                   ("a.h", "h", False), ("a.i", None, False)}, got
    cfg = read_all('{a {:uses #{b c} :api :any} ; c\n b {:uses :any}}')[0]
    assert cfg["a"][":uses"] == frozenset({"b", "c"}) and cfg["b"][":uses"] == ":any"


# --------------------------------------------------------------------------
# ns form -> references
# --------------------------------------------------------------------------
def _libspecs(items, prefix, kind, out, ign=False):
    for it in items:
        if isinstance(it, Seq) and it.kind == "cond":
            _libspecs(it[1::2], prefix, kind, out, ign)
        elif isinstance(it, Sym) and not it.startswith(":"):
            out.append({"ns": prefix + it, "alias": None, "kind": kind, "pos": it.pos,
                        "ign": ign or it.ign, "as_alias": False})
        elif isinstance(it, Seq) and it and isinstance(it[0], Sym):
            head, rest = it[0], it[1:]
            if rest and not (isinstance(rest[0], Sym) and rest[0].startswith(":")):
                _libspecs(rest, prefix + head + ".", kind, out, ign or it.ign)  # prefix list
                continue
            alias, as_alias = None, False
            for k, v in zip(rest[0::2], rest[1::2]):
                if k in (":as", ":as-alias") and isinstance(v, Sym):
                    alias, as_alias = str(v), k == ":as-alias"
            out.append({"ns": prefix + head, "alias": alias, "kind": kind, "pos": head.pos,
                        "ign": ign or it.ign or head.ign, "as_alias": as_alias})


def _imports(items, out):
    for it in items:
        if isinstance(it, Seq) and it.kind == "cond":
            _imports(it[1::2], out)
        elif isinstance(it, Sym) and "." in it:
            out.append({"ns": it.rsplit(".", 1)[0].replace("_", "-"), "alias": None,
                        "kind": "import", "pos": it.pos, "ign": it.ign, "as_alias": False})
        elif isinstance(it, Seq) and it and isinstance(it[0], Sym):
            out.append({"ns": it[0].replace("_", "-"), "alias": None, "kind": "import",
                        "pos": it[0].pos, "ign": it.ign or it[0].ign, "as_alias": False})


def ns_refs(form):
    out = []

    def clause(c):
        if isinstance(c, Seq) and c.kind == "cond":
            for b in c[1::2]:
                clause(b)
        elif isinstance(c, Seq) and c and isinstance(c[0], Sym):
            if c[0] in (":require", ":use", ":require-macros"):
                _libspecs(c[1:], "", c[0][1:], out)
            elif c[0] == ":import":
                _imports(c[1:], out)

    for c in form[2:]:
        clause(c)
    return out


# --------------------------------------------------------------------------
# kondo linter semantics (mirrors .clj-kondo/src/hooks/common/modules.clj)
# --------------------------------------------------------------------------
def kondo_module(ns):
    m = re.match(r"metabase-enterprise\.([^.]+)", ns)
    if m:
        return "enterprise/" + m.group(1)
    m = re.match(r"metabase\.([^.]+)", ns)
    return m.group(1) if m else None


def api_set(cfg, module):
    """frozenset of API namespaces, or None when unrestricted (:any / no config)."""
    if module not in cfg:
        return None
    a = cfg[module].get(":api")
    if a == ":any":
        return None
    if isinstance(a, frozenset):
        return a
    p = ("metabase-enterprise." + module.split("/", 1)[1]) if module.startswith("enterprise/") \
        else "metabase." + module
    return frozenset({p + ".api", p + ".core", p + ".init"})


def scc(nodes, adj):
    """Tarjan, iterative."""
    index, low, on, stack, out, idx = {}, {}, set(), [], [], [0]
    for root in nodes:
        if root in index:
            continue
        work = [(root, iter(adj.get(root, ())))]
        index[root] = low[root] = idx[0]; idx[0] += 1
        stack.append(root); on.add(root)
        while work:
            v, it = work[-1]
            for w in it:
                if w not in index:
                    index[w] = low[w] = idx[0]; idx[0] += 1
                    stack.append(w); on.add(w)
                    work.append((w, iter(adj.get(w, ()))))
                    break
                if w in on:
                    low[v] = min(low[v], index[w])
            else:
                work.pop()
                if work:
                    low[work[-1][0]] = min(low[work[-1][0]], low[v])
                if low[v] == index[v]:
                    comp = []
                    while True:
                        w = stack.pop(); on.discard(w); comp.append(w)
                        if w == v:
                            break
                    out.append(comp)
    return out


DEF_RE = re.compile(r"^\((?:[\w.\-]+/)?(def[\w\-]*[!*]?)\s+(\S+)", re.M)
NOT_SURFACE = {"defmethod", "defn-", "def-", "defmulti-"}
IMPORT_VARS_RE = re.compile(r"^\((?:[\w.\-]+/)?import-vars\b", re.M)


def public_symbols(text):
    """Public top-level vars: non-private def* forms + potemkin import-vars symbols."""
    names = []
    for m in DEF_RE.finditer(text):
        if m.group(1) in NOT_SURFACE or m.group(1).endswith("-"):
            continue
        tail = text[m.end(1):m.end(1) + 200].split("\n", 1)[0]
        if "^:private" in tail or ":private true" in tail:
            continue
        toks = re.sub(r"\^\{[^}]*\}|\^\S+", " ", tail).split()  # drop metadata before the name
        names.append(toks[0] if toks else m.group(2))
    for m in IMPORT_VARS_RE.finditer(text):
        try:
            form = Reader(text, m.start()).read()
        except (EOFError, ValueError, IndexError):
            continue
        for v in form[1:]:
            if isinstance(v, Seq):
                names.extend(str(x) for x in v[1:])
    return names


def public_surface(text):
    return len(public_symbols(text))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--map", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    _self_check()
    repo = args.repo
    mm = json.load(open(args.map))
    modules = mm["modules"]

    # ---- declared graph -------------------------------------------------
    top = read_all(open(os.path.join(repo, CONFIG)).read())[0]
    cfg = {str(k): v for k, v in top[":metabase/modules"].items()}
    backend = sorted(m for m in modules if not m.startswith("driver/"))
    drivers = sorted(m for m in modules if m.startswith("driver/"))
    assert set(cfg) == set(backend), (set(cfg) ^ set(backend))
    uses = {m: cfg[m].get(":uses") for m in backend}
    uses_any = sorted(m for m in backend if uses[m] == ":any")
    uses_missing = sorted(m for m in backend if uses[m] is None)
    declared = {(m, str(u)) for m in backend if isinstance(uses[m], frozenset) for u in uses[m]}
    api_any = sorted(m for m in backend if cfg[m].get(":api") == ":any")
    api_default = sorted(m for m in backend if cfg[m].get(":api") is None)
    friends = {(m, str(f)) for m in backend for f in (cfg[m].get(":friends") or ())}
    bypass = sorted(m for m in backend if cfg[m].get(":model-imports") == ":bypass")
    model_any = sorted(m for m in backend
                       if ":any" in (cfg[m].get(":model-imports"), cfg[m].get(":model-exports")))
    model_exports = {str(k): m for m in backend
                     for k in (cfg[m].get(":model-exports") or ()) if str(k) != ":any"}
    model_imports_n = sum(len(cfg[m].get(":model-imports") or ()) for m in backend
                          if isinstance(cfg[m].get(":model-imports"), frozenset))
    # driver plugins are linted by kondo as part of module `driver` (their
    # namespaces are metabase.driver.<name>); plugin-to-plugin dependencies are
    # declared in resources/metabase-plugin.yaml (dependencies: - plugin: ...).
    plugin_name, plugin_deps = {}, defaultdict(set)
    for d in drivers:
        n = d.split("/", 1)[1]
        y = os.path.join(repo, "modules/drivers", n, "resources/metabase", n, "metabase-plugin.yaml")
        txt = open(y).read() if os.path.exists(y) else ""
        m = re.search(r"^info:\s*\n\s+name:\s*(.+)$", txt, re.M)
        if m:
            plugin_name[m.group(1).strip()] = d
        plugin_deps[d] = set(x.strip() for x in re.findall(r"^\s*-\s*plugin:\s*(.+)$", txt, re.M))
    declared_plugin = {(d, plugin_name[p]) for d in drivers for p in plugin_deps[d] if p in plugin_name}

    def allowed(a, b):
        """(declared?, reason) for module edge a -> b against the DIRECT declared graph."""
        ka = "driver" if a.startswith("driver/") else a
        kb = "driver" if b.startswith("driver/") else b
        if a.startswith("driver/"):
            if (a, b) in declared_plugin:
                return True, "plugin-manifest"
            if ka == kb:
                return True, "driver-spi"          # plugin -> its host module `driver`
            if kb in (uses.get(ka) or ()):
                return True, "inherited-driver-uses"
            return False, "undeclared"
        if uses.get(ka) == ":any":
            return False, "uses-any"
        if kb in (uses.get(ka) or ()):
            return True, "uses"
        return False, "undeclared"

    # ---- source inventory ----------------------------------------------
    files = []
    roots = SRC_ROOTS + ["modules/drivers/%s/src" % d.split("/", 1)[1] for d in drivers]
    for root in roots:
        for dp, _, fns in os.walk(os.path.join(repo, root)):
            for fn in fns:
                if fn.endswith(EXTS):
                    files.append(os.path.relpath(os.path.join(dp, fn), repo))
    files.sort()
    owner, nsfile, parsed, unparsed, unmapped = {}, defaultdict(list), {}, [], []
    for f in files:
        mod = match_module(f, modules)
        if not mod:
            unmapped.append(f)
            continue
        text = open(os.path.join(repo, f), encoding="utf-8", errors="replace").read()
        try:
            form, end = read_ns_form(text)
        except (EOFError, ValueError, IndexError) as e:
            form, end = None, 0
        owner[f] = mod
        if form is None or len(form) < 2 or not isinstance(form[1], Sym):
            unparsed.append(f)
            continue
        ns = str(form[1])
        nsfile[ns].append(f)
        parsed[f] = (ns, form, end, text)
    kondo_disagree = [f for f, (ns, *_r) in parsed.items()
                      if not owner[f].startswith("driver/") and kondo_module(ns) != owner[f]]

    def target_file(ns, src):
        c = nsfile.get(ns)
        if not c:
            return None
        ext = os.path.splitext(src)[1]
        same = [x for x in c if x.endswith(ext)]
        return (same or c)[0]

    # ---- actual graph ----------------------------------------------------
    file_edges = []          # one row per cross-file ns-form reference
    pair_req = Counter()     # (a,b) -> require-level references
    pair_sites = Counter()   # (a,b) -> usage sites (alias-qualified tokens; >= 1 per require)
    edge_reasons = defaultdict(Counter)
    api_stats = Counter()
    api_sites = Counter()
    friend_edges, suppressed_refs, rest_rule = Counter(), [], []
    file_pairs = set()
    unresolved_mb = Counter()
    kinds = Counter()
    for f, (ns, form, end, text) in parsed.items():
        a = owner[f]
        body = "\n".join(l for l in text[end:].split("\n") if not l.lstrip().startswith(";"))
        for r in ns_refs(form):
            tf = target_file(r["ns"], f)
            if tf is None:
                if r["ns"].startswith(("metabase.", "metabase-enterprise.")) and r["kind"] != "import":
                    unresolved_mb[r["ns"]] += 1
                continue
            if tf != f:
                file_pairs.add((f, tf) if f < tf else (tf, f))
            b = owner[tf]
            if a == b:
                continue
            kinds[r["kind"] + ("/as-alias" if r["as_alias"] else "")] += 1
            line = text.count("\n", 0, r["pos"]) + 1
            nsites = 0
            if r["alias"]:
                nsites = len(re.findall(r"(?<![A-Za-z0-9_.*+!?<>=/'\-])" + re.escape(r["alias"]) +
                                        r"/[A-Za-z0-9*+!?<>=_.'\-]+", body))
            nsites = max(nsites, 1)
            ok, why = allowed(a, b)
            if r["ign"]:
                suppressed_refs.append({"file": f, "line": line, "ns": r["ns"], "src": a, "dst": b,
                                        "declared": ok})
            pair_req[(a, b)] += 1
            pair_sites[(a, b)] += nsites
            edge_reasons[(a, b)]["suppressed" if r["ign"] else "plain"] += 1
            # public-surface check (target module's :api set; friends are a guarded bypass)
            tb_api = None if b.startswith("driver/") else api_set(cfg, b)
            if tb_api is None:
                cls = "no_surface"
            elif r["ns"] in tb_api:
                cls = "api"
            elif (b, "driver" if a.startswith("driver/") else a) in friends:
                cls = "friend_internal"
                friend_edges[(a, b)] += 1
            else:
                cls = "internal"
            api_stats[cls] += 1
            api_sites[cls] += nsites
            ka = "driver" if a.startswith("driver/") else a
            if b.endswith("-rest") and not ka.endswith(("-rest", "-routes", "core")):
                rest_rule.append([f, line, r["ns"]])
            file_edges.append((f, tf, a, b, r["ns"], r["alias"] or "", line, r["kind"], nsites,
                               cls, why, int(r["ign"])))

    edges = sorted(pair_req)
    named = sorted(modules)
    adj, radj = defaultdict(set), defaultdict(set)
    for a, b in edges:
        adj[a].add(b); radj[b].add(a)
    viol, guarded = [], []
    for a, b in edges:
        ok, why = allowed(a, b)
        if not ok:
            all_suppressed = edge_reasons[(a, b)]["plain"] == 0
            g = "uses-any" if why == "uses-any" else ("inline-kondo-ignore" if all_suppressed else None)
            viol.append({"src": a, "dst": b, "requires": pair_req[(a, b)], "guard": g})
            if g:
                guarded.append((a, b))
    declared_all = declared | declared_plugin
    declared_unused = sorted(e for e in declared_all if e not in pair_req)
    declared_unknown_target = sorted(e for e in declared if e[1] not in modules)

    fan_in = {m: len(radj[m]) for m in named}
    fan_out = {m: len(adj[m]) for m in named}
    inst = [fan_out[m] / (fan_in[m] + fan_out[m]) for m in named if fan_in[m] + fan_out[m]]
    comps = [c for c in scc(named, adj) if len(c) > 1]
    comps.sort(key=len, reverse=True)
    med_in, med_out = statistics.median(fan_in.values()), statistics.median(fan_out.values())
    god = sorted((m for m in named if fan_in[m] > 3 * med_in or fan_out[m] > 3 * med_out),
                 key=lambda m: -(fan_in[m] + fan_out[m]))
    top_in = max(named, key=lambda m: fan_in[m])

    # Newman Q: file-level undirected deduped reference graph under the module partition
    try:
        import networkx as nx
        g = nx.Graph()
        g.add_nodes_from(owner)
        g.add_edges_from(file_pairs)
        part = defaultdict(set)
        for f, m in owner.items():
            part[m].add(f)
        newman_q = round(nx.community.modularity(g, part.values()), 4)
        nx_version = nx.__version__
    except ImportError:
        newman_q, nx_version = {"nc": "tooling-failed"}, None

    # public surface per module (complexity concentration)
    surface, ns_count = {}, Counter(owner.values())
    for m in named:
        aset = None if m.startswith("driver/") else api_set(cfg, m)
        n = 0
        for f, (ns, _f, _e, text) in parsed.items():
            if owner[f] == m and (aset is None or ns in aset):
                n += public_surface(text)
        surface[m] = n
    with_src = [m for m in named if ns_count[m]]
    mean_surface = sum(surface[m] for m in with_src) / len(with_src)
    top_surface = max(with_src, key=lambda m: surface[m])
    api_ns_missing = sorted("%s:%s" % (m, n) for m in backend if isinstance(cfg[m].get(":api"), frozenset)
                            for n in cfg[m][":api"] if n not in nsfile)

    total_req = sum(api_stats.values())
    with_surface = total_req - api_stats["no_surface"]
    out = {
        "repo": "metabase/metabase",
        "url": "https://github.com/metabase/metabase.git",
        "sha": "3df32386973f087c532367ed11ecf37739567020",
        "clone_date": "2026-07-17",
        "extractor": "scripts/metabase_graph.py",
        "files_scanned": len(files), "files_mapped": len(owner), "files_unmapped": unmapped,
        "files_without_ns_form": unparsed,
        "kondo_module_vs_map_disagreements": kondo_disagree,
        "namespaces": len(nsfile),
        "unresolved_metabase_requires": dict(unresolved_mb.most_common(40)),
        "unresolved_metabase_requires_total": sum(unresolved_mb.values()),
        "reference_kinds": dict(kinds),
        "modules_declared": len(cfg) + len(drivers),
        "modules_detected": len(named),
        "modules_without_source": sorted(m for m in named if not ns_count[m]),
        "edges_declared": len(declared_all),
        "edges_declared_detail": {
            "kondo_uses_explicit": len(declared), "plugin_manifest": len(declared_plugin),
            "declared_targets_not_in_map": declared_unknown_target,
            "driver_plugin_rule": "driver/<x> sources are linted by the project as kondo module "
                                  "`driver`: edges to `driver` (SPI host) and to uses(driver) are "
                                  "treated as declared but NOT added to edges_declared"},
        "edges_actual": len(edges),
        "references_cross_module": total_req,
        "usage_sites_cross_module": sum(pair_sites.values()),
        "violations": len(viol),
        "violation_rate": round(len(viol) / len(edges), 4),
        "guarded_violations": len(guarded),
        "violations_unguarded": len(viol) - len(guarded),
        "violations_detail": viol,
        "declared_unused_edges": len(declared_unused),
        "declared_unused_detail": ["%s -> %s" % e for e in declared_unused],
        "guarded_idiom": {
            "uses_any_modules": uses_any, "uses_unlisted_modules": uses_missing,
            "api_any_modules": api_any, "api_default_convention_modules": api_default,
            "friends_grants": len(friends),
            "friends_grants_detail": sorted("%s <- %s" % e for e in friends),
            "model_imports_bypass_modules": bypass, "model_any_modules": model_any,
            "model_exports_declared": len(model_exports), "model_imports_declared": model_imports_n,
            "inline_kondo_ignore_cross_module_refs": suppressed_refs,
            "friend_internal_references": api_stats["friend_internal"],
            "friend_internal_module_edges": len(friend_edges),
            "edges_from_uses_any_modules": sum(1 for a, _b in edges if uses.get(a) == ":any"),
            "rest_rule_hits": rest_rule,
        },
        "cycles": len(comps),
        "largest_cycle_size": len(comps[0]) if comps else 0,
        "cycle_sizes": [len(c) for c in comps],
        "largest_cycle_members": sorted(comps[0]) if comps else [],
        "fan_in_max": max(fan_in.values()), "fan_in_median": med_in,
        "fan_out_max": max(fan_out.values()), "fan_out_median": med_out,
        "instability_mean": round(sum(inst) / len(inst), 4),
        "instability_modules_with_edges": len(inst),
        "dependency_attraction": round(fan_in[top_in] / len(named), 4),
        "dependency_attraction_module": "%s (fan-in %d)" % (top_in, fan_in[top_in]),
        "newman_q": newman_q,
        "newman_q_detail": {"files": len(owner), "file_pairs": len(file_pairs), "networkx": nx_version},
        "complexity_concentration": round(surface[top_surface] / mean_surface, 4),
        "complexity_concentration_detail": {
            "max_module": top_surface, "max_surface": surface[top_surface],
            "mean_surface": round(mean_surface, 2), "modules_with_source": len(with_src),
            "proxy": "public top-level def* forms + potemkin import-vars symbols in the module's "
                     ":api namespaces (all namespaces when :api is :any or for driver plugins)",
            "declared_api_namespaces_not_found": api_ns_missing},
        "api_boundary_ratio": round(api_stats["api"] / with_surface, 4),
        "api_boundary_ratio_detail": {
            "unit": "ns-form reference (require/use/import), the linter's own unit",
            "references": dict(api_stats),
            "ratio_over_all_references_no_surface_as_miss": round(api_stats["api"] / total_req, 4),
            "ratio_over_all_references_no_surface_as_hit":
                round((api_stats["api"] + api_stats["no_surface"]) / total_req, 4),
            "usage_sites": dict(api_sites),
            "ratio_usage_site_weighted":
                round(api_sites["api"] / (sum(api_sites.values()) - api_sites["no_surface"]), 4)},
        "god_modules_rule": "fan_in > 3*median_fan_in (%s) or fan_out > 3*median_fan_out (%s)"
                            % (3 * med_in, 3 * med_out),
        "god_modules": god,
        "degrees": {m: [fan_in[m], fan_out[m]] for m in named},
        "surface": surface,
        "pairs": [[a, b, pair_req[(a, b)], pair_sites[(a, b)]] for a, b in edges],
    }
    os.makedirs(args.out, exist_ok=True)
    json.dump(out, open(os.path.join(args.out, "graph.json"), "w"), indent=1)
    with open(os.path.join(args.out, "file_edges.tsv"), "w") as fh:
        fh.write("src_file\tdst_file\tsrc_module\tdst_module\tns\talias\tline\tkind\tusage_sites\t"
                 "surface_class\tdeclared_reason\tkondo_ignore\n")
        for row in sorted(file_edges):
            fh.write("\t".join(str(x) for x in row) + "\n")
    brief = {k: v for k, v in out.items()
             if k not in ("degrees", "surface", "pairs", "violations_detail", "declared_unused_detail",
                          "guarded_idiom", "god_modules", "largest_cycle_members")}
    print(json.dumps(brief, indent=1))


if __name__ == "__main__":
    main()
