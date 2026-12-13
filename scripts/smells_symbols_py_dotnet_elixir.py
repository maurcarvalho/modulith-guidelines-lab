#!/usr/bin/env python3
"""Symbol graph (instrument I2) for the Python, C#, and Elixir repositories of
the smell study: BE1 (symbol reading) and EV3 (dead public surface).

Implements analysis/SMELL-RULEBOOKS.md Part 3, "I2 Symbol graph, BE1 (symbol
reading), and EV3". One reader per language turns the source files into
top-level declarations and name-based references; one aggregator computes the
two values. Module assignment is the frozen matcher (scripts/smells_gate.py).
The public surface of each repository is the convention its frozen
api_boundary_ratio was measured with (REPOS below). The clone is only read
(git ls-tree, git cat-file).

Usage (from the repository root):
  python3.13 scripts/smells_symbols_py_dotnet_elixir.py <repo> [--list]
  python3.13 scripts/smells_symbols_py_dotnet_elixir.py --mutate <src-dir> <dst-dir>
  python3.13 scripts/smells_symbols_py_dotnet_elixir.py --selftest
<repo> is a key of REPOS. Output: data/raw/<repo>/smells/symbols.json and
values_symbols.json. --list also prints every dead surface symbol and every
bypassing reference (calibration reading aid; nothing more is written).

--mutate copies the source files of the pinned tree of workdir clone <src-dir>
to <dst-dir>, adds new files inside existing named modules (a surface symbol
nobody references, a surface symbol referenced from another named module, a
reference from a named module to a non-surface symbol of another), runs the
instrument on the pinned tree and on the copy, and prints only the comparison
of the injected items (instrument check, not recall).
"""
import ast
import json
import os
import re
import subprocess
import sys
import time
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from smells_data_dotnet_elixir import CS, EX, ex_modules, tx  # noqa: E402
from smells_gate import CLONE_DIR, frozen_matcher  # noqa: E402

sys.setrecursionlimit(20000)
SCRIPT = "scripts/smells_symbols_py_dotnet_elixir.py"
EXT = {"cs": (".cs", ".csproj"), "ex": (".ex", ".exs", ".eex", ".heex"), "py": (".py",)}
AMBIG = ("?", "?", "?")

# The surface convention of each repository, as its module-map log and the
# basis of its frozen api_boundary_ratio state it.
REPOS = {
    "modular-monolith-with-ddd": {
        "lang": "cs",
        "surface": re.compile(r"^src/Modules/[^/]+/(?:IntegrationEvents|Application/Contracts)/"),
        "convention": "public top-level types declared in a module's IntegrationEvents project or "
                      "Application/Contracts directory",
        "plugin": (False, "A sample application whose projects are not packaged for outside consumers."),
    },
    "orchardcore": {
        "lang": "cs",
        "surface": re.compile(r"^src/OrchardCore/[^/]+\.Abstractions/"),
        "convention": "public top-level types declared in a companion *.Abstractions project of a named module",
        "plugin": (True, "The Abstractions and Core projects are shipped as packages that third-party "
                         "modules compile against (the module system loads external modules)."),
    },
    "plausible": {
        "lang": "ex",
        "convention": "Phoenix context entry modules: defined modules with exactly two name segments "
                      "owned by a named module",
        "plugin": (False, "An application; its Plugins API is an HTTP API, and no Elixir package is "
                          "published for outside code to call."),
    },
    "posthog": {
        "lang": "py",
        "surface": re.compile(r"^products/[a-z0-9_]+/backend/facade(?:/|\.py$)"),
        "subjects": re.compile(r"^products\."),
        "convention": "top-level names of the files under products/<name>/backend/facade (the facade "
                      "convention of the products.* modules; the other named modules have no surface "
                      "convention and are not subjects, as in the frozen api_boundary_ratio)",
        "plugin": (False, "The Python packages are not published; extensions run in a separate "
                          "plugin server outside the mapped Python code."),
    },
}

