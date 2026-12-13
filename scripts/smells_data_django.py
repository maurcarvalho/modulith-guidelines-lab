#!/usr/bin/env python3
"""Data-family extractor (instrument I5), Django ORM: links, query sites, and
write sites for DC4, DC1, DC5 (analysis/SMELL-RULEBOOKS.md, Part 3, row
"Django ORM"). Writes the data.json contract of scripts/smells_data.py; the
rates are computed there, not here.

Static (`ast`), no data flow. The adapter config, the frozen matcher, the model
discovery and the table naming are those of scripts/smells_gate_python.py; the
table list is the one in gate.json.

Usage:
  python3.13 scripts/smells_data_django.py <repo>     # writes data/raw/<repo>/smells/data.json
  python3.13 scripts/smells_data_django.py --mutate <src-dir> <dst-dir>
  python3.13 scripts/smells_data_django.py --selftest

--mutate copies the tracked files of workdir/<repo> to <dst-dir> (outside
workdir/), injects one known violation per detector into a new file of a named
module, extracts both trees, and compares the injected sites only.
"""
import ast
import csv
import json
import os
import re
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smells_gate_python as G  # noqa: E402  (adapters, model discovery, table naming)
from smells_gate import frozen_matcher  # noqa: E402  (module assignment, Amendment 1)

SCRIPT = "scripts/smells_data_django.py"
FK = {"ForeignKey", "OneToOneField", "ParentalKey"}
MANAGERS = {"objects", "_default_manager"}
WRITE_MGR = {"create", "bulk_create", "bulk_update", "update", "delete", "get_or_create",
             "update_or_create"}
WRITE_MGR |= {"a" + w for w in WRITE_MGR}          # async forms of the same methods
WRITE_INST = {"save", "delete", "asave", "adelete"}
EXEC = {"execute", "executemany"}
CURSOR_RE = re.compile(r"cursor|^(cur|c)$", re.I)   # last identifier of the receiver
SQL_RE = re.compile(r"\b(DELETE\s+FROM|FROM|JOIN|INTO|UPDATE)\s+(\S+)", re.I)
OUT, ABSTRACT, EXT, OTHER = "<out>", "<abstract>", "<ext>", "<other>"  # never table names
MUTATION_FILE = "smells_mutation_i5.py"

CAVEATS = [
    "Class names resolve through the imports of the file and of the unit (function-local "
    "imports included) to a model class of the repository, with the gate's index. A model "
    "class of a third-party package, an unmanaged model, or any model whose table is not in "
    "the gate's table list gives a site that is neither emitted nor unresolved; it is counted "
    "in counts.*_table_not_listed.",
    "Query site: one site per manager access (`Model.objects`, `Model._default_manager`, or a "
    "manager attribute declared on the model class or an in-repository parent) that is "
    "followed by a called method. 'Any queryset method' is read literally, so a manager "
    "access followed by a write method (`Model.objects.create`) is a query site and a write "
    "site. A proxy model resolves to the table of its concrete parent. A manager access on a "
    "receiver that is not a class name (`self.model.objects`, `cls.objects`, "
    "`get_user_model().objects`) or on an abstract model is unresolved; this also counts "
    "non-ORM attributes that happen to be named `objects`.",
    "Write site, manager or queryset: a listed write method anywhere on the call chain of a "
    "manager access. The async forms (`acreate`, `aupdate`, `asave`, ...) are read as the "
    "listed methods. A write on a queryset held in a variable (`qs.update(...)`) or on a "
    "related manager (`order.items.create(...)`) has no manager access in its text and is "
    "not a site (not read).",
    "Write site, instance: `save` or `delete` on a receiver typed in the unit: a parameter or "
    "variable annotation, `x = Model(...)` in the same unit, `Model(...).save()`, `self` or "
    "`super()` inside a method of a model class, `self.attr` when the class annotates `attr` "
    "or its constructor annotates a parameter of that name. A name typed two ways in one "
    "unit is unresolved. `save()` or `delete()` with no positional argument on any other "
    "receiver is an unresolved write site (this includes forms and serializers).",
    "Raw SQL: `execute` and `executemany` on a receiver whose last identifier contains "
    "`cursor` or is `cur` or `c`, and `raw` on a manager chain. The literal is the first "
    "argument: a string, an f-string, a `+` concatenation, the left side of `%`, the "
    "receiver of `.format`, or a name assigned exactly once to such a literal in the same "
    "unit. FROM and JOIN give query sites; INTO, UPDATE, and DELETE FROM give write sites. An "
    "identifier that is not in the table list is ignored; an interpolated identifier or a "
    "non-literal argument is unresolved. `RawSQL`, `extra`, and other execution calls are "
    "not read. `Model.objects.raw(...)` is one orm site on the model plus raw sites for the "
    "other listed tables in its literal.",
    "Links: `ForeignKey`, `OneToOneField`, `ManyToManyField` calls in the body of a model "
    "class with a listed table, and in its abstract in-repository parents (one link per "
    "concrete child). A field class that subclasses one of these in the repository, any name "
    "ending in `ManyToManyField`, and `ParentalKey` (a ForeignKey subclass of a third-party "
    "library) are read as the same forms. Level is `fk` unless `db_constraint=False`; a "
    "many-to-many link is one link between the two entity tables at level `fk` (the join "
    "table carries the constraints), also when `through` names a model. `GenericForeignKey` "
    "is emitted as a polymorphic link. The target is a class name, `'self'`, or an "
    "`'app.Model'` / `'Model'` string; `settings.AUTH_USER_MODEL` and other expressions are "
    "counted in counts.links_target_unresolved. The implicit parent pointer of multi-table "
    "inheritance is a database foreign key with no field declaration and is not emitted.",
    "Unit: the innermost function or method; a class body or module body is a top-level "
    "block with no typed names. One hop is not implemented: every write site has hop 0.",
    "unresolved_query_sites and unresolved_write_sites count sites in named modules only, to "
    "match the resolved share computed by scripts/smells_data.py; counts.unresolved_*_all "
    "include the residual and unmapped files. Test, migration, and map-excluded files are "
    "not scanned for sites.",
]


