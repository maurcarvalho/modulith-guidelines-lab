#!/usr/bin/env python3
"""Reference graph, declared graph, channels, and graph metrics for dolibarr.

Repo: dolibarr/dolibarr, https://github.com/dolibarr/dolibarr.git
Pinned SHA: 07db77f07132a55c943bcee6a162ce7b1b9a1d0f (clone date 2026-07-17)

Consumes the frozen map data/module-maps/dolibarr.json (longest glob wins; `*` is
one path segment, `**` any depth). Stdlib only, no PHP runtime: this is a regex
scan over comment-stripped source, not a resolver.

Canonical reference graph (kinds):
  include   require/include(_once) whose path is DOL_DOCUMENT_ROOT.'/literal.php'
            or a literal relative path that exists at the pinned SHA
  class     new X / X:: / extends X / implements X / instanceof X, where X is a
            global class, interface, or trait declared in exactly one in-scope
            file (or in several files of one module)
Recorded but NOT merged into the canonical graph (channels / variants):
  dol_include_once('/literal.php') string includes, global function calls.

Precision limits (stated, not hidden): dynamic include paths, variable class
names (new $classname), type hints, docblock types, and string class names are
not resolved; class names declared in more than one module are dropped as
ambiguous; a name imported with `use Vendor\\X` or written qualified is skipped.

Usage (from the lab root):
  python3 scripts/dolibarr_graph.py workdir/dolibarr data/module-maps/dolibarr.json data/raw/dolibarr
"""
import json
import os
import re
import statistics
import subprocess
import sys
from collections import Counter, defaultdict

REPO, MAP, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
mm = json.load(open(MAP))
RESIDUAL = mm["residual"]


def rx(g):
    return re.compile("^" + re.escape(g).replace(r"\*\*", ".*").replace(r"\*", "[^/]*") + "$")


EXCL = [rx(g) for g in mm["exclude"]]
GLOBS = sorted(((rx(g), m, g) for m, gs in mm["modules"].items() for g in gs),
               key=lambda t: -len(t[2]))
_mc = {}


def module_of(path):
    if path not in _mc:
        _mc[path] = None if any(r.match(path) for r in EXCL) else next(
            (m for r, m, _ in GLOBS if r.match(path)), None)
    return _mc[path]


# One alternation, leftmost token wins: block comment, line comment, inline HTML,
# heredoc/nowdoc, single- and double-quoted strings.
TOK = re.compile(
    r"(?P<bc>/\*.*?(?:\*/|\Z))"
    r"|(?P<lc>(?://|#(?!\[))[^\n]*?(?=\n|\?>|\Z))"
    r"|(?P<html>\?>.*?(?:<\?php|<\?=|\Z))"
    r"|(?P<hd><<<[ \t]*(?P<q>['\"]?)(?P<id>\w+)(?P=q)\n.*?\n[ \t]*(?P=id)\b)"
    r"|(?P<sq>'(?:\\.|[^'\\])*')"
    r'|(?P<dq>"(?:\\.|[^"\\])*")', re.S)


def blank(s):
    return re.sub(r"[^\n]", " ", s)


def strip(text, keep_strings):
    """Blank comments and inline HTML (and string bodies unless keep_strings),
    preserving line numbers."""
    m = re.search(r"<\?(?:php|=)", text)
    if not m:
        return blank(text)
    head, body = blank(text[:m.end()]), text[m.end():]

    def rep(t):
        if t.lastgroup in ("sq", "dq", "hd") and keep_strings:
            return t.group(0)
        if t.lastgroup in ("sq", "dq"):
            return t.group(0)[0] + blank(t.group(0)[1:-1]) + t.group(0)[-1]
        return blank(t.group(0))
    return head + TOK.sub(rep, body)


assert strip("<?php $a='x//y'; // c\n/* new Foo */ new Bar();", False).count("Foo") == 0
assert "x//y" in strip("<?php $a='x//y'; // c\n", True)
assert "Baz" not in strip("<?php a(); ?><b>new Baz</b><?php b();", False)

files = [f for f in subprocess.run(["git", "-C", REPO, "ls-files"], capture_output=True,
                                   text=True).stdout.split("\n")
         if f.endswith(".php") and module_of(f)]
code, codes = {}, {}  # strings blanked / strings kept
for f in files:
    t = open(os.path.join(REPO, f), encoding="utf-8", errors="replace").read()
    code[f], codes[f] = strip(t, False), strip(t, True)