CAVEATS = {
    "all": [
        "A reference is every textual occurrence of a symbol's name that resolves, including the "
        "import, alias, or using statement when that statement names the symbol; "
        "counts.reference_pairs_* carry the same counts with one reference per (file, symbol).",
        "Tests, generated, and vendored files are recognized by path (test and spec directories and "
        "file names, obj, bin, node_modules, vendor, deps, wwwroot, designer and generated files) in "
        "addition to the exclusions of the frozen map. Migrations are scanned when the map keeps them.",
        "A file the frozen matcher assigns to no module is outside the map: it is not a consumer. "
        "Dead surface symbols that such a file references are counted in "
        "counts.dead_symbols_referenced_outside_map and stay dead.",
        "Names are resolved for the whole file: a local name that shadows an imported or aliased "
        "name is read as the imported one.",
    ],
    "cs": [
        "A symbol is a top-level type (class, interface, struct, record, enum, delegate) identified by "
        "namespace and name; the parts of a partial type are one symbol filed under its first file; "
        "generic arity is ignored. A surface symbol also needs the public modifier.",
        "A type name resolves through the enclosing namespaces first, then the using directives of the "
        "file and the global usings of its project; a name found in two imported namespaces, or "
        "declared under one namespace and name by two other modules, is unresolved.",
        "A using directive that only brings extension methods into scope names no symbol and is not a "
        "reference. Member names are not type names: an identifier after a dot counts only when the "
        "text before the dot is a namespace. A property or local named like a visible type is read "
        "as the type. Razor and Liquid views are not read.",
    ],
    "ex": [
        "A symbol is a module (defmodule, nested names joined); functions are members, not symbols. "
        "Elixir has no re-export of a module.",
        "A reference is a capitalized dotted token, with its first segment expanded through the alias "
        "statements of the file, that equals a defined module name exactly. A token under a root "
        "namespace of the repository that equals no defined module is unresolved (no longest-prefix "
        "fallback). Strings, heredocs, and comments are removed first.",
        "Not read: __MODULE__-relative names, modules named only in strings or atoms, apply/3, "
        "import-only access to functions after the import line itself.",
    ],
    "py": [
        "A symbol is a top-level class, function, or assigned name of a file. A surface symbol is one "
        "without a leading underscore in a surface file, plus a same-module name that a surface file "
        "re-exports (imported in an __init__.py or listed in __all__), followed one level.",
        "A reference is the import statement that names the symbol, each later use of the bound name, "
        "and each attribute access module.name through an imported module. A star import counts for "
        "the names used. An import from a repository package whose name cannot be resolved (a second "
        "level of re-export, a dynamic attribute, a file outside the scan) is unresolved.",
        "Not read: string references (Django app labels, importlib, dotted paths in settings), "
        "__getattr__ hooks, names inside string annotations.",
    ],
}

SKIP_DIR = re.compile(r"(?i)^(tests?|specs?|__tests__|node_modules|vendor|deps|obj|bin|wwwroot|_build)$")
SKIP_CAMEL = re.compile(r"(?:^|[._-]|(?<=[a-z0-9]))Tests?(?:$|[._-]|(?=[A-Z]))")
SKIP_FILE = re.compile(r"(?:Tests?|\.Designer|\.g|\.generated)\.cs$|_test\.exs?$"
                       r"|(?:^|/)(?:test_[^/]*|[^/]*_test|conftest)\.py$|_pb2(?:_grpc)?\.py$")


def skipped(path):
    """Tests, generated, and vendored files."""
    *dirs, _ = path.split("/")
    return bool(SKIP_FILE.search(path)) or any(SKIP_DIR.match(d) or SKIP_CAMEL.search(d) for d in dirs)


# ---------------------------------------------------------------------------
# Source trees: the pinned tree through git, or a directory (mutated copy).
# ---------------------------------------------------------------------------
def git_files(clone, sha, ext):
    names = [p for p in subprocess.run(["git", "-C", clone, "ls-tree", "-r", "-z", "--name-only", sha],
                                       capture_output=True, check=True).stdout.decode().split("\0")
             if p.endswith(ext)]
    out = subprocess.run(["git", "-C", clone, "cat-file", "--batch"], capture_output=True, check=True,
                         input="".join(f"{sha}:{p}\n" for p in names).encode()).stdout
    files, pos = {}, 0
    for p in names:
        nl = out.index(b"\n", pos)
        size = int(out[pos:nl].split()[-1])
        files[p] = out[nl + 1:nl + 1 + size].decode("utf-8", "replace").lstrip("﻿")
        pos = nl + size + 2
    return files


def dir_files(root, ext):
    files = {}
    for d, _, names in os.walk(root):
        for n in names:
            if n.endswith(ext):
                with open(os.path.join(d, n), encoding="utf-8", errors="replace") as fh:
                    files[os.path.relpath(os.path.join(d, n), root)] = fh.read().lstrip("﻿")
    return files


# Every reader returns (decls, refs, unresolved):
#   decls       {(module, file, name): is_surface}
#   refs        Counter {(source file, key of decls): occurrences}, other-module targets only
#   unresolved  Counter {source file: occurrences}
# ---------------------------------------------------------------------------
# C#
# ---------------------------------------------------------------------------
CS_TYPES = {"class_declaration", "interface_declaration", "struct_declaration", "record_declaration",
            "record_struct_declaration", "enum_declaration", "delegate_declaration"}