def resolve(idx, m, node, local):
    """Expression -> ('int', Module, ClassDef), ('ext',) for a name imported from
    outside the repository, or None when the text binds it to no class."""
    parts = G.expr_dotted(node) if isinstance(node, (ast.Name, ast.Attribute)) else None
    if not parts:
        return None
    root = parts[0]
    bound = local.get(root) or m.imports.get(root)
    if bound:
        mod, attr = bound
        if len(parts) == 1:
            r = idx.lookup(mod, attr) if attr else ("ext", None, None)
        else:
            base = mod if attr is None else (mod + "." + attr if mod else attr)
            r = idx.lookup(".".join([base] + parts[1:-1]), parts[-1])
    elif len(parts) == 1:
        r = idx.lookup(m.name, root)  # a class of the file, or one behind a star import
        if r[0] != "int":
            return None
    else:
        return None
    if r[0] == "int":
        return r
    return None if r[1] in idx.mods else ("ext",)  # in-repository name that is not a class


class Catalog:
    """Model classes and their tables, named as the gate names them."""

    def __init__(self, idx, mods, configs, tables):
        self.idx, self.tables = idx, set(tables)
        self.info = {}       # (module name, class name) -> (kind, table, app label)
        self.by_label = {}   # (app label, class name), lower case -> (Module, ClassDef)
        self.by_table = {}   # table -> (Module, ClassDef), first declaration
        self._managers = {}
        for m in mods:
            for cls in m.classes.values():
                if not idx.is_model(m, cls):
                    continue
                node, _ = G.meta_value(idx, m, cls, "app_label")
                label = G.const_str(node) or G.default_app_label(m.name, configs)[0]
                kind, table = "table", None
                proxy, _ = G.meta_value(idx, m, cls, "proxy")
                if G.is_abstract(cls):
                    kind = "abstract"
                elif isinstance(proxy, ast.Constant) and proxy.value is True:
                    kind = "proxy"
                else:
                    tnode, tmod = G.meta_value(idx, m, cls, "db_table")
                    table = f"{label}_{cls.name.lower()}" if tnode is None else \
                        (G.const_str(tnode, tmod.consts) or ast.unparse(tnode))
                    self.by_table.setdefault(table, (m, cls))
                self.info[(m.name, cls.name)] = (kind, table, label)
                self.by_label.setdefault((label.lower(), cls.name.lower()), (m, cls))

    def table(self, m, cls, depth=0):
        """A listed table name, OUT (a table outside the list), or ABSTRACT."""
        kind, table, _ = self.info[(m.name, cls.name)]
        if kind == "abstract":
            return ABSTRACT
        if kind == "proxy":
            for b in self.idx.bases(m, cls):
                if b[0] == "int" and depth < 12 and self.idx.is_model(b[1], b[2]) \
                        and not G.is_abstract(b[2]):
                    return self.table(b[1], b[2], depth + 1)
            return OUT
        return table if table in self.tables else OUT

    def own_managers(self, cls):
        out = set()
        for node in cls.body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1 \
                    and isinstance(node.targets[0], ast.Name) and isinstance(node.value, ast.Call):
                f = node.value.func
                name = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")
                if name.endswith("Manager") or name == "as_manager" or (
                        isinstance(f, ast.Call) and getattr(f.func, "attr", "") == "from_queryset"):
                    out.add(node.targets[0].id)
        return out

    def managers(self, m, cls, depth=0):
        key = (m.name, cls.name)
        if key not in self._managers:
            self._managers[key] = set()  # cycle guard
            out = self.own_managers(cls)
            for b in self.idx.bases(m, cls):
                if b[0] == "int" and depth < 12:
                    out |= self.managers(b[1], b[2], depth + 1)
            self._managers[key] = out
        return self._managers[key]

    def fields(self, m, cls, seen):
        """(call, declaring Module) of the field calls of the class body and of
        its abstract in-repository parents."""
        if (m.name, cls.name) in seen:
            return []
        seen.add((m.name, cls.name))
        out = []
        for node in cls.body:
            value = node.value if isinstance(node, (ast.Assign, ast.AnnAssign)) else None
            if isinstance(value, ast.Call):
                out.append((value, m))
        for b in self.idx.bases(m, cls):
            if b[0] == "int" and G.is_abstract(b[2]):
                out += self.fields(b[1], b[2], seen)
        return out

    def field_kind(self, m, func, depth=0):
        parts = G.expr_dotted(func) if isinstance(func, (ast.Name, ast.Attribute)) else None
        if not parts:
            return None
        if parts[-1] in FK:
            return "fk"
        if parts[-1].endswith("ManyToManyField"):
            return "m2m"
        if parts[-1] == "GenericForeignKey":
            return "poly"
        r = self.idx.resolve_base(m, func) if depth < 6 else None
        if r and r[0] == "int":  # a field class of the repository: read its bases
            for b in r[2].bases:
                kind = self.field_kind(r[1], b, depth + 1)
                if kind:
                    return kind
        return None