# ---- symbol tables (global names; PHP class and function names are case-insensitive)
CLS = re.compile(r"^[ \t]*(?:abstract\s+|final\s+|readonly\s+)*(?:class|interface|trait)\s+(\w+)", re.M)
FUN = re.compile(r"^function\s+&?(\w+)\s*\(", re.M)  # column 0 = global (methods are indented)
cls_files, fun_files = defaultdict(set), defaultdict(set)
for f in files:
    for m in CLS.finditer(code[f]):
        cls_files[m.group(1).lower()].add(f)
    for m in FUN.finditer(code[f]):
        fun_files[m.group(1).lower()].add(f)


def resolve(table, name):
    fs = table.get(name.lower())
    if not fs:
        return None, "unknown"
    mods = {module_of(x) for x in fs}
    if len(mods) > 1:
        return None, "ambiguous"
    return sorted(fs)[0], "ok"


INC = re.compile(r"(?<![\w$>])(?:require_once|require|include_once|include)\b\s*\(?([^;]*);")
DOLINC = re.compile(r"\bdol_include_once\s*\(\s*(['\"])(/[^'\"$]+)\1")
LIT = re.compile(r"(['\"])([^'\"]*)\1")
REFS = [
    ("new", re.compile(r"\bnew\s+(\\?)((?:\w+\\)*)(\w+)")),
    ("static", re.compile(r"(?<![\w\\$>])(\\?)((?:\w+\\)*)(\w+)\s*::")),
    ("instanceof", re.compile(r"\binstanceof\s+(\\?)((?:\w+\\)*)(\w+)")),
]
INHERIT = re.compile(r"\b(?:extends|implements)\s+([\\\w]+(?:\s*,\s*[\\\w]+)*)")
USE = re.compile(r"^[ \t]*use\s+([\w\\]+)(?:\s+as\s+(\w+))?\s*;", re.M)
CALL = re.compile(r"(?<![\w$>:\\])(\w+)\s*\(")
GUARD = re.compile(r"isModEnabled\s*\(|->enabled\b")
SKIP = {"self", "parent", "static"}

sites = []      # canonical: (src, line, kind, name, dstfile)
dolinc_sites = []
fun_sites = []
stats = Counter()


def line_of(text, pos):
    return text.count("\n", 0, pos) + 1


for f in files:
    c, cs = code[f], codes[f]
    d = os.path.dirname(f)
    for m in INC.finditer(cs):
        if not c[m.start():m.start() + 3].strip():
            continue  # the keyword sits inside a string or comment
        expr = m.group(1)
        lits = LIT.findall(expr)
        target = None
        if "$" in re.sub(r"'[^']*'", "", expr):
            stats["include_dynamic"] += 1
            continue
        if "DOL_DOCUMENT_ROOT" in expr and len(lits) == 1:
            target = "htdocs" + lits[0][1]
        elif len(lits) == 1 and "DOL_" not in expr:
            target = os.path.normpath(os.path.join(d, lits[0][1].lstrip("/") if "__DIR__" in expr
                                                   or "dirname" in expr else lits[0][1]))
        if target and target in code:
            sites.append((f, line_of(cs, m.start()), "include", os.path.basename(target), target))
        else:
            stats["include_unresolved"] += 1
    for m in DOLINC.finditer(cs):
        if not c[m.start():m.start() + 3].strip():
            continue
        t = "htdocs" + m.group(2)
        if t in code:
            dolinc_sites.append((f, line_of(cs, m.start()), "dol_include_once", os.path.basename(t), t))
        else:
            stats["dol_include_once_unresolved"] += 1
    imported, traits = set(), []
    for m in USE.finditer(c):
        if "\\" in m.group(1) or m.start() == 0 or c[m.start() - 1] == "\n" and not c[m.start()].isspace():
            imported.add((m.group(2) or m.group(1).split("\\")[-1]).lower())  # namespace import
        else:
            traits.append((m.start(), m.group(1)))  # indented, unqualified: trait use
    refs = [(k, m.start(), m.group(1), m.group(2), m.group(3)) for k, r in REFS for m in r.finditer(c)]
    for m in INHERIT.finditer(c):
        for n in re.split(r"\s*,\s*", m.group(1)):
            refs.append(("inherit", m.start(), "", "\\".join(n.strip("\\").split("\\")[:-1]),
                         n.split("\\")[-1]))
    refs += [("inherit", pos, "", "", n) for pos, n in traits]
    for kind, pos, _, ns, name in refs:
        if os.environ.get("DOLI_DEBUG") and (ns or name.lower() in imported):
            stats["dbg:" + ns + name] += 1
        if name.lower() in SKIP:
            continue
        if ns or name.lower() in imported:
            stats["class_qualified_or_imported_skipped"] += 1
            continue
        t, why = resolve(cls_files, name)
        if t:
            sites.append((f, line_of(c, pos), kind, name, t))
        else:
            stats["class_" + why] += 1
    for m in CALL.finditer(c):
        name = m.group(1)
        if name.lower() not in fun_files or re.search(r"function\s+&?$", c[max(0, m.start() - 12):m.start()]):
            continue
        t, why = resolve(fun_files, name)
        if t:
            fun_sites.append((f, line_of(c, m.start()), "call", name, t))
        else:
            stats["function_" + why] += 1


