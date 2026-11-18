#!/usr/bin/env python3.13
"""moodle/moodle declared + actual module graph, graph health, sampling, ISI frame.

Repo: https://github.com/moodle/moodle.git
Pinned SHA: 23f47c2e4349231defd8cf56935558e41242ea8e (clone date 2026-07-17)
Consumes the frozen module map data/module-maps/moodle.json (468 named modules,
one directory glob each, LONGEST-PREFIX-WINS; residual `core`).

No PHP toolchain exists on the measurement host, so the actual graph is a token
scan in Python (graded scan-verified, see commands.sh for the spot checks):

LEXING      comments, string literals, heredocs and inline HTML are blanked
            (newlines kept, so line numbers are real) before any reference is
            matched. A commented-out or quoted class name is never a reference.
SYMBOLS     every class/interface/trait/enum (namespace-qualified) and every
            brace-depth-0 function defined in an in-scope .php file; class_alias()
            targets and db/renamedclasses.php entries are indexed as aliases.
            This covers both resolution regimes Moodle uses: namespaced classes
            under classes/ (the component autoloader) and legacy global classes
            and functions in lib.php/locallib.php. A name defined in more than
            one module is AMBIGUOUS and dropped (counted).
REFERENCES  class contexts: new X, X::, extends/implements, instanceof, catch,
            parameter/property/return types, trait use, attributes, any
            backslash-qualified name; resolved with PHP name rules (use imports,
            current namespace, no global fallback for classes). Function calls:
            name( not preceded by ->, ::, function, new; resolved against the
            global function index. A qualified name whose class file is not in
            the index but whose first namespace segment is a frankenstyle
            component resolves to that component (counted separately).
NOT SEEN    $obj->method() dispatch on untyped values, global constants, variable
            class names, string class names, include paths; the string channels
            are counted by scripts/moodle_channels.py and never merged in.

DECLARED    version.php `$plugin->dependencies` keys + subplugin -> owner edges
            from db/subplugins.json (the partial graph recorded at screening).

Usage (lab root):
  python3.13 scripts/moodle_graph.py workdir/moodle data/raw/moodle
"""
import bisect
import fnmatch
import json
import os
import random
import re
import subprocess
import sys
from collections import Counter, defaultdict

SEED = 20261118
MAP_PATH = "data/module-maps/moodle.json"
HEADER = {"repo": "moodle/moodle", "url": "https://github.com/moodle/moodle.git",
          "sha": "23f47c2e4349231defd8cf56935558e41242ea8e", "clone_date": "2026-07-17"}

NAME = r"\\?[A-Za-z_]\w*(?:\\[A-Za-z_]\w*)*"
NB = r"(?<![\w\\$>:])"   # not inside a name, a variable, ->member or ::member

STRIP_RE = re.compile(r"""
    (?P<c1>//(?:(?!\?>)[^\n])*|\#(?!\[)(?:(?!\?>)[^\n])*)
  | (?P<c2>/\*.*?\*/)
  | (?P<s1>'(?:\\.|[^'\\])*')
  | (?P<s2>"(?:\\.|[^"\\])*")
  | (?P<hd><<<[ \t]*(?P<q>['"]?)(?P<tag>[A-Za-z_]\w*)(?P=q)\n.*?\n[ \t]*(?P=tag)\b)
  | (?P<html>\?>.*?(?:<\?php|<\?=|\Z))
""", re.S | re.X)
OPEN_RE = re.compile(r"<\?php|<\?=")


def strip_php(text, keep_strings=False):
    """Blank comments/HTML (and strings unless keep_strings); newlines survive."""
    m = OPEN_RE.search(text)
    if not m:
        return "\n" * text.count("\n")
    text = "\n" * text.count("\n", 0, m.end()) + text[m.end():]

    def rep(mm):
        s = mm.group(0)
        if keep_strings and mm.lastgroup in ("s1", "s2", "hd"):
            return s
        nl = "\n" * s.count("\n")
        return ("''" + nl) if mm.lastgroup in ("s1", "s2", "hd") else (" " + nl)
    return STRIP_RE.sub(rep, text)


