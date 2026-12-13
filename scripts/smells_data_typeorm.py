#!/usr/bin/env python3
"""Data-family extractor (instrument I5) for the TypeORM and MikroORM row of
analysis/SMELL-RULEBOOKS.md, Part 3: association and foreign-key links (DC4),
query sites (DC1) and write sites (DC5). It writes the data.json contract of
scripts/smells_data.py and computes no rate.

  python3.13 scripts/smells_data_typeorm.py <repo> [--root <dir> --out <dir>]
  python3.13 scripts/smells_data_typeorm.py --mutate <src-dir> <dst-dir>
  python3.13 scripts/smells_data_typeorm.py --selftest

<repo> is n8n (TypeORM) or modular-monolith-nodejs (MikroORM, calibration
reference). Neither has stages. The adapter, the frozen matcher, the table
list and the entity-to-table rules come from scripts/smells_gate_tsjs_b.py and
data/raw/<repo>/smells/gate.json. Files are read from the pinned tree (git
cat-file), or from --root for a mutated copy, whose result goes to --out.

--mutate copies the pinned tree of <src-dir> (workdir/<repo>) to <dst-dir> and
adds one file with one known violation per detector; a run with --root on that
copy reports whether each injected item was read.
"""
import fnmatch
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smells_gate_tsjs_b as gate  # noqa: E402
from git_cci import match_module  # noqa: E402
from smells_gate_tsjs_a import git, is_excluded, strip_comments  # noqa: E402

SCRIPT = "scripts/smells_data_typeorm.py"
MUTANT = "smells_mutant_data.ts"
EXPECTED = ".smells_mutation.json"

WRITES = {"save", "insert", "update", "upsert", "delete", "remove", "softDelete", "persist",
          "persistAndFlush", "removeAndFlush", "nativeInsert", "nativeUpdate", "nativeDelete"}
RAW = {"query", "execute"}
CALL_RE = re.compile(
    rb"\.\s*(find\w*|count|createQueryBuilder|query|execute|" + "|".join(sorted(WRITES)).encode()
    + rb")\s*(?:<[^()]*>)?\s*\(")
RELATION_RE = re.compile(rb"@(ManyToOne|OneToMany|OneToOne|ManyToMany)\s*\(")
SCHEMA_RE = re.compile(rb"new\s+EntitySchema\b")
NO_FK_RE = re.compile(r"createForeignKeyConstraints?\s*:\s*false")
MANAGERS = {"EntityManager", "DataSource", "Connection", "QueryRunner", "MikroORM"}
FUNCS = ("method_definition", "function_declaration", "arrow_function", "function_expression",
         "generator_function_declaration")
CLASSES = ("class_declaration", "abstract_class_declaration")
PREFIX_RE = re.compile(r"\$\{[\w.]*[pP]refix\}")
SQL_RE = re.compile(
    r"\b(delete\s+from|insert\s+into|into|update|from|join)\s+(?:only\s+)?[\"'`\[]?"
    r"(\$\{[^}]*\})?(?:\w+[\"`\]]?\.[\"`\[]?)?(\w*)", re.I)
FK_RE = re.compile(
    r"\bcreateTable\(\s*([^,)\s]+)|\.withForeignKey\(\s*[^,]+,\s*\{\s*tableName:\s*([^,}\s]+)"
    r"|\baddForeignKey\(\s*([^,\s]+)\s*,\s*[^,]+,\s*\[\s*([^,\]\s]+)"
    r"|\b(?:create|alter)\s+table\s+(?:if\s+(?:not\s+)?exists\s+)?(?:only\s+)?" + gate.NAME_EXPR
    + r"|\breferences\s+" + gate.NAME_EXPR, re.I)

CAVEATS = [
    "Unit: the text searched for a declaration is the function that holds the site plus the "
    "functions that enclose it, up to the method or top-level function, and the top-level "
    "block of the file. A callback is read as part of the unit that contains it.",
    "Candidate site: a call of a listed method counts as a site only when its receiver is a "
    "repository or a manager by the resolution rules (a declared type, getRepository, a "
    "class extending a repository, a property named manager or em, the parameter of a "
    "transaction callback), or when its first argument is an entity class or entity name. "
    "A call of find, delete, update and the like on any other receiver (arrays, maps, "
    "services) is not a site and is not counted as unresolved.",
    "Unresolved site: the receiver is a repository or a manager but no table can be named "
    "from the unit (a repository typed with a type parameter, a manager call without an "
    "entity argument or with an argument of undeclared type, a raw SQL argument that is not "
    "a literal, an interpolated table name). Counted only in named modules.",
    "Entity names resolve by class name across the repository; imports are not followed. A "
    "class name declared for two different tables resolves to no table.",
    "Query methods: names that start with find, plus count and createQueryBuilder, as the "
    "row is written. countBy, exists, existsBy, sum, increment and other names are not read. "
    "A method of a custom repository whose name starts with find is a query site of the "
    "bound entity at the caller.",
    "Write methods: the listed names, plus persistAndFlush and removeAndFlush, read as "
    "persist and remove (the same MikroORM call followed by a flush). softRemove, restore, "
    "increment, decrement and clear are not read.",
    "Query builder: createQueryBuilder is one query site of the bound entity or of the entity "
    "passed to it; the chained from, join, into, update(Entity) without an entity argument, "
    "delete().from() and execute calls are not read, so a builder used to write is recorded "
    "as a query site and joined tables are not recorded. update, insert or delete with an "
    "entity class as first argument is a write site on any receiver, the builder included.",
    "Association target: the arrow function or the string, as the row is written; a "
    "decorator that names no target (MikroORM infers it) takes the first entity name in the "
    "declared type of the property. EntitySchema properties with reference 1:1, 1:m, m:1 or "
    "m:n are read as the same associations. Every association is level fk unless the "
    "decorator sets createForeignKeyConstraints (or createForeignKeyConstraint) to false, as "
    "the row is written; whether a migration creates the constraint is not checked for an "
    "association.",
    "An association declared in a class without a table of its own (an abstract base or a "
    "mixin) or whose target has no listed table is counted in "
    "counts.link_declarations_unresolved and emitted nowhere.",
    "Foreign keys in migrations: REFERENCES clauses of SQL text (source table from the "
    "nearest preceding CREATE TABLE or ALTER TABLE), withForeignKey after createTable, and "
    "addForeignKey, in the migration files of the gate adapter, without the body of the "
    "down method. A constraint dropped by a later migration is still emitted (no replay).",
    "Raw SQL: query and execute calls on a repository, a manager, or getConnection() of a "
    "manager, with a string literal, a template literal, a concatenation of them, or an "
    "identifier assigned one in the same unit. An interpolation that names a table prefix is "
    "removed; any other interpolation at a table position is unresolved. One site per table "
    "and role per literal. Tagged templates and query-builder raw fragments are not read.",
    "Hop 1 (write sites only): a call whose receiver resolves by the same rules to a class "
    "of the repository, where the called method (own or inherited) holds hop-0 write sites, "
    "is emitted at the caller with hop 1 for each table of those sites. Calls to plain "
    "functions and to methods of untyped receivers are not followed.",
    "Excluded: files the frozen map excludes (tests, fixtures, vendored and development "
    "trees), the ignore globs of the gate adapter, declaration files, and every file under a "
    "directory named migrations. No generated-code marker was searched beyond the map.",
    "Reading a table through an association traversal or a relations or populate option is "
    "not a site (stated under-approximation of DC1).",
]