def cross(ss):
    return [s for s in ss if module_of(s[0]) != module_of(s[4])]


def edge_weights(ss):
    w = Counter()
    for s in cross(ss):
        w[(module_of(s[0]), module_of(s[4]))] += 1
    return w


W = edge_weights(sites)
edges = set(W)
modules = list(mm["modules"])
named = [m for m in modules if m != RESIDUAL]

# ---- declared graph: $this->depends in the descriptors
declared_raw, declared, desc_nonempty = set(), set(), 0
unmapped = set(mm["notes"]["no_dedicated_dir_modules"])
for f in sorted(x for x in files if re.match(r"htdocs/core/modules/mod\w+\.class\.php$", x)):
    src = re.match(r".*/mod(\w+)\.class\.php", f).group(1)
    deps = set()
    for m in re.finditer(r"\$this->depends\s*=\s*(?:array\s*\(|\[)(.*?)(?:\)|\])\s*;", codes[f], re.S):
        deps |= {x for x in re.findall(r"['\"]mod(\w+)['\"]", m.group(1))}
    desc_nonempty += bool(deps)
    for dst in deps:
        declared_raw.add((src, dst))
        if src in named and dst in named and src != dst:
            declared.add((src, dst))


def closure(es):
    adj = defaultdict(set)
    for a, b in es:
        adj[a].add(b)
    out = set()
    for a in list(adj):
        seen, stack = set(), list(adj[a])
        while stack:
            x = stack.pop()
            if x not in seen:
                seen.add(x)
                stack.extend(adj[x])
        out |= {(a, b) for b in seen if b != a}
    return out


named_edges = {e for e in edges if RESIDUAL not in e}
viol = sorted(named_edges - declared)
viol_trans = named_edges - closure(declared_raw)
declaring = {a for a, _ in declared_raw}
unused = sorted(declared - edges)


def guarded(s):
    lines = code[s[0]].split("\n")
    return bool(GUARD.search("\n".join(lines[max(0, s[1] - 7):s[1]])))


site_by_edge = defaultdict(list)
for s in cross(sites):
    site_by_edge[(module_of(s[0]), module_of(s[4]))].append(s)
g_all = [e for e in viol if all(guarded(s) for s in site_by_edge[e])]
g_any = [e for e in viol if any(guarded(s) for s in site_by_edge[e])]


# ---- graph metrics
def sccs(nodes, es):
    adj = defaultdict(list)
    for a, b in es:
        adj[a].append(b)
    idx, low, on, st, res, n = {}, {}, set(), [], [], [0]
    sys.setrecursionlimit(10000)

    def go(v):
        idx[v] = low[v] = n[0]
        n[0] += 1
        st.append(v)
        on.add(v)
        for w in adj[v]:
            if w not in idx:
                go(w)
                low[v] = min(low[v], low[w])
            elif w in on:
                low[v] = min(low[v], idx[w])
        if low[v] == idx[v]:
            comp = []
            while True:
                w = st.pop()
                on.discard(w)
                comp.append(w)
                if w == v:
                    break
            res.append(comp)
    for v in nodes:
        if v not in idx:
            go(v)
    return sorted((c for c in res if len(c) > 1), key=len, reverse=True)