def links(cat, counts):
    out = []
    for (modname, cname), (kind, table, label) in cat.info.items():
        if kind != "table" or table not in cat.tables:
            continue
        m = cat.idx.mods[modname]
        if cat.by_table[table] != (m, m.classes[cname]):
            continue  # table declared twice: first declaration kept, as in the gate
        for call, dm in cat.fields(m, m.classes[cname], set()):
            fkind = cat.field_kind(dm, call.func)
            if not fkind:
                continue
            row = {"from_table": table, "to_table": None, "level": "association-only",
                   "polymorphic": True, "file": dm.path, "line": call.lineno}
            if fkind != "poly":
                kws = {k.arg: k.value for k in call.keywords}
                tgt = kws.get("to") or (call.args[0] if call.args else None)
                s = G.const_str(tgt, dm.consts)
                if s == "self":
                    to = table
                elif s is not None:
                    lab, _, name = s.rpartition(".")
                    mc = cat.by_label.get(((lab or label).lower(), name.lower()))
                    to = cat.table(*mc) if mc else OUT
                else:
                    r = resolve(cat.idx, dm, tgt, {})
                    to = None if r is None else OUT if r == ("ext",) else \
                        cat.table(r[1], r[2]) if cat.idx.is_model(r[1], r[2]) else None
                if to in (None, ABSTRACT):
                    counts["links_target_unresolved"] += 1
                    continue
                if to == OUT:
                    counts["links_target_table_not_listed"] += 1
                    continue
                dbc = kws.get("db_constraint")
                row.update(to_table=to, polymorphic=False, level="association-only" if isinstance(
                    dbc, ast.Constant) and dbc.value is False else "fk")
            out.append(row)
    return out


def literal_like(node):
    return isinstance(node, (ast.JoinedStr, ast.BinOp)) or G.const_str(node) is not None or (
        isinstance(node, ast.Call) and getattr(node.func, "attr", "") == "format")


def sql_text(node, binds, depth=0):
    """Text of a raw SQL literal with every interpolation replaced by NUL, or None."""
    if G.const_str(node) is not None:
        return node.value
    if isinstance(node, ast.JoinedStr):
        return "".join(v.value if isinstance(v, ast.Constant) else "\0" for v in node.values)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left, right = sql_text(node.left, binds, depth), sql_text(node.right, binds, depth)
        return None if left is None and right is None else (left or "\0") + (right or "\0")
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod):
        return sql_text(node.left, binds, depth)
    if isinstance(node, ast.Call) and getattr(node.func, "attr", "") == "format":
        return sql_text(node.func.value, binds, depth)
    if isinstance(node, ast.Name) and depth == 0 and node.id in binds:
        return sql_text(binds[node.id], binds, 1)
    return None


def sql_tables(text, tables):
    """[(table or None when interpolated, 'q' or 'w')] named in a raw SQL literal."""
    out = []
    for kw, token in SQL_RE.findall(text):
        kind = "q" if kw.upper() in ("FROM", "JOIN") else "w"
        if token[0] in "\0{%":
            out.append((None, kind))
            continue
        name = re.sub(r'["`\[\]]', "", token.split("\0")[0].strip("();,")).rpartition(".")[2]
        name = name if name in tables else name.lower()
        if name in tables:
            out.append((name, kind))
    return out