def load_map():
    mm = json.load(open(MAP_PATH))
    prefixes = sorted(((g[0][:-2], n) for n, g in mm["modules"].items()),
                      key=lambda x: -len(x[0]))          # "dir/" , longest first
    return mm, prefixes


def module_of(path, prefixes, cache={}):
    d = path.rsplit("/", 1)[0] + "/"
    if d not in cache:
        cache[d] = next((n for p, n in prefixes if d.startswith(p)), "core")
    return cache[d]


def in_scope(path, excludes, _re=[]):
    if not _re:
        _re.append(re.compile("|".join(fnmatch.translate(g) for g in excludes)))
    return not _re[0].match(path)


NS_RE = re.compile(r"^[ \t]*namespace\s+([\w\\]+)\s*[;{]", re.M)
USE_RE = re.compile(r"^use\s+(?:(function|const)\s+)?([^;(]+);", re.M)
DEF_RE = re.compile(
    r"[{}]|\bfunction\s+&?\s*([A-Za-z_]\w*)\s*\(|"
    + NB + r"(?:(?:abstract|final|readonly)\s+)*\b(class|interface|trait|enum)\s+([A-Za-z_]\w*)")
ALIAS_RE = re.compile(
    r"\bclass_alias\(\s*['\"]?(\\?[\w\\]+?)(?:::class)?['\"]?\s*,\s*"
    r"(['\"]?)(\\?[\w\\]+?)(::class)?['\"]?\s*[,)]")


class PhpFile:
    """Lexed file: namespace, use aliases, definitions, code with imports blanked."""

    def __init__(self, text):
        code = strip_php(text)
        m = NS_RE.search(code)
        self.ns = m.group(1) if m else ""
        self.aliases, self.fn_aliases = {}, {}
        for m in USE_RE.finditer(code):
            if m.group(1) == "const":
                continue
            body = m.group(2).strip()
            g = re.match(r"\\?([\w\\]+)\\\s*\{(.*)\}$", body, re.S)
            items = ([g.group(1) + "\\" + i.strip() for i in g.group(2).split(",")]
                     if g else [i.strip() for i in body.split(",")])
            for it in items:
                mm = re.match(r"\\?([\w\\]+)(?:\s+as\s+(\w+))?$", it)
                if mm:
                    fq = mm.group(1)
                    alias = (mm.group(2) or fq.rsplit("\\", 1)[-1]).lower()
                    (self.fn_aliases if m.group(1) else self.aliases)[alias] = fq
        code = USE_RE.sub(lambda mm: "\n" * mm.group(0).count("\n"), code)
        code = NS_RE.sub("", code, count=1)
        self.code = code
        self.starts = [0] + [i + 1 for i, c in enumerate(code) if c == "\n"]
        self.classes, self.functions = [], []           # (fqn_lower, line)
        depth = 0
        pre = (self.ns + "\\") if self.ns else ""
        for m in DEF_RE.finditer(code):
            t = m.group(0)
            if t == "{":
                depth += 1
            elif t == "}":
                depth -= 1
            elif m.group(1):
                if depth == 0:
                    self.functions.append(((pre + m.group(1)).lower(), self.line(m.start())))
            elif m.group(3).lower() not in ("extends", "implements"):
                self.classes.append(((pre + m.group(3)).lower(), self.line(m.start())))

    def line(self, pos):
        return bisect.bisect_right(self.starts, pos)

    def fq_class(self, name):
        if name.startswith("\\"):
            return name[1:].lower()
        first, _, rest = name.partition("\\")
        fl = first.lower()
        if fl == "namespace":
            return (self.ns + "\\" + rest).lower()
        if fl in self.aliases:
            return (self.aliases[fl] + ("\\" + rest if rest else "")).lower()
        return (((self.ns + "\\") if self.ns else "") + name).lower()