DOTTED = re.compile(r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*")


def cs_scan(text):
    """(declarations [(namespace, name, public)], usings [(target, alias,
    global, namespace)], uses Counter {(kind, name, left, namespace)}).
    kind: u = bare identifier, a = attribute name, q = name after `left.`."""
    b = text.encode()
    decls, usings, uses, cur = [], [], Counter(), [""]

    def walk(n, fld):
        t = n.type
        if t == "using_directive":
            alias, kids = n.child_by_field_name("name"), n.named_children
            if kids and (alias is None or kids[-1].id != alias.id) and DOTTED.fullmatch(tx(kids[-1], b)):
                usings.append((tx(kids[-1], b), tx(alias, b) if alias is not None else None,
                               tx(n, b).startswith("global"), cur[0]))
            return
        if t in ("namespace_declaration", "file_scoped_namespace_declaration"):
            name, outer = n.child_by_field_name("name"), cur[0]
            cur[0] = (outer + "." if outer else "") + tx(name, b)
            for c in n.named_children:
                if c.id != name.id:
                    walk(c, None)
            if t == "namespace_declaration":  # a file-scoped namespace holds to the end of the file
                cur[0] = outer
            return
        if t == "identifier":
            p = n.parent
            if fld != "name":
                uses[("u", tx(n, b), "", cur[0])] += 1
            elif p.type == "attribute":
                uses[("a", tx(n, b), "", cur[0])] += 1
            elif p.type in ("qualified_name", "member_access_expression"):
                left = tx(p.child_by_field_name("qualifier" if p.type == "qualified_name" else "expression"), b)
                if DOTTED.fullmatch(left):
                    uses[("q", tx(n, b), left, cur[0])] += 1
            return
        if t in CS_TYPES:
            p = n.parent
            if p.type in ("compilation_unit", "file_scoped_namespace_declaration") or (
                    p.type == "declaration_list" and p.parent.type == "namespace_declaration"):
                decls.append((cur[0], tx(n.child_by_field_name("name"), b),
                              any(c.type == "modifier" and tx(c, b) == "public" for c in n.children)))
        for i, c in enumerate(n.children):
            if c.is_named:
                walk(c, n.field_name_for_child(i))
    walk(CS.parse(b).root_node, None)
    return decls, usings, uses


def read_cs(src, module_of, cfg):
    projects = {os.path.dirname(p) for p in src if p.endswith(".csproj")}

    def project(p):
        d = os.path.dirname(p)
        while d and d not in projects:
            d = os.path.dirname(d)
        return d

    scans = {p: cs_scan(t) for p, t in sorted(src.items()) if p.endswith(".cs")}
    types, decls, global_usings = defaultdict(dict), {}, defaultdict(list)
    for p, (ds, us, _) in scans.items():
        m = module_of(p)
        for ns, name, public in ds:
            key = types[(ns, name)].setdefault(m, (m, p, name))
            decls[key] = decls.get(key, False) or (public and bool(cfg["surface"].search(p)))
        global_usings[project(p)] += [u for u, alias, glob, _ in us if glob and not alias]

    def chain(ns):  # the enclosing namespaces, innermost first, down to the global one
        parts = ns.split(".") if ns else []
        return [".".join(parts[:i]) for i in range(len(parts), -1, -1)]

    refs, unresolved = Counter(), Counter()
    for p, (_, us, uses) in scans.items():
        m = module_of(p)

        def pick(ns, name):
            # shortcut: project references are not read, so a type of another module in a shared
            # namespace is visible here; read ProjectReference if such false bypasses grow.
            c = types.get((ns, name))
            if not c:
                return None
            return c[m] if m in c else next(iter(c.values())) if len(c) == 1 else AMBIG

        ns_alias, type_alias, imports = {}, {}, []

        def qualified(left, name, ns):  # a partially qualified name is tried inside the enclosing namespaces
            head = left.split(".")[0]
            left = ns_alias.get(head, head) + left[len(head):]
            return next((h for h in (pick((o + "." if o else "") + left, name) for o in chain(ns)) if h), None)

        found = Counter()
        for target, alias, _, ns in us:
            left, _, name = target.rpartition(".")
            k = pick(left, name) if left else None  # using static Type, or an alias of a type
            if k:
                found[k] += 1
            if alias and k:
                type_alias[alias] = k
            elif alias:
                ns_alias[alias] = target
            else:
                imports.append(target)
        imports = list(dict.fromkeys(imports + global_usings[project(p)]))
        for (kind, name, left, ns), n in uses.items():
            if kind == "q":
                k = qualified(left, name, ns)
            else:
                k = type_alias.get(name) if kind == "u" else None
                for cand in (name,) if kind == "u" else (name, name + "Attribute"):
                    k = k or next((h for h in (pick(o, cand) for o in chain(ns)) if h), None)
                    if not k:
                        hits = {h for h in (pick(u, cand) for u in imports) if h}
                        k = hits.pop() if len(hits) == 1 else AMBIG if hits else None
            if k:
                found[k] += n
        for k, n in found.items():
            if k is AMBIG:
                unresolved[p] += n
            elif k[0] != m:
                refs[(p, k)] += n
    return decls, refs, unresolved


# ---------------------------------------------------------------------------
# Elixir
# ---------------------------------------------------------------------------
def _blank(rep):
    return lambda m: rep + "\n" * m.group(0).count("\n")


def ex_strip(text):
    """Heredocs, sigil strings, strings, and comments removed, lines kept (the
    rule of scripts/plausible_graph.py, which built the frozen graph)."""
    text = re.sub(r'"""[\s\S]*?"""', _blank('""'), text)
    text = re.sub(r"'''[\s\S]*?'''", _blank("''"), text)
    text = re.sub(r'~[a-zA-Z]"(?:[^"\\]|\\.)*"', '""', text)
    text = re.sub(r'"(?:[^"\\]|\\.)*"', '""', text)
    return re.sub(r"#[^\n]*", "", text)


EX_NAME = r"[A-Z]\w*(?:\.[A-Z]\w*)*"
EX_ALIAS = re.compile(r"^[ \t]*alias\s+(%s)(?:\.\{([^}]*)\})?(?:\s*,\s*as:\s*([A-Z]\w*))?" % EX_NAME, re.M)
EX_TOKEN = re.compile(r"(?<![\w.:])" + EX_NAME)


def ex_scan(path, text):
    """(defined module names, uses Counter {full module name: occurrences})."""
    b = text.encode()
    mods = [name for _, name in ex_modules(EX.parse(b).root_node, b)[0]] if path.endswith((".ex", ".exs")) else []
    aliases, uses = {}, Counter()

    def expand(tok):
        head, dot, rest = tok.partition(".")
        return aliases[head] + dot + rest if head in aliases else tok

    def alias(m):  # the statement is one reference per module it names, then leaves the text
        base = expand(m.group(1))
        if m.group(2) is None:
            aliases[m.group(3) or base.split(".")[-1]] = base
            uses[base] += 1
        for part in (m.group(2) or "").split(","):
            if re.fullmatch(EX_NAME, part.strip()):
                aliases[part.strip().split(".")[-1]] = base + "." + part.strip()
                uses[base + "." + part.strip()] += 1
        return "\n" * m.group(0).count("\n")

    for m in EX_TOKEN.finditer(EX_ALIAS.sub(alias, ex_strip(text))):
        uses[expand(m.group(0))] += 1
    return mods, uses


def read_ex(src, module_of, cfg):
    scans = {p: ex_scan(p, t) for p, t in sorted(src.items())}
    table = {}
    for p, (mods, _) in scans.items():
        for name in mods:
            table.setdefault(name, (module_of(p), p, name))
    decls = {k: len(name.split(".")) == 2 for name, k in table.items()}
    roots = {name.split(".")[0] for name in table}
    refs, unresolved = Counter(), Counter()
    for p, (_, uses) in scans.items():
        m = module_of(p)
        for tok, n in uses.items():
            k = table.get(tok)
            if k is None:
                unresolved[p] += n if tok.split(".")[0] in roots else 0
            elif k[0] != m:
                refs[(p, k)] += n
    return decls, refs, +unresolved


# ---------------------------------------------------------------------------
# Python
# ---------------------------------------------------------------------------
def py_scan(text):
    """Top-level declared names, top-level import bindings, __all__, every
    import of the file, loaded names, and attribute chains rooted at a name."""
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return None
    decls, top, exported = set(), {}, set()

    def body(stmts):
        for s in stmts:
            if isinstance(s, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                decls.add(s.name)
            elif isinstance(s, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
                for t in s.targets if isinstance(s, ast.Assign) else [s.target]:
                    if isinstance(t, ast.Name):
                        decls.add(t.id)
                        if t.id == "__all__" and isinstance(s.value, (ast.List, ast.Tuple)):
                            exported.update(e.value for e in s.value.elts if isinstance(e, ast.Constant))
            elif isinstance(s, getattr(ast, "TypeAlias", ())):
                decls.add(s.name.id)
            elif isinstance(s, ast.ImportFrom):
                for a in s.names:
                    top[a.asname or a.name] = (s.level, s.module or "", a.name)
            elif isinstance(s, ast.Import):
                for a in s.names:
                    if a.asname:
                        top[a.asname] = (0, a.name, None)
            elif isinstance(s, (ast.If, ast.Try, ast.With)):
                body(s.body + getattr(s, "orelse", []) + getattr(s, "finalbody", []))
                for h in getattr(s, "handlers", []):
                    body(h.body)
    body(tree.body)
    imports, names, chains = [], Counter(), Counter()
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom):
            imports += [(n.level, n.module or "", a.name, a.asname) for a in n.names]
        elif isinstance(n, ast.Import):
            imports += [(0, a.name, None, a.asname) for a in n.names]
        elif isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load):
            names[n.id] += 1
        elif isinstance(n, ast.Attribute):
            parts, v = [n.attr], n.value
            while isinstance(v, ast.Attribute):
                parts.append(v.attr)
                v = v.value
            if isinstance(v, ast.Name):
                chains[(v.id, *reversed(parts))] += 1
    return decls - top.keys(), top, exported, imports, names, chains


def py_dotted(p):
    parts = p[:-3].split("/")
    return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)