def txt(n):
    return n.text.decode(errors="replace")


def named(n, field):
    return n.child_by_field_name(field)


def type_text(n):
    """Type of a field, parameter or declarator, without the colon; None when absent."""
    t = named(n, "type")
    return txt(t).lstrip(":").strip() if t is not None else None


def pairs(obj):
    return {txt(named(p, "key")).strip("'\""): named(p, "value")
            for p in obj.named_children if p.type == "pair"}


def unwrap(n):
    while n is not None and n.type in ("parenthesized_expression", "as_expression", "await_expression",
                                       "non_null_expression", "satisfies_expression"):
        n = n.named_children[0]
    return n


def target_name(n):
    """Entity named by a decorator argument or schema value: a string or an arrow function."""
    n = unwrap(n)
    if n is None:
        return None
    if n.type == "string":
        return txt(n)[1:-1]
    if n.type == "arrow_function":
        return txt(unwrap(named(n, "body"))).split(".")[-1]
    return None


def sql_tables(sql):
    """[(role, name or None)] of the table positions of an SQL text; None is an
    interpolated table name."""
    out = []
    for m in SQL_RE.finditer(sql):
        role = "query" if m.group(1).lower() in ("from", "join") else "write"
        interp, name = m.group(2), m.group(3)
        if interp and not PREFIX_RE.fullmatch(interp):
            out.append((role, None))
        elif name:
            out.append((role, name))
    return out