N = NAME
CLASS_PATTERNS = [(k, re.compile(p)) for k, p in [
    ("new", r"\bnew\s+(" + N + r")"),
    ("static", NB + r"(" + N + r")\s*::"),
    ("inherit", r"\b(?:extends|implements)\s+(" + N + r"(?:\s*,\s*" + N + r")*)"),
    ("instanceof", r"\binstanceof\s+(" + N + r")"),
    ("catch", r"\bcatch\s*\(\s*(" + N + r"(?:\s*\|\s*" + N + r")*)"),
    ("type", NB + r"((?:" + N + r"\s*\|\s*)*" + N + r")\s+(?:&\s*)?(?:\.\.\.\s*)?\$\w"),
    ("type", r"\)\s*:\s*\??\s*((?:" + N + r"\s*\|\s*)*" + N + r")\s*(?:[{;]|=>)"),
    ("trait", r"(?m)^[ \t]+use\s+(" + N + r"(?:\s*,\s*" + N + r")*)\s*[;{]"),
    ("attribute", r"#\[\s*(" + N + r")"),
    ("qualified", NB + r"(\\?[A-Za-z_]\w*(?:\\[A-Za-z_]\w*)+|\\[A-Za-z_]\w*)"),
]]
NAME_RE = re.compile(N)
CALL_RE = re.compile(NB + r"(?:(function|new|fn)\s+&?\s*)?([A-Za-z_]\w*)\s*\(")
SKIP = {"self", "static", "parent"}


def references(pf):
    """Yield (pos, kind, raw_name, is_call) for every candidate reference."""
    code, seen = pf.code, set()
    for kind, rx in CLASS_PATTERNS:
        for m in rx.finditer(code):
            for nm in NAME_RE.finditer(code, m.start(1), m.end(1)):
                name = nm.group(0)
                if nm.start() in seen or name.lower() in SKIP:
                    continue
                seen.add(nm.start())
                call = False
                if kind == "qualified":
                    call = (code[nm.end():nm.end() + 40].lstrip()[:1] == "("
                            and not re.search(r"\bnew\s+$", code[max(0, nm.start() - 12):nm.start()]))
                yield nm.start(), kind, name, call
    for m in CALL_RE.finditer(code):
        if not m.group(1) and m.start(2) not in seen:
            yield m.start(2), "call", m.group(2), True


def scan_definitions(root, files, prefixes):
    """-> parsed files, class index, function index, ambiguity counts."""
    parsed, cls, fn, alias_raw = {}, defaultdict(set), defaultdict(set), []
    for f in files:
        text = open(os.path.join(root, f), encoding="utf-8", errors="replace").read()
        pf = parsed[f] = PhpFile(text)
        for name, _ in pf.classes:
            cls[name].add(f)
        for name, _ in pf.functions:
            fn[name].add(f)
        if "class_alias" in text or f.endswith("db/renamedclasses.php"):
            raw = strip_php(text, keep_strings=True)
            for m in ALIAS_RE.finditer(raw):
                old = m.group(3).replace("\\\\", "\\")
                old = pf.fq_class(old) if m.group(4) else old.lstrip("\\").lower()
                alias_raw.append((old, None, f))
            if f.endswith("db/renamedclasses.php"):
                for m in re.finditer(r"['\"]\\*([\w\\]+)['\"]\s*=>\s*['\"]\\*([\w\\]+)['\"]", raw):
                    alias_raw.append((m.group(1).replace("\\\\", "\\").lower(),
                                      m.group(2).replace("\\\\", "\\").lower(), f))

    def collapse(index):
        out, ambiguous = {}, 0
        for name, fs in index.items():
            if len({module_of(f, prefixes) for f in fs}) > 1:
                ambiguous += 1
            else:
                out[name] = sorted(fs)[0]
        return out, ambiguous
    cls_ix, amb_c = collapse(cls)
    fn_ix, amb_f = collapse(fn)
    aliases = 0
    for old, new, f in alias_raw:                       # aliases never override a definition
        target = cls_ix.get(new) if new else f
        if target and old not in cls_ix and old not in cls:
            cls_ix[old] = target
            aliases += 1
    return parsed, cls_ix, fn_ix, {"ambiguous_class_names_dropped": amb_c,
                                   "ambiguous_function_names_dropped": amb_f,
                                   "class_aliases_indexed": aliases}