def read_py(src, module_of, cfg):
    scans = {p: s for p, s in ((p, py_scan(t)) for p, t in sorted(src.items())) if s}
    mod_file, packages = {}, set()
    for p in scans:
        dotted = py_dotted(p)
        if p.endswith("__init__.py") or dotted not in mod_file:  # a package wins over a file of the same name
            mod_file[dotted] = p
        packages.update(dotted.rsplit(".", i)[0] for i in range(1, dotted.count(".") + 1))
    roots = {d.split(".")[0] for d, p in mod_file.items() if module_of(p)}

    def absolute(p, level, module):
        if not level:
            return module
        pkg = p[:-3].split("/")[:-1]
        pkg = pkg[:len(pkg) - (level - 1)]
        return ".".join(pkg + ([module] if module else []))

    def symbol(dotted, name, follow=1):
        """A declaration key, ("mod", dotted name) for a module, or None."""
        f = mod_file.get(dotted)
        if f:
            decls, top = scans[f][0], scans[f][1]
            if name in decls:
                return (module_of(f), f, name)
            if name in top and follow:  # a re-exporting file is followed one level
                level, module, orig = top[name]
                base = absolute(f, level, module)
                if orig is None:
                    return ("mod", base) if base in mod_file or base in packages else None
                return symbol(base, orig, follow - 1)
        sub = f"{dotted}.{name}" if dotted else name
        return ("mod", sub) if sub in mod_file or sub in packages else None

    decls = {}
    for p, (ds, top, exported, *_) in scans.items():
        m, surface = module_of(p), bool(cfg["surface"].search(p))
        for name in ds:
            decls.setdefault((m, p, name), False)
            if surface and not name.startswith("_"):
                decls[(m, p, name)] = True
        for name in (top if p.endswith("/__init__.py") else exported & top.keys()) if surface else ():
            k = symbol(py_dotted(p), name)  # a re-export of a surface file, followed one level
            if k and k[0] == m and not k[2].startswith("_"):
                decls[k] = True

    refs, unresolved = Counter(), Counter()
    for p, (own, _, _, imports, names, chains) in scans.items():
        m, bound, stars, found = module_of(p), {}, [], Counter()
        for level, module, name, asname in imports:
            base = absolute(p, level, module)
            if base.split(".")[0] not in roots:
                continue
            if name is None:  # import a.b.c [as x]
                if asname:
                    bound[asname] = ("mod", base)
                else:
                    bound[base.split(".")[0]] = ("mod", base.split(".")[0])
            elif name == "*":
                stars.append(base)
            else:
                k = symbol(base, name)
                if k is None:
                    unresolved[p] += 1
                else:
                    bound[asname or name] = k
                    found[k] += k[0] != "mod"
        for name, n in names.items():
            k = bound.get(name)
            if k is None and name not in own:
                k = next((h for h in (symbol(s, name) for s in stars) if h and h[0] != "mod"), None)
            if k and k[0] != "mod":
                found[k] += n
        for (root, *attrs), n in chains.items():
            k = bound.get(root)
            for i, attr in enumerate(attrs):
                if not k or k[0] != "mod":
                    break
                at, k = k[1], symbol(k[1], attr)
                if i == len(attrs) - 1:
                    if k is None and at in mod_file:
                        unresolved[p] += n
                    elif k and k[0] != "mod":
                        found[k] += n
        for k, n in found.items():
            if n and k[0] != m:
                refs[(p, k)] += n
    return decls, refs, unresolved