class Reader:
    def __init__(self, sources, kind, modules, excludes, residual, tables, migrations=(), ignore=()):
        """sources: {path: bytes} of the tree; tables: the gate table list."""
        from tree_sitter_language_pack import get_parser
        self.parser = get_parser("typescript")
        self.kind, self.modules, self.excludes, self.residual = kind, modules, tuple(excludes), residual
        self.tables = {t: t for t in tables}
        self.lower = {t.lower(): t for t in tables}
        self.migrations = {p: s for p, s in sources.items()
                           if any(fnmatch.fnmatch(p, g) for g in migrations)
                           and not is_excluded(p, self.excludes)}
        self.src = {p: s for p, s in sources.items()
                    if p.endswith((".ts", ".js")) and not p.endswith(".d.ts")
                    and not is_excluded(p, self.excludes) and not is_excluded(p, ignore)
                    and "/migrations/" not in "/" + p}
        self.idx, self.by_file = {}, {}
        self.ent, self.schema_vars = {}, {}
        self.links, self.query, self.write = [], [], []
        self.unres = {"query": 0, "write": 0}
        self.counts = {"files_scanned": len(self.src), "files_with_candidate_calls": 0,
                       "link_declarations_unresolved": 0, "sites_entity_without_listed_table": 0,
                       "migration_files_read": len(self.migrations)}
        self.caveats = list(CAVEATS)
        self.hop0 = {}  # (file, class, method) -> {(table, kind)}

    # ---- helpers -------------------------------------------------------
    def module_of(self, path):
        m = match_module(path, self.modules, self.excludes)
        return None if m == self.residual else m

    def parse(self, path):
        self.path, self.root, self._decls = path, self.parser.parse(self.src[path]).root_node, {}

    def line(self, n):
        return n.start_point[0] + 1

    def table(self, name):
        return self.tables.get(name) or self.lower.get(name.lower())

    # ---- class and interface index ---------------------------------------
    def index(self):
        for path in sorted(self.src):
            if not re.search(rb"\b(class|interface|type)\s", self.src[path]):
                continue
            self.parse(path)
            for n in self.root.named_children:
                if n.type == "export_statement":
                    n = named(n, "declaration") or n
                d = {"file": path, "ext": None, "args": [], "props": {}, "methods": {}}
                if n.type in CLASSES:
                    for h in n.children:
                        for e in h.children if h.type == "class_heritage" else ():
                            if e.type == "extends_clause":
                                d["ext"] = txt(named(e, "value")).split(".")[-1]
                                ta = named(e, "type_arguments")
                                d["args"] = [txt(a) for a in ta.named_children] if ta is not None else []
                    for m in named(n, "body").named_children:
                        if m.type == "public_field_definition":
                            d["props"][txt(named(m, "name"))] = type_text(m)
                        elif m.type == "method_definition":
                            d["methods"][txt(named(m, "name"))] = (m.start_byte, m.end_byte)
                            if txt(named(m, "name")) == "constructor":
                                for p in named(m, "parameters").named_children:
                                    if any(c.type in ("accessibility_modifier", "readonly")
                                           for c in p.children) and named(p, "pattern") is not None:
                                        d["props"][txt(named(p, "pattern"))] = type_text(p)
                elif n.type == "interface_declaration" or (
                        n.type == "type_alias_declaration" and named(n, "value") is not None
                        and named(n, "value").type == "object_type"):
                    body = named(n, "body") if n.type == "interface_declaration" else named(n, "value")
                    for m in body.named_children:
                        if m.type == "property_signature":
                            d["props"][txt(named(m, "name"))] = type_text(m)
                else:
                    continue
                d["name"] = txt(named(n, "name"))
                self.idx.setdefault(d["name"], []).append(d)
                self.by_file.setdefault(path, []).append(d)

    def lookup(self, name, path):
        defs = self.idx.get(name, [])
        same = [d for d in defs if d["file"] == path]
        return same[0] if same else defs[0] if len(defs) == 1 else None

    def parent(self, d):
        return self.lookup(d["ext"], d["file"]) if d.get("ext") else None

    def is_repo(self, d, depth=0):
        if not d or not d.get("ext") or depth > 6:
            return False
        return d["ext"].endswith("Repository") or self.is_repo(self.parent(d), depth + 1)

    def bound(self, d, depth=0):
        """Entity of a class that extends the repository of an entity, or None."""
        if not self.is_repo(d) or depth > 6:
            return None
        own = [e for e in map(self.entity_in, d["args"]) if e]
        return own[0] if own else self.bound(self.parent(d), depth + 1)

    def entity_in(self, type_str):
        """Entity named by a type: X, X[], Array<X>, X | null."""
        m = re.fullmatch(r"(?:Array<)?\s*([\w.]+)\s*>?(?:\[\])?", (type_str or "").split("|")[0].strip())
        name = m.group(1).split(".")[-1] if m else None
        return name if name in self.ent else None

    # ---- entities (gate rules) --------------------------------------------
    def entities(self):
        marker = re.compile(gate.MARKERS[self.kind][0].replace("[[:space:]]", r"\s"))
        files = {p: s.decode(errors="replace") for p, s in self.src.items() if p.endswith(".ts")}
        files = {p: s for p, s in files.items() if marker.search(s)}
        found, children = {}, []  # class or entity name -> {tables}

        def add(name, table):
            found.setdefault(name, set()).add(table)

        scan = gate.typeorm_scan(files)[0] if self.kind == "typeorm" else gate.mikroorm_scan(files)[0]
        for path in sorted(files):
            src = strip_comments(files[path])
            for m in gate.ENTITY_RE.finditer(src):
                end = gate.balanced(src, m.end() - 1)
                args = src[m.end():end - 1].strip()
                cm = gate.CLASS_AFTER_RE.match(src, end)
                if not cm:
                    continue
                if self.kind == "typeorm":
                    nm = re.match(r"['\"]([\w.]+)['\"]", args) or \
                        re.match(r"\{\s*name:\s*['\"]([\w.]+)['\"]", args)
                    table = None if m.group(1) == "ChildEntity" else \
                        nm.group(1) if nm else gate.typeorm_snake(cm.group(1))
                else:
                    nm = gate.MIKRO_TABLE_RE.search(args)
                    table = None if re.search(r"\babstract:\s*true|\bdiscriminatorValue:", args) \
                        else nm.group(1) if nm else cm.group(1)
                if table is None:
                    children.append((cm.group(1), None, path))
                else:
                    assert table in scan, (path, table)  # same reading as the gate
                    add(cm.group(1), table)
            if self.kind == "mikroorm" and "EntitySchema" in src:
                self.parse(path)
                for m in SCHEMA_RE.finditer(self.src[path]):
                    new = self.root.descendant_for_byte_range(m.start(), m.start())
                    while new is not None and new.type != "new_expression":
                        new = new.parent
                    args = named(new, "arguments").named_children if new is not None else []
                    if not args or args[0].type != "object":
                        continue
                    obj = pairs(args[0])
                    name = target_name(obj.get("name"))
                    if not name:
                        continue
                    cls = txt(unwrap(obj["class"])) if "class" in obj else None
                    if new.parent.type == "variable_declarator":
                        self.schema_vars[txt(named(new.parent, "name"))] = name
                    self.schemas.append((path, name, obj))
                    ext = target_name(obj.get("extends"))
                    table = target_name(obj.get("tableName")) or target_name(obj.get("collection")) or name
                    if table in scan and not ext or table in scan and path in scan[table]:
                        add(name, table)
                        if cls:
                            add(cls, table)
                    else:  # abstract, or a single-table-inheritance child: the parent's table
                        children.append((name, ext, path))
                        if cls:
                            children.append((cls, ext, path))
        self.ent = {n: (next(iter(t)) if len(t) == 1 else None) for n, t in found.items()}
        for name, ext, path in children:  # a child entity shares the table of its parent
            d = self.lookup(name, path)
            ext = ext or (d and d.get("ext"))
            if name not in self.ent and ext in self.ent:
                self.ent[name] = self.ent[ext]
        ambiguous = sorted(n for n, t in found.items() if len(t) > 1)
        if ambiguous:
            self.caveats.append("Entity names declared for two tables, resolved to no table: "
                                + ", ".join(ambiguous) + ".")
        off = sorted(n for n, t in self.ent.items() if t and not self.table(t))
        if off:
            self.caveats.append("Entities whose table is not in the gate table list (their sites and "
                                "links are not emitted): " + ", ".join(off) + ".")

    def ent_table(self, name):
        t = self.ent.get(name)
        return self.table(t) if t else None

    # ---- links ---------------------------------------------------------------
    def link(self, frm, to, level, node_or_line, path=None):
        a, b = self.ent_table(frm) if path is None else frm, self.ent_table(to) if path is None else to
        if not a or not b:
            self.counts["link_declarations_unresolved"] += 1
            return
        line = node_or_line if isinstance(node_or_line, int) else self.line(node_or_line)
        self.links.append({"from_table": a, "to_table": b, "level": level, "polymorphic": False,
                           "file": path or self.path, "line": line})

    def decorator_links(self):
        for m in RELATION_RE.finditer(self.src[self.path]):
            dec = self.root.descendant_for_byte_range(m.start(1), m.start(1))
            while dec is not None and dec.type != "decorator":
                dec = dec.parent
            if dec is None or dec.parent.type != "public_field_definition":
                continue
            cls = dec.parent
            while cls is not None and cls.type not in CLASSES:
                cls = cls.parent
            args = named(dec.named_children[0], "arguments").named_children
            target = target_name(args[0]) if args else None
            if not target and args and args[0].type == "object":
                target = target_name(pairs(args[0]).get("entity"))
            if not target:  # no target written: the declared type of the property
                target = next((w for w in re.findall(r"\w+", type_text(dec.parent) or "")
                               if w in self.ent), None)
            level = "association-only" if NO_FK_RE.search(txt(dec)) else "fk"
            self.link(txt(named(cls, "name")) if cls is not None else "", target or "", level, dec)

    def schema_links(self):
        for path, name, obj in self.schemas:
            self.path = path
            props = obj.get("properties")
            for value in pairs(props).values() if props is not None and props.type == "object" else ():
                if value.type != "object":
                    continue
                p = pairs(value)
                ref = target_name(p.get("reference")) or target_name(p.get("kind"))
                if ref in ("1:1", "1:m", "m:1", "m:n"):
                    level = "association-only" if NO_FK_RE.search(txt(value)) else "fk"
                    self.link(name, target_name(p.get("entity")) or "", level, value)

    def migration_links(self):
        for path in sorted(self.migrations):
            src = strip_comments(self.migrations[path].decode(errors="replace"))
            up, current = gate.without_down(src), None
            for m in FK_RE.finditer(up):
                g = m.groups()
                name = lambda i: gate.table_name(g[i], src, i < 4) if g[i] else None  # noqa: E731
                line = up.count("\n", 0, m.start()) + 1
                if g[0] or g[4]:
                    current = name(0) or name(4)
                    continue
                frm, to = (name(2), name(3)) if g[2] else (current, name(1) or name(5))
                self.link(self.table(frm or "") or "", self.table(to or "") or "", "fk", line, path)

    # ---- types of expressions -------------------------------------------------
    def decls(self, fn):
        """{name: ('type', text) | ('value', node) | ('manager',)} declared by one function
        (parameters, and declarators outside nested functions) or by the top-level block."""
        d = self._decls.get(fn.id)
        if d is not None:
            return d
        d = self._decls[fn.id] = {}
        trx = False
        if fn.parent is not None and fn.parent.type == "arguments":
            callee = named(fn.parent.parent, "function")
            trx = callee is not None and callee.type == "member_expression" and \
                txt(named(callee, "property")) in ("transaction", "transactional")
        params = named(fn, "parameters")
        plist = list(params.named_children) if params is not None else []
        for p in plist:
            pat = named(p, "pattern")
            if pat is not None and pat.type == "rest_pattern":
                pat = pat.named_children[0]
            if pat is not None and pat.type == "identifier":
                t = type_text(p)
                d[txt(pat)] = ("type", t) if t else ("manager",) if trx else None
        if named(fn, "parameter") is not None:
            d[txt(named(fn, "parameter"))] = ("manager",) if trx else None
        stack = [named(fn, "body")] if fn.type in FUNCS else list(fn.children)
        while stack:
            n = stack.pop()
            if n is None or n.type in FUNCS or n.type in CLASSES:
                continue
            if n.type == "variable_declarator" and named(n, "name").type == "identifier":
                t = type_text(n)
                d[txt(named(n, "name"))] = ("type", t) if t else ("value", named(n, "value"))
            stack.extend(n.children)
        return d

    def declared(self, node, name):
        n = node.parent
        while n is not None:
            if n.type in FUNCS or n.type == "program":
                d = self.decls(n)
                if name in d:
                    return d[name]
            n = n.parent
        return None

    def classify(self, text, path, binding=None):
        """('manager',) | ('repo', entity or None) | ('cls', definition) | None for a type."""
        text = next((p.strip() for p in (text or "").replace("readonly ", "").split("|")
                     if p.strip() not in ("null", "undefined", "")), "")
        m = re.fullmatch(r"([\w.]+)\s*(?:<(.*)>)?", text, re.S)
        if not m:
            return None
        name = m.group(1).split(".")[-1]
        if name in MANAGERS or name.endswith("EntityManager"):
            return ("manager",)
        d = self.lookup(name, path)
        if d:
            return ("cls", d)
        if name.endswith("Repository"):
            ents = [e for e in map(self.entity_in, re.split(r",", m.group(2) or "")) if e]
            return ("repo", ents[0] if ents else binding)
        return None

    def type_of(self, n):
        n0 = n
        if n is not None and n.type in ("as_expression", "satisfies_expression") \
                and len(n.named_children) > 1:
            r = self.classify(txt(n.named_children[1]), self.path)
            if r:
                return r
        n = unwrap(n)
        if n is None:
            return None
        if n.type == "this":
            cls = n0
            while cls is not None and cls.type not in CLASSES:
                cls = cls.parent
            d = self.lookup(txt(named(cls, "name")), self.path) if cls is not None else None
            return ("cls", d) if d else None
        if n.type == "identifier":
            d = self.declared(n, txt(n))
            if not d:
                return None
            if d[0] == "type":
                return self.classify(d[1], self.path)
            if d[0] == "value":  # only a class or entity written in the initializer
                v = unwrap(d[1])
                return self.type_of(d[1]) if v is not None and v.type in (
                    "new_expression", "call_expression") else None
            return d
        if n.type == "new_expression":
            return self.classify(txt(named(n, "constructor")), self.path)
        if n.type == "member_expression":
            prop, obj = txt(named(n, "property")), self.type_of(named(n, "object"))
            if obj and obj[0] == "cls":
                d = obj[1]
                for _ in range(6):
                    if d is None or prop in d["props"]:
                        break
                    d = self.parent(d)
                if d is not None and prop in d["props"]:
                    r = self.classify(d["props"][prop], d["file"], self.bound(obj[1]))
                    if r:
                        return r
            return ("manager",) if prop in ("manager", "em") else None
        if n.type == "call_expression":
            fn, args = named(n, "function"), named(n, "arguments").named_children
            prop = txt(named(fn, "property")) if fn.type == "member_expression" else txt(fn)
            a0 = txt(args[0]) if args and args[0].type == "identifier" else None
            if prop == "getRepository":
                e = a0 if a0 in self.ent else self.schema_vars.get(a0)
                return ("repo", e)
            if prop == "get" and a0 and self.lookup(a0, self.path):
                return ("cls", self.lookup(a0, self.path))
            if prop == "getConnection" and fn.type == "member_expression" \
                    and self.type_of(named(fn, "object")) == ("manager",):
                return ("manager",)
        return None

    def data_layer(self, t):
        return bool(t) and (t[0] in ("manager", "repo") or self.is_repo(t[1]))

    def entity_of(self, t):
        if not t or t[0] == "manager":
            return None
        return t[1] if t[0] == "repo" else self.bound(t[1])

    def arg_entity(self, a):
        """Entity of a write argument: a class or entity name, new X(), or an identifier
        whose type is declared in the unit; the first element of an array literal."""
        a = unwrap(a)
        if a is None:
            return None
        if a.type == "array" and a.named_children:
            a = unwrap(a.named_children[0])
        if a.type == "string":
            return txt(a)[1:-1] if txt(a)[1:-1] in self.ent else None
        if a.type == "new_expression":
            return self.entity_in(txt(named(a, "constructor")))
        if a.type == "identifier":
            if txt(a) in self.ent:
                return txt(a)
            d = self.declared(a, txt(a))
            if d and d[0] == "type":
                return self.entity_in(d[1])
            if d and d[0] == "value" and unwrap(d[1]) is not None \
                    and unwrap(d[1]).type == "new_expression":
                return self.entity_in(txt(named(unwrap(d[1]), "constructor")))
        return None

    def literal(self, n):
        """SQL text of a literal argument, a non-literal piece written as ${?}; None when
        the argument is not a literal."""
        n = unwrap(n)
        if n is None:
            return None
        if n.type in ("string", "template_string"):
            return txt(n)[1:-1]
        if n.type == "binary_expression" and txt(named(n, "operator")) == "+":
            parts = [self.literal(named(n, "left")), self.literal(named(n, "right"))]
            return None if parts == [None, None] else "".join(p if p is not None else "${?}" for p in parts)
        if n.type == "identifier":
            d = self.declared(n, txt(n))
            return self.literal(d[1]) if d and d[0] == "value" and d[1] is not None \
                and unwrap(d[1]).type != "identifier" else None
        return None

    # ---- sites --------------------------------------------------------------------
    def calls(self, regex):
        """(method node, receiver node, argument nodes) of the member calls a regex finds."""
        for m in regex.finditer(self.src[self.path]):
            n = self.root.descendant_for_byte_range(m.start(1), m.start(1))
            mem = n.parent if n is not None else None
            if n is None or n.type != "property_identifier" or mem.type != "member_expression":
                continue
            call = mem.parent
            if call is None or call.type != "call_expression" or named(call, "function").id != mem.id:
                continue
            yield n, named(mem, "object"), named(call, "arguments").named_children

    def method_key(self, n):
        for d in self.by_file.get(self.path, ()):
            for name, (a, b) in d["methods"].items():
                if a <= n.start_byte < b:
                    return (self.path, d["name"], name)
        return None

    def emit(self, role, n, table, kind):
        module = self.module_of(self.path)
        if table is None:
            if module:
                self.unres[role] += 1
            return
        site = {"file": self.path, "line": self.line(n), "module": module, "table": table, "kind": kind}
        if role == "write":
            site["hop"] = 0
            key = self.method_key(n)
            if key:
                self.hop0.setdefault(key, set()).add((table, kind))
        (self.query if role == "query" else self.write).append(site)

    def sites(self):
        for n, recv, args in self.calls(CALL_RE):
            p, t = txt(n), self.type_of(recv)
            a0 = unwrap(args[0]) if args else None
            if p in RAW:
                sql = self.literal(a0) if self.data_layer(t) else None
                if sql is None:
                    if self.data_layer(t) and p == "query" and a0 is not None:
                        self.emit("query", n, None, "raw")
                    if p == "query" or not (p in WRITES):
                        continue
                else:
                    found = sql_tables(sql)
                    for role, name in sorted({(r, self.table(nm)) for r, nm in found if nm}
                                             - {("query", None), ("write", None)}):
                        self.emit(role, n, name, "raw")
                    for role in sorted({r for r, nm in found if nm is None}):
                        self.emit(role, n, None, "raw")
                    continue
            role = "write" if p in WRITES else "query"
            entity = self.entity_of(t)
            if not entity and (t is None or self.data_layer(t)) and a0 is not None \
                    and a0.type in ("identifier", "string"):
                name = txt(a0).strip("'\"`")
                entity = name if name in self.ent else None
            if not entity and t == ("manager",) and role == "write":
                entity = self.arg_entity(a0)
            if entity:
                if self.ent_table(entity):
                    self.emit(role, n, self.ent_table(entity), "orm")
                else:
                    self.counts["sites_entity_without_listed_table"] += 1
            elif self.data_layer(t):
                self.emit(role, n, None, "orm")

    def hop1(self):
        names = sorted({k[2] for k in self.hop0})
        if not names:
            return
        regex = re.compile(rb"\.\s*(" + "|".join(map(re.escape, names)).encode() + rb")\s*(?:<[^()]*>)?\s*\(")
        direct = {(s["file"], s["line"], s["table"]) for s in self.write}
        for path in sorted(self.src):
            if not regex.search(self.src[path]):
                continue
            self.parse(path)
            for n, recv, _ in self.calls(regex):
                t = self.type_of(recv)
                d = t[1] if t and t[0] == "cls" else None
                for _ in range(6):
                    if d is None or txt(n) in d["methods"]:
                        break
                    d = self.parent(d)
                for table, kind in sorted(self.hop0.get((d["file"], d["name"], txt(n)), ())) if d else ():
                    if (path, self.line(n), table) not in direct:
                        self.write.append({"file": path, "line": self.line(n), "module": self.module_of(path),
                                           "table": table, "kind": kind, "hop": 1})

    def run(self):
        self.schemas = []
        self.index()
        self.entities()
        for path in sorted(self.src):
            s = self.src[path]
            rel, call = RELATION_RE.search(s), CALL_RE.search(s)
            if not (rel or call):
                continue
            self.parse(path)
            if rel:
                self.decorator_links()
            if call:
                self.counts["files_with_candidate_calls"] += 1
                self.sites()
        self.schema_links()
        self.migration_links()
        self.hop1()
        key = lambda s: (s["file"], s["line"], s["table"] or "", s.get("kind", s.get("level")), s.get("hop", 0))  # noqa: E731
        links = sorted(self.links, key=lambda s: (s["file"], s["line"], s["from_table"], s["to_table"]))
        self.counts.update({
            "links": len(links),
            "links_fk": sum(s["level"] == "fk" for s in links),
            "links_association_only": sum(s["level"] == "association-only" for s in links),
            "links_from_migrations": sum(s["file"] in self.migrations for s in links),
            "query_sites": len(self.query),
            "query_sites_raw": sum(s["kind"] == "raw" for s in self.query),
            "write_sites_hop0": sum(s["hop"] == 0 for s in self.write),
            "write_sites_hop1": sum(s["hop"] == 1 for s in self.write),
            "write_sites_raw": sum(s["kind"] == "raw" for s in self.write),
            "entity_names": len(self.ent)})
        return {"links": links, "query_sites": sorted(self.query, key=key),
                "unresolved_query_sites": self.unres["query"],
                "write_sites": sorted(self.write, key=key),
                "unresolved_write_sites": self.unres["write"],
                "counts": self.counts, "caveats": self.caveats}