def health(nodes, es):
    fi, fo = Counter(b for _, b in es), Counter(a for a, _ in es)
    inst = [fo[m] / (fi[m] + fo[m]) for m in nodes if fi[m] + fo[m]]
    cyc = sccs(nodes, es)
    top = max(nodes, key=lambda m: fi[m])
    medi, medo = statistics.median(fi[m] for m in nodes), statistics.median(fo[m] for m in nodes)
    god = sorted(m for m in nodes if fi[m] > 3 * medi or fo[m] > 3 * medo) \
        if len(nodes) >= 8 and min(medi, medo) >= 1 else {"nc": "metric-degenerate"}
    return {"nodes": len(nodes), "edges": len(es), "cycles": len(cyc),
            "largest_cycle_size": len(cyc[0]) if cyc else 0, "scc_sizes": [len(c) for c in cyc],
            "median_fan_in": medi, "median_fan_out": medo,
            "fan_in_max": fi[top], "fan_out_max": max(fo.values() or [0]),
            "instability_mean": round(statistics.mean(inst), 4),
            "dependency_attraction": round(fi[top] / len(nodes), 4),
            "dependency_attraction_module": top, "god_modules": god,
            "fan_in": dict(fi.most_common()), "fan_out": dict(fo.most_common())}


def newman_q(ss):
    pairs = {tuple(sorted((s[0], s[4]))) for s in ss if s[0] != s[4]}
    deg, intra = Counter(), Counter()
    for a, b in pairs:
        deg[a] += 1
        deg[b] += 1
        if module_of(a) == module_of(b):
            intra[module_of(a)] += 1
    m = len(pairs)
    dsum = Counter()
    for f, k in deg.items():
        dsum[module_of(f)] += k
    q = sum(intra[c] / m - (dsum[c] / (2 * m)) ** 2 for c in dsum)
    return round(q, 4), len(deg), m


q, qn, qm = newman_q(sites)

# ---- public-surface proxy: defined global symbols (classes + functions) per module
surface = Counter({m: 0 for m in modules})
for tbl in (cls_files, fun_files):
    for name, fs in tbl.items():
        for mod in {module_of(x) for x in fs}:
            surface[mod] += 1
big = max(modules, key=lambda m: surface[m])
bign = max(named, key=lambda m: surface[m])

# ---- channels (counted, never merged into edges)
def count(pat, where=code):
    r = re.compile(pat)
    return sum(len(r.findall(where[f])) for f in files)


trig_files = [f for f in files if re.match(r"htdocs/core/triggers/interface_.*\.class\.php$", f)]
hook_ctx = sum(len(re.findall(r"['\"]hooks['\"]\s*=>", codes[f])) for f in files
               if "/core/modules/mod" in f)
dol_w = edge_weights(dolinc_sites)
channels = {
    "hookmanager_executeHooks_sites": count(r"->executeHooks\s*\("),
    "hookmanager_executeHooks_sites_in_named_modules":
        sum(len(re.findall(r"->executeHooks\s*\(", code[f])) for f in files if module_of(f) != RESIDUAL),
    "hookmanager_initHooks_sites": count(r"->initHooks\s*\("),
    "descriptor_hook_registrations": hook_ctx,
    "trigger_call_sites": count(r"->(?:call_trigger|runTrigger|run_triggers)\s*\("),
    "trigger_interface_files": len(trig_files),
    "dol_include_once_sites": count(r"\bdol_include_once\s*\("),
    "dol_include_once_literal_resolved": len(dolinc_sites),
    "dol_include_once_cross_module_sites": len(cross(dolinc_sites)),
    "dol_include_once_cross_module_edges_not_in_canonical": len(set(dol_w) - edges),
    "conf_global_flag_sites": count(r"\$conf->global->\w+|\bgetDolGlobal(?:String|Int|Bool|Float)\s*\("),
    "isModEnabled_guard_sites": count(r"\bisModEnabled\s*\("),
    "dynamic_include_sites": stats["include_dynamic"],
    "dynamic_class_instantiation_sites": count(r"\bnew\s+\$\w+"),
    "runtime_activation_depends_edges": len(declared_raw),
}