READERS = {"cs": read_cs, "ex": read_ex, "py": read_py}


# ---------------------------------------------------------------------------
# Values
# ---------------------------------------------------------------------------
def analyze(files, module_of, residual, cfg):
    src = {p: t for p, t in files.items() if not skipped(p)}
    decls, refs, unresolved = READERS[cfg["lang"]](src, module_of, cfg)
    scope = cfg.get("subjects")

    def subject(m):
        return m is not None and m != residual and (scope is None or bool(scope.match(m)))

    mods = defaultdict(lambda: {"surface_symbols": 0, "dead_symbols": 0, "inbound_references": 0,
                                "bypassing_references": 0})
    c, used, outside, bypassing = Counter(), set(), set(), []
    for (f, k), n in sorted(refs.items(), key=lambda kv: (kv[0][0], *map(str, kv[0][1]))):
        source = module_of(f)
        if source is None:
            outside.add(k)
            continue
        c["references_resolved"] += n
        if subject(k[0]):
            used.add(k)
            mods[k[0]]["inbound_references"] += n
            c["references_resolved_to_named_module"] += n
            c["reference_pairs_to_named_module"] += 1
            if not decls[k]:
                mods[k[0]]["bypassing_references"] += n
                c["references_bypassing"] += n
                c["reference_pairs_bypassing"] += 1
                bypassing.append({"from_file": f, "from_module": source, "module": k[0], "file": k[1],
                                  "name": k[2], "references": n})
        elif k[0] is None:
            c["references_resolved_outside_map"] += n
        elif k[0] == residual:
            c["references_resolved_to_residual"] += n
        else:
            c["references_resolved_to_named_module_outside_convention_scope"] += n
    dead = []
    for k, surface in sorted(decls.items(), key=lambda kv: tuple(map(str, kv[0]))):
        if subject(k[0]):
            c["declarations_in_named_modules"] += 1
            mods[k[0]]["surface_symbols"] += surface
            if surface and k not in used:
                mods[k[0]]["dead_symbols"] += 1
                dead.append({"module": k[0], "file": k[1], "name": k[2]})
                c["dead_symbols_referenced_outside_map"] += k in outside
    scanned = [p for p in src if not p.endswith(".csproj")]
    c["files_scanned"] = len(scanned)
    for p in scanned:
        m = module_of(p)
        c["files_outside_map" if m is None else "files_in_residual" if m == residual
          else "files_in_named_modules"] += 1
    c["declarations_total"] = len(decls)
    c["references_unresolved"] = sum(n for f, n in unresolved.items() if module_of(f) is not None)
    c["references_total"] = c["references_resolved"] + c["references_unresolved"]
    c["surface_symbols"] = sum(v["surface_symbols"] for v in mods.values())
    c["dead_symbols"] = len(dead)
    for key in ("references_resolved_to_named_module", "references_bypassing", "reference_pairs_to_named_module",
                "reference_pairs_bypassing", "dead_symbols_referenced_outside_map"):
        c[key] += 0
    return {"modules": {m: mods[m] for m in sorted(mods)}, "dead": dead, "counts": dict(sorted(c.items())),
            "bypassing": bypassing}


def share(num, den):
    return round(num / den, 4) if den else None


