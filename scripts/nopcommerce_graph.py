#!/usr/bin/env python3
"""Declared + actual module graph, graph-health metrics, runtime-channel counts,
and the ISI sampling frame for nopCommerce (plugin platform, C# / Razor).

Usage (from the lab root):
  python3 scripts/nopcommerce_graph.py workdir/nopcommerce \
      data/module-maps/nopcommerce.json data/raw/nopcommerce [--selftest]

Declared graph: <ProjectReference> in every csproj, collapsed through the frozen
module map (plugin.json DependsOn is counted; it declares no edges at this pin).

Actual graph (no build): every mapped .cs / .cshtml file is lexed (comments and
string literals blanked), top-level type declarations are indexed by
(namespace, name) with their visibility, and a using directive (or an inherited
_ViewImports / global using, or a namespace-qualified name) is attributed to a
module ONLY when a type hosted by that module in that namespace is actually used
in the file. Extension-method calls count as a use of the declaring static class.

Stdlib only. Paths written to outputs are relative to the cloned repo root.
shortcut: nested types and partially-qualified names (Admin.Factories.X) are not
resolved; upgrade to a Roslyn pass if plugin-to-plugin references ever compile.
"""
import fnmatch
import json
import os
import random
import re
import sys
from collections import defaultdict

SEED = 20261118
KEYWORDS = {"where", "new", "var", "class", "struct", "interface", "enum", "record"}


# ---------------------------------------------------------------- lexer
def lex_cs(src):
    """Return (code, nocomment, literals): `code` has comments AND string/char
    literal bodies blanked; `nocomment` blanks comments only; literals is a list
    of (line, text) for ordinary/verbatim/interpolated/raw string literals.
    Interpolation holes are kept as code. Newlines are preserved."""
    n = len(src)
    code = list(src)
    nocom = list(src)
    lits = []
    i = 0
    line = 1
    # stack entries: brace depth inside an interpolation hole
    holes = []  # each: [depth, verbatim, quote_len]

    def blank(buf, a, b):
        for k in range(a, b):
            if buf[k] != "\n":
                buf[k] = " "

    def scan_string(i, verbatim, interp, raw_q, dollars):
        """i points at first char after the opening quote(s). Returns index after
        the closing quote, or (index, 'hole') when an interpolation hole opens."""
        nonlocal line
        start = i
        while i < n:
            c = src[i]
            if c == "\n":
                line += 1
            if raw_q:
                if src.startswith('"' * raw_q, i):
                    j = i + raw_q
                    while j < n and src[j] == '"':
                        j += 1
                    end = j - raw_q
                    blank(code, start, end)
                    lits.append((line, src[start:end]))
                    return j, None
                i += 1
                continue
            if c == '"':
                if verbatim and i + 1 < n and src[i + 1] == '"':
                    i += 2
                    continue
                blank(code, start, i)
                lits.append((line, src[start:i]))
                return i + 1, None
            if c == "\\" and not verbatim:
                i += 2
                continue
            if interp and c == "{":
                if i + 1 < n and src[i + 1] == "{":
                    i += 2
                    continue
                blank(code, start, i)
                lits.append((line, src[start:i]))
                return i + 1, "hole"
            if not verbatim and c == "\n":  # unterminated ordinary string
                blank(code, start, i)
                return i, None
            i += 1
        blank(code, start, n)
        return n, None

    while i < n:
        c = src[i]
        if c == "\n":
            line += 1
            i += 1
            continue
        if c == "/" and i + 1 < n and src[i + 1] == "/":
            j = src.find("\n", i)
            j = n if j < 0 else j
            blank(code, i, j)
            blank(nocom, i, j)
            i = j
            continue
        if c == "/" and i + 1 < n and src[i + 1] == "*":
            j = src.find("*/", i + 2)
            j = n if j < 0 else j + 2
            line += src.count("\n", i, j)
            blank(code, i, j)
            blank(nocom, i, j)
            i = j
            continue
        if c == "'":
            m = re.compile(r"'(\\.[^']*|[^'\\\n])'").match(src, i)
            if m:
                blank(code, i + 1, m.end() - 1)
                i = m.end()
                continue
            i += 1
            continue
        if holes and c == "{":
            holes[-1][0] += 1
            i += 1
            continue
        if holes and c == "}":
            if holes[-1][0] == 0:
                _, verbatim, _ = holes.pop()
                i, st = scan_string(i + 1, verbatim, True, 0, 1)
                if st == "hole":
                    holes.append([0, verbatim, 0])
                continue
            holes[-1][0] -= 1
            i += 1
            continue
        if c == '"' or (c in "$@" and re.compile(r'[$@]+"').match(src, i)):
            m = re.compile(r'([$@]*)("+)').match(src, i)
            prefix, quotes = m.group(1), m.group(2)
            verbatim = "@" in prefix
            interp = "$" in prefix
            if len(quotes) >= 3:  # raw string literal (holes not parsed)
                i, _ = scan_string(m.end(), False, False, len(quotes), 0)
                continue
            if len(quotes) == 2:  # empty string
                lits.append((line, ""))
                i = m.end()
                continue
            i, st = scan_string(m.end(), verbatim, interp, 0, 1)
            if st == "hole":
                holes.append([0, verbatim, 0])
            continue
        i += 1
    return "".join(code), "".join(nocom), lits