fun_w = edge_weights(fun_sites)
all_edges_fn = edges | set(fun_w)
kinds = Counter(s[2] for s in cross(sites))
full, nonly = health(modules, edges), health(named, named_edges)
out = {
    "repo": "dolibarr/dolibarr", "url": mm["url"], "sha": mm["sha"], "clone_date": mm["clone_date"],
    "php_files_scanned": len(files),
    "modules_in_partition": len(modules), "named_modules": len(named),
    "symbols": {"classes": len(cls_files), "global_functions": len(fun_files)},
    "sites_total": len(sites), "cross_module_sites": len(cross(sites)),
    "cross_module_sites_by_kind": dict(kinds),
    "cross_module_sites_named_to_named": sum(v for e, v in W.items() if RESIDUAL not in e),
    "cross_module_sites_named_to_residual": sum(v for e, v in W.items() if e[1] == RESIDUAL),
    "cross_module_sites_residual_to_named": sum(v for e, v in W.items() if e[0] == RESIDUAL),
    "unresolved": {k: v for k, v in stats.items() if not k.startswith("dbg:")},
    "debug_top_skipped": [x for x in stats.most_common(60) if x[0].startswith("dbg:")][:25],
    "edges_actual": len(edges),
    "edges_named_to_named": len(named_edges),
    "edges_named_to_residual": sum(1 for e in edges if e[1] == RESIDUAL),
    "edges_residual_to_named": sum(1 for e in edges if e[0] == RESIDUAL),
    "declared": {
        "descriptors_with_nonempty_depends": desc_nonempty,
        "edges_raw_all_descriptors": len(declared_raw),
        "edges_declared": len(declared),
        "edges_to_or_from_core_resident_modules": sum(1 for a, b in declared_raw if a in unmapped or b in unmapped),
        "list": sorted(declared),
    },
    "violations": len(viol), "edges_checked": len(named_edges),
    "violation_rate": round(len(viol) / len(named_edges), 4),
    "violations_transitive_variant": len(viol_trans),
    "violation_rate_transitive_variant": round(len(viol_trans) / len(named_edges), 4),
    "violations_declaring_sources_only": {
        "edges_checked": sum(1 for e in named_edges if e[0] in declaring),
        "violations": sum(1 for e in viol if e[0] in declaring)},
    "declared_unused_edges": len(unused), "declared_unused_list": unused,
    "guarded_violations": len(g_all), "guarded_violations_any_site": len(g_any),
    "guard_rule": "site is guarded when isModEnabled( or ->enabled occurs on its line or the 6 lines above; "
                  "an edge is guarded when every one of its sites is",
    "graph": full, "graph_named_only": nonly,
    "newman_q": q, "newman_q_basis": {"file_nodes": qn, "file_edges": qm},
    "surface_proxy": {
        "definition": "global classes/interfaces/traits + column-0 global functions defined per module at HEAD",
        "largest": big, "largest_surface": surface[big],
        "mean_all": round(statistics.mean(surface.values()), 3),
        "complexity_concentration": round(surface[big] / statistics.mean(surface.values()), 4),
        "named_only": {"largest": bign, "largest_surface": surface[bign],
                       "mean": round(statistics.mean(surface[m] for m in named), 3),
                       "complexity_concentration":
                           round(surface[bign] / statistics.mean(surface[m] for m in named), 4)},
        "per_module": dict(surface.most_common())},
    "variant_plus_function_calls": {
        "cross_module_call_sites": len(cross(fun_sites)), "edges": len(all_edges_fn),
        "edges_named_to_named": sum(1 for e in all_edges_fn if RESIDUAL not in e),
        "violations": len({e for e in all_edges_fn if RESIDUAL not in e} - declared)},
    "variant_plus_dol_include_once": {"edges": len(edges | set(dol_w))},
    "string_reference_channels": channels,
    "edge_weights": {f"{a}->{b}": v for (a, b), v in sorted(W.items(), key=lambda kv: -kv[1])},
}
os.makedirs(OUT, exist_ok=True)
json.dump(out, open(os.path.join(OUT, "graph.json"), "w"), indent=1)
json.dump({"repo": out["repo"], "url": out["url"], "sha": out["sha"], "clone_date": out["clone_date"],
           "guard_rule": out["guard_rule"],
           "violations": [{"edge": f"{a}->{b}", "sites": len(site_by_edge[(a, b)]),
                           "guarded_all_sites": (a, b) in g_all, "guarded_any_site": (a, b) in g_any,
                           "in_transitive_declared": (a, b) not in viol_trans} for a, b in viol]},
          open(os.path.join(OUT, "violations.json"), "w"), indent=1)
json.dump({"repo": out["repo"], "url": out["url"], "sha": out["sha"], "clone_date": out["clone_date"],
           "fields": ["src_file", "line", "kind", "name", "dst_file", "src_module", "dst_module"],
           "sites": [list(s) + [module_of(s[0]), module_of(s[4])] for s in sorted(cross(sites))]},
          open(os.path.join(OUT, "sites.json"), "w"))
print(json.dumps({k: v for k, v in out.items()
                  if k not in ("edge_weights", "declared_unused_list") and not isinstance(v, dict)}, indent=1))
for k in ("declared", "graph", "graph_named_only", "surface_proxy", "unresolved", "string_reference_channels",
          "variant_plus_function_calls", "cross_module_sites_by_kind"):
    print(k, json.dumps({a: b for a, b in out[k].items() if a not in ("list", "per_module", "fan_in", "fan_out")}))