# --------------------------------------------------------------------------
# Driver
# --------------------------------------------------------------------------
def read_git(repo_dir, sha, pathspec):
    rows = [r.split(None, 3) for r in git(repo_dir, "ls-tree", "-r", sha, "--", *pathspec).splitlines()]
    rows = [(r[2], r[3].split("\t")[-1]) for r in rows if r[1] == "blob"]
    rows = [(b, p) for b, p in ((r[0], r[1]) for r in rows) if p.endswith((".ts", ".js"))]
    out = subprocess.run(["git", "-C", repo_dir, "cat-file", "--batch"], check=True, capture_output=True,
                         input="".join(b + "\n" for b, _ in rows).encode()).stdout
    sources, i = {}, 0
    for _, path in rows:
        nl = out.index(b"\n", i)
        size = int(out[i:nl].split()[2])
        sources[path] = out[nl + 1:nl + 1 + size]
        i = nl + size + 2
    return sources


def read_dir(root, pathspec):
    sources = {}
    for spec in pathspec:
        for base, _, names in os.walk(os.path.join(root, spec)):
            for name in names:
                if name.endswith((".ts", ".js")):
                    full = os.path.join(base, name)
                    with open(full, "rb") as fh:
                        sources[os.path.relpath(full, root)] = fh.read()
    return sources


