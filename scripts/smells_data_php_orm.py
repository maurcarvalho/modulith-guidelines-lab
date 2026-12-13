#!/usr/bin/env python3
"""Data-family extractor (instrument I5) for PHP object-relational mappers:
Eloquent and Doctrine ORM, plus the row "Doctrine DBAL and other SQL builders"
(analysis/SMELL-RULEBOOKS.md, Part 3: Common terms, I5 by data layer, DC4, DC1,
DC5). It writes the links and sites of the data.json contract documented in
scripts/smells_data.py; that script computes the rates.

Structure only. The table list and each table's owner come from the gate
(data/raw/<repo>/smells/gate.json); the adapter, the frozen module matcher and
the table readers are imported from scripts/smells_gate_php.py. A site resolves
from the text of its unit alone: no data flow, no call resolution (hop 0 only).

Usage:
  python3.13 scripts/smells_data_php_orm.py <repo>           # -> data/raw/<repo>/smells/data.json
  python3.13 scripts/smells_data_php_orm.py <repo> --root <copied-tree>
                                                             # -> <copied-tree>.data.json, checked
                                                             #    against the mutation manifest
  python3.13 scripts/smells_data_php_orm.py --mutate <src-dir> <dst-dir>
  python3.13 scripts/smells_data_php_orm.py --selftest
"""
import collections
import fnmatch
import json
import os
import re
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from smells_gate_php import (ADAPTERS, READERS, ROOT, TEST_SEGMENT, Repo,  # noqa: E402
                             php_header, plural_snake, resolve)

SCRIPT = "scripts/smells_data_php_orm.py"
LAYER = {"eloquent": "Eloquent", "doctrine-xml": "Doctrine ORM"}
MANIFEST = ".smells_mutations.json"

# I5 rows, read literally.
ELOQUENT_ASSOC = {"belongsTo", "hasOne", "hasMany", "belongsToMany"}
ELOQUENT_MORPH = {"morphTo", "morphOne", "morphMany", "morphToMany", "morphedByMany"}
ELOQUENT_WRITE = {"create", "update", "save", "delete", "insert", "upsert", "updateOrCreate", "firstOrCreate"}
DOCTRINE_ASSOC = "many-to-one|one-to-many|one-to-one|many-to-many"
BUILDER_READ = {"from", "join", "innerJoin", "leftJoin", "rightJoin", "crossJoin"}
BUILDER_WRITE = {"insert", "update", "delete"}
# Execution calls that take SQL text. The loose names are common method names,
# so they are read only when an SQL literal is passed.
EXEC = {"executeStatement", "executeQuery", "executeUpdate", "fetchAllAssociative", "fetchAssociative",
        "fetchOne", "fetchNumeric", "fetchFirstColumn", "fetchAllKeyValue", "fetchAllNumeric",
        "fetchAllAssociativeIndexed", "createNativeQuery"}
EXEC_LOOSE = {"query", "exec", "prepare"}
DB_EXEC = {"select", "selectOne", "scalar", "insert", "update", "delete", "statement", "unprepared",
           "affectingStatement", "raw"}

CALLS = ("member_call_expression", "nullsafe_member_call_expression", "scoped_call_expression")
DECL_RE = re.compile(r"^[ \t]*(?:(?:abstract|final|readonly)\s+)*(class|interface|trait)\s+(\w+)([^{;]*)\{", re.M)
DOC_BEFORE = re.compile(r"/\*\*((?:(?!\*/).)*)\*/\s*(?:#\[[^\n]*\]\s*)*\Z", re.S)
DOC_TYPE = re.compile(r"@(?:param|var)\s+([^\s$]+)(?:\s+\$(\w+))?")
SQL_VERB = re.compile(r"\b(SELECT|INSERT|UPDATE|DELETE)\b", re.I)
SQL_KW = re.compile(r"\b(DELETE\s+FROM|FROM|JOIN|INTO|UPDATE)\s+[`\"\[]?(\x00|[\w.]+)", re.I)
DQL_KW = re.compile(r"\b(DELETE(?:\s+FROM)?|FROM|JOIN|UPDATE)\s+(\x00|[\w.\\]+)", re.I)
MANAGER = re.compile(r"(Object|Entity)Manager(Interface)?$")
REPOSITORY = re.compile(r"Repository(Interface)?$")
PRIMITIVE = {"null", "int", "string", "bool", "float", "array", "mixed", "object", "iterable", "callable",
             "void", "self", "static", "false", "true", "never"}

_PARSER = None


def parse(src):
    global _PARSER
    if _PARSER is None:
        from tree_sitter_language_pack import get_parser
        _PARSER = get_parser("php")
    return _PARSER.parse(src.encode("utf-8", "replace")).root_node


def text(node):
    return node.text.decode("utf-8", "replace")


def line(node):
    return node.start_point[0] + 1


# ---------------------------------------------------------------- schema knowledge