def lex_razor(src):
    """Razor: blank @* *@ and <!-- --> comments plus C#-style comments that sit
    inside @{ } / @functions blocks is out of reach of a scan, so only the two
    comment forms are blanked; quoted attribute values are KEPT (they carry C#)."""
    def blank(m):
        return re.sub(r"[^\n]", " ", m.group(0))
    out = re.sub(r"@\*.*?\*@", blank, src, flags=re.S)
    out = re.sub(r"<!--.*?-->", blank, out, flags=re.S)
    return out


def selftest():
    code, nocom, lits = lex_cs(
        'using A.B; // using X.Y;\n/* class Hidden {} */\n'
        'var s = "class Fake : IConsumer<Q>"; var c = \'"\'; var t = @"a ""q"" b";\n'
        'var u = $"x {Foo.Bar("in")} y {{no}}"; var r = """raw "Type" here""";\n'
        'public class Real {}\n')
    assert "X.Y" not in code and "Hidden" not in code and "Hidden" not in nocom
    assert "Fake" not in code and "Fake" in nocom
    assert "Foo.Bar(" in code and "Real" in code and "raw" not in code
    assert any(t == "class Fake : IConsumer<Q>" for _, t in lits)
    assert any(t == "in" for _, t in lits), lits
    assert code.count("\n") == 5
    dt = declared_types("namespace A.B;\npublic class C { private class N {} }\ninternal enum E {}\n")
    assert [(d[0], d[1], d[2]) for d in dt] == [("C", "A.B", "public"), ("E", "A.B", "internal")], dt
    dt = declared_types("namespace A\n{\n    public static class S { class N {} }\n}\n")
    assert [(d[0], d[1], d[4]) for d in dt] == [("S", "A", True)], dt
    assert IDENT_RE.findall("[NopResourceDisplayName(x)] a.Skip") == ["NopResourceDisplayName"]
    rz = lex_razor("@* @using Dead.Ns *@\n@using Live.Ns\n<!-- Old -->")
    assert "Dead" not in rz and "Live.Ns" in rz and "Old" not in rz
    print("selftest ok")


# ---------------------------------------------------------------- regexes
NS_RE = re.compile(r"^[ \t]*namespace\s+([\w.]+)", re.M)
TYPE_RE = re.compile(
    r"(?<![\w.])((?:(?:public|internal|private|protected|static|abstract|sealed|partial|"
    r"readonly|ref|unsafe|new|file)\s+)*)"
    r"(class|interface|struct|enum|record\s+class|record\s+struct|record)\s+([A-Za-z_]\w*)")
DELEG_RE = re.compile(
    r"(?<![\w.])((?:(?:public|internal|private|protected|unsafe|new)\s+)*)"
    r"delegate\s+[\w<>\[\],.?\s]+?\s+([A-Za-z_]\w*)\s*[<(]")
EXT_RE = re.compile(
    r"\bstatic\s+(?:async\s+)?[\w<>\[\],.?()\s]+?\s+([A-Za-z_]\w*)\s*(?:<[^>()]*>)?\s*\(\s*this\s")
USING_RE = re.compile(
    r"^[ \t]*(global\s+)?using\s+(static\s+)?(?:([A-Za-z_]\w*)\s*=\s*)?([A-Za-z_][\w.]*)\s*;", re.M)
RZ_USING_RE = re.compile(r"^[ \t]*@using\s+(static\s+)?(?:([A-Za-z_]\w*)\s*=\s*)?([A-Za-z_][\w.]*)", re.M)
IDENT_RE = re.compile(r"(?<![\w.])([A-Z_]\w*)")          # first segment / bare identifier
MEMBER_RE = re.compile(r"\.\s*([A-Z_]\w*)\s*(?:<[^<>()]*>)?\s*\(")  # .Method( calls
QUAL_RE = re.compile(r"(?<![\w.])(Nop(?:\.[A-Za-z_]\w*)+)")