def load(repo, root=None):
    cfg = gate.ADAPTERS[repo]
    g = json.load(open(f"data/raw/{repo}/smells/gate.json"))
    mm = json.load(open(f"data/module-maps/{repo}.json"))
    sources = read_dir(root, cfg["pathspec"]) if root else \
        read_git(os.path.join("workdir", repo), g["sha"], cfg["pathspec"])
    reader = Reader(sources, cfg["schema"].split("+")[-1], mm["modules"], mm.get("exclude", []),
                    mm.get("residual"), [t["table"] for t in g["table_ownership"]["tables"]],
                    cfg.get("migrations", ()), cfg["ignore"])
    return cfg, g, mm, reader


def run(repo, root=None, out_dir=None):
    cfg, g, mm, reader = load(repo, root)
    out = {"repo": cfg["csv_name"], "sha": g["sha"],
           "data_layer": {"typeorm": "TypeORM", "mikroorm": "MikroORM"}[reader.kind],
           "residual": mm.get("residual"), **reader.run(), "script": SCRIPT}
    out_dir = out_dir or f"data/raw/{repo}/smells"
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "data.json"), "w") as fh:
        json.dump(out, fh, indent=1)
        fh.write("\n")
    c = out["counts"]
    resolved = c["query_sites"] + len(out["write_sites"]) - c["write_sites_hop1"]
    total = resolved + out["unresolved_query_sites"] + out["unresolved_write_sites"]
    print(repo, json.dumps(c), "unresolved query/write:", out["unresolved_query_sites"],
          out["unresolved_write_sites"], "resolved share (hop 0, all files):",
          round(resolved / total, 4) if total else None)
    expected = os.path.join(root, EXPECTED) if root else None
    if expected and os.path.exists(expected):
        ok = True
        for item in json.load(open(expected)):
            pool = out[item.pop("in")]
            hit = any(all(s.get(k) == v for k, v in item.items()) for s in pool)
            ok &= hit
            print("mutation check:", "detected" if hit else "MISSED", json.dumps(item))
        sys.exit(0 if ok else 1)