class Schema:
    """What the text of the repository declares about classes and tables."""

    def __init__(self, kind, tables):
        self.kind, self.tables = kind, set(tables)
        self.class_table = {}   # class name -> table (the gate's readers, mapping files)
        self.decl = {}          # class or interface name -> its header
        self.iface_model = {}   # Doctrine: configured interface -> model class
        self.repo_model = {}    # Doctrine: configured repository class -> model class

    def index(self, path, src):
        ns, uses, _ = php_header(src)
        for m in DECL_RE.finditer(src):
            tail = m.group(3)
            ext = re.search(r"\bextends\s+([\w\\,\s]+?)(?=\bimplements\b|\Z)", tail)
            imp = re.search(r"\bimplements\s+([\w\\,\s]+)", tail)
            names = lambda g: [resolve(n, ns, uses) for n in g.group(1).split(",") if n.strip()] if g else []
            doc = DOC_BEFORE.search(src[:m.start()])
            self.decl[(ns + "\\" if ns else "") + m.group(2)] = {
                "kind": m.group(1), "extends": names(ext), "implements": names(imp),
                "doc": doc.group(1) if doc else "", "ns": ns, "uses": uses, "file": path}
        # the resource configuration: model, interface and repository of one resource
        for chunk in src.split("scalarNode('model')")[1:]:
            val = lambda key: re.search(
                (r"\A" if key == "model" else r"scalarNode\('%s'\)" % key) + r"->defaultValue\(([\w\\]+)::class\)", chunk)
            model = val("model")
            if not model:
                continue
            model = resolve(model.group(1), ns, uses)
            for key, dest in (("interface", self.iface_model), ("repository", self.repo_model)):
                if val(key):
                    dest[resolve(val(key).group(1), ns, uses)] = model

    def _through(self, fq, own, links, seen):
        """own(fq), else the one table that the parents agree on."""
        if fq in seen:
            return None
        t = own(fq)
        if t:
            return t
        d = self.decl.get(fq)
        found = {self._through(p, own, links, seen | {fq}) for k in links for p in (d[k] if d else ())}
        found.discard(None)
        return found.pop() if len(found) == 1 else None

    def type_table(self, fq):
        """Table of an entity class, of a class that extends one, or of an
        interface the configured target-entity map binds to one."""
        def own(n):
            if n in self.class_table:
                return self.class_table[n]
            return self.type_table(self.iface_model[n]) if n in self.iface_model else None
        t = self._through(fq.lstrip("\\"), own, ("extends",), frozenset())
        return t if t in self.tables else None

    def repo_like(self, fq, depth=0):
        d = self.decl.get(fq)
        return bool(REPOSITORY.search(fq)) or bool(
            d and depth < 8 and any(self.repo_like(p, depth + 1) for p in d["extends"]))

    def repo_table(self, fq):
        """Table of the entity a repository class or interface is bound to by
        its declaration: the resource configuration, or the docblock template
        and generic parameters of the class."""
        def own(n):
            if n in self.repo_model:
                return self.type_table(self.repo_model[n])
            d = self.decl.get(n)
            if not d:
                return None
            for m in re.finditer(r"@template\s+\w+\s+of\s+([\w\\]+)|@(?:extends|implements)\s+[\w\\]+<([\w\\]+)>", d["doc"]):
                t = self.type_table(resolve(m.group(1) or m.group(2), d["ns"], d["uses"]))
                if t:
                    return t
            return None
        return self._through(fq, own, ("extends", "implements"), frozenset())


# ---------------------------------------------------------------- site scanner