def declared_graph(root, mm):
    """version.php dependencies + subplugin -> owner; returns edge -> source kind."""
    mods = mm["modules"]
    dir_of = {n: g[0][:-3] for n, g in mods.items()}
    by_dir = {d: n for n, d in dir_of.items()}
    edges, unknown_targets = {}, []
    for n, d in dir_of.items():
        vp = os.path.join(root, d, "version.php")
        if os.path.isfile(vp):
            raw = strip_php(open(vp, encoding="utf-8", errors="replace").read(), True)
            for m in re.finditer(r"\$plugin->dependencies\s*=\s*(?:\[|array\s*\()(.*?)(?:\]|\))\s*;", raw, re.S):
                for dep in re.findall(r"['\"](\w+)['\"]\s*=>", m.group(1)):
                    if dep in mods and dep != n:
                        edges[(n, dep)] = "version.php"
                    elif dep != n:
                        unknown_targets.append((n, dep))
        spf = os.path.join(root, d, "db", "subplugins.json")
        if os.path.isfile(spf):                          # same enumeration as screening
            sp = json.load(open(spf))
            ent = ({t: os.path.join(d, r) for t, r in sp["subplugintypes"].items()}
                   if "subplugintypes" in sp else
                   {t: os.path.join("public", r) for t, r in sp.get("plugintypes", {}).items()})
            for sdir in ent.values():
                for child, cd in dir_of.items():
                    if os.path.dirname(cd) == os.path.normpath(sdir):
                        edges.setdefault((child, n), "subplugin-owner")
    return edges, unknown_targets, by_dir


def tarjan_scc(nodes, adj):
    index, low, on, stack, out, counter = {}, {}, set(), [], [], [0]
    for root in nodes:
        if root in index:
            continue
        work = [(root, iter(adj.get(root, ())))]
        index[root] = low[root] = counter[0]; counter[0] += 1
        stack.append(root); on.add(root)
        while work:
            v, it = work[-1]
            for w in it:
                if w not in index:
                    index[w] = low[w] = counter[0]; counter[0] += 1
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


def median(xs):
    xs = sorted(xs)
    n = len(xs)
    return xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2


def newman_q(file_edges, comm):
    """Modularity of an undirected, deduped file graph under partition comm."""
    m = len(file_edges)
    deg, inside = Counter(), Counter()
    for a, b in file_edges:
        deg[a] += 1; deg[b] += 1
        if comm[a] == comm[b]:
            inside[comm[a]] += 1
    tot = Counter()
    for f, d in deg.items():
        tot[comm[f]] += d
    return sum(inside[c] / m - (tot[c] / (2 * m)) ** 2 for c in tot) if m else 0.0


def stratum(name):
    for p in ("block_", "mod_", "repository_", "qbank_", "qtype_", "core_"):
        if name.startswith(p):
            return p
    return "other"


def is_public_symbol(fqn, target_file, module_dir):
    """Supplementary API-boundary proxy (NOT a declared convention, see metrics)."""
    rel = target_file[len(module_dir) + 1:]
    if rel.startswith("classes/"):
        return "\\local\\" not in "\\" + fqn + "\\" and "/local/" not in "/" + rel
    return rel in ("lib.php", "externallib.php")