def declared_types(code):
    """Top-level type declarations in lexed C#: [(name, namespace, vis, pos, static)].
    Top level = brace depth 0 (file-scoped namespace) or 1 (block namespace)."""
    nss = [(m.start(), m.group(1)) for m in NS_RE.finditer(code)]
    depth, depths = 0, []
    for ch in code:
        depths.append(depth)
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
    out = []
    for m in list(TYPE_RE.finditer(code)) + list(DELEG_RE.finditer(code)):
        name = m.group(m.lastindex)
        if name in KEYWORDS:
            continue
        pos = m.start(m.lastindex)
        ns, block = "", 0
        for p, nm in nss:
            if p <= pos:
                ns = nm
                block = 0 if code[p + len(m_ns_text(code, p)):].lstrip().startswith(";") else 1
        if depths[pos] > block:
            continue
        mods = m.group(1).split()
        out.append((name, ns, "public" if "public" in mods else "internal", pos, "static" in mods))
    return out


def m_ns_text(code, p):
    return NS_RE.match(code, p).group(0)


def line_of(text, pos):
    return text.count("\n", 0, pos) + 1


def main():
    if "--selftest" in sys.argv:
        selftest()
        return
    repo, map_path, out_dir = sys.argv[1], sys.argv[2], sys.argv[3]
    mm = json.load(open(map_path))
    modules, excludes, residual = mm["modules"], mm["exclude"], mm.get("residual")
    named = [m for m in modules if m != residual]

    def module_of(rel):
        for g in excludes:
            if fnmatch.fnmatch(rel, g):
                return None
        for name, globs in modules.items():
            if any(fnmatch.fnmatch(rel, g) for g in globs):
                return name
        return None

    # ------------------------------------------------ file inventory
    files = {}      # rel -> dict
    csprojs = []
    manifests = {}  # module -> plugin.json dict
    for dp, dn, fn in os.walk(os.path.join(repo, "src")):
        dn[:] = sorted(d for d in dn if d not in ("bin", "obj", "node_modules", ".git"))
        for f in sorted(fn):
            rel = os.path.relpath(os.path.join(dp, f), repo).replace(os.sep, "/")
            if f.endswith(".csproj"):
                csprojs.append(rel)
            mod = module_of(rel)
            if mod is None:
                continue
            if f == "plugin.json":
                manifests[mod] = json.loads(open(os.path.join(repo, rel), encoding="utf-8-sig").read())
            if f.endswith(".cs") or f.endswith(".cshtml"):
                files[rel] = {"module": mod, "ext": os.path.splitext(f)[1]}

    # ------------------------------------------------ declared graph (csproj)
    proj_dirs = sorted((os.path.dirname(c) for c in csprojs), key=len, reverse=True)
    declared_proj, declared = [], set()
    for c in csprojs:
        src_mod = module_of(c)
        txt = open(os.path.join(repo, c), encoding="utf-8-sig").read()
        for inc in re.findall(r'<ProjectReference\s+Include="([^"]+)"', txt):
            p = inc.replace("\\", "/").replace("$(SolutionDir)", "src/")
            tgt = os.path.normpath(p if p.startswith("src/") else os.path.join(os.path.dirname(c), p))
            tgt = tgt.replace(os.sep, "/").replace("//", "/")
            dst_mod = module_of(tgt)
            declared_proj.append({"from": c, "to": tgt, "from_module": src_mod, "to_module": dst_mod,
                                  "to_exists": os.path.exists(os.path.join(repo, tgt))})
            if src_mod and dst_mod and src_mod != dst_mod:
                declared.add((src_mod, dst_mod))
    depends_on = {m: d.get("DependsOn") for m, d in manifests.items() if d.get("DependsOn")}
    system_names = {d["SystemName"]: m for m, d in manifests.items()}

    def project_of(rel):
        for d in proj_dirs:
            if rel.startswith(d + "/"):
                return d
        return None

    # ------------------------------------------------ pass 1: lex + declarations
    types = defaultdict(list)       # simple name -> [decl]
    ext_methods = defaultdict(list)  # method name -> [decl of static class]
    ns_owner = defaultdict(lambda: defaultdict(int))  # namespace -> module -> top-level types
    global_usings = defaultdict(set)
    for rel, info in files.items():
        src = open(os.path.join(repo, rel), encoding="utf-8-sig", errors="replace").read()
        if info["ext"] == ".cshtml":
            info["code"] = info["nocom"] = lex_razor(src)
            info["lits"] = []
            info["ns"] = None
            info["usings"] = [(m.group(3), line_of(info["code"], m.start()), bool(m.group(1)), m.group(2))
                              for m in RZ_USING_RE.finditer(info["code"])]
            continue
        code, nocom, lits = lex_cs(src)
        info["code"], info["nocom"], info["lits"] = code, nocom, lits
        decls = declared_types(code)
        nss = NS_RE.findall(code)
        info["ns"] = nss[0] if nss else None
        info["usings"] = []
        for m in USING_RE.finditer(code):
            info["usings"].append((m.group(4), line_of(code, m.start()), bool(m.group(2)), m.group(3)))
            if m.group(1):
                global_usings[project_of(rel)].add(m.group(4))
        statics = []
        for name, ns, vis, pos, is_static in decls:
            d = {"name": name, "ns": ns, "module": info["module"], "file": rel,
                 "vis": vis, "line": line_of(code, pos), "static": is_static}
            types[name].append(d)
            ns_owner[d["ns"]][info["module"]] += 1
            if d["static"]:
                statics.append((pos, d))
        if statics:
            for m in EXT_RE.finditer(code):
                owner = None
                for p, d in statics:
                    if p <= m.start():
                        owner = d
                if owner:
                    ext_methods[m.group(1)].append(owner)

    # dedupe partial declarations: keep one representative per (ns, name), first file
    type_index = defaultdict(dict)  # name -> ns -> decl (first file wins; partial count kept)
    for name, ds in types.items():
        for d in sorted(ds, key=lambda x: x["file"]):
            rep = type_index[name].setdefault(d["ns"], dict(d, parts=0))
            rep["parts"] += 1
            if d["vis"] == "public":
                rep["vis"] = "public"
    ext_index = defaultdict(dict)
    for name, ds in ext_methods.items():
        for d in sorted(ds, key=lambda x: x["file"]):
            ext_index[name].setdefault(d["ns"], d)
    all_ns = set(ns_owner)

    # ------------------------------------------------ pass 2: resolve references
    view_imports = {os.path.dirname(r): r for r in files if r.endswith("/_ViewImports.cshtml")}
    sites = []                 # cross-module reference sites
    file_edges = set()         # undirected file-level edges (all, incl. intra-module)
    intra_refs = 0
    type_refs = defaultdict(lambda: [0, 0])  # (src_mod,dst_mod) -> [public, internal] (file,type) pairs
    unconfirmed = defaultdict(int)  # using directives pointing at a foreign-owned ns with no type used
    for rel, info in files.items():
        code, mod = info["code"], info["module"]
        visible = {}  # namespace -> (kind, line)
        for ns, ln, _static, _alias in info["usings"]:
            visible.setdefault(ns, ("using", ln))
            if _static or _alias:  # using static N.T / alias = N.T: also import N
                head = ns.rsplit(".", 1)[0]
                visible.setdefault(head, ("using", ln))
        for ns in global_usings.get(project_of(rel), ()):
            visible.setdefault(ns, ("global-using", None))
        if info["ext"] == ".cshtml":
            d = os.path.dirname(rel)
            proj = project_of(rel) or ""
            while True:
                vi = view_imports.get(d)
                if vi and vi != rel:
                    for ns, ln, _s, _a in files[vi]["usings"]:
                        visible.setdefault(ns, ("inherited-viewimports", None))
                if d == proj or "/" not in d:
                    break
                d = os.path.dirname(d)
        chain = []
        if info["ns"]:
            parts = info["ns"].split(".")
            chain = [".".join(parts[:k]) for k in range(len(parts), 0, -1)]

        first_use = {}
        for m in IDENT_RE.finditer(code):
            first_use.setdefault(m.group(1), m.start())
        member_use = {}
        for m in MEMBER_RE.finditer(code):
            member_use.setdefault(m.group(1), m.start())

        hits = defaultdict(list)  # (ns, kind, line) -> [(decl, pos)]

        def record(decl, pos, ns, kind, ln):
            if decl["file"] == rel:
                return
            hits[(ns, kind, ln)].append((decl, pos))

        for name, pos in first_use.items():
            # [NopResourceDisplayName] names the type NopResourceDisplayNameAttribute
            cands = type_index.get(name) or type_index.get(name + "Attribute")
            if not cands:
                continue
            for ns in chain:               # enclosing-namespace lookup, innermost first
                if ns in cands:
                    record(cands[ns], pos, ns, "ns-chain", None)
                    break
            else:
                for ns, d in cands.items():
                    if ns in visible:
                        record(d, pos, ns, visible[ns][0], visible[ns][1])
        for name, pos in member_use.items():
            for ns, d in ext_index.get(name, {}).items():
                if ns in visible:
                    record(d, pos, ns, visible[ns][0], visible[ns][1])
        for m in QUAL_RE.finditer(code):   # namespace-qualified names
            segs = m.group(1).split(".")
            for k in range(len(segs) - 1, 0, -1):
                ns = ".".join(segs[:k])
                if ns in all_ns and segs[k] in type_index and ns in type_index[segs[k]]:
                    lstart = code.rfind("\n", 0, m.start()) + 1
                    if re.match(r"[ \t]*(@?using|namespace)\b", code[lstart:m.start()]):
                        break
                    record(type_index[segs[k]][ns], m.start(), ns, "qualified", None)
                    break

        seen_pairs = set()
        for (ns, kind, ln), lst in hits.items():
            by_mod = defaultdict(list)
            for d, pos in lst:
                tf = d["file"]
                if tf != rel:
                    file_edges.add((rel, tf) if rel < tf else (tf, rel))
                by_mod[d["module"]].append((d, pos))
            for dst, items in by_mod.items():
                if dst == mod:
                    intra_refs += 1
                    continue
                items.sort(key=lambda x: x[1])
                tnames = []
                for d, pos in items:
                    key = (d["ns"], d["name"])
                    if key not in seen_pairs:
                        seen_pairs.add(key)
                        type_refs[(mod, dst)][0 if d["vis"] == "public" else 1] += 1
                    if d["name"] not in tnames:
                        tnames.append(d["name"])
                sites.append({
                    "src": mod, "dst": dst, "file": rel, "ext": info["ext"],
                    "line": ln or line_of(code, items[0][1]), "kind": kind, "namespace": ns,
                    "types": tnames,
                    "first_use_line": line_of(code, items[0][1]),
                    "internal_types": sorted({d["name"] for d, _ in items if d["vis"] != "public"}),
                })
        confirmed_ns = {ns for (ns, kind, ln) in hits}
        for ns, (kind, ln) in visible.items():
            if kind == "using" and ns not in confirmed_ns and ns in ns_owner:
                owners = [m_ for m_ in ns_owner[ns] if m_ != mod]
                if owners and mod not in ns_owner[ns]:
                    unconfirmed[(mod, owners[0])] += 1

    sites.sort(key=lambda s: (s["src"], s["dst"], s["file"], s["line"], s["namespace"], s["kind"]))

    # ------------------------------------------------ module graph + metrics
    weights = defaultdict(int)
    for s in sites:
        weights[(s["src"], s["dst"])] += 1
    actual = set(weights)
    nodes = list(modules)
    violations = sorted(actual - declared)
    unused = sorted(declared - actual)
    fan_in = {m: 0 for m in nodes}
    fan_out = {m: 0 for m in nodes}
    for a, b in actual:
        fan_out[a] += 1
        fan_in[b] += 1

    def median(v):
        v = sorted(v)
        k = len(v)
        return v[k // 2] if k % 2 else (v[k // 2 - 1] + v[k // 2]) / 2

    inst = [fan_out[m] / (fan_in[m] + fan_out[m]) for m in nodes if fan_in[m] + fan_out[m]]
    # SCCs (Tarjan, iterative-free recursion is fine at 33 nodes)
    adj = defaultdict(list)
    for a, b in actual:
        adj[a].append(b)
    index, low, onstack, stack, sccs, counter = {}, {}, set(), [], [], [0]

    def strong(v):
        index[v] = low[v] = counter[0]
        counter[0] += 1
        stack.append(v)
        onstack.add(v)
        for w in adj[v]:
            if w not in index:
                strong(w)
                low[v] = min(low[v], low[w])
            elif w in onstack:
                low[v] = min(low[v], index[w])
        if low[v] == index[v]:
            comp = []
            while True:
                w = stack.pop()
                onstack.discard(w)
                comp.append(w)
                if w == v:
                    break
            sccs.append(comp)

    for v in nodes:
        if v not in index:
            strong(v)
    cyc = [sorted(c) for c in sccs if len(c) > 1]

    def newman_q(edges, part):
        m_ = len(edges)
        if not m_:
            return None
        intra, deg = defaultdict(int), defaultdict(int)
        for a, b in edges:
            ca, cb = part[a], part[b]
            deg[ca] += 1
            deg[cb] += 1
            if ca == cb:
                intra[ca] += 1
        return round(sum(intra[c] / m_ - (deg[c] / (2 * m_)) ** 2 for c in deg), 4)

    part = {r: i["module"] for r, i in files.items()}
    q_all = newman_q(file_edges, part)
    named_edges = {e for e in file_edges if part[e[0]] != residual and part[e[1]] != residual}
    q_named = newman_q(named_edges, part)
    cross_file_edges = sum(1 for a, b in file_edges if part[a] != part[b])

    # public surface (top-level types, partials merged)
    surface = {m: {"public": 0, "internal": 0} for m in nodes}
    for name, byns in type_index.items():
        for ns, d in byns.items():
            surface[d["module"]][d["vis"]] += 1
    pub = {m: surface[m]["public"] for m in nodes}
    avg_pub = sum(pub.values()) / len(nodes)
    pub_named = [pub[m] for m in named]

    med_in, med_out = median(fan_in.values()), median(fan_out.values())
    if len(nodes) >= 8 and max(med_in, med_out) >= 1:
        god = sorted(m for m in nodes if fan_in[m] > 3 * med_in or fan_out[m] > 3 * med_out)
    else:
        god = {"nc": "metric-degenerate"}

    site_public = sum(1 for s in sites if not s["internal_types"])
    tr_pub = sum(v[0] for v in type_refs.values())
    tr_int = sum(v[1] for v in type_refs.values())
    by_kind, by_ext, by_layer = defaultdict(int), defaultdict(int), defaultdict(int)
    for s in sites:
        by_kind[s["kind"]] += 1
        by_ext[s["ext"]] += 1
        by_layer[".".join(s["namespace"].split(".")[:3 if s["namespace"].startswith("Nop.Web.Framework") else 2])] += 1

    # ------------------------------------------------ runtime channels (counted, never merged)
    ch = defaultdict(int)
    ch["plugin_json_depends_on_declarations"] = len(depends_on)
    full_type_names = {}
    for name, byns in type_index.items():
        for ns, d in byns.items():
            full_type_names[(ns + "." + name) if ns else name] = d["module"]
    di_re = re.compile(r"\.\s*(AddScoped|AddTransient|AddSingleton|AddHttpClient|AddHostedService|"
                       r"TryAddScoped|TryAddTransient|TryAddSingleton)\s*(?:<([^;()]*?)>)?\s*\(")
    refl_re = re.compile(r"\bType\.GetType\s*\(|\bActivator\.CreateInstance\b|\bAssembly\.Load\w*\s*\(|"
                         r"\.GetMethod\s*\(|\.GetProperty\s*\(|\.GetField\s*\(|\.InvokeMember\s*\(|"
                         r"\.MakeGenericType\s*\(|\.MakeGenericMethod\s*\(")
    cons_re = re.compile(r"\bIConsumer\s*<\s*([\w.]+)")
    detail = {"di_cross": [], "event_consumer_types": defaultdict(int), "string_type_names": [],
              "systemname_literals": []}

    def owner_of_simple(name):
        byns = type_index.get(name.split(".")[-1])
        if not byns:
            return None
        owners = {d["module"] for d in byns.values()}
        return owners.pop() if len(owners) == 1 else "ambiguous"

    for rel, info in files.items():
        if info["ext"] != ".cs":
            continue
        code, mod = info["code"], info["module"]
        side = "core" if mod == residual else "plugin"
        for m in di_re.finditer(code):
            ch["di_registrations_%s_sites" % side] += 1
            first = (m.group(2) or "").split(",")[0].strip()
            own = owner_of_simple(re.sub(r"<.*", "", first)) if first else None
            if own and own not in (mod, "ambiguous"):
                ch["di_registrations_cross_module_service_type"] += 1
                detail["di_cross"].append({"file": rel, "line": line_of(code, m.start()),
                                           "service": first, "from": mod, "to": own})
        if side == "plugin":
            ch["inopstartup_implementations_plugin"] += len(re.findall(r":\s*[^{;]*\bINopStartup\b", code))
            ch["iroute_provider_implementations_plugin"] += len(re.findall(r":\s*[^{;]*\bIRouteProvider\b", code))
            ch["view_location_expander_implementations_plugin"] += len(
                re.findall(r":\s*[^{;]*\bIViewLocationExpander\b", code))
            ch["widget_zone_constant_sites_plugin"] += len(re.findall(r"\b(?:Public|Admin)WidgetZones\.\w+", code))
            ch["service_locator_resolve_sites_plugin"] += len(
                re.findall(r"\bEngineContext\.Current\.Resolve\w*\s*[<(]", code))
            ch["event_publish_sites_plugin"] += len(re.findall(r"\.\s*PublishAsync\s*[<(]", code))
        ch["reflection_call_sites_%s" % side] += len(refl_re.findall(code))
        for m in cons_re.finditer(code):
            if re.search(r"\binterface\s+IConsumer\b", code):
                continue
            ev_owner = owner_of_simple(m.group(1))
            ch["event_consumer_subscriptions_%s" % side] += 1
            if ev_owner and ev_owner not in (mod, "ambiguous"):
                ch["event_consumer_subscriptions_cross_module_event_type"] += 1
            detail["event_consumer_types"]["%s<-%s" % (side, ev_owner or "external/generic")] += 1
        for ln, text in info["lits"]:
            t = text.strip()
            if t in full_type_names and "." in t:
                ch["type_name_string_literals"] += 1
                if full_type_names[t] != mod:
                    ch["type_name_string_literals_cross_module"] += 1
                detail["string_type_names"].append({"file": rel, "line": ln, "literal": t,
                                                    "from": mod, "to": full_type_names[t]})
            if t in system_names:
                tgt = system_names[t]
                if tgt == mod:
                    ch["plugin_systemname_literals_own_module"] += 1
                else:
                    key = "core_to_plugin" if mod == residual else "plugin_to_plugin"
                    ch["plugin_systemname_literals_%s" % key] += 1
                    detail["systemname_literals"].append({"file": rel, "line": ln, "literal": t,
                                                          "from": mod, "to": tgt})
    ivt = 0
    for rel in list(files) + csprojs:
        p = os.path.join(repo, rel)
        txt = files[rel]["nocom"] if rel in files else open(p, encoding="utf-8-sig", errors="replace").read()
        ivt += len(re.findall(r"InternalsVisibleTo", txt))
    ch["internals_visible_to_total"] = ivt
    ch["internals_visible_to_cross_module"] = 0 if ivt == 0 else -1  # -1 = inspect manually
    for k in ("di_registrations_plugin_sites", "di_registrations_core_sites",
              "di_registrations_cross_module_service_type", "inopstartup_implementations_plugin",
              "event_consumer_subscriptions_plugin", "event_consumer_subscriptions_core",
              "event_consumer_subscriptions_cross_module_event_type", "event_publish_sites_plugin",
              "reflection_call_sites_plugin", "reflection_call_sites_core", "type_name_string_literals",
              "type_name_string_literals_cross_module", "plugin_systemname_literals_core_to_plugin",
              "plugin_systemname_literals_plugin_to_plugin", "plugin_systemname_literals_own_module",
              "widget_zone_constant_sites_plugin", "service_locator_resolve_sites_plugin",
              "iroute_provider_implementations_plugin", "view_location_expander_implementations_plugin"):
        ch.setdefault(k, 0)

    # ------------------------------------------------ ISI two-stage draw
    rng = random.Random(SEED)
    by_pair = defaultdict(list)
    for s in sites:
        by_pair[(s["src"], s["dst"])].append(s)
    pairs = sorted(by_pair)
    drawn, taken = [], set()
    total_sites = len(sites)
    while len(drawn) < min(20, total_sites):
        pair = rng.choices(pairs, weights=[len(by_pair[p]) for p in pairs])[0]
        pool = [k for k in range(len(by_pair[pair])) if (pair, k) not in taken]
        if not pool:
            continue
        k = rng.choice(pool)
        taken.add((pair, k))
        s = dict(by_pair[pair][k])
        lines = files[s["file"]]["nocom"].split("\n")
        raw = open(os.path.join(repo, s["file"]), encoding="utf-8-sig", errors="replace").read().split("\n")
        pat = re.compile(r"(?<![\w.])(" + "|".join(map(re.escape, s["types"])) + r")\b")
        use_lines = [i + 1 for i, l in enumerate(lines) if pat.search(l)
                     and not re.match(r"\s*@?using\b", l)][:8]
        s["pair_weight"] = len(by_pair[pair])
        s["snippet"] = ["%d: %s" % (i, raw[i - 1].strip()[:200]) for i in sorted(set([s["line"]] + use_lines))]
        drawn.append(s)

    # ------------------------------------------------ outputs
    meta = {"repo": mm["repo"], "url": mm["url"], "sha": mm["sha"], "clone_date": mm["clone_date"],
            "script": "scripts/nopcommerce_graph.py", "paths_relative_to": "cloned repository root"}
    graph = {
        "_meta": meta,
        "files_scanned": {"cs": sum(1 for i in files.values() if i["ext"] == ".cs"),
                          "cshtml": sum(1 for i in files.values() if i["ext"] == ".cshtml")},
        "files_per_module": {m: sum(1 for i in files.values() if i["module"] == m) for m in nodes},
        "top_level_types_indexed": sum(len(v) for v in type_index.values()),
        "extension_methods_indexed": sum(len(v) for v in ext_index.values()),
        "namespaces_owned_by_multiple_modules": {ns: dict(o) for ns, o in ns_owner.items() if len(o) > 1},
        "global_usings": {k: sorted(v) for k, v in global_usings.items()},
        "declared": {"project_references": declared_proj,
                     "module_edges": sorted(declared), "plugin_json_depends_on": depends_on},
        "actual": {"module_edges": [{"from": a, "to": b, "sites": weights[(a, b)]} for a, b in sorted(actual)],
                   "sites_total": total_sites, "sites_by_kind": dict(by_kind), "sites_by_ext": dict(by_ext),
                   "sites_by_target_layer": dict(by_layer),
                   "unconfirmed_foreign_usings": {"%s->%s" % k: v for k, v in sorted(unconfirmed.items())},
                   "unconfirmed_foreign_usings_total": sum(unconfirmed.values())},
        "metrics": {
            "modules_nodes": len(nodes), "modules_named": len(named),
            "edges_declared": len(declared), "edges_actual": len(actual),
            "violations": len(violations), "violation_edges": violations,
            "violation_rate": round(len(violations) / len(actual), 4) if actual else None,
            "declared_unused_edges": len(unused), "declared_unused": unused,
            "cycles": len(cyc), "largest_cycle_size": max((len(c) for c in cyc), default=0), "cycle_members": cyc,
            "median_fan_in": med_in, "median_fan_out": med_out,
            "max_fan_in": max(fan_in.values()), "max_fan_out": max(fan_out.values()),
            "instability_mean": round(sum(inst) / len(inst), 4) if inst else None,
            "dependency_attraction": round(max(fan_in.values()) / len(nodes), 4),
            "dependency_attraction_top": max(fan_in, key=fan_in.get),
            "newman_q": q_all, "newman_q_named_modules_only": q_named,
            "file_graph": {"edges": len(file_edges), "cross_module_edges": cross_file_edges,
                           "named_only_edges": len(named_edges)},
            "public_surface": surface,
            "complexity_concentration": round(max(pub.values()) / avg_pub, 4),
            "complexity_concentration_largest": max(pub, key=pub.get),
            "complexity_concentration_named_only": round(max(pub_named) / (sum(pub_named) / len(pub_named)), 4),
            "complexity_concentration_named_largest": max(named, key=lambda m: pub[m]),
            "api_boundary_ratio_site_level": round(site_public / total_sites, 4) if total_sites else None,
            "api_boundary_sites_public": site_public, "api_boundary_sites_total": total_sites,
            "api_boundary_ratio_type_level": round(tr_pub / (tr_pub + tr_int), 4) if tr_pub + tr_int else None,
            "type_refs_public": tr_pub, "type_refs_internal": tr_int,
            "god_modules": god,
        },
        "string_reference_channels": dict(sorted(ch.items())),
        "channel_detail": {"di_cross_module": detail["di_cross"],
                           "event_consumer_event_owner": dict(detail["event_consumer_types"]),
                           "type_name_string_literals": detail["string_type_names"],
                           "plugin_systemname_literals_cross_module": detail["systemname_literals"]},
    }
    json.dump(graph, open(os.path.join(out_dir, "graph.json"), "w"), indent=1)
    json.dump({"_meta": meta, "sites": sites}, open(os.path.join(out_dir, "cross_module_sites.json"), "w"))
    json.dump({"_meta": meta, "seed": SEED,
               "design": "two-stage: module pair drawn with probability proportional to its site count "
                         "(random.Random(seed).choices), then one uniform site within the pair "
                         "(without replacement)",
               "frame_sites": total_sites, "frame_pairs": len(pairs), "drawn": drawn},
              open(os.path.join(out_dir, "isi_candidates.json"), "w"), indent=1)
    print(json.dumps({k: graph["metrics"][k] for k in graph["metrics"]
                      if k not in ("public_surface", "violation_edges", "declared_unused", "cycle_members")},
                     indent=1))
    print(json.dumps(graph["string_reference_channels"], indent=1))
    print(json.dumps(graph["actual"]["sites_by_kind"]), json.dumps(graph["actual"]["sites_by_ext"]),
          json.dumps(graph["actual"]["sites_by_target_layer"]),
          "unconfirmed", graph["actual"]["unconfirmed_foreign_usings_total"])


if __name__ == "__main__":
    main()