class Scan:
    def __init__(self, schema):
        self.s = schema
        self.links, self.q, self.w = [], [], []
        self.n = collections.Counter()

    # -- types declared in the text

    def classify(self, type_text, f):
        """('entity', table) | ('repo', table or None) | ('manager',) | ('other',) | ('unknown',)"""
        found = []
        for part in re.split(r"\|(?![^<]*>)", type_text.strip().lstrip("?")):
            base, _, arg = part.strip().lstrip("?").partition("<")
            arg = arg.rstrip(">").split(",")[-1].strip()
            if not re.fullmatch(r"\\?[A-Za-z_][\w\\]*", base) or base.lower() in PRIMITIVE:
                continue
            fq = resolve(base, f["ns"], f["uses"])
            t = self.s.type_table(fq)
            if t:
                found.append(("entity", t))
            elif self.s.repo_like(fq):
                ok = re.fullmatch(r"\\?[A-Za-z_][\w\\]*", arg)
                found.append(("repo", (self.s.type_table(resolve(arg, f["ns"], f["uses"])) if ok else None)
                              or self.s.repo_table(fq)))
            else:
                found.append(("manager",) if MANAGER.search(fq) else ("other",))
        strong = {c for c in found if c[0] in ("entity", "repo")}
        if len(strong) == 1:
            return strong.pop()
        if strong or not found:
            return ("unknown",)
        return ("manager",) if ("manager",) in found else ("other",)

    @staticmethod
    def better(a, b):
        """Of the signature type and the docblock type, the one that names a table."""
        named = lambda c: c[0] in ("entity", "repo") and c[-1]
        return a if named(a) or not (named(b) or a[0] == "unknown") else b

    def doc_types(self, node, f):
        """{variable: class} from the docblock right before a declaration; a
        @var with no variable name is stored under the empty name."""
        prev = node.prev_named_sibling
        if prev is None or prev.type != "comment":
            return {}
        return {m.group(2) or "": self.classify(m.group(1), f) for m in DOC_TYPE.finditer(text(prev))}

    def class_props(self, cls, f):
        props, ctor = {}, {}
        body = cls.child_by_field_name("body")
        for member in (body.named_children if body else ()):
            docs = self.doc_types(member, f)
            if member.type == "property_declaration":
                ty = member.child_by_field_name("type")
                sig = self.classify(text(ty), f) if ty else ("unknown",)
                for el in member.named_children:
                    if el.type == "property_element":
                        props[text(el.child_by_field_name("name")).lstrip("$")] = self.better(sig, docs.get("", ("unknown",)))
            elif member.type == "method_declaration" and text(member.child_by_field_name("name")) == "__construct":
                for p in member.child_by_field_name("parameters").named_children:
                    if p.type not in ("simple_parameter", "property_promotion_parameter"):
                        continue
                    name = text(p.child_by_field_name("name")).lstrip("$")
                    ty = p.child_by_field_name("type")
                    c = self.better(self.classify(text(ty), f) if ty else ("unknown",), docs.get(name, ("unknown",)))
                    (props if p.type == "property_promotion_parameter" else ctor)[name] = c
        for name, c in ctor.items():  # a constructor parameter that carries the property's name
            if props.get(name, ("unknown",))[0] == "unknown":
                props[name] = c
        return props

    def unit_env(self, unit, f):
        env = dict(self.doc_types(unit, f))
        stack = [unit]
        while stack:
            n = stack.pop()
            if n.type in ("simple_parameter", "variadic_parameter") and n.child_by_field_name("type"):
                name = text(n.child_by_field_name("name")).lstrip("$")
                env[name] = self.better(self.classify(text(n.child_by_field_name("type")), f),
                                        env.get(name, ("unknown",)))
            elif n.type == "assignment_expression":
                left, right = n.child_by_field_name("left"), n.child_by_field_name("right")
                if left.type == "variable_name" and right.type == "object_creation_expression" \
                        and right.named_children and right.named_children[0].type in ("name", "qualified_name"):
                    env.setdefault(text(left).lstrip("$"), self.classify(text(right.named_children[0]), f))
            elif n.type == "comment":
                for m in DOC_TYPE.finditer(text(n)):
                    if m.group(2):
                        env[m.group(2)] = self.better(self.classify(m.group(1), f), env.get(m.group(2), ("unknown",)))
            stack.extend(n.named_children)
        env.pop("", None)
        return env

    def recv(self, node, f):
        if node is None:
            return ("unknown",)
        if node.type == "parenthesized_expression" and node.named_children:
            return self.recv(node.named_children[0], f)
        if node.type == "variable_name":
            name = text(node).lstrip("$")
            return ("this",) if name == "this" else (f["env"] or {}).get(name, ("unknown",))
        if node.type == "member_access_expression" and text(node.child_by_field_name("object")) == "$this":
            return f["props"].get(text(node.child_by_field_name("name")), ("unknown",))
        if node.type == "object_creation_expression" and node.named_children:
            return self.classify(text(node.named_children[0]), f)
        return ("expr",)

    # -- emission

    def site(self, dest, f, node, table, kind):
        row = {"file": f["path"], "line": line(node), "module": f["module"], "table": table, "kind": kind}
        if dest is self.w:
            row["hop"] = 0
        dest.append(row)

    def unresolved(self, what, f):
        self.n["unresolved_%s_sites" % what if f["module"] else "unresolved_%s_sites_outside_named_modules" % what] += 1

    # -- SQL and DQL text

    def flat(self, node, f):
        """The text of a string expression, piece by piece; every part that is
        not a literal becomes a NUL marker. A class constant is the class name."""
        t = node.type
        if t in ("string_content", "nowdoc_string", "escape_sequence"):
            return text(node)
        if t in ("string", "encapsed_string", "heredoc", "heredoc_body", "nowdoc", "nowdoc_body"):
            return "".join(self.flat(c, f) for c in node.named_children
                           if c.type not in ("heredoc_start", "heredoc_end"))
        if t == "binary_expression" and text(node.child_by_field_name("operator")) == ".":
            return self.flat(node.child_by_field_name("left"), f) + self.flat(node.child_by_field_name("right"), f)
        if t in ("parenthesized_expression", "argument") and node.named_children:
            return self.flat(node.named_children[0], f)
        if t == "class_constant_access_expression" and text(node).endswith("::class"):
            return resolve(text(node.named_children[0]), f["ns"], f["uses"])
        if t == "function_call_expression" and text(node.child_by_field_name("function")).lstrip("\\") == "sprintf":
            args = node.child_by_field_name("arguments").named_children
            return re.sub(r"%(\d+\$)?[sd]", "\x00", self.flat(args[0], f)) if args else "\x00"
        return "\x00"

    def sql(self, node, sql_text, f):
        # shortcut: the first table after each keyword only (no comma joins),
        # upgrade if a repository writes implicit joins.
        for m in SQL_KW.finditer(sql_text):
            kw, ident = m.group(1).upper(), m.group(2)
            what, dest = ("query", self.q) if kw in ("FROM", "JOIN") else ("write", self.w)
            if ident == "\x00":
                self.unresolved(what, f)
            elif ident.rsplit(".", 1)[-1] in self.s.tables:
                self.site(dest, f, node, ident.rsplit(".", 1)[-1], "raw")

    def dql(self, node, dql_text, f):
        for m in DQL_KW.finditer(dql_text):
            kw, ident = m.group(1).upper(), m.group(2)
            what, dest = ("query", self.q) if kw in ("FROM", "JOIN") else ("write", self.w)
            if "." in ident and "\\" not in ident:
                continue  # a join over an association path is a traversal, not a site
            t = None if ident == "\x00" else self.s.type_table(ident)
            self.site(dest, f, node, t, "orm") if t else self.unresolved(what, f)

    # -- calls

    def scope_table(self, call, f):
        """Table of the model class a static call names."""
        scope = call.child_by_field_name("scope")
        if scope.type == "relative_scope":
            return self.s.type_table(f["cls"]) if f["cls"] and text(scope) in ("self", "static") else None
        if scope.type in ("name", "qualified_name"):
            return self.s.type_table(resolve(text(scope), f["ns"], f["uses"]))
        return None

    def db_table(self, call, f):
        """(is DB::table(...), table or None) for a static call."""
        scope, name = call.child_by_field_name("scope"), call.child_by_field_name("name")
        if text(scope).rsplit("\\", 1)[-1] != "DB" or text(name) != "table":
            return False, None
        args = call.child_by_field_name("arguments").named_children
        return True, (self.table_literal(args[0]) if args else None)

    def table_literal(self, arg):
        node = arg.named_children[0] if arg.type == "argument" and arg.named_children else arg
        if node.type != "string":
            return None
        parts = self.flat(node, None).strip().strip("`").split()
        return parts[0] if parts and parts[0] in self.s.tables else None

    def entity_arg(self, arg, f):
        node = arg.named_children[0] if arg.named_children else arg
        if node.type == "class_constant_access_expression" and text(node).endswith("::class"):
            return self.s.type_table(resolve(text(node.named_children[0]), f["ns"], f["uses"]))
        return None

    def call(self, node, f):
        name_node = node.child_by_field_name("name")
        if name_node is None or name_node.type != "name":
            return
        name, static = text(name_node), node.type == "scoped_call_expression"
        args = node.child_by_field_name("arguments")
        args = args.named_children if args is not None else []
        obj = None if static else node.child_by_field_name("object")
        db = static and text(node.child_by_field_name("scope")).rsplit("\\", 1)[-1] == "DB"
        eloquent, doctrine = self.s.kind == "eloquent", self.s.kind == "doctrine-xml"

        # raw SQL literal passed to an execution call (every row)
        if name in EXEC or name in EXEC_LOOSE or (db and name in DB_EXEC):
            flats = [self.flat(a, f) for a in args]
            sql_text = next((t for t in flats if SQL_VERB.search(t)), None)
            if sql_text is not None:
                return self.sql(node, sql_text, f)
            # shortcut: a first or second argument that is no literal at all is
            # taken as the statement; upgrade if parameter arrays are passed first.
            if name not in EXEC_LOOSE and any(t == "\x00" and a.named_children and a.named_children[0].type != "array_creation_expression"
                                              for t, a in zip(flats[:2], args[:2])):
                self.unresolved("query", f)
            if name not in BUILDER_WRITE:
                return

        # builders with a table literal or an entity class (DBAL row; DB::table)
        if static:
            is_table, t = self.db_table(node, f)
            if is_table:
                return self.site(self.q, f, node, t, "orm") if t else (
                    self.n.update(["table_literal_not_in_list"]) if args and args[0].named_children[0].type == "string"
                    else self.unresolved("query", f))
        if name in BUILDER_READ or name in BUILDER_WRITE:
            dest = self.q if name in BUILDER_READ else self.w
            for a in args[:2] if name in BUILDER_READ else args[:1]:
                t = self.table_literal(a) or (self.entity_arg(a, f) if doctrine else None)
                if t:
                    return self.site(dest, f, node, t, "orm")

        if eloquent:
            if static:
                t = self.scope_table(node, f)
                if t:  # a model class followed by a static method
                    self.site(self.q, f, node, t, "orm")
                    if name in ELOQUENT_WRITE:
                        self.site(self.w, f, node, t, "orm")
                return
            own = self.s.type_table(f["cls"]) if f["cls"] else None
            if text(obj) == "$this" and own and name in ELOQUENT_ASSOC | ELOQUENT_MORPH:
                if name in ELOQUENT_MORPH:
                    return self.links.append({"from_table": own, "to_table": None, "level": "association-only",
                                              "polymorphic": True, "file": f["path"], "line": line(node)})
                target = self.entity_arg(args[0], f) if args else None
                if target is None and args and args[0].named_children[0].type == "string":
                    target = self.s.type_table(self.flat(args[0], f).replace("\\\\", "\\"))
                if target is None:
                    return self.n.update(["association_target_unresolved"])
                return self.links.append({"from_table": own, "to_table": target, "level": "association-only",
                                          "polymorphic": False, "file": f["path"], "line": line(node)})
            if name in ELOQUENT_WRITE:
                self.eloquent_write(node, obj, own, f)
            return

        if doctrine and not static:
            d = self.recv(obj, f)
            if name == "getRepository":
                t = self.entity_arg(args[0], f) if args else None
                return self.site(self.q, f, node, t, "orm") if t else self.unresolved("query", f)
            if name in ("persist", "remove"):
                a = self.recv(args[0].named_children[0], f) if args and args[0].named_children else ("unknown",)
                if a[0] != "entity":
                    # remove() is a common method name: without a typed entity it is
                    # a site only on a manager or a repository
                    if d[0] == "other" or (name == "remove" and d[0] not in ("manager", "repo")):
                        return
                t = a[1] if a[0] == "entity" else d[1] if d[0] == "repo" else None
                return self.site(self.w, f, node, t, "orm") if t else self.unresolved("write", f)
            if d[0] == "repo":  # a receiver declared as a repository bound to one entity
                if name == "add":
                    return self.n.update(["repository_add_calls_not_read"])
                return self.site(self.q, f, node, d[1], "orm") if d[1] else self.unresolved("query", f)
            if name == "createQueryBuilder" and d[0] == "this" and f["cls"] and self.s.repo_like(f["cls"]):
                t = self.s.repo_table(f["cls"])
                return self.site(self.q, f, node, t, "orm") if t else self.unresolved("query", f)
            if name == "createQuery" and args:
                self.dql(node, self.flat(args[0], f), f)

    def eloquent_write(self, node, obj, own, f):
        d = self.recv(obj, f)
        if d[0] == "entity" or (d[0] == "this" and own):
            return self.site(self.w, f, node, d[1] if d[0] == "entity" else own, "orm")
        if d[0] == "unknown":
            return self.unresolved("write", f)
        if d[0] != "expr":
            return  # a receiver declared with a type that is no model
        root = obj
        while root.type in ("member_call_expression", "nullsafe_member_call_expression"):
            root = root.child_by_field_name("object")
        if root.type == "scoped_call_expression":
            t = self.scope_table(root, f) or self.db_table(root, f)[1]
            if t:
                self.site(self.w, f, node, t, "orm")
            elif self.db_table(root, f)[0]:
                self.unresolved("write", f)
            return
        r = self.recv(root, f)
        if r[0] in ("entity", "unknown") or (r[0] == "this" and own):
            self.unresolved("write", f)  # a write through a relation or an untyped chain

    def file(self, path, src, module):
        ns, uses, _ = php_header(src)
        base = {"path": path, "module": module, "ns": ns, "uses": uses, "cls": None, "props": {}, "env": None}
        stack = [(parse(src), base)]
        while stack:
            node, f = stack.pop()
            t = node.type
            if t in ("class_declaration", "interface_declaration", "trait_declaration") and node.child_by_field_name("name"):
                f = dict(f, cls=(ns + "\\" if ns else "") + text(node.child_by_field_name("name")), env=None)
                f["props"] = self.class_props(node, f)
            elif t in ("method_declaration", "function_definition") or (
                    t in ("anonymous_function", "arrow_function") and f["env"] is None):
                f = dict(f)
                f["env"] = self.unit_env(node, f)
            elif t in CALLS:
                self.call(node, f)
            stack.extend((c, f) for c in node.named_children)