def load(name):
    cfg = REPOS[name]
    with open(f"data/module-maps/{name}.json") as fh:
        mm = json.load(fh)
    with open(f"data/raw/{name}/smells/gate.json") as fh:
        g = json.load(fh)
    with open(f"data/raw/{name}/metrics.json") as fh:
        sampled = bool(json.load(fh).get("sampled", False))
    return cfg, mm, g, sampled, f"workdir/{CLONE_DIR.get(name, name)}"


def run(name, files=None):
    cfg, mm, g, sampled, clone = load(name)
    files = files if files is not None else git_files(clone, g["sha"], EXT[cfg["lang"]])
    res = analyze(files, frozen_matcher(name, mm), mm.get("residual"), cfg)
    c = res["counts"]
    symbols = {"repo": g["repo"], "sha": g["sha"], "convention": cfg["convention"],
               "residual": mm.get("residual"), "modules": res["modules"], "dead": res["dead"], "counts": c,
               "publishes_plugin_api": cfg["plugin"][0], "publishes_plugin_api_evidence": cfg["plugin"][1],
               "sampled": sampled, "script": SCRIPT, "caveats": CAVEATS["all"] + CAVEATS[cfg["lang"]]}
    scope = "subjects are the products.* modules; " if cfg.get("subjects") else ""
    plugin = "; publishes a plugin or extension API" if cfg["plugin"][0] else ""
    rows = [
        {"smell": "BE1", "measure": "bypass_reference_share", "reading": "symbol",
         "value": share(c["references_bypassing"], c["references_resolved_to_named_module"]),
         "numerator": c["references_bypassing"], "denominator": c["references_resolved_to_named_module"],
         "instrument": "I2", "note": (scope + "one reference per occurrence of the name").strip()},
        {"smell": "EV3", "measure": "dead_surface_share", "reading": "no-wiring-exclusion",
         "value": share(c["dead_symbols"], c["surface_symbols"]),
         "numerator": c["dead_symbols"], "denominator": c["surface_symbols"], "instrument": "I2",
         "note": scope + "upper bound: outside consumers and registration-only use are invisible" + plugin}]
    return symbols, {"repo": g["repo"], "rows": rows}, res


# ---------------------------------------------------------------------------
# Mutation check
# ---------------------------------------------------------------------------
def mut_ddd(files, module_of):
    ns = "CompanyName.MyMeetings.Modules"
    a, b = (f"src/Modules/Administration/IntegrationEvents/SmellMutation{x}.cs" for x in ("Dead", "Used"))
    c = "src/Modules/Administration/Domain/SmellMutationInternal.cs"
    user = "src/Modules/Meetings/Application/SmellMutationConsumer.cs"
    return {a: f"namespace {ns}.Administration.IntegrationEvents;\npublic class SmellMutationDead {{ }}\n",
            b: f"namespace {ns}.Administration.IntegrationEvents;\npublic class SmellMutationUsed {{ }}\n",
            c: f"namespace {ns}.Administration.Domain.SmellMutation;\npublic class SmellMutationInternal {{ }}\n",
            user: f"using {ns}.Administration.IntegrationEvents;\nusing {ns}.Administration.Domain.SmellMutation;\n"
                  f"namespace {ns}.Meetings.Application.SmellMutation;\ninternal class SmellMutationConsumer\n"
                  "{\n    private SmellMutationUsed used;\n    private SmellMutationInternal bypass;\n}\n"}, \
        [(a, "SmellMutationDead"), (b, "SmellMutationUsed"), (c, "SmellMutationInternal")], user, (1, 1)


def mut_plausible(files, module_of):
    a, b, c = (f"lib/plausible/goals/smell_mutation_{x}.ex" for x in ("dead", "used", "internal"))
    user = "lib/plausible/billing/smell_mutation_consumer.ex"
    body = " do\n  def run, do: :ok\nend\n"
    return {a: "defmodule Plausible.SmellMutationDead" + body, b: "defmodule Plausible.SmellMutationUsed" + body,
            c: "defmodule Plausible.Goals.SmellMutationInternal" + body,
            user: "defmodule Plausible.Billing.SmellMutationConsumer do\n  alias Plausible.SmellMutationUsed\n\n"
                  "  def run, do: {SmellMutationUsed.run(), Plausible.Goals.SmellMutationInternal.run()}\nend\n"}, \
        [(a, "Plausible.SmellMutationDead"), (b, "Plausible.SmellMutationUsed"),
         (c, "Plausible.Goals.SmellMutationInternal")], user, (2, 1)


def mut_posthog(files, module_of):
    facade = REPOS["posthog"]["surface"]
    owner = min(p for p in files if facade.search(p) and "/facade/" in p).split("/")[1]
    other = min(p.split("/")[1] for p in files if re.match(r"products/[^/]+/backend/[^/]+\.py$", p)
                and p.split("/")[1] != owner and (module_of(p) or "").startswith("products."))
    a, b = (f"products/{owner}/backend/facade/smell_mutation_{x}.py" for x in ("dead", "used"))
    c = f"products/{owner}/backend/smell_mutation_internal.py"
    user = f"products/{other}/backend/smell_mutation_consumer.py"
    return {a: "def smell_mutation_dead():\n    return 1\n", b: "def smell_mutation_used():\n    return 1\n",
            c: "def smell_mutation_internal():\n    return 1\n",
            user: f"from products.{owner}.backend.facade.smell_mutation_used import smell_mutation_used\n"
                  f"from products.{owner}.backend import smell_mutation_internal as internal\n\n\n"
                  "def consume():\n    return smell_mutation_used() + internal.smell_mutation_internal()\n"}, \
        [(a, "smell_mutation_dead"), (b, "smell_mutation_used"), (c, "smell_mutation_internal")], user, (2, 1)