class Scanner:
    """Query and write sites of one file."""

    def __init__(self, cat, m, module, out, counts):
        self.cat, self.m, self.module, self.out, self.counts = cat, m, module, out, counts
        self.seen = set()

    def classify(self, node, imps):
        """(status, Module, ClassDef); status is a listed table, OUT, ABSTRACT, EXT
        or OTHER (a class that is not a model). None: no class binding."""
        r = resolve(self.cat.idx, self.m, node, imps)
        if r is None:
            return None
        if r == ("ext",):
            return (EXT, None, None)
        if self.cat.idx.is_model(r[1], r[2]):
            return (self.cat.table(r[1], r[2]), r[1], r[2])
        return (OTHER, r[1], r[2])

    def typed(self, node, imps):
        """Table (or OUT) of an annotation or constructor name, else None."""
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            try:
                node = ast.parse(node.value, mode="eval").body
            except SyntaxError:
                return None
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
            none = isinstance(node.left, ast.Constant) and node.left.value is None
            node = node.right if none else node.left
        if isinstance(node, ast.Subscript) and (G.expr_dotted(node.value) or [""])[-1] == "Optional":
            node = node.slice
        c = self.classify(node, imps)
        return c[0] if c and c[0] not in (ABSTRACT, EXT, OTHER) else None

    def unit(self, fn, cls, imps):
        """Names the text of the unit binds: local imports, typed names, literals."""
        imps, types, binds, twice = dict(imps), {}, {}, set()
        for n in ast.walk(fn):
            if isinstance(n, ast.Import):
                for a in n.names:
                    root = a.name.split(".")[0]
                    imps[a.asname or root] = (a.name if a.asname else root, None)
            elif isinstance(n, ast.ImportFrom):
                mod = self.m._abs(n.level, n.module)
                for a in n.names:
                    if a.name != "*":
                        imps[a.asname or a.name] = (mod, a.name)

        def note(name, status):
            if status:
                types[name] = status if types.get(name, status) == status else None

        if cls is not None and fn.args.args and fn.args.args[0].arg == "self" \
                and getattr(self.m.classes.get(cls.name), "lineno", 0) == cls.lineno \
                and (self.m.name, cls.name) in self.cat.info:  # a top-level model class
            note("self", self.cat.table(self.m, cls).replace(ABSTRACT, ""))
        for a in fn.args.posonlyargs + fn.args.args + fn.args.kwonlyargs:
            if a.annotation is not None:
                note(a.arg, self.typed(a.annotation, imps))
        for n in ast.walk(fn):
            if isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name):
                note(n.target.id, self.typed(n.annotation, imps))
            elif isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
                name = n.targets[0].id
                if isinstance(n.value, ast.Call):
                    note(name, self.typed(n.value.func, imps))
                if literal_like(n.value):
                    twice.add(name) if name in binds else binds.update({name: n.value})
        for name in twice:
            del binds[name]
        return imps, types, binds

    def props(self, cls, imps):
        out = {}
        for node in cls.body:
            if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                out[node.target.id] = self.typed(node.annotation, imps)
            elif isinstance(node, ast.FunctionDef) and node.name == "__init__":
                for a in node.args.args + node.args.kwonlyargs:
                    if a.annotation is not None:
                        out.setdefault(a.arg, self.typed(a.annotation, imps))
        return {k: v for k, v in out.items() if v}

    def manager_root(self, node, imps):
        """Manager access under a call chain -> (node, status), status a listed
        table, OUT, or None (unresolved)."""
        while True:
            if isinstance(node, ast.Call):
                node = node.func
            elif isinstance(node, ast.Subscript):
                node = node.value
            elif isinstance(node, ast.Attribute):
                c = self.classify(node.value, imps)
                if c and c[1] is not None and c[0] != OTHER:  # a model class of the repository
                    if node.attr in MANAGERS or node.attr in self.cat.managers(c[1], c[2]):
                        return node, None if c[0] == ABSTRACT else c[0]
                    return None
                if node.attr in MANAGERS:
                    if c is None:
                        return node, None
                    return (node, OUT) if c[0] == EXT else None
                node = node.value
            else:
                return None

    def emit(self, what, node, status, kind="orm"):
        """what: 'query' or 'write'. One site per (line, table, kind)."""
        if status is None:
            self.counts[f"unresolved_{what}_all"] += 1
            self.counts[f"unresolved_{what}_named"] += self.module is not None
        elif status == OUT:
            self.counts[f"{what}_table_not_listed"] += 1
        else:
            site = {"file": self.m.path, "line": node.lineno, "module": self.module,
                    "table": status, "kind": kind}
            if what == "write":
                site["hop"] = 0
            self.out[what].append(site)

    def raw(self, call, binds, skip=None):
        text = sql_text(call.args[0], binds) if call.args else None
        if text is None:
            return self.emit("query", call, None, "raw")
        for table, kind in sorted(set(sql_tables(text, self.cat.tables)), key=str):
            if table is None or table != skip:
                self.emit("query" if kind == "q" else "write", call, table, "raw")

    def call(self, c, ctx):
        f = c.func
        if not isinstance(f, ast.Attribute):
            return
        imps, types, binds, props = ctx
        root = self.manager_root(f.value, imps)
        if root:
            node, status = root
            if (id(node), "q") not in self.seen:
                self.seen.add((id(node), "q"))
                self.emit("query", node, status)
            if f.attr in WRITE_MGR and (id(node), "w") not in self.seen:
                self.seen.add((id(node), "w"))
                self.emit("write", node, status)
            if f.attr == "raw":
                self.raw(c, binds, skip=status)
        elif f.attr in EXEC and CURSOR_RE.search(
                getattr(f.value, "attr", None) or getattr(f.value, "id", None)
                or ("cursor" if "cursor" in ast.unparse(f.value) else "")):
            self.raw(c, binds)
        elif f.attr in WRITE_INST:
            r = f.value
            if isinstance(r, ast.Name):
                status = types.get(r.id)
            elif isinstance(r, ast.Attribute) and getattr(r.value, "id", "") == "self":
                status = props.get(r.attr)
            elif isinstance(r, ast.Call) and getattr(r.func, "id", "") == "super":
                status = types.get("self")
            elif isinstance(r, ast.Call):
                status = self.typed(r.func, imps)
            else:
                status = None
            if status or not c.args:
                self.emit("write", c, status or None)

    def walk(self, node, cls, ctx):
        for ch in ast.iter_child_nodes(node):
            if isinstance(ch, (ast.FunctionDef, ast.AsyncFunctionDef)):
                self.walk(ch, cls, (*self.unit(ch, cls, ctx[0]), ctx[3]))
            elif isinstance(ch, ast.ClassDef):
                self.walk(ch, ch, (ctx[0], {}, {}, self.props(ch, ctx[0])))
            else:
                if isinstance(ch, ast.Call):
                    self.call(ch, ctx)
                self.walk(ch, cls, ctx)