def mutate(src, dst):
    """Copy the pinned tree of src to dst and add one file, in the directory of the first
    table of the first owning module, with one violation per detector against the first
    table of the second owning module (modules and tables in sorted order)."""
    repo = os.path.basename(os.path.normpath(src))
    cfg, g, mm, reader = load(repo)
    assert not os.path.exists(dst) and "workdir" not in os.path.abspath(dst).split(os.sep), dst
    os.makedirs(dst)
    tar = subprocess.Popen(["git", "-C", src, "archive", g["sha"]], stdout=subprocess.PIPE)
    subprocess.run(["tar", "-x", "-C", dst], stdin=tar.stdout, check=True)
    assert tar.wait() == 0
    reader.schemas = []
    reader.index()
    reader.entities()
    owned = sorted((t["module"], t["table"], t["model_file"]) for t in g["table_ownership"]["tables"]
                   if t["status"] == "named" and t["owner_basis"] == "entity-class")
    cls_of = lambda table: sorted(n for n, t in reader.ent.items()  # noqa: E731
                                  if t == table and reader.idx.get(n))
    mod_a, tab_a, file_a = owned[0]
    mod_b, tab_b = next((m, t) for m, t, _ in owned if m != mod_a and cls_of(t))
    cls_b = cls_of(tab_b)[0]
    path = os.path.join(os.path.dirname(file_a), MUTANT)
    assert reader.module_of(path) == mod_a and not os.path.exists(os.path.join(dst, path))
    if reader.kind == "typeorm":
        entity, relation = f"@Entity('{tab_a}')", f"@ManyToOne(() => {cls_b}, {{ createForeignKeyConstraints: false }})"
        field, raw = "manager", f"await this.manager.query('SELECT * FROM \"{tab_b}\"');"
        write = "await this.manager.save(row);"
    else:
        entity = f"@Entity({{ tableName: '{tab_a}' }})"
        relation = f"@ManyToOne({{ entity: () => {cls_b}, createForeignKeyConstraint: false }})"
        field, raw = "em", f"await this.em.getConnection().execute('select * from \"{tab_b}\"');"
        write = "await this.em.persistAndFlush(row);"
    lines = [
        f"// Injected by {SCRIPT} --mutate (instrument check, not repository code).",
        entity,
        "export class SmellsMutantLink {",
        f"\t{relation}",
        f"\ttarget: {cls_b};",
        "}",
        "",
        "export class SmellsMutantService {",
        f"\tconstructor(private readonly {field}: EntityManager) {{}}",
        "",
        f"\tasync run(row: {cls_b}) {{",
        f"\t\t{raw}",
        f"\t\tawait this.{field}.find({cls_b}, {{}});",
        f"\t\t{write}",
        "\t}",
        "}",
        ""]
    with open(os.path.join(dst, path), "w") as fh:
        fh.write("\n".join(lines))
    site = {"file": path, "module": mod_a, "table": tab_b}
    expected = [
        {"in": "links", "file": path, "line": 4, "from_table": tab_a, "to_table": tab_b,
         "level": "association-only"},
        {"in": "query_sites", **site, "line": 12, "kind": "raw"},
        {"in": "query_sites", **site, "line": 13, "kind": "orm"},
        {"in": "write_sites", **site, "line": 14, "kind": "orm", "hop": 0}]
    with open(os.path.join(dst, EXPECTED), "w") as fh:
        json.dump(expected, fh, indent=1)
    print(f"mutated copy of {repo} at {dst}: {path} in module {mod_a!r} against table "
          f"{tab_b!r} of module {mod_b!r}")