MUTATIONS = {"modular-monolith-with-ddd": mut_ddd, "plausible": mut_plausible, "posthog": mut_posthog}


def mutate(src_dir, dst):
    clone = os.path.basename(os.path.normpath(src_dir))
    name = next((k for k, v in CLONE_DIR.items() if v == clone), clone)
    cfg, mm, g, _, clone = load(name)
    assert os.path.abspath(dst).startswith("/private/tmp/") and not os.path.exists(dst), dst
    files = git_files(clone, g["sha"], EXT[cfg["lang"]])  # not git archive: it drops export-ignore paths
    for p, text in files.items():
        os.makedirs(os.path.dirname(os.path.join(dst, p)), exist_ok=True)
        with open(os.path.join(dst, p), "w") as fh:
            fh.write(text)
    module_of = frozen_matcher(name, mm)
    new, (a, b, c), user, (want_b, want_c) = MUTATIONS[name](files, module_of)
    owner, consumer = module_of(a[0]), module_of(user)
    assert owner and consumer and owner != consumer and mm.get("residual") not in (owner, consumer)
    assert all(module_of(p) == owner and not skipped(p) for p, _ in (a, b, c)) and not skipped(user)
    for p, text in new.items():
        assert p not in files, p
        with open(os.path.join(dst, p), "w") as fh:
            fh.write(text)
    _, _, base = run(name)
    _, _, mut = run(name, dir_files(dst, EXT[cfg["lang"]]))

    def sym(k):
        return {"module": owner, "file": k[0], "name": k[1]}

    def byp(res, k):
        return sum(r["references"] for r in res["bypassing"] if r["from_file"] == user and (r["file"], r["name"]) == k)

    injected = [sym(a), sym(b)]
    delta = {k: mut["counts"][k] - base["counts"][k] for k in mut["counts"] if mut["counts"][k] != base["counts"].get(k)}
    checks = {
        "a_dead_surface_symbol_listed_dead": sym(a) in mut["dead"],
        "b_referenced_surface_symbol_not_dead": sym(b) not in mut["dead"],
        "b_references_counted": delta.get("references_resolved_to_named_module", 0) - byp(mut, c) == want_b,
        "c_bypassing_reference_counted": byp(mut, c) == want_c,
        "surface_symbols_delta_is_2": delta.get("surface_symbols") == 2,
        "dead_symbols_delta_is_1": delta.get("dead_symbols") == 1,
        "bypassing_delta_is_c": delta.get("references_bypassing") == want_c,
        "dead_list_otherwise_unchanged": [d for d in mut["dead"] if d not in injected] == base["dead"],
        "nothing_injected_in_unmutated_run": not any(d["file"] in new for d in base["dead"]) and not any(
            r["from_file"] == user for r in base["bypassing"]),
    }
    print(json.dumps({"repo": name, "injected_files": sorted(new), "surface_owner": owner, "consumer": consumer,
                      "count_deltas": delta, "checks": checks}, indent=1))
    sys.exit(0 if all(checks.values()) else 1)