# ---------------------------------------------------------------- links outside PHP code

def doctrine_links(path, xml, schema, counts):
    """Association elements of one mapping file. Doctrine generates the
    constraint of every association it maps, so the level is fk."""
    xml = re.sub(r"<!--.*?-->", lambda m: re.sub(r"[^\n]", " ", m.group(0)), xml, flags=re.S)
    out, table, ns = [], None, ""
    for m in re.finditer(r"<(entity|mapped-superclass|%s)\b([^>]*)>" % DOCTRINE_ASSOC, xml):
        attr = dict(re.findall(r"([\w-]+)\s*=\s*\"([^\"]*)\"", m.group(2)))
        if m.group(1) in ("entity", "mapped-superclass"):
            cls = attr.get("name", "")
            ns, table = cls.rpartition("\\")[0], attr.get("table")
            if table:
                schema.class_table.setdefault(cls, table)
            continue
        target = attr.get("target-entity", "")
        target = target.lstrip("\\") if "\\" in target else (ns + "\\" if ns else "") + target
        to = schema.type_table(target)
        if table not in schema.tables:
            counts["association_source_table_not_in_list"] += 1
        elif to is None:
            counts["association_target_unresolved"] += 1
        else:
            out.append({"from_table": table, "to_table": to, "level": "fk", "polymorphic": False,
                        "file": path, "line": xml.count("\n", 0, m.start()) + 1})
    return out


def up_body(src):
    cut = src.find("function down(")
    return src[:cut] if cut >= 0 else src