def analyze(src, tables, named_module, model_bases, scan=None, extra=()):
    """src: path -> text of the non-test, non-migration Python files, in listed
    order. named_module(path) -> named module or None. `scan` limits the files
    read for sites; `extra` names model classes whose table joins the list (the
    mutation check). Returns (links, query sites, write sites, counts, catalog)."""
    counts = dict.fromkeys((
        "files_scanned", "files_not_parsed", "links_target_unresolved",
        "links_target_table_not_listed", "query_table_not_listed", "write_table_not_listed",
        "unresolved_query_all", "unresolved_query_named", "unresolved_write_all",
        "unresolved_write_named"), 0)
    mods = []
    for path, text in src.items():
        try:
            mods.append(G.Module(path, ast.parse(text)))
        except (SyntaxError, RecursionError):
            counts["files_not_parsed"] += 1
    idx = G.Index(mods, model_bases)
    cat = Catalog(idx, mods, G.app_configs(mods), tables)
    cat.tables |= {t for (_, c), (_, t, _) in cat.info.items() if c in extra and t}
    names = MANAGERS | WRITE_INST | EXEC | {"raw"}
    for m in mods:
        for cls in m.classes.values():
            if (m.name, cls.name) in cat.info:
                names |= cat.own_managers(cls)
    prefilter = re.compile(r"\.(" + "|".join(sorted(map(re.escape, names))) + r")\b")
    out = {"query": [], "write": []}
    for m in mods:
        if scan is not None and m.path not in scan:
            continue
        counts["files_scanned"] += 1
        if not prefilter.search(src[m.path]):
            continue
        s = Scanner(cat, m, named_module(m.path), out, counts)
        try:
            s.walk(ast.parse(src[m.path]), None, ({}, {}, {}, {}))  # parsed again: trees are not kept
        except RecursionError:
            counts["files_not_parsed"] += 1
    key = lambda r: (r["file"], r["line"], r.get("table") or r.get("to_table") or "", r.get("kind", ""))  # noqa: E731
    return (sorted(links(cat, counts), key=lambda r: (r["file"], r["line"], r["from_table"])),
            sorted(out["query"], key=key), sorted(out["write"], key=key), counts, cat)