# ---------------------------------------------------------------------------
def selftest():
    def module_of(p):
        return {"a": "A", "b": "B", "shared": "rest"}.get(p.split("/")[0])

    def values(files, cfg):
        r = analyze(files, module_of, "rest", cfg)
        return r, r["counts"], [(d["module"], d["name"]) for d in r["dead"]]

    # C#: used and unused surface types, a bypass, a qualified name, an attribute, a member that is
    # not a type, a test file, an internal type in the surface, a name with two owners.
    cs = {"lang": "cs", "surface": re.compile(r"^[^/]+/Contracts/")}
    files = {
        "a/a.csproj": "", "b/b.csproj": "",
        "a/Contracts/Used.cs": "namespace A.Contracts;\npublic class Used { }\npublic class MarkerAttribute { }\n"
                               "public interface IUnused { }\nclass Hidden { }\n",
        "a/Contracts/Records.cs": "namespace A.Contracts { public record OnlyTests(int X); }",
        "a/Domain/Order.cs": "namespace A.Domain;\npublic class Order { public class Line { } }\n"
                             "public enum Status { Open }\n",
        "b/Service.cs": "using A.Contracts;\nusing A.Domain;\nusing S1;\nnamespace B;\n[Marker]\nclass Service : Base {\n"
                        "  Used used; // IUnused in a comment\n  string s = \"IUnused\";\n"
                        "  Order Order { get; set; }\n  Twice w;\n  void M(Thing t) { var x = t.Status; var y = A.Domain.Status.Open;"
                        " var z = new Order.Line(); }\n}\n",
        "b/Tests/ServiceTests.cs": "using A.Contracts;\nclass T { OnlyTests o; }\n",
        "shared/Glue.cs": "using A.Contracts;\nusing S1;\nusing X = A.Domain.Order;\nclass Glue { Hidden h; X x; Twice t; }\n",
        "shared/Twice.cs": "namespace S1 { public class Twice { } }",
        "a/Twice.cs": "namespace S1 { public class Twice { } }\nnamespace A.Contracts { class User { Used u; } }",
    }
    r, c, dead = values(files, cs)
    assert dead == [("A", "OnlyTests"), ("A", "IUnused")], dead
    assert r["modules"]["A"] == {"surface_symbols": 4, "dead_symbols": 2, "inbound_references": 8,
                                 "bypassing_references": 6}, r["modules"]
    byp = {(x["from_file"], x["name"]): x["references"] for x in r["bypassing"]}
    assert byp == {("b/Service.cs", "Order"): 2, ("b/Service.cs", "Status"): 1, ("shared/Glue.cs", "Hidden"): 1,
                   ("shared/Glue.cs", "Order"): 2}, byp  # Twice: own module wins in Glue, two owners in Service
    assert c["references_resolved_to_named_module"] == 8 and c["references_unresolved"] == 1, c

    # Elixir: entry modules, brace and renamed aliases, a nested module, a docstring, a test file.
    ex = {"lang": "ex"}
    files = {
        "a/sites.ex": "defmodule App.Sites do\n  defmodule Cache do\n  end\n  def get, do: 1\nend\n",
        "a/unused.ex": "defmodule App.Unused do\nend\n",
        "a/site/domain.ex": "defmodule App.Site.Domain do\nend\ndefmodule App.Site.Other do\nend\n",
        "b/billing.ex": "defmodule App.Billing do\n  @moduledoc \"\"\"\n  App.Unused.run()\n  \"\"\"\n"
                        "  alias App.Sites\n  alias App.Site.{Domain, Other}\n  alias App.Sites.Cache, as: C\n"
                        "  def run, do: {Sites.get(), %Domain{}, C.x(), App.Missing.y(), String.trim(\"App.Unused\")}\nend\n",
        "b/billing_test.exs": "defmodule App.BillingTest do\n  alias App.Unused\nend\n",
        "shared/web.ex": "defmodule AppWeb do\n  def x, do: App.Billing.run()\nend\n",
    }
    r, c, dead = values(files, ex)
    assert dead == [("A", "App.Unused")], dead
    assert r["modules"]["A"] == {"surface_symbols": 2, "dead_symbols": 1, "inbound_references": 7,
                                 "bypassing_references": 5}, r["modules"]
    assert r["modules"]["B"] == {"surface_symbols": 1, "dead_symbols": 0, "inbound_references": 1,
                                 "bypassing_references": 0}, r["modules"]
    assert c["references_unresolved"] == 1, c

    # Python: a facade file, a re-export followed one level, a module attribute, a star import,
    # a private name, a second level of re-export (unresolved), a test file.
    py = {"lang": "py", "surface": re.compile(r"^[^/]+/facade(/|\.py$)")}
    files = {
        "a/__init__.py": "", "b/__init__.py": "",
        "a/facade/__init__.py": "from .api import used, unused\nfrom ..models import Model\nfrom .deep import far\n",
        "a/facade/api.py": "from ..models import Helper\n\ndef used():\n    return Helper\n\ndef unused():\n    pass\n\n"
                           "LIMIT = 1\n_private = 2\n\ndef only_tests():\n    pass\n",
        "a/facade/deep.py": "from .api import used as far\n",
        "a/models.py": "class Model:\n    pass\n\nclass Helper:\n    pass\n\nclass Internal:\n    pass\n",
        "b/views.py": "from a.facade import used, Model, far\nfrom a import models\nimport a.facade.api\nfrom a.models import *\n\n"
                      "def view():\n    return used(), Model, models.Internal, a.facade.api.LIMIT, Helper\n",
        "b/tests/test_views.py": "from a.facade.api import only_tests\n",
        "shared/util.py": "from a.models import Internal as I\nx = I\n",
    }
    r, c, dead = values(files, py)
    assert dead == [("A", "only_tests"), ("A", "unused")], dead
    assert r["modules"]["A"] == {"surface_symbols": 5, "dead_symbols": 2, "inbound_references": 9,
                                 "bypassing_references": 4}, r["modules"]
    assert c["references_unresolved"] == 1, c
    assert skipped("src/Foo.Tests/A.cs") and skipped("x/test_a.py") and not skipped("lib/data_migration/x.ex")
    print("selftest ok")


def main():
    args = sys.argv[1:]
    if args == ["--selftest"]:
        return selftest()
    if len(args) == 3 and args[0] == "--mutate":
        return mutate(args[1], args[2])
    if not args or args[0] not in REPOS or args[1:] not in ([], ["--list"]):
        sys.exit(__doc__)
    start = time.time()
    symbols, values, res = run(args[0])
    for path, data in ((f"data/raw/{args[0]}/smells/symbols.json", symbols),
                       (f"data/raw/{args[0]}/smells/values_symbols.json", values)):
        with open(path, "w") as fh:
            json.dump(data, fh, indent=1)
            fh.write("\n")
    if args[1:]:
        print(json.dumps({"dead": res["dead"], "bypassing": res["bypassing"]}, indent=1))
    print(json.dumps({"counts": symbols["counts"], "rows": [(r["smell"], r["value"], r["numerator"], r["denominator"])
                                                             for r in values["rows"]],
                      "seconds": round(time.time() - start, 1)}, indent=1))


if __name__ == "__main__":
    main()