def sql_constraints(sources):
    """{(table, constraint): (target, file, line)} after replaying ALTER TABLE
    statements of migrations in order.
    shortcut: ALTER TABLE ... ADD CONSTRAINT and DROP only; a constraint written
    inside CREATE TABLE and a table rename are not replayed, upgrade if a
    repository declares its constraints that way."""
    live = {}
    pat = re.compile(r"ALTER\s+TABLE\s+`?(\w+)`?\s+(?:ADD\s+CONSTRAINT\s+`?(\w+)`?\s+FOREIGN\s+KEY\s*\([^)]*\)\s*"
                     r"REFERENCES\s+`?(\w+)`?|DROP\s+(?:FOREIGN\s+KEY|CONSTRAINT)\s+`?(\w+)`?)"
                     r"|DROP\s+TABLE\s+(?:IF\s+EXISTS\s+)?`?(\w+)`?", re.I)
    for f, src in sources:
        body = up_body(src)
        for m in pat.finditer(body):
            if m.group(5):
                live = {k: v for k, v in live.items() if k[0] != m.group(5)}
            elif m.group(3):
                live[(m.group(1), m.group(2))] = (m.group(3), f, body.count("\n", 0, m.start()) + 1)
            else:
                live.pop((m.group(1), m.group(4)), None)
    return live


def laravel_constraints(f, src):
    """[(table, target, line)] for foreign(...)->on('t') and foreignId(...)->constrained().
    shortcut: dropForeign is not replayed, upgrade if a constraint is dropped later."""
    body, out = up_body(src), []
    opened = [(m.start(), m.group(1)) for m in re.finditer(r"Schema::(?:create|table)\(\s*'(\w+)'", body)]
    pat = re.compile(r"->foreignId\(\s*'(\w+)'\s*\)(?:(?!;).)*?->constrained\(\s*(?:'(\w+)')?"
                     r"|->foreign\(\s*'\w+'\s*\)(?:(?!;).)*?->on\(\s*'(\w+)'", re.S)
    for m in pat.finditer(body):
        table = next((t for pos, t in reversed(opened) if pos < m.start()), None)
        target = m.group(2) or m.group(3) or plural_snake(re.sub(r"_id$", "", m.group(1)))
        if table:
            out.append((table, target, body.count("\n", 0, m.start()) + 1))
    return out


# ---------------------------------------------------------------- one repository

def is_migration(path, cfg):
    dirs = cfg.get("migrations_dir", ())
    return (any(fnmatch.fnmatch(path, g) for g in cfg.get("create_globs", ()))
            or path.startswith((dirs,) if isinstance(dirs, str) else tuple(dirs)))


def load(name, root=None):
    cfg = dict(ADAPTERS[name])
    if cfg["kind"] not in LAYER:
        sys.exit("no I5 reader in this script for the data layer of " + name)
    repo = Repo(name, cfg.get("git_only", False))
    if root:  # a copied tree (mutation check): files from disk
        repo.dir, repo.git_only, repo.head_verified = root, False, True
        repo.files = sorted(os.path.relpath(os.path.join(d, f), root)
                            for d, _, fs in os.walk(root) for f in fs if f != MANIFEST)
        repo.fileset = set(repo.files)
    gate = json.load(open(os.path.join(ROOT, "data", "raw", name, "smells", "gate.json")))
    schema = Schema(cfg["kind"], [t["table"] for t in gate["table_ownership"]["tables"]])
    raw, _, _ = READERS[cfg["kind"]](repo, cfg, [])
    for table, info in raw.items():
        for f in info["cands"]:
            ns, _, classes = php_header(repo.read(f))
            for _, cls, _ in classes:
                schema.class_table.setdefault((ns + "\\" if ns else "") + cls, table)
    sources = {f: repo.read(f) for f in repo.php_files()}
    for f, src in sources.items():
        schema.index(f, src)
    return cfg, repo, gate, schema, sources