def load(repo):
    mm = json.load(open(os.path.join("data", "module-maps", repo + ".json")))
    gate = json.load(open(os.path.join("data", "raw", repo, "smells", "gate.json")))
    module_of = frozen_matcher(repo, mm)
    residual = mm.get("residual")

    def named_module(path):
        mod = module_of(path)
        return None if mod == residual else mod

    return mm, gate, named_module


def read_tree(repo, root, files, mm):
    """(src, scan): the gate's file set, and the subset read for sites."""
    cfg = G.ADAPTERS[repo]
    src, scan = {}, set()
    for path in files:
        if not path.endswith(".py") or G.any_glob(path, G.TEST_GLOBS + cfg["extra_test_globs"]) \
                or G.any_glob(path, G.SKIP_GLOBS):
            continue
        try:
            with open(os.path.join(root, path), encoding="utf-8", errors="replace") as f:
                src[path] = f.read()
        except OSError:  # a tracked link that points nowhere
            continue
        if not G.any_glob(path, mm.get("exclude", [])):
            scan.add(path)
    return src, scan


def tracked(repo, repo_dir):
    """Tracked files at the pinned SHA; the clone must sit on it, unmodified."""
    sha = next(r for r in csv.DictReader(open("data/repos.csv"))
               if r["name"] == json.load(open(f"data/module-maps/{repo}.json"))["repo"])["sha"]
    assert G.git(repo_dir, "rev-parse", "HEAD").strip() == sha, "clone is not at the pinned SHA"
    assert not G.git(repo_dir, "status", "--porcelain", "--untracked-files=no").strip()
    return sha, G.git(repo_dir, "ls-tree", "-r", "--name-only", sha).splitlines()


def extract(repo, root, files, extra=()):
    mm, gate, named_module = load(repo)
    cfg = G.ADAPTERS[repo]
    tables = [t["table"] for t in gate["table_ownership"]["tables"]]
    src, scan = read_tree(repo, root, files, mm)
    lk, q, w, counts, cat = analyze(src, tables, named_module,
                                    G.EXTERNAL_MODEL_BASES | cfg["extra_model_bases"], scan, extra)
    # the catalog must name the model tables exactly as the gate did
    mine = {t: m.path for t, (m, _) in cat.by_table.items()}
    for t in gate["table_ownership"]["tables"]:
        assert not t["model_file"] or mine.get(t["table"]) == t["model_file"], t
    counts.update({
        "links_fk": sum(r["level"] == "fk" and not r["polymorphic"] for r in lk),
        "links_association_only": sum(r["level"] != "fk" and not r["polymorphic"] for r in lk),
        "links_polymorphic": sum(r["polymorphic"] for r in lk),
        "query_sites": len(q), "query_sites_raw": sum(r["kind"] == "raw" for r in q),
        "query_sites_named": sum(r["module"] is not None for r in q),
        "write_sites": len(w), "write_sites_raw": sum(r["kind"] == "raw" for r in w),
        "write_sites_named": sum(r["module"] is not None for r in w)})
    return {"repo": gate["repo"], "sha": gate["sha"], "data_layer": "Django ORM",
            "residual": mm.get("residual"), "links": lk, "query_sites": q,
            "unresolved_query_sites": counts["unresolved_query_named"], "write_sites": w,
            "unresolved_write_sites": counts["unresolved_write_named"],
            "counts": dict(sorted(counts.items())), "script": SCRIPT, "caveats": CAVEATS}


def run(repo):
    repo_dir = os.path.join("workdir", repo)
    sha, files = tracked(repo, repo_dir)
    data = extract(repo, repo_dir, files)
    assert data["sha"] == sha
    out = os.path.join("data", "raw", repo, "smells", "data.json")
    with open(out, "w") as f:
        json.dump(data, f, indent=1)
        f.write("\n")
    c = data["counts"]
    for what in ("query", "write"):
        n = c[f"{what}_sites_named"]
        c[f"{what}_share"] = round(n / (n + c[f"unresolved_{what}_named"]), 4) \
            if n + c[f"unresolved_{what}_named"] else None
    print(f"{repo}: files={c['files_scanned']} not_parsed={c['files_not_parsed']} "
          f"links fk={c['links_fk']} association-only={c['links_association_only']} "
          f"polymorphic={c['links_polymorphic']} target_unresolved={c['links_target_unresolved']} "
          f"target_not_listed={c['links_target_table_not_listed']} | "
          f"query={c['query_sites']} (raw {c['query_sites_raw']}, named {c['query_sites_named']}) "
          f"unresolved={c['unresolved_query_named']} resolved_share={c['query_share']} "
          f"not_listed={c['query_table_not_listed']} | "
          f"write={c['write_sites']} (raw {c['write_sites_raw']}, named {c['write_sites_named']}) "
          f"unresolved={c['unresolved_write_named']} resolved_share={c['write_share']} "
          f"not_listed={c['write_table_not_listed']}")