def selftest():
    assert sql_tables('SELECT a FROM "${tablePrefix}user" u JOIN public.role r ON 1=1') == \
        [("query", "user"), ("query", "role")]
    assert sql_tables("DELETE FROM ${table} WHERE 1") == [("write", None)]
    assert sql_tables("insert into `log` (a) select a from tmp") == [("write", "log"), ("query", "tmp")]
    src = {
        "a/user.ts": b"@Entity()\nexport class User {\n  @ManyToOne(() => Role, { createForeignKeyConstraints: false })\n"
                     b"  role: Role;\n  @OneToMany('Post', 'author')\n  posts: Post[];\n}\n"
                     b"@Entity('role')\nexport class Role {}\n",
        "a/user.repository.ts": b"export class UserRepository extends Repository<User> {\n"
                                b"  async byMail(m: string) { return await this.findOne({}); }\n"
                                b"  async purge() { await this.delete({}); }\n}\n",
        "b/post.ts": b"@Entity()\nexport class Post {\n  @ManyToOne('User', 'posts')\n  author: User;\n}\n",
        "b/post.service.ts":
            b"export class PostService {\n"
            b"  constructor(private readonly userRepository: UserRepository,\n"
            b"    private readonly dataSource: DataSource, private readonly generic: Repository<T>) {}\n"
            b"  async run(post: Post, items: string[]) {\n"
            b"    await this.userRepository.findOneBy({});\n"                    # 5 orm query, user
            b"    await this.dataSource.query(`SELECT 1 FROM ${prefix}role`);\n"  # 6 raw query, role
            b"    await this.dataSource.manager.save(post);\n"                   # 7 write, post
            b"    await this.generic.find();\n"                                  # 8 unresolved
            b"    items.find((i) => i);\n"                                       # 9 not a site
            b"    await this.userRepository.purge();\n"                          # 10 hop 1, user
            b"    await this.dataSource.transaction(async (trx) => {\n"
            b"      await trx.delete(Role, {});\n"                               # 12 write, role
            b"      await trx.query('UPDATE ' + name + ' SET a = 1');\n"         # 13 unresolved write
            b"    });\n  }\n}\n",
        "b/migrations/1-a.ts": b"export class A { async up(q) { await q.query('ALTER TABLE \"post\" ADD CONSTRAINT x "
                               b"FOREIGN KEY (\"roleId\") REFERENCES \"role\" (\"id\")'); } }\n",
        "b/post.test.ts": b"class T { constructor(private readonly r: UserRepository) {} f() { this.r.find(); } }\n",
    }
    r = Reader(src, "typeorm", {"a": ["a/**"], "b": ["b/**"]}, ["**/*.test.ts"], None,
               ["user", "role", "post"], ["b/migrations/*"])
    out = r.run()
    links = {(s["from_table"], s["to_table"], s["level"], s["file"], s["line"]) for s in out["links"]}
    assert links == {("user", "role", "association-only", "a/user.ts", 3),
                     ("user", "post", "fk", "a/user.ts", 5), ("post", "user", "fk", "b/post.ts", 3),
                     ("post", "role", "fk", "b/migrations/1-a.ts", 1)}, links
    q = [(s["file"], s["line"], s["module"], s["table"], s["kind"]) for s in out["query_sites"]]
    assert q == [("a/user.repository.ts", 2, "a", "user", "orm"),
                 ("b/post.service.ts", 5, "b", "user", "orm"),
                 ("b/post.service.ts", 6, "b", "role", "raw")], q
    w = [(s["file"], s["line"], s["module"], s["table"], s["kind"], s["hop"]) for s in out["write_sites"]]
    assert w == [("a/user.repository.ts", 3, "a", "user", "orm", 0),
                 ("b/post.service.ts", 7, "b", "post", "orm", 0),
                 ("b/post.service.ts", 10, "b", "user", "orm", 1),
                 ("b/post.service.ts", 12, "b", "role", "orm", 0)], w
    assert (out["unresolved_query_sites"], out["unresolved_write_sites"]) == (1, 1), out
    # MikroORM: schema objects, a repository base class, inferred targets
    src = {
        "m/schema.ts": b"export const couchSchema = new EntitySchema<P, R>({ name: 'Couch', class: Couch as any,\n"
                       b"  properties: { bookings: { reference: '1:m', entity: () => Booking } } });\n"
                       b"export const bookingSchema = new EntitySchema<B>({ name: 'Booking', properties: {} });\n",
        "m/base.ts": b"export abstract class BaseRepository<TEntity, TProps> {\n"
                     b"  protected readonly repo: EntityRepository<TProps>;\n}\n",
        "m/couch.repository.ts": b"export class CouchRepo extends BaseRepository<Couch, P> {\n"
                                 b"  get() { return this.repo.findOneOrFail({}); }\n"
                                 b"  save(c: Couch) { return this.repo.persistAndFlush(c); }\n}\n",
        "u/user.ts": b"@Entity()\nexport class User {\n  @OneToOne({ fieldName: 'p' })\n  profile: Profile;\n}\n"
                     b"@Entity()\nexport class Profile {}\n",
        "u/user.repository.ts": b"interface Deps { db: Db }\nexport class UserRepo {\n"
                                b"  constructor(private readonly deps: Deps) {}\n"
                                b"  add(user: User) { return this.deps.db.em.persistAndFlush(user); }\n"
                                b"  get() { return this.deps.db.em.getRepository(User).findOne({}); }\n}\n",
    }
    out = Reader(src, "mikroorm", {"m": ["m/**"], "u": ["u/**"]}, [], None,
                 ["Couch", "Booking", "User", "Profile"]).run()
    assert {(s["from_table"], s["to_table"], s["level"]) for s in out["links"]} == \
        {("Couch", "Booking", "fk"), ("User", "Profile", "fk")}, out["links"]
    assert [(s["line"], s["table"]) for s in out["query_sites"]] == [(2, "Couch"), (5, "User")], out
    assert [(s["line"], s["table"]) for s in out["write_sites"]] == [(3, "Couch"), (4, "User")], out
    assert (out["unresolved_query_sites"], out["unresolved_write_sites"]) == (0, 0)
    print("selftest ok")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["--selftest"]:
        selftest()
    elif len(a) == 3 and a[0] == "--mutate":
        mutate(a[1], a[2])
    elif len(a) == 1 and a[0] in ("n8n", "modular-monolith-nodejs"):
        run(a[0])
    elif len(a) == 5 and a[0] in ("n8n", "modular-monolith-nodejs") and a[1] == "--root" and a[3] == "--out":
        run(a[0], a[2], a[4])
    else:
        sys.exit(__doc__)