def extract(name, root=None):
    cfg, repo, gate, schema, sources = load(name, root)
    scan = Scan(schema)
    named = lambda p: (lambda m: m if m and m != repo.residual else None)(repo.module(p))
    links, joins = [], set()

    if cfg["kind"] == "doctrine-xml":
        mappings = [f for f in repo.files if fnmatch.fnmatch(f, cfg["mapping_glob"]) and not repo.excluded(f)]
        texts = {f: repo.read(f) for f in mappings}
        for f in mappings:  # every class and table first, so a target declared in a later file resolves
            doctrine_links(f, texts[f], schema, collections.Counter())
            joins.update(re.findall(r"<join-table\b[^>]*\bname=\"(\w+)\"", texts[f]))
        for f in mappings:
            links += doctrine_links(f, texts[f], schema, scan.n)
    migrations = sorted((i, os.path.basename(f), f) for f in repo.files
                        for i, g in enumerate(cfg.get("create_globs", ())) if fnmatch.fnmatch(f, g))
    if cfg["kind"] == "doctrine-xml":
        cons = sql_constraints((f, repo.read(f)) for _, _, f in migrations)
        cons = [(table, to, f, ln) for (table, _), (to, f, ln) in cons.items()]
    else:
        cons = [(table, to, f, ln) for _, _, f in migrations for table, to, ln in laravel_constraints(f, repo.read(f))]
    for table, to, f, ln in cons:
        if table in joins:
            scan.n["constraints_of_join_tables_skipped"] += 1
        elif table in schema.tables and to in schema.tables:
            links.append({"from_table": table, "to_table": to, "level": "fk", "polymorphic": False, "file": f, "line": ln})
        else:
            scan.n["constraints_table_not_in_list"] += 1

    scanned = 0
    for f in sorted(sources):
        if TEST_SEGMENT.search(f) or is_migration(f, cfg):
            continue
        scanned += 1
        scan.file(f, sources[f], named(f))
    links += scan.links
    constrained = {frozenset((ln["from_table"], ln["to_table"])) for ln in links if ln["level"] == "fk"}
    for ln in links:  # a link with a database constraint is fk
        if not ln["polymorphic"] and frozenset((ln["from_table"], ln["to_table"])) in constrained:
            ln["level"] = "fk"

    def uniq(rows, key):
        return sorted({json.dumps(r, sort_keys=True): r for r in rows}.values(), key=key)
    site_key = lambda r: (r["file"], r["line"], r["table"], r["kind"])
    counts = dict(sorted(scan.n.items()))
    for k in ("unresolved_query_sites", "unresolved_write_sites"):
        counts.pop(k, None)
    counts.update(files_scanned=scanned, mapping_files=len(mappings) if cfg["kind"] == "doctrine-xml" else 0,
                  migration_files=len(migrations), tables_in_list=len(schema.tables))
    doctrine = cfg["kind"] == "doctrine-xml"
    caveats = [
        "Hop 1 is not implemented: every write site is in the unit itself (hop 0). No call is resolved to a callee.",
        "Sites are not emitted for files the module map excludes, for files under a test, spec, or fixture "
        "directory (the path pattern of the gate script), or for migration files. Seeder, factory, and "
        "sample-data loader classes inside a module are neither and are scanned.",
        "Declared types (Common terms, Resolution): a parameter type of the unit or of a closure inside it, a "
        "typed property, a constructor parameter that is promoted or carries the property's name, a local "
        "assigned from `new X`, and a docblock @param or @var type, including the generic parameter of a "
        "repository type. A variable assigned from a call is untyped, so a write on it is unresolved.",
        "Unresolved counts cover files in named modules only, so they are comparable with the emitted sites; "
        "the counts for files outside named modules are in counts.",
        "kind is raw only for a raw SQL literal passed to an execution call. A builder call with a table literal "
        "(from, join, insert, update, delete, DB::table) goes through the data layer and is tagged orm.",
        "Raw SQL: the first table after FROM, JOIN, INTO, UPDATE, and DELETE FROM is matched against the table "
        "list; a table that is not in the list is no site; an interpolated name is unresolved; an execution call "
        "whose statement is no literal at all (a variable) is one unresolved query site. The generic names "
        "query, exec, and prepare are read only when an SQL literal is passed.",
    ]
    if doctrine:
        caveats += [
            "Every association in a mapping file is level fk: Doctrine generates the constraint (I5 row). No "
            "association-only link can occur in this data layer. Migration constraints are replayed from ALTER "
            "TABLE ... ADD CONSTRAINT and DROP statements only; constraints of many-to-many join tables are "
            "skipped because the association is emitted as one link between the two entity tables.",
            "A target or type that is an interface resolves through the model and interface pairs of the "
            "resource configuration classes (scalarNode('model') and scalarNode('interface') defaults), and "
            "through the interfaces an interface extends when they agree on one table.",
            "A repository is bound to an entity by the repository default of the resource configuration, by the "
            "docblock of its class or interface (@template T of X, @extends or @implements with X), or by the "
            "generic parameter of the declared type of the receiver. Every method call on such a receiver is "
            "one query site, except remove (a write site) and add. The add method of the resource repository "
            "persists an entity but is not in the I5 row; it is counted in counts.repository_add_calls_not_read "
            "and is no site.",
            "persist is a write site on any receiver unless the receiver is declared with a type that is no "
            "manager or repository. remove is a write site only with a typed entity argument or on a manager "
            "or repository receiver. EntityManager::find, repository methods called inside a repository class "
            "other than createQueryBuilder, and attribute or annotation mappings are not read.",
            "A query builder from, join, update, or delete call with an entity class constant is read as a site "
            "of that entity (the builder form of a DQL string naming X).",
        ]
    else:
        caveats += [
            "Query site: every static call on a model class (also self and static inside a model class), "
            "whatever the method, so a factory or a custom static method counts. A chain that starts at a model "
            "class and calls a write method is also one write site.",
            "Write site: a method of the I5 list on a receiver typed as a model, on $this inside a model class, "
            "or at the end of a chain that starts at a model class or at DB::table with a literal. A listed "
            "method on an untyped variable, or reached through a relation method, is unresolved. increment, "
            "decrement, saveMany, destroy, and forceDelete are not in the I5 row and are not read.",
            "Association links are level association-only unless a migration constraint links the same two "
            "tables (foreign()->on() and foreignId()->constrained(), up() bodies; dropForeign is not replayed). "
            "The morph family is emitted as polymorphic with no target. hasOneThrough and hasManyThrough are "
            "not in the I5 row and are not read.",
        ]
    return {"repo": repo.full_name, "sha": repo.sha, "data_layer": LAYER[cfg["kind"]], "residual": repo.residual,
            "links": uniq(links, lambda r: (r["file"], r["line"], r["from_table"], r["to_table"] or "")),
            "query_sites": uniq(scan.q, site_key), "unresolved_query_sites": scan.n["unresolved_query_sites"],
            "write_sites": uniq(scan.w, site_key), "unresolved_write_sites": scan.n["unresolved_write_sites"],
            "counts": counts, "script": SCRIPT, "caveats": caveats}


def run(name, root=None):
    data = extract(name, root)
    dest = (root.rstrip("/") + ".data.json") if root else os.path.join(ROOT, "data", "raw", name, "smells", "data.json")
    with open(dest, "w") as fh:
        json.dump(data, fh, indent=1)
        fh.write("\n")
    level = collections.Counter("polymorphic" if ln["polymorphic"] else ln["level"] for ln in data["links"])
    named_q = sum(1 for s in data["query_sites"] if s["module"])
    total = named_q + data["unresolved_query_sites"]
    print("%s files=%d links=%s query=%d (unresolved %d) write=%d (unresolved %d) resolved_query_share=%s"
          % (name, data["counts"]["files_scanned"], dict(sorted(level.items())), len(data["query_sites"]),
             data["unresolved_query_sites"], len(data["write_sites"]), data["unresolved_write_sites"],
             round(named_q / total, 4) if total else None))
    manifest = os.path.join(root, MANIFEST) if root else None
    if manifest and os.path.exists(manifest):
        check(name, data, json.load(open(manifest)))


def check(name, data, manifest):
    """Mutation check: only the injected sites are compared."""
    ok = True
    for exp in manifest["expected"]:
        hit = any(all(row.get(k) == v for k, v in exp["match"].items()) for row in data[exp["list"]])
        ok &= hit
        print("  injected %-28s detected=%s" % (exp["what"], "yes" if hit else "NO"))
    base = os.path.join(ROOT, "data", "raw", name, "smells", "data.json")
    if os.path.exists(base):
        base = json.load(open(base))
        for key in ("links", "query_sites", "write_sites"):
            inside = lambda d: sum(1 for r in d[key] if r["file"] in manifest["files"])
            print("  %-12s in injected files: unmutated %d, mutated %d; elsewhere: unmutated %d, mutated %d"
                  % (key, inside(base), inside(data), len(base[key]) - inside(base), len(data[key]) - inside(data)))
    if not ok:
        sys.exit("mutation check failed")


# ---------------------------------------------------------------- mutator