def mutate(src_dir, dst_dir):
    repo = os.path.basename(os.path.normpath(src_dir))
    assert "workdir" not in os.path.abspath(dst_dir).split(os.sep), "destination inside workdir/"
    _, files = tracked(repo, src_dir)
    for path in files:
        os.makedirs(os.path.dirname(os.path.join(dst_dir, path)) or dst_dir, exist_ok=True)
        if os.path.lexists(os.path.join(src_dir, path)):
            shutil.copy2(os.path.join(src_dir, path), os.path.join(dst_dir, path),
                         follow_symlinks=False)
    before = extract(repo, src_dir, files)
    _, gate, named_module = load(repo)
    rows = sorted((t for t in gate["table_ownership"]["tables"]
                   if t.get("owner_basis") == "entity-class"), key=lambda t: t["table"])
    target = rows[0]                                             # table of the other owner
    host = next(t for t in rows if t["module"] != target["module"])  # module that receives the file
    new = os.path.join(os.path.dirname(host["model_file"]), MUTATION_FILE)
    assert new not in files and named_module(new) == host["module"], new
    cls = next(c for c in ast.parse(open(os.path.join(src_dir, target["model_file"])).read()).body
               if isinstance(c, ast.ClassDef) and
               f"_{c.name.lower()}" == target["table"][target["table"].index("_"):])
    lines = [
        "from django.db import connection, models",
        f"from {G.dotted(target['model_file'])} import {cls.name}",
        "",
        "",
        "class SmellsMutationLink(models.Model):",
        f"    target = models.ForeignKey({cls.name}, on_delete=models.CASCADE, db_constraint=False)",
        "",
        "",
        "def smells_mutation_orm_query():",
        f"    return {cls.name}.objects.filter(pk=1).count()",
        "",
        "",
        "def smells_mutation_raw_query():",
        "    with connection.cursor() as cursor:",
        f"        cursor.execute(\"SELECT id FROM {target['table']} WHERE id = %s\", [1])",
        "",
        "",
        f"def smells_mutation_write(row: {cls.name}):",
        "    row.save()",
        f"    {cls.name}.objects.filter(pk=1).update(pk=1)",
    ]
    with open(os.path.join(dst_dir, new), "w") as f:
        f.write("\n".join(lines) + "\n")
    after = extract(repo, dst_dir, files + [new], extra={"SmellsMutationLink"})
    line = lambda text: next(i for i, s in enumerate(lines, 1) if text in s)  # noqa: E731
    t, mod = target["table"], host["module"]
    expected = [
        ("DC4 cross-owner association (association-only)", "links",
         {"to_table": t, "level": "association-only", "polymorphic": False, "line": line("ForeignKey")}),
        ("DC1 cross-owner ORM query", "query_sites",
         {"table": t, "module": mod, "kind": "orm", "line": line(".count()")}),
        ("DC1 cross-owner raw SQL query", "query_sites",
         {"table": t, "module": mod, "kind": "raw", "line": line("cursor.execute")}),
        ("DC5 write, typed instance save", "write_sites",
         {"table": t, "module": mod, "kind": "orm", "hop": 0, "line": line("row.save()")}),
        ("DC5 write, manager update", "write_sites",
         {"table": t, "module": mod, "kind": "orm", "hop": 0, "line": line(".update(")}),
    ]
    print(f"{repo}: injected {new} into module {mod}; target table {t} is owned by "
          f"{target['module']}")
    ok = mod != target["module"]
    for label, key, want in expected:
        hit = lambda d: any(r["file"] == new and all(r[k] == v for k, v in want.items())  # noqa: E731
                            for r in d[key])
        print(f"  {label}: unmutated={hit(before)} mutated={hit(after)}")
        ok = ok and hit(after) and not hit(before)
    rest = all([r for r in after[k] if r["file"] != new] == before[k]
               for k in ("links", "query_sites", "write_sites"))
    print(f"  sites outside the injected file identical in both runs: {rest}")
    sys.exit(0 if ok and rest else 1)