def main():
    root, out = sys.argv[1], sys.argv[2]
    mm, prefixes = load_map()
    named = sorted(mm["modules"])
    tracked = subprocess.run(["git", "-C", root, "ls-files"], capture_output=True,
                             text=True, check=True).stdout.splitlines()
    scope = [f for f in tracked if in_scope(f, mm["exclude"])]
    frozen = set(open(os.path.join(out, "files_app.txt")).read().splitlines())
    assert set(scope) == frozen, "map excludes must reproduce the screening file list"
    files = sorted(f for f in scope if f.endswith(".php"))

    parsed, cls_ix, fn_ix, stats = scan_definitions(root, files, prefixes)
    mod_set = set(named)
    sites = defaultdict(list)       # (src, dst) -> [[file, line, kind, symbol, target_file]]
    file_edges = set()
    tally = Counter()
    for f in files:
        pf, src = parsed[f], module_of(f, prefixes)
        for pos, kind, name, call in references(pf):
            target, sym = None, None
            if kind == "call" and "\\" not in name:
                low = name.lower()
                for cand in ([pf.fn_aliases[low].lower()] if low in pf.fn_aliases else
                             ([(pf.ns + "\\" + low).lower()] if pf.ns else []) + [low]):
                    if cand in fn_ix:
                        target, sym = fn_ix[cand], cand + "()"
                        break
            else:
                fq = pf.fq_class(name)
                if call and fq in fn_ix:
                    target, sym = fn_ix[fq], fq + "()"
                elif fq in cls_ix:
                    target, sym = cls_ix[fq], fq
                elif "\\" in fq:
                    seg = fq.split("\\", 1)[0]
                    dst = "core" if seg == "core" else seg if seg in mod_set else None
                    if dst and dst != src:
                        tally["sites_resolved_by_namespace_prefix_only"] += 1
                        sites[(src, dst)].append([f, pf.line(pos), kind, fq, None])
                    continue
            if not target:
                continue
            dst = module_of(target, prefixes)
            tally["sites_resolved_total"] += 1
            if target != f:
                file_edges.add((f, target) if f < target else (target, f))
            if dst != src:
                sites[(src, dst)].append([f, pf.line(pos), kind, sym, target])

    # ---- module graphs -------------------------------------------------------
    nn = {p: s for p, s in sites.items() if p[0] != "core" and p[1] != "core"}
    edges = sorted(nn)
    adj, fan_in, fan_out = defaultdict(set), Counter(), Counter()
    for s, t in edges:
        adj[s].add(t); fan_out[s] += 1; fan_in[t] += 1
    fi = {m: fan_in[m] for m in named}
    fo = {m: fan_out[m] for m in named}
    inst = [fo[m] / (fi[m] + fo[m]) for m in named if fi[m] + fo[m]]
    sccs = sorted((sorted(c) for c in tarjan_scc(named, adj) if len(c) > 1), key=len, reverse=True)

    declared, unknown_targets, _ = declared_graph(root, mm)
    dset = set(declared)
    closure = {m: set() for m in named}
    dadj = defaultdict(set)
    for s, t in dset:
        dadj[s].add(t)
    for m in named:
        todo = list(dadj[m])
        while todo:
            x = todo.pop()
            if x not in closure[m]:
                closure[m].add(x); todo.extend(dadj[x])
    viol = [e for e in edges if e not in dset]
    viol_trans = [e for e in edges if e[1] not in closure[e[0]]]
    is_plugin = lambda m: not m.startswith("core_")
    pp = [e for e in edges if is_plugin(e[0]) and is_plugin(e[1])]
    pp_viol = [e for e in pp if e not in dset]
    declarers = {s for (s, t), k in declared.items() if k == "version.php"}
    dp = [e for e in pp if e[0] in declarers]
    unused = sorted(e for e in dset if e not in nn)

    # guarded: every site of the violation edge sits <= 15 lines below an
    # existence/enablement probe (window heuristic on the raw source).
    guard_re = re.compile(r"class_exists\(|function_exists\(|method_exists\(|get_plugin_directory\(|"
                          r"get_component_directory\(|is_plugin_enabled\(|plugin_manager|is_enabled\(|"
                          r"get_plugin_list\(|file_exists\(")
    raw_lines = {}

    def guarded_site(f, line):
        if f not in raw_lines:
            raw_lines[f] = open(os.path.join(root, f), encoding="utf-8", errors="replace").read().split("\n")
        return any(guard_re.search(l) for l in raw_lines[f][max(0, line - 16):line])
    guarded = sorted(e for e in viol if all(guarded_site(s[0], s[1]) for s in nn[e]))

    # ---- newman q (file graph; residual core is one community) -----------------
    comm = {f: module_of(f, prefixes) for f in files}
    q = newman_q(file_edges, comm)

    # ---- public-surface proxy (defined symbols) ---------------------------------
    surface = Counter()
    for f in files:
        surface[module_of(f, prefixes)] += len(parsed[f].classes) + len(parsed[f].functions)
    surf_named = {m: surface[m] for m in named}
    cc_full = max(surf_named.values()) / (sum(surf_named.values()) / len(named))
    dir_of = {n: g[0][:-3] for n, g in mm["modules"].items()}
    pub = tot = 0
    for (s, t), ss in nn.items():
        for f, line, kind, sym, target in ss:
            if target:
                tot += 1
                pub += is_public_symbol(sym.rstrip("()"), target, dir_of[t])

    # ---- giant sampling: 10 most central + 10 stratified random -----------------
    degree = {m: fi[m] + fo[m] for m in named}
    central = sorted(named, key=lambda m: (-degree[m], m))[:10]
    rest = [m for m in named if m not in central]
    strata = defaultdict(list)
    for m in rest:
        strata[stratum(m)].append(m)
    quota = {k: 10 * len(v) / len(rest) for k, v in strata.items()}
    alloc = {k: int(v) for k, v in quota.items()}
    for k in sorted(quota, key=lambda k: (-(quota[k] - alloc[k]), k))[:10 - sum(alloc.values())]:
        alloc[k] += 1
    rng = random.Random(SEED)
    rand = [m for k in sorted(strata) for m in rng.sample(sorted(strata[k]), alloc[k])]
    sampled = central + rand
    cc_sample = max(surf_named[m] for m in sampled) / (sum(surf_named[m] for m in sampled) / 20)

    # ---- ISI frame: two-stage, pair weight = site count, no replacement ----------
    rng2 = random.Random(SEED)
    avail = [(p, len(nn[p])) for p in edges]
    picks = []
    while avail and len(picks) < 20:
        r = rng2.uniform(0, sum(w for _, w in avail))
        acc = 0
        for i, (p, w) in enumerate(avail):
            acc += w
            if r <= acc:
                break
        p, w = avail.pop(i)
        site = rng2.choice(sorted(map(tuple, nn[p])))
        picks.append({"src": p[0], "dst": p[1], "pair_sites": w, "file": site[0],
                      "line": site[1], "kind": site[2], "symbol": site[3], "target_file": site[4]})

    kinds = Counter(s[2] for ss in nn.values() for s in ss)
    core_out = sum(len(v) for p, v in sites.items() if p[1] == "core")
    core_in = sum(len(v) for p, v in sites.items() if p[0] == "core")
    god_thr_in, god_thr_out = 3 * median(fi.values()), 3 * median(fo.values())
    metrics = {
        **HEADER,
        "scope": {"php_files_scanned": len(files), "app_scope_files": len(scope),
                  "graph_languages": "PHP only (JS AMD and Mustache references are counted as channels)"},
        "symbol_index": {"classes": len(cls_ix), "functions": len(fn_ix), **stats},
        "sites": {"resolved_total_incl_same_module": tally["sites_resolved_total"],
                  "named_to_named": sum(len(v) for v in nn.values()),
                  "named_to_named_by_kind": dict(kinds.most_common()),
                  "named_to_core_residual": core_out, "core_residual_to_named": core_in,
                  "resolved_by_namespace_prefix_only": tally["sites_resolved_by_namespace_prefix_only"]},
        "modules_detected": len(named),
        "edges_actual": len(edges),
        "edges_declared": len(dset),
        "edges_declared_by_source": dict(Counter(declared.values())),
        "declared_targets_not_in_map": unknown_targets,
        "violations": len(viol),
        "violation_rate": round(len(viol) / len(edges), 4),
        "declared_unused_edges": len(unused),
        "guarded_violations": len(guarded),
        "violation_variants": {
            "transitive_closure": {"violations": len(viol_trans),
                                   "rate": round(len(viol_trans) / len(edges), 4)},
            "plugin_to_plugin_only": {"edges": len(pp), "violations": len(pp_viol),
                                      "rate": round(len(pp_viol) / len(pp), 4)},
            "plugin_to_plugin_from_declaring_plugins": {
                "declaring_plugins": len(declarers), "edges": len(dp),
                "violations": sum(1 for e in dp if e not in dset),
                "rate": round(sum(1 for e in dp if e not in dset) / len(dp), 4) if dp else None},
            "edges_touching_a_core_subsystem": len(edges) - len(pp)},
        "cycles": len(sccs),
        "largest_cycle_size": len(sccs[0]) if sccs else 0,
        "scc_sizes": [len(c) for c in sccs],
        "fan_in_max": max(fi.values()), "fan_in_max_module": max(named, key=lambda m: fi[m]),
        "fan_out_max": max(fo.values()), "fan_out_max_module": max(named, key=lambda m: fo[m]),
        "median_fan_in": median(fi.values()), "median_fan_out": median(fo.values()),
        "instability_mean": round(sum(inst) / len(inst), 4),
        "instability_modules_with_edges": len(inst),
        "modules_without_any_named_edge": len(named) - len(inst),
        "dependency_attraction": round(max(fi.values()) / len(named), 4),
        "newman_q": round(q, 4),
        "newman_q_file_edges": len(file_edges),
        "complexity_concentration": round(cc_full, 4),
        "complexity_concentration_sampled20": round(cc_sample, 4),
        "surface_max_module": max(named, key=lambda m: surf_named[m]),
        "surface_max": max(surf_named.values()),
        "surface_mean": round(sum(surf_named.values()) / len(named), 2),
        "api_boundary_proxy": {"public_sites": pub, "sites_with_known_target_file": tot,
                               "ratio": round(pub / tot, 4)},
        "god_modules_3x_median": sorted(m for m in named if (god_thr_in and fi[m] > god_thr_in)
                                        or (god_thr_out and fo[m] > god_thr_out)),
        "sampling": {"seed": SEED, "central10": central, "random10": rand,
                     "strata_sizes_after_central": {k: len(v) for k, v in sorted(strata.items())},
                     "allocation": alloc},
    }
    dump = lambda name, obj: json.dump(obj, open(os.path.join(out, name), "w"), indent=1)
    dump("metrics_graph.json", metrics)
    dump("graph.json", {**HEADER, "edges": [
        {"src": s, "dst": t, "sites": len(nn[(s, t)]), "declared": declared.get((s, t)),
         "guarded": (s, t) in set(guarded)} for s, t in edges],
        "declared_edges": [{"src": s, "dst": t, "source": k, "observed": (s, t) in nn}
                           for (s, t), k in sorted(declared.items())],
        "fan_in": fi, "fan_out": fo, "surface": surf_named, "sccs": sccs})
    dump("sites.json", {**HEADER, "sites": {f"{s}->{t}": v for (s, t), v in sorted(nn.items())}})
    dump("isi_candidates.json", {**HEADER, "seed": SEED, "frame_pairs": len(edges),
                                 "frame_sites": sum(len(v) for v in nn.values()), "picks": picks})
    dump("sampled.json", {**HEADER, **metrics["sampling"], "sampled": sampled})
    print(json.dumps({k: metrics[k] for k in (
        "edges_actual", "edges_declared", "violations", "violation_rate", "declared_unused_edges",
        "guarded_violations", "cycles", "largest_cycle_size", "median_fan_in", "median_fan_out",
        "instability_mean", "dependency_attraction", "newman_q", "complexity_concentration")}, indent=1))