def mutate(src, dst):
    """Copy a tree and inject one known violation per detector into new files
    of an existing named module: a cross-owner association, a cross-owner raw
    SQL query, a cross-owner query through the mapper, and a write to a table
    of another module."""
    name = os.path.basename(src.rstrip("/"))
    dst = os.path.abspath(dst)
    if dst.startswith(ROOT + os.sep) or os.path.exists(dst):
        sys.exit("the destination must be a new directory outside the lab tree")
    cfg, repo, gate, schema, sources = load(name)
    rows = [t for t in gate["table_ownership"]["tables"] if t["owner_basis"] == "entity-class"]
    own = rows[0]                                             # first table in name order
    other = next(t for t in rows if t["module"] != own["module"])
    fq = lambda t: next(c for c, tb in sorted(schema.class_table.items())
                        if tb == t["table"] and schema.decl.get(c, {}).get("file") == t["model_file"])
    ns, other_cls = fq(own).rpartition("\\")[0], fq(other)
    model_dir = os.path.dirname(own["model_file"])
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns(".git", "vendor", "node_modules"))
    files, sites = {}, model_dir + "/ZzMutantSites.php"
    if cfg["kind"] == "eloquent":
        link, level, target = model_dir + "/ZzMutantLink.php", "association-only", other_cls
        files[link] = ["<?php", "namespace %s;" % ns, "use Illuminate\\Database\\Eloquent\\Model;",
                       "class ZzMutantLink extends Model", "{", "    protected $table = '%s';" % own["table"],
                       "    public function zzTarget()", "    {",
                       "        return $this->belongsTo(\\%s::class);" % target, "    }", "}"]
        files[sites] = ["<?php", "namespace %s;" % ns, "use Illuminate\\Support\\Facades\\DB;",
                        "class ZzMutantSites", "{",
                        "    public function rawQuery() { return DB::select('SELECT id FROM %s WHERE id = 1'); }" % other["table"],
                        "    public function ormQuery() { return \\%s::where('id', 1)->first(); }" % target,
                        "    public function write(\\%s $row) { $row->save(); }" % target, "}"]
        link_line = 9
    else:
        # the configured interface of the target, so the target-entity map is exercised
        target = next((i for i in sorted(schema.iface_model) if schema.type_table(i) == other["table"]), other_cls)
        mapping = sorted(f for f in repo.files if fnmatch.fnmatch(f, cfg["mapping_glob"]))[0]
        link, level = os.path.dirname(mapping) + "/ZzMutant.orm.xml", "fk"
        files[link] = ['<?xml version="1.0" encoding="UTF-8"?>',
                       '<doctrine-mapping xmlns="http://doctrine-project.org/schemas/orm/doctrine-mapping">',
                       '    <mapped-superclass name="%s\\ZzMutant" table="%s">' % (ns, own["table"]),
                       '        <many-to-one field="zzTarget" target-entity="%s" />' % target,
                       "    </mapped-superclass>", "</doctrine-mapping>"]
        files[sites] = ["<?php", "namespace %s;" % ns, "use Doctrine\\ORM\\EntityManagerInterface;",
                        "class ZzMutantSites", "{",
                        "    public function rawQuery() { return $this->entityManager->getConnection()->executeQuery('SELECT id FROM %s WHERE id = 1'); }" % other["table"],
                        "    public function ormQuery() { return $this->entityManager->getRepository(\\%s::class)->findAll(); }" % target,
                        "    public function write(\\%s $row) { $this->entityManager->persist($row); }" % target,
                        "    public function __construct(private EntityManagerInterface $entityManager) {}", "}"]
        link_line = 4
    for path, lines in files.items():
        assert not os.path.exists(os.path.join(dst, path)), path
        with open(os.path.join(dst, path), "w") as fh:
            fh.write("\n".join(lines) + "\n")
    module = repo.module(sites)
    assert module == own["module"] and repo.module(link) not in (None, repo.residual)
    site = lambda ln, kind: {"file": sites, "line": ln, "module": module, "table": other["table"], "kind": kind}
    expected = [
        {"what": "DC4 cross-owner association", "list": "links",
         "match": {"file": link, "line": link_line, "from_table": own["table"], "to_table": other["table"], "level": level}},
        {"what": "DC1 cross-owner raw SQL query", "list": "query_sites", "match": site(6, "raw")},
        {"what": "DC1 cross-owner mapper query", "list": "query_sites", "match": site(7, "orm")},
        {"what": "DC5 write to another owner", "list": "write_sites", "match": site(8, "orm")}]
    with open(os.path.join(dst, MANIFEST), "w") as fh:
        json.dump({"repo": name, "files": sorted(files), "own_table": own["table"], "own_module": own["module"],
                   "other_table": other["table"], "other_module": other["module"], "expected": expected}, fh, indent=1)
    print("%s -> %s: injected %s (%s, %s) against %s (%s)" % (
        name, dst, ", ".join(sorted(files)), own["table"], own["module"], other["table"], other["module"]))


# ---------------------------------------------------------------- selftest