def selftest():
    src = {
        "shop/models.py": (
            "from django.db import models\n"
            "from crm.models import Customer\n"
            "class Base(models.Model):\n"
            "    owner = models.ForeignKey('crm.Customer', on_delete=models.CASCADE)\n"
            "    class Meta:\n"
            "        abstract = True\n"
            "class Order(Base):\n"
            "    buyer = models.ForeignKey(Customer, on_delete=models.CASCADE, db_constraint=False)\n"
            "    parent = models.ForeignKey('self', null=True, on_delete=models.CASCADE)\n"
            "    tags = models.ManyToManyField('Tag')\n"
            "    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)\n"
            "    thing = GenericForeignKey('ct', 'oid')\n"
            "    live = LiveManager()\n"
            "    def save(self, *a, **k):\n"
            "        super().save(*a, **k)\n"
            "class Tag(models.Model):\n"
            "    pass\n"
            "class OrderProxy(Order):\n"
            "    class Meta:\n"
            "        proxy = True\n"),
        "crm/models.py": (
            "from django.db import models\n"
            "class Customer(models.Model):\n"
            "    pass\n"),
        "crm/views.py": (
            "from django.contrib.auth.models import User\n"
            "from shop.models import Order, OrderProxy, Base\n"
            "def read(request):\n"
            "    from shop.models import Tag\n"
            "    Order.objects.filter(pk=1).exclude(pk=2).count()\n"
            "    Order.live.all()\n"
            "    OrderProxy.objects.get(pk=1)\n"
            "    Tag._default_manager.first()\n"
            "    User.objects.all()\n"
            "    request.model.objects.all()\n"
            "    Base.objects.all()\n"
            "def raw(cursor, name):\n"
            "    sql = 'SELECT 1 FROM shop_order o JOIN \"crm_customer\" c ON 1=1 JOIN other x'\n"
            "    cursor.execute(sql)\n"
            "    cursor.execute('DELETE FROM shop_tag WHERE id = %s', [1])\n"
            "    cursor.execute(f'SELECT 1 FROM {name}')\n"
            "    cursor.execute(name)\n"
            "    client.execute('SELECT 1 FROM shop_order')\n"
            "def write(order: Order, other: 'Order | None', form):\n"
            "    order.save()\n"
            "    other.delete()\n"
            "    t = OrderProxy()\n"
            "    t.save()\n"
            "    form.save()\n"
            "    cache.delete('key')\n"
            "    Order.objects.filter(pk=1).update(x=1)\n"
            "    Order.objects.create()\n"),
    }
    tables = {"shop_order", "shop_tag", "crm_customer", "shop_order_tags"}
    lk, q, w, counts, _ = analyze(src, tables, lambda p: p.split("/")[0], G.EXTERNAL_MODEL_BASES)
    got = {(r["from_table"], r["to_table"], r["level"], r["polymorphic"], r["line"]) for r in lk}
    assert got == {
        ("shop_order", "crm_customer", "fk", False, 4),                 # inherited, string target
        ("shop_order", "crm_customer", "association-only", False, 8),   # db_constraint=False
        ("shop_order", "shop_order", "fk", False, 9),
        ("shop_order", "shop_tag", "fk", False, 10),                    # many-to-many, entity tables
        ("shop_order", None, "association-only", True, 12)}, got
    assert counts["links_target_unresolved"] == 1                      # settings.AUTH_USER_MODEL
    site = lambda rows: [(r["line"], r["table"], r["kind"]) for r in rows if r["file"] == "crm/views.py"]  # noqa: E731
    assert site(q) == [
        (5, "shop_order", "orm"), (6, "shop_order", "orm"), (7, "shop_order", "orm"),
        (8, "shop_tag", "orm"),
        (14, "crm_customer", "raw"), (14, "shop_order", "raw"),
        (26, "shop_order", "orm"), (27, "shop_order", "orm")], site(q)
    assert site(w) == [
        (15, "shop_tag", "raw"), (20, "shop_order", "orm"), (21, "shop_order", "orm"),
        (23, "shop_order", "orm"), (26, "shop_order", "orm"), (27, "shop_order", "orm")], site(w)
    assert [(r["line"], r["table"]) for r in w if r["file"] == "shop/models.py"] == [(15, "shop_order")]
    assert all(r["module"] == "crm" and r["hop"] == 0 for r in w if r["file"] == "crm/views.py")
    assert counts["query_table_not_listed"] == 1                       # User.objects
    assert counts["unresolved_query_named"] == 4   # request.model, abstract Base, f-string, non-literal
    assert counts["unresolved_write_named"] == 1                       # form.save()
    assert sql_tables("INSERT INTO a SELECT x FROM public.b, UPDATE \0 SET", {"a", "b"}) == \
        [("a", "w"), ("b", "q"), (None, "w")]
    print("selftest ok")


if __name__ == "__main__":
    sys.setrecursionlimit(20000)
    if sys.argv[1:] == ["--selftest"]:
        selftest()
    elif len(sys.argv) == 4 and sys.argv[1] == "--mutate":
        mutate(sys.argv[2], sys.argv[3])
    elif len(sys.argv) == 2 and sys.argv[1] in G.ADAPTERS:
        run(sys.argv[1])
    else:
        sys.exit(__doc__)