def selftest():
    src = """<?php
namespace mod_a\\output;
use core\\url;
use mod_b\\thing as T;
// new \\mod_c\\ghost();
$s = 'new \\mod_c\\ghost()';
class view extends \\mod_b\\base implements \\core\\renderable {
    use \\mod_d\\helper;
    public function go(T $t, ?\\mod_e\\dto $d): \\mod_f\\result {
        b_helper(1); $this->b_helper(); return T::make(new url('/'));
    }
}
function a_top() {}
"""
    pf = PhpFile(src)
    assert pf.ns == "mod_a\\output" and pf.aliases["t"] == "mod_b\\thing"
    assert [c for c, _ in pf.classes] == ["mod_a\\output\\view"]
    assert [f for f, _ in pf.functions] == ["mod_a\\output\\a_top"]      # method go() is depth 1
    got = {(k, pf.fq_class(n) if k != "call" else n) for _, k, n, _ in references(pf)}
    for want in [("inherit", "mod_b\\base"), ("inherit", "core\\renderable"), ("trait", "mod_d\\helper"),
                 ("type", "mod_b\\thing"), ("type", "mod_e\\dto"), ("type", "mod_f\\result"),
                 ("static", "mod_b\\thing"), ("new", "core\\url"), ("call", "b_helper")]:
        assert want in got, (want, sorted(got))
    assert not any("mod_c" in n for _, n in got), "comments and strings must not yield references"
    assert sum(1 for k, n in got if k == "call" and n == "b_helper") == 1
    assert strip_php("a<?php x(); ?>new y()<?php z();").count("y") == 0
    print("selftest ok")


if __name__ == "__main__":
    selftest() if sys.argv[1:] == ["--selftest"] else main()