def selftest():
    def scan(kind, tables, classes, files, config=""):
        s = Schema(kind, tables)
        s.class_table.update(classes)
        for p, src in list(files.items()) + [("Configuration.php", config)]:
            s.index(p, src)
        sc = Scan(s)
        for p, src in files.items():
            sc.file(p, src, "m")
        return s, sc
    rows = lambda dest: sorted((r["file"], r["line"], r["table"], r["kind"]) for r in dest)

    # Eloquent: one association, one orm query, one raw SQL query, one write, one unresolved
    model = ("<?php\nnamespace App;\nclass Order extends Model {\n"
             " function user() { return $this->belongsTo(User::class); }\n"
             " function tags() { return $this->morphToMany(Tag::class, 't'); }\n"
             " function done() { $this->save(); }\n}\n")
    svc = ("<?php\nnamespace App;\nuse Illuminate\\Support\\Facades\\DB;\nclass Svc {\n"
           " function a() { return User::where('x', 1)->first(); }\n"
           " function b() { return DB::select('select * from `orders` o join users u on 1 where a = ' . $x); }\n"
           " function c(Order $o, $p) { $o->update([]); $p->save(); }\n"
           " function d() { DB::table('users')->insert([]); DB::statement(\"delete from {$t}\"); }\n"
           " function e() { Order::factory()->create(); $this->helper->create(); DB::table($n)->get(); }\n}\n")
    s, sc = scan("eloquent", {"orders", "users"}, {"App\\Order": "orders", "App\\User": "users"},
                 {"Order.php": model, "Svc.php": svc})
    assert [(l["from_table"], l["to_table"], l["level"], l["polymorphic"]) for l in sorted(sc.links, key=lambda l: l["line"])] == [
        ("orders", "users", "association-only", False), ("orders", None, "association-only", True)], sc.links
    assert rows(sc.q) == [("Svc.php", 5, "users", "orm"), ("Svc.php", 6, "orders", "raw"), ("Svc.php", 6, "users", "raw"),
                          ("Svc.php", 8, "users", "orm"), ("Svc.php", 9, "orders", "orm")], rows(sc.q)
    assert rows(sc.w) == [("Order.php", 6, "orders", "orm"), ("Svc.php", 7, "orders", "orm"),
                          ("Svc.php", 8, "users", "orm"), ("Svc.php", 9, "orders", "orm")], rows(sc.w)
    assert sc.n["unresolved_write_sites"] == 3 and sc.n["unresolved_query_sites"] == 1, sc.n  # $p, {$t}, helper; $n
    assert laravel_constraints("m.php", "Schema::create('items', function ($t) {\n $t->foreignId('order_id')->constrained();\n"
                               " $t->foreignId('product_id');\n $t->foreign('u')->references('id')->on('users');\n});"
                               ) == [("items", "orders", 2), ("items", "users", 4)]

    # Doctrine: mapping association through the target-entity map, repository
    # binding, DQL, raw SQL, persist with a typed argument, one unresolved
    config = ("<?php\nnamespace B;\nuse C\\Order;\nuse C\\OrderInterface;\n"
              "->scalarNode('model')->defaultValue(Order::class)->end()\n"
              "->scalarNode('interface')->defaultValue(OrderInterface::class)->end()\n")
    iface = "<?php\nnamespace Core;\ninterface OrderInterface extends \\C\\OrderInterface, Aware {\n}\n"
    repo_if = ("<?php\nnamespace C;\n/**\n * @template T of OrderInterface\n */\n"
               "interface OrderRepositoryInterface extends RepositoryInterface {\n}\n")
    repo_cls = ("<?php\nnamespace C;\nclass OrderRepository extends EntityRepository implements OrderRepositoryInterface {\n"
                " function f() { return $this->createQueryBuilder('o')->innerJoin('o.items', 'i'); }\n}\n")
    svc = ("<?php\nnamespace C;\nuse Core\\OrderInterface as CoreOrder;\nclass Svc {\n"
           " /** @param RepositoryInterface<Item> $items */\n"
           " function __construct(private OrderRepositoryInterface $orders, private RepositoryInterface $items,\n"
           "   private EntityManagerInterface $em, private RepositoryInterface $any) {}\n"
           " function a(CoreOrder $o, $x) { $this->orders->findOneBy([]); $this->em->persist($o); $this->em->persist($x); }\n"
           " function b() { $this->em->createQuery('SELECT i FROM ' . Item::class . ' i JOIN i.order o')->getResult(); }\n"
           " function c() { $this->em->getConnection()->executeStatement('UPDATE c_item SET a = 1'); }\n"
           " function d() { $this->items->add($i); $this->items->remove($i); $this->any->find(1); $form->remove('f'); }\n"
           " function e() { $this->em->getRepository(Item::class)->find(1); $this->em->createQuery('DELETE C\\Item i'); }\n"
           " function g() { $qb->from(Order::class, 'o'); $conn->delete('c_item', []); /** @var Item $n */ $n = f(); $m->remove($n); }\n}\n")
    xml = ('<doctrine-mapping>\n <mapped-superclass name="C\\Item" table="c_item">\n'
           '  <!-- <many-to-one field="x" target-entity="C\\Item"/> -->\n'
           '  <many-to-one field="order" target-entity="Core\\OrderInterface"/>\n'
           '  <many-to-one field="z" target-entity="Unknown"/>\n </mapped-superclass>\n</doctrine-mapping>\n')
    s, sc = scan("doctrine-xml", {"c_order", "c_item"}, {"C\\Order": "c_order", "C\\Item": "c_item"},
                 {"OrderInterface.php": iface, "OrderRepositoryInterface.php": repo_if,
                  "OrderRepository.php": repo_cls, "Svc.php": svc}, config)
    n = collections.Counter()
    assert [(l["from_table"], l["to_table"], l["level"], l["line"]) for l in doctrine_links("I.orm.xml", xml, s, n)] == [
        ("c_item", "c_order", "fk", 4)] and n["association_target_unresolved"] == 1
    assert s.repo_table("C\\OrderRepository") == "c_order" and s.type_table("Core\\OrderInterface") == "c_order"
    assert rows(sc.q) == [("OrderRepository.php", 4, "c_order", "orm"), ("Svc.php", 8, "c_order", "orm"),
                          ("Svc.php", 9, "c_item", "orm"), ("Svc.php", 12, "c_item", "orm"),
                          ("Svc.php", 13, "c_order", "orm")], rows(sc.q)
    assert rows(sc.w) == [("Svc.php", 8, "c_order", "orm"), ("Svc.php", 10, "c_item", "raw"),
                          ("Svc.php", 11, "c_item", "orm"), ("Svc.php", 12, "c_item", "orm"),
                          ("Svc.php", 13, "c_item", "orm"), ("Svc.php", 13, "c_item", "orm")], rows(sc.w)
    assert sc.n["unresolved_write_sites"] == 1 and sc.n["unresolved_query_sites"] == 1, sc.n  # persist($x); $this->any
    assert sc.n["repository_add_calls_not_read"] == 1
    cons = sql_constraints([("1.php", "ALTER TABLE a ADD CONSTRAINT FK_1 FOREIGN KEY (b_id) REFERENCES b (id);\n"
                             "ALTER TABLE a ADD CONSTRAINT FK_2 FOREIGN KEY (c_id) REFERENCES c (id)"),
                            ("2.php", "ALTER TABLE a DROP FOREIGN KEY FK_2; function down() { ALTER TABLE a DROP FOREIGN KEY FK_1 }")])
    assert cons == {("a", "FK_1"): ("b", "1.php", 1)}, cons
    print("selftest ok")


if __name__ == "__main__":
    sys.setrecursionlimit(10000)
    a = sys.argv[1:]
    if a == ["--selftest"]:
        selftest()
    elif len(a) == 3 and a[0] == "--mutate":
        mutate(a[1], a[2])
    elif len(a) == 3 and a[1] == "--root" and a[0] in ADAPTERS:
        run(a[0], os.path.abspath(a[2]))
    elif len(a) == 1 and a[0] in ADAPTERS:
        run(a[0])
    else:
        sys.exit(__doc__)
