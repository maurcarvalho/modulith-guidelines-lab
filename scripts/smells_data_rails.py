#!/usr/bin/env python3
"""Data-family extractor (instrument I5) for the ActiveRecord data layer.

Implements analysis/SMELL-RULEBOOKS.md Part 3: the common terms, the
ActiveRecord row of "I5 by data layer", and the sites that DC4, DC1 and DC5
read. It writes links and sites only; scripts/smells_data.py applies table
ownership and computes the rates.

Usage:
  python3.13 scripts/smells_data_rails.py <repo>                 # e.g. solidus
  python3.13 scripts/smells_data_rails.py railswhey-app <stage>  # e.g. 7D
  python3.13 scripts/smells_data_rails.py <repo> [stage] --mutate <src-dir> <dst-dir>
  python3.13 scripts/smells_data_rails.py --selftest

Reads the clone like scripts/smells_gate_rails.py (same adapters, model index,
table names and frozen matcher, imported from it) and the gate.json of the
same state. Writes data.json next to that gate.json; the contract is the
docstring of scripts/smells_data.py.

--mutate is the instrument check of the calibration: <src-dir> is a plain copy
of the tree at the pinned SHA (git archive), it is copied to <dst-dir>, four
new files with one known violation each are added inside one named module, the
extractor runs on both trees, and only the injected sites are compared.
Nothing is written under data/.

What is read (interpretations are repeated in the caveats of every output):
  links   belongs_to, has_one, has_many, has_and_belongs_to_many written
          without a receiver in the body of a model class; foreign keys from
          the schema dump, or from the migrations replayed by file name when
          no dump is kept.
  query   a model constant directly followed by a finder or relation method;
          raw SQL literals passed to an execution call.
  write   the write methods of the rulebook on a model constant (through
          relation and finder methods), on self inside a model class, or on a
          local or instance variable assigned from such a chain in the same
          unit; raw SQL literals; one hop through `Const.method` and
          `Const.new.method`.
"""
import json
import os
import re
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smells_gate_rails as G  # noqa: E402  (adapters, model index, table names)
from smells_gate import frozen_matcher  # noqa: E402  (module assignment, Amendment 1)

SCRIPT = "scripts/smells_data_rails.py"

ASSOC = {"belongs_to", "has_one", "has_many", "has_and_belongs_to_many"}
# the methods the rulebook names; the other finder and relation methods are an
# interpretation of "a finder or relation method" and are counted apart
LISTED_QUERY = {"where", "find", "find_by", "joins", "includes", "pluck", "exists?", "count"}
# relation and finder methods that keep the model (a relation or a record of it)
KEEP = {"where", "not", "rewhere", "order", "reorder", "limit", "offset", "joins", "left_joins",
        "left_outer_joins", "includes", "preload", "eager_load", "references", "distinct",
        "unscoped", "unscope", "all", "lock", "readonly", "group", "having", "select", "or",
        "and", "merge", "take", "take!", "first", "first!", "last", "last!", "sole", "new",
        "build", "create", "create!", "first_or_create", "first_or_create!",
        "first_or_initialize", "create_or_find_by", "create_or_find_by!"}
QUERY = (KEEP - {"not", "or", "and", "new", "build", "create", "create!"}) | LISTED_QUERY | {
    "any?", "many?", "none?", "one?", "empty?", "average", "minimum", "maximum", "sum",
    "calculate", "pick", "ids", "in_batches", "second", "third", "from", "with",
    "find_by!", "find_each", "find_in_batches", "find_or_create_by", "find_or_create_by!",
    "find_or_initialize_by", "find_sole_by", "find_signed", "find_signed!",
    "find_by_token_for", "find_by_token_for!"}
WRITE = {"create", "create!", "update", "update!", "save", "save!", "destroy", "delete",
         "insert_all", "upsert_all", "update_all", "delete_all", "destroy_all", "touch",
         "increment!"}
# write names that only ActiveRecord defines (no collection or file method of that name)
# methods that write and that the rulebook does not list; counted, never emitted
UNLISTED_WRITE = {"destroy!", "update_column", "update_columns", "update_attribute",
                  "update_attribute!", "insert", "insert!", "insert_all!", "upsert", "toggle!",
                  "decrement!", "find_or_create_by", "find_or_create_by!", "create_or_find_by",
                  "create_or_find_by!", "first_or_create", "first_or_create!"}
WRITE_SURE = {"create!", "update!", "save!", "insert_all", "upsert_all", "update_all",
              "delete_all", "destroy_all", "increment!"}
EXEC_SURE = {"exec_query", "exec_update", "exec_delete", "exec_insert", "select_all",
             "select_one", "select_rows", "select_value", "select_values", "find_by_sql",
             "count_by_sql"}
EXEC = EXEC_SURE | {"execute"}
DYNAMIC_CLASS = re.compile(r"(safe_)?constantize|klass|class|\w+_class")
SQL = re.compile(r'\b(delete\s+from|insert\s+into|into|update|from|join)\s+(\x00|[`"\[]?[\w.]+)', re.I)
STRING_WRAP = {"squish", "strip", "freeze", "chomp", "strip_heredoc"}
MIGRATION = re.compile(r"(^|/)db/(\w+_)?migrate/")
SCHEMA_DUMP = re.compile(r"(^|/)db/(\w+_)?schema\.rb$")


def line(node):
    return node.start_point[0] + 1


def named_args(call):
    args = call.child_by_field_name("arguments")
    return [c for c in args.children if c.is_named] if args is not None else []


def options(call):
    """Keyword options of a call -> {key: (literal or None, source text)}."""
    out = {}
    for a in named_args(call):
        for p in ([a] if a.type == "pair" else a.children if a.type == "hash" else []):
            if p.type == "pair":
                k, v = p.child_by_field_name("key"), p.child_by_field_name("value")
                if k is not None and v is not None:
                    out[(G.literal(k) or G.txt(k)).strip(":")] = (G.literal(v), G.txt(v))
    return out


# --------------------------------------------------------------------------
# Foreign keys
# --------------------------------------------------------------------------
def fks_schema_rb(path, text):
    return {(m.group(1), m.group(2)): (path, i)
            for i, ln in enumerate(text.splitlines(), 1)
            for m in [re.match(r'\s*add_foreign_key\s+"([^"]+)",\s*"([^"]+)"', ln)] if m}


def fk_ops(root, inf):
    """Ordered foreign-key operations of one migration; `down` bodies skipped."""
    ops, dynamic = [], 0

    def fk_target(call, ref):
        nonlocal dynamic
        lit, src = options(call).get("foreign_key", (None, "false"))
        if src in ("false", "nil"):
            return None
        m = re.search(r"to_table:\s*(?::(\w+)|['\"](\w+)['\"])?", src)
        if m and not (m.group(1) or m.group(2)):
            dynamic += 1  # to_table: with a non-literal value
            return None
        return (m.group(1) or m.group(2)) if m else ref and inf.pluralize(ref)

    def walk(node, table):
        nonlocal dynamic
        t = node.type
        if t in ("method", "singleton_method") and G.txt(node.child_by_field_name("name")) == "down":
            return
        if t == "call":
            recv, meth = node.child_by_field_name("receiver"), node.child_by_field_name("method")
            name = G.txt(meth) if meth is not None else ""
            if recv is not None and name == "down" and node.child_by_field_name("block"):
                return
            lits = [G.literal(c) for c in named_args(node) if c.type != "pair"]
            add = lambda a, b: ops.append(("add", a, b, line(node))) if a and b else None  # noqa: E731
            if recv is None and name in ("create_table", "change_table"):
                table = lits[0] if lits else None
            elif recv is None and name == "add_foreign_key":
                to = lits[1] if len(lits) > 1 else options(node).get("to_table", (None,))[0]
                if lits and lits[0] and to:
                    add(lits[0], to)
                else:
                    dynamic += 1
            elif recv is None and name == "remove_foreign_key":
                to = lits[1] if len(lits) > 1 else options(node).get("to_table", (None,))[0]
                ops.append(("remove", lits[0] if lits else None, to, line(node)))
            elif recv is None and name in ("add_reference", "add_belongs_to") and len(lits) > 1:
                add(lits[0], fk_target(node, lits[1]))
            elif recv is None and name == "drop_table" and lits:
                ops.append(("drop", lits[0], None, line(node)))
            elif recv is None and name == "rename_table" and len(lits) > 1:
                ops.append(("rename", lits[0], lits[1], line(node)))
            elif recv is not None and table and name in ("references", "belongs_to") and lits:
                add(table, fk_target(node, lits[0]))
            elif recv is not None and table and name == "foreign_key" and lits:
                add(table, lits[0])
        for c in node.children:
            walk(c, table)

    walk(root, None)
    return ops, dynamic


def fks_migrations(repo, inf):
    """Replay by file name -> ({(from, to): (file, line)}, non-literal count)."""
    files = sorted((f for f in repo.files if MIGRATION.search(f) and f.endswith(".rb")
                    and not G.is_test_or_vendor(f)), key=lambda f: (os.path.basename(f), f))
    fks, dynamic = {}, 0
    for f in files:
        ops, dyn = fk_ops(G.parse(repo.read(f)).root_node, inf)
        dynamic += dyn
        for op, a, b, ln in ops:
            if op == "add":
                fks.setdefault((a, b), (f, ln))
            elif op == "remove":
                for k in [k for k in fks if k[0] == a and b in (None, k[1])]:
                    del fks[k]
            elif op == "drop":
                for k in [k for k in fks if a in k]:
                    del fks[k]
            elif op == "rename":
                for k in [k for k in fks if a in k]:
                    fks[tuple(b if x == a else x for x in k)] = fks.pop(k)
    return fks, dynamic


# --------------------------------------------------------------------------
# Sites and association declarations
# --------------------------------------------------------------------------
class Scanner:
    def __init__(self, idx, tables, module_of, residual):
        self.idx, self.tables, self.residual = idx, set(tables), residual
        self.module_of = module_of
        self.query, self.write = set(), set()
        self.unresolved_query = self.unresolved_write = self.unresolved_write_sure = 0
        self.listed_query = self.unlisted_write = 0
        self.assocs = {}      # (class, association name) -> declaration
        self.skipped = {}     # reason -> count of declarations that give no link
        self.unit_writes = {}  # (class, method, singleton) -> {(table, kind)}
        self.calls = []       # (file, line, callee key) for the one hop
        self.files = 0

    # ---- names ----------------------------------------------------------
    def const(self, name, scopes):
        name = re.sub(r"\s", "", name)
        parts = scopes[-1][0].split("::") if scopes and not name.startswith("::") else []
        for i in range(len(parts), -1, -1):
            c = "::".join(parts[:i] + [name.lstrip(":")])
            if c in self.idx.known or c in self.idx.classes or c in self.idx.external:
                return c
        return None

    def is_model(self, fqn):
        return (fqn in self.idx.classes or fqn in self.idx.external) and self.idx.is_ar(fqn)

    def table(self, fqn):
        t = self.idx.table_of(fqn)
        return t if t in self.tables else None

    def typ(self, n, scopes, unit):
        """Model class an expression is typed to by the text of the unit, or None."""
        t = n.type
        if t in ("constant", "scope_resolution"):
            f = self.const(G.txt(n), scopes)
            return f if f and self.is_model(f) else None
        if t == "self":
            return scopes[-1][0] if scopes and self.is_model(scopes[-1][0]) else None
        if t in ("identifier", "instance_variable"):
            return unit["env"].get(G.txt(n))
        if t == "parenthesized_statements":
            inner = [c for c in n.children if c.is_named]
            return self.typ(inner[0], scopes, unit) if len(inner) == 1 else None
        if t == "call" and n.child_by_field_name("receiver") is not None:
            r, m = n.child_by_field_name("receiver"), G.txt(n.child_by_field_name("method"))
            if m == "class" and r.type == "self":
                return self.typ(r, scopes, unit)
            if m in KEEP or m in QUERY:
                return self.typ(r, scopes, unit)
        return None

    def module(self, path):
        m = self.module_of(path)
        return None if m == self.residual else m

    # ---- walk -----------------------------------------------------------
    def scan(self, path, text):
        self.files += 1
        root = G.parse(text).root_node
        begins, bodies = [], []
        stack = [root]
        while stack:  # heredoc bodies follow their openings in document order
            n = stack.pop()
            (begins if n.type == "heredoc_beginning" else bodies if n.type == "heredoc_body"
             else []).append(n)
            stack.extend(reversed(n.children))
        self.heredoc = {b.start_byte: bodies[i] for i, b in enumerate(begins) if i < len(bodies)}
        self.path = path
        self.walk(root, [], {"env": {}, "locals": set(), "key": None}, False)

    def walk(self, n, scopes, unit, single):
        t = n.type
        skip = None
        if t in ("class", "module") and n.is_named:  # not the keyword token
            fqn = G.qualify(G.txt(n.child_by_field_name("name")), [s for s, _ in scopes])
            body = n.child_by_field_name("body")
            for c in (body.children if body is not None else []):
                self.walk(c, scopes + [(fqn, t)], {"env": {}, "locals": set(), "key": None}, False)
            return
        if t in ("alias", "undef", "method_parameters", "block_parameters", "lambda_parameters"):
            unit["locals"] |= set(re.findall(r"\w+[!?]?", G.txt(n)))
            return
        if t == "singleton_class":
            single = True
        elif t in ("method", "singleton_method"):
            skip = n.child_by_field_name("name")
            unit = {"env": {}, "locals": set(),
                    "key": (scopes[-1][0], G.txt(skip), single or t == "singleton_method")
                    if scopes else None}
        elif t == "call":
            skip = n.child_by_field_name("method")
            self.call(n, scopes, unit)
        elif t == "identifier" and G.txt(n) in WRITE:
            self.implicit_write(n, G.txt(n), scopes, unit)
        for c in n.children:
            if skip is None or (c.start_byte, c.end_byte) != (skip.start_byte, skip.end_byte):
                self.walk(c, scopes, unit, single)
        if t in ("assignment", "operator_assignment"):
            left, right = n.child_by_field_name("left"), n.child_by_field_name("right")
            if left is not None and right is not None and \
                    left.type in ("identifier", "instance_variable"):
                f = self.typ(right, scopes, unit)
                unit["locals"].add(G.txt(left))
                if f:
                    unit["env"][G.txt(left)] = f
                elif t == "assignment":
                    unit["env"].pop(G.txt(left), None)

    def call(self, n, scopes, unit):
        r, meth = n.child_by_field_name("receiver"), n.child_by_field_name("method")
        if meth is None:
            return
        m, at = G.txt(meth), line(meth)
        if m in ASSOC:
            self.association(n, m, r, scopes)
        elif m in EXEC and named_args(n):
            self.raw(n, m, r, at, unit)
        elif r is None:
            if m in WRITE:
                self.implicit_write(meth, m, scopes, unit)
        else:
            if m in QUERY:
                self_class = r.type == "call" and r.child_by_field_name("receiver") is not None \
                    and r.child_by_field_name("receiver").type == "self" \
                    and G.txt(r.child_by_field_name("method")) == "class"
                f = self.typ(r, scopes, unit) if r.type in ("constant", "scope_resolution") \
                    or self_class else None
                if f:
                    self.site(self.query, f, at, "orm", listed=m in LISTED_QUERY)
                elif DYNAMIC_CLASS.fullmatch(G.txt(
                        (r.child_by_field_name("method") if r.type == "call" else None) or r)):
                    self.unresolved_query += 1  # a class held in a variable or returned by a call
            if m in UNLISTED_WRITE and self.typ(r, scopes, unit):
                self.unlisted_write += 1
            if m in WRITE:
                f = self.typ(r, scopes, unit)
                if f:
                    self.site(self.write, f, at, "orm", unit=unit, name=m)
                elif r.type in ("constant", "scope_resolution"):
                    pass  # a constant that is not a model: not a data-layer receiver
                elif m == "delete" and named_args(n):
                    pass  # delete(key) on an untyped receiver is a collection call
                else:
                    self.unresolved_write += 1
                    self.unresolved_write_sure += m in WRITE_SURE
            # one hop: Const.method(...) and Const.new(...).method(...)
            if m not in WRITE and not m in QUERY and m != "new":
                inst = r.type == "call" and G.txt(r.child_by_field_name("method") or r) == "new"
                c = r.child_by_field_name("receiver") if inst else r
                if c is not None and c.type in ("constant", "scope_resolution"):
                    f = self.const(G.txt(c), scopes)
                    if f:
                        self.calls.append((self.path, at, (f, m, not inst)))

    def site(self, store, fqn, at, kind, unit=None, name=None, listed=False):
        t = self.table(fqn)
        if store is self.query:
            if t:
                store.add((self.path, at, t, kind))
                self.listed_query += listed
            else:
                self.unresolved_query += 1
        elif t:
            self.add_write(t, at, kind, unit)
        else:
            self.unresolved_write += 1
            self.unresolved_write_sure += name in WRITE_SURE

    def add_write(self, table, at, kind, unit):
        self.write.add((self.path, at, table, kind, 0))
        if unit and unit["key"]:
            self.unit_writes.setdefault(unit["key"], set()).add((table, kind))

    def implicit_write(self, n, m, scopes, unit):
        if m in unit["locals"] or not scopes:
            return
        fqn, kind = scopes[-1]
        if self.is_model(fqn):
            self.site(self.write, fqn, line(n), "orm", unit=unit, name=m)
        elif kind == "module" and unit["key"]:  # a concern: the including class is not named
            self.unresolved_write += 1
            self.unresolved_write_sure += m in WRITE_SURE

    # ---- raw SQL --------------------------------------------------------
    def sql_text(self, n):
        t = n.type
        if t in ("string", "heredoc_body"):
            return "".join(G.txt(c) if c.type in ("string_content", "heredoc_content")
                           else "\0" if c.type == "interpolation" else " "
                           for c in n.children if c.is_named)
        if t == "heredoc_beginning":
            body = self.heredoc.get(n.start_byte)
            return self.sql_text(body) if body is not None else None
        if t == "call" and n.child_by_field_name("receiver") is not None and \
                G.txt(n.child_by_field_name("method")) in STRING_WRAP:
            return self.sql_text(n.child_by_field_name("receiver"))
        if t == "binary" and G.txt(n.child_by_field_name("operator")) == "+":
            parts = [self.sql_text(n.child_by_field_name(s)) for s in ("left", "right")]
            return None if parts == [None, None] else " ".join("\0" if p is None else p for p in parts)
        if t in ("array", "parenthesized_statements"):
            inner = [c for c in n.children if c.is_named]
            return self.sql_text(inner[0]) if inner else None
        return None

    def raw(self, n, m, r, at, unit):
        text = self.sql_text(named_args(n)[0])
        if text is None:
            if m in EXEC_SURE or (r is not None and "connection" in G.txt(r)):
                self.unresolved_query += 1  # the statement is not a literal at the call
            return
        for kw, ident in SQL.findall(text):
            writes = kw.lower().split()[0] in ("delete", "insert", "into", "update")
            name = ident.lstrip('`"[').lower().removeprefix("public.")
            if ident == "\0":  # interpolated table name
                if writes:
                    self.unresolved_write += 1
                else:
                    self.unresolved_query += 1
            elif name in self.tables:
                if writes:
                    self.add_write(name, at, "raw", unit)
                else:
                    self.query.add((self.path, at, name, "raw"))

    # ---- associations ---------------------------------------------------
    def association(self, n, m, r, scopes):
        bump = lambda k: self.skipped.__setitem__(k, self.skipped.get(k, 0) + 1)  # noqa: E731
        if r is not None:
            return bump("declared on a receiver (patch, class_eval, with_options)")
        if not scopes or not self.is_model(scopes[-1][0]):
            if scopes and scopes[-1][1] == "module":
                bump("declared in a module (concern); the including class is not named")
            return  # a class that is not a model: another DSL of the same name
        args = named_args(n)
        name = G.literal(args[0]) if args else None
        if not name:
            return bump("association name is not a literal")
        self.assocs[(scopes[-1][0], name)] = {
            "kind": m, "name": name, "opts": options(n), "file": self.path, "line": line(n)}

    def find_assoc(self, fqn, name):
        seen = set()
        while fqn and fqn not in seen:
            if (fqn, name) in self.assocs:
                return fqn, self.assocs[(fqn, name)]
            seen.add(fqn)
            fqn = self.idx.resolve_super(fqn) if fqn in self.idx.classes else None
        return None

    def lookup(self, name, fqn, exact):
        """ActiveRecord compute_type: the name seen from the nesting of the class."""
        parts = [] if name.startswith("::") else fqn.split("::")
        pool = {c if exact else c.lower(): c for c in list(self.idx.classes) + list(self.idx.external)}
        for i in range(len(parts), -1, -1):
            c = "::".join(parts[:i] + [name.lstrip(":")])
            c = pool.get(c if exact else c.lower())
            if c and self.is_model(c):
                return c
        return None

    def target(self, fqn, a, depth=0):
        """Model class an association points at, 'poly', or None (not resolved)."""
        o, inf = a["opts"], self.idx.inf
        if o.get("polymorphic", ("", ""))[1] == "true" or "as" in o:
            return "poly"
        if "class_name" in o:
            lit, src = o["class_name"]
            m = re.fullmatch(r"((?:::)?[\w:]+)\.(?:name|to_s)", src)
            lit = lit or (m.group(1) if m else None)
            return self.lookup(lit, fqn, True) if lit else None
        if "through" in o:
            if "source_type" in o:
                return self.lookup(o["source_type"][0] or "\0", "", True)
            via = o["through"][0] and self.find_assoc(fqn, o["through"][0])
            mid = via and depth < 4 and self.target(via[0], via[1], depth + 1)
            if not mid or mid == "poly":
                return None
            s = o.get("source", (a["name"],))[0] or a["name"]
            for cand in (s, inf.singularize(s), inf.pluralize(s)):
                src = self.find_assoc(mid, cand)
                if src:
                    t = self.target(src[0], src[1], depth + 1)
                    return None if t == "poly" else t
            return None
        base = a["name"] if a["kind"] in ("belongs_to", "has_one") else inf.singularize(a["name"])
        camel = "::".join("".join(w.capitalize() for w in p.split("_")) for p in base.split("/"))
        return self.lookup(camel, fqn, False)

    def links(self, fks):
        """fks: {(from, to): (file, line)} -> link rows (constraints, then associations)."""
        bump = lambda k: self.skipped.__setitem__(k, self.skipped.get(k, 0) + 1)  # noqa: E731
        out, pairs = [], set()
        for (a, b), (f, ln) in fks.items():
            if a in self.tables and b in self.tables:
                pairs.add(frozenset((a, b)))
                out.append({"from_table": a, "to_table": b, "level": "fk",
                            "polymorphic": False, "file": f, "line": ln})
        for (fqn, _), a in self.assocs.items():
            src, tgt = self.table(fqn), self.target(fqn, a)
            if not src:
                bump("declaring class has no table in the table list")
            elif tgt == "poly":
                out.append({"from_table": src, "to_table": None, "level": "association-only",
                            "polymorphic": True, "file": a["file"], "line": a["line"]})
            elif not tgt:
                bump("target class not resolved")
            elif not self.table(tgt):
                bump("target class has no table in the table list")
            else:
                dst = self.table(tgt)
                out.append({"from_table": src, "to_table": dst, "polymorphic": False,
                            "level": "fk" if frozenset((src, dst)) in pairs else "association-only",
                            "file": a["file"], "line": a["line"]})
        return sorted(out, key=lambda x: (x["file"], x["line"], x["from_table"], x["to_table"] or ""))

    def hop(self):
        for path, at, key in self.calls:
            for table, kind in self.unit_writes.get(key, ()):
                self.write.add((path, at, table, kind, 1))


# --------------------------------------------------------------------------
# Repository setup (same reading as the gate) and extraction
# --------------------------------------------------------------------------
class Tree:
    """A plain directory read in place of the clone (mutation check)."""

    def __init__(self, root, like):
        self.root, self.sha, self.full_name, self.head_verified = root, like.sha, like.full_name, False
        self.files = sorted(os.path.relpath(os.path.join(d, f), root)
                            for d, dirs, fs in os.walk(root) for f in fs
                            if ".git" not in os.path.relpath(d, root).split(os.sep))
        self.fileset = set(self.files)

    def read(self, path):
        with open(os.path.join(self.root, path), "rb") as f:
            return f.read().decode("utf-8", "replace")


def setup(name, stage=None, tree=None):
    ad = G.ADAPTERS[name]
    if ad.get("staged"):
        branch, sha = next(ln.split()[:2] for ln in open(f"data/raw/{name}/stages.txt")
                           if ln.split("-")[0] == stage)
        repo = G.Repo(name, (ad["staged"], sha))
        mm = json.load(open(f"data/module-maps/{name}-{stage}.json"))
        out = f"data/raw/{name}/{stage}/smells"
    else:
        repo = G.Repo(name)
        mm = json.load(open(f"data/module-maps/{name}.json"))
        out = f"data/raw/{name}/smells"
    if tree:
        repo = Tree(tree, repo)
    gate = json.load(open(f"{out}/gate.json"))
    if gate["sha"] != repo.sha:
        raise SystemExit("gate.json was computed at another SHA")
    # inflection rules and model index, built as scripts/smells_gate_rails.py builds them
    inf = G.Inflector()
    for f in sorted(f for f in repo.files if f.endswith(".rb") and "/config/" in "/" + f
                    and "inflections" in os.path.basename(f) and not G.is_test_or_vendor(f)):
        inf.load_ruby(repo.read(f))
    idx = G.ModelIndex(inf, ad.get("external_bases", {}), ad.get("super_aliases", {}))
    idx.overrides = dict(ad.get("table_overrides", {}))
    pre = re.compile(r"^\s*(class|module)\s|isolate_namespace", re.M)
    texts = {}
    for f in repo.files:
        if not f.endswith((".rb", ".rake")) or G.is_test_or_vendor(f) \
                or MIGRATION.search(f) or SCHEMA_DUMP.search(f):
            continue
        texts[f] = repo.read(f)
        if f.endswith(".rb") and not re.search(r"(^|/)db/", f) and pre.search(texts[f]) \
                and not any(s in f for s in ad["model_skip"]):
            idx.add_file(f, texts[f])
    return ad, repo, mm, gate, idx, texts, out


def extract(name, stage=None, tree=None):
    ad, repo, mm, gate, idx, texts, out = setup(name, stage, tree)
    tables = [t["table"] for t in gate["table_ownership"]["tables"]]
    sc = Scanner(idx, tables, frozen_matcher(name, mm), mm.get("residual"))
    for f in sorted(texts):
        sc.scan(f, texts[f])
    sc.hop()
    kind = ad["schema"][0]
    if kind == "migrations":
        fks, fk_dynamic = fks_migrations(repo, idx.inf)
        fk_source = "migrations replayed by file name (no schema dump is kept)"
    elif kind.startswith("schema.rb"):
        fks, fk_dynamic = {}, 0
        for f in sorted(f for f in repo.files if SCHEMA_DUMP.fullmatch(f)):
            fks.update(fks_schema_rb(f, repo.read(f)))
        fk_source = "schema dump"
    else:
        raise SystemExit(f"foreign keys of a {kind} dump are not read by this script")
    links = sc.links(fks)
    q = [{"file": f, "line": ln, "module": sc.module(f), "table": t, "kind": k}
         for f, ln, t, k in sorted(sc.query)]
    w = [{"file": f, "line": ln, "module": sc.module(f), "table": t, "kind": k, "hop": h}
         for f, ln, t, k, h in sorted(sc.write)]
    n = lambda rows, **kv: sum(all(r[k] == v for k, v in kv.items()) for r in rows)  # noqa: E731
    in_db = lambda rows: sum(bool(re.search(r"(^|/)db/", r["file"])) for r in rows)  # noqa: E731
    counts = {
        "files_scanned": sc.files, "tables": len(tables),
        "links": len(links), "links_fk": n(links, level="fk"),
        "links_association_only": n(links, level="association-only", polymorphic=False),
        "links_polymorphic": n(links, polymorphic=True),
        "foreign_keys_read": len(fks), "foreign_keys_non_literal": fk_dynamic,
        "association_declarations": len(sc.assocs),
        "association_declarations_without_link": dict(sorted(sc.skipped.items())),
        "query_sites": len(q), "query_sites_orm": n(q, kind="orm"), "query_sites_raw": n(q, kind="raw"),
        "query_sites_orm_listed_methods": sc.listed_query,
        "query_sites_in_named_module": sum(r["module"] is not None for r in q),
        "query_sites_under_db": in_db(q),
        "unresolved_query_sites": sc.unresolved_query,
        "write_sites": len(w), "write_sites_hop0": n(w, hop=0), "write_sites_hop1": n(w, hop=1),
        "write_sites_raw": n(w, kind="raw"),
        "write_sites_in_named_module": sum(r["module"] is not None for r in w),
        "write_sites_under_db": in_db(w),
        "unresolved_write_sites": sc.unresolved_write,
        "unresolved_write_sites_activerecord_only_names": sc.unresolved_write_sure,
        "typed_calls_to_write_methods_not_in_rulebook": sc.unlisted_write,
    }
    caveats = [
        "Files read: every .rb and .rake file of the tree outside test and vendor directories "
        "(the segments of scripts/smells_gate_rails.py), outside db/*migrate/ and the schema "
        "dumps. Seed and sample-data scripts under db/ are not migrations and are read; "
        f"{counts['query_sites_under_db']} query sites and {counts['write_sites_under_db']} write "
        "sites sit under a db/ directory. Templates (.erb, .haml, .rabl, .jbuilder) are not read.",
        "Constants are resolved from the nesting of the innermost class or module to a class of "
        "the model index of the gate script; a subclass under single-table inheritance gives the "
        "table of its base class. A model whose table is not in the table list gives an "
        "unresolved site.",
        "Query site: a model constant (or self.class inside a model class) directly followed by "
        "a finder or relation method, one site per constant. The rulebook names where, find, "
        "find_by, joins, includes, pluck, exists?, count; it was read as examples of 'a finder or "
        "relation method', and the other methods of ActiveRecord::Querying are matched too. "
        f"{counts['query_sites_orm_listed_methods']} of {counts['query_sites_orm']} ORM query sites "
        "use one of the eight named methods. A call that starts with a scope, an implicit "
        "receiver inside the model (where(...) in a class method or scope body), an association "
        "traversal, and the tables named by joins/includes arguments are not sites. "
        "find_or_create_by and its family are query sites only. A dynamic finder "
        "(find_by_<attribute>) is not matched, because a class method of the same shape cannot "
        "be told apart from it.",
        "Unresolved query site: a model constant whose table is not known, a finder on a "
        "receiver that ends in constantize, klass, class or *_class, an interpolated table name "
        "in a raw SQL literal, and an execution call whose statement is not a literal at the call.",
        "Write site: the fifteen methods of the rulebook. 'Typed receiver' was read, for a "
        "language without type declarations, as: a model constant through relation and finder "
        "methods (Model.where(...).update_all, Model.find(id).destroy, Model.new(...).save); self "
        "or the implicit receiver inside the body of a model class (callbacks included); a local "
        "or instance variable assigned in the same unit from such a chain (the last assignment in "
        "source order, branches not separated). Every other explicit receiver is unresolved, "
        "except a constant that is not a model and delete(argument) on an untyped receiver "
        "(a collection call). The unresolved write count is an upper bound: update, delete, "
        "create, save, destroy and touch also exist on hashes, files and service objects; "
        f"{counts['unresolved_write_sites_activerecord_only_names']} of "
        f"{counts['unresolved_write_sites']} unresolved write sites use a name that only "
        "ActiveRecord defines. Methods that write and are not in the list of the rulebook "
        "(destroy!, update_column, update_columns, update_attribute, insert, upsert, toggle!, "
        "decrement!, find_or_create_by, create_or_find_by, first_or_create) are not write sites; "
        f"{counts['typed_calls_to_write_methods_not_in_rulebook']} such calls have a typed "
        "receiver. An implicit write in a module (concern) is unresolved; in a class "
        "that is not a model it is not a site.",
        "One hop is implemented for writes: a call Const.method(...) or Const.new(...).method(...) "
        "whose callee is a method written with def in the body of that class or module "
        "(def self.x or class << self for the first form) takes the resolved hop-0 write sites of "
        "the callee, at the line of the call, with hop 1. Inherited methods, methods made "
        "module-level by extend self or module_function, calls on self and calls on variables are "
        "not followed.",
        "Raw SQL literal: the first argument of execute, exec_query, exec_update, exec_delete, "
        "exec_insert, select_all, select_one, select_rows, select_value, select_values, "
        "find_by_sql, count_by_sql, when it is a string, a heredoc, a concatenation with +, or "
        "the first element of an array. Identifiers after FROM and JOIN give query sites; after "
        "INTO, UPDATE and DELETE FROM they give write sites. Only the first table of a "
        "comma-separated FROM list is read. SQL fragments passed to where, joins, order, "
        "Arel.sql and similar builders are not execution calls and are not read.",
        "Link: one row per association declaration written without a receiver in the body of a "
        "model class, and one row per foreign key. Target: class_name (a literal, or "
        "Constant.name / Constant.to_s) or the inflected name, looked up from the nesting of the "
        "declaring class as ActiveRecord does. A through association is resolved through the "
        "declarations of the through class (source or the association name) and links the two "
        "entity tables. has_and_belongs_to_many links the two entity tables. An association is "
        "'fk' when a foreign key exists between its two tables in either direction, so a "
        "many-to-many link is 'association-only' even where its join table carries foreign keys "
        "(those constraints are rows of their own).",
        "Polymorphic: belongs_to with polymorphic: true and the has_one / has_many side declared "
        "with as: are both emitted with polymorphic true and no target table.",
        f"Foreign keys: {fk_source}. In a dump: add_foreign_key lines. In migrations: "
        "add_foreign_key, remove_foreign_key, t.references / t.belongs_to / add_reference with "
        "foreign_key: true or foreign_key: {to_table:}, t.foreign_key, replayed with drop_table "
        f"and rename_table; `down` bodies are skipped. {fk_dynamic} foreign-key calls name a "
        "table with a non-literal expression and are not read. Foreign keys created by SQL text "
        "are not read.",
        "Association declarations that give no link: "
        + ("; ".join(f"{k}: {v}" for k, v in sorted(sc.skipped.items())) or "none") + ".",
    ]
    data = {"repo": repo.full_name, **({"stage": gate["stage"]} if "stage" in gate else {}),
            "sha": repo.sha, "data_layer": "ActiveRecord", "residual": mm.get("residual"),
            "links": links, "query_sites": q, "unresolved_query_sites": sc.unresolved_query,
            "write_sites": w, "unresolved_write_sites": sc.unresolved_write,
            "counts": counts, "script": SCRIPT, "caveats": caveats}
    return data, out, (idx, gate, sc)


def run(name, stage=None):
    data, out, _ = extract(name, stage)
    with open(f"{out}/data.json", "w") as fh:
        json.dump(data, fh, indent=1)
        fh.write("\n")
    print(json.dumps(data["counts"]))


# --------------------------------------------------------------------------
# Mutation check
# --------------------------------------------------------------------------
def mutate(name, stage, src, dst):
    here = os.path.abspath(".")
    for d in (src, dst):
        if os.path.commonpath([here, os.path.abspath(d)]) == here:
            raise SystemExit("the mutation trees must live outside the repository")
    base, _, (idx, gate, sc) = extract(name, stage, src)
    rows = [t for t in gate["table_ownership"]["tables"] if t["status"] == "named"]
    cls = {t: v[0][1] for t, v in idx.owners().items()}  # table -> model class
    linked = {frozenset((ln["from_table"], ln["to_table"])) for ln in base["links"]}
    # first (own table, foreign table) pair in table order, both with a model class, not yet
    # linked, where a new file next to the model of the own table falls in the owning module
    pick = next(((a, b) for a in rows for b in rows
                 if a["module"] != b["module"] and a["table"] in cls and b["table"] in cls
                 and a["model_file"] and frozenset((a["table"], b["table"])) not in linked
                 and sc.module(os.path.join(os.path.dirname(a["model_file"]), "x.rb")) == a["module"]),
                None)
    if not pick:
        raise SystemExit("no pair of tables with two owners to inject into")
    a, b = pick
    folder, mod, tb, kb = os.path.dirname(a["model_file"]), a["module"], b["table"], "::" + cls[b["table"]]
    files = {
        "smell_mutation_association.rb":
            f"class {cls[a['table']]}\n  belongs_to :smell_mutation_target, class_name: \"{kb}\", optional: true\nend\n",
        "smell_mutation_raw_query.rb":
            "module SmellMutationRawQuery\n  def self.call\n"
            f"    ActiveRecord::Base.connection.execute(\"SELECT id FROM {tb}\")\n  end\nend\n",
        "smell_mutation_orm_query.rb":
            f"module SmellMutationOrmQuery\n  def self.call\n    {kb}.where(id: 1).count\n  end\nend\n",
        "smell_mutation_write.rb":
            f"module SmellMutationWrite\n  def self.call\n    {kb}.where(id: 1).update_all(id: 1)\n  end\nend\n",
    }
    shutil.copytree(src, dst, symlinks=True)
    for f, text in files.items():
        with open(os.path.join(dst, folder, f), "x") as fh:
            fh.write(text)
    p = lambda f: os.path.join(folder, f)  # noqa: E731
    expected = {
        "DC4 cross-owner association": ("links", {
            "from_table": a["table"], "to_table": tb, "level": "association-only",
            "polymorphic": False, "file": p("smell_mutation_association.rb"), "line": 2}),
        "DC1 cross-owner raw SQL query": ("query_sites", {
            "file": p("smell_mutation_raw_query.rb"), "line": 3, "module": mod, "table": tb, "kind": "raw"}),
        "DC1 cross-owner ORM query": ("query_sites", {
            "file": p("smell_mutation_orm_query.rb"), "line": 3, "module": mod, "table": tb, "kind": "orm"}),
        "DC5 write to a table of another owner": ("write_sites", {
            "file": p("smell_mutation_write.rb"), "line": 3, "module": mod, "table": tb, "kind": "orm", "hop": 0}),
    }
    mutated = extract(name, stage, dst)[0]
    key = lambda r: json.dumps(r, sort_keys=True)  # noqa: E731
    ok, new = True, 0
    for label, (field, row) in expected.items():
        hit = row in mutated[field] and row not in base[field]
        ok &= hit
        print(f"{'detected' if hit else 'MISSED  '}  {label}: {key(row)}")
    for field in ("links", "query_sites", "write_sites"):
        new += len({key(r) for r in mutated[field]} ^ {key(r) for r in base[field]})
    # the write file also holds one ORM query site (the constant followed by where)
    extra = new - len(expected) - 1
    print(f"injected into module {mod} ({folder}); owner of {tb}: {b['module']}; "
          f"other differences between the two runs: {extra}")
    if not ok or extra:
        raise SystemExit(1)


# --------------------------------------------------------------------------
def selftest():
    idx = G.ModelIndex(G.Inflector(), {})
    src = {
        "app/models/application_record.rb":
            "class ApplicationRecord < ActiveRecord::Base\n self.abstract_class = true\nend",
        "sales/app/models/order.rb":
            "class Order < ApplicationRecord\n belongs_to :user\n has_many :items\n"
            " has_many :notes, as: :notable\n has_many :tags, through: :items\n"
            " def close!\n  update!(state: 1)\n  touch\n end\nend",
        "sales/app/models/item.rb":
            "class Item < ApplicationRecord\n belongs_to :order\n belongs_to :tag, class_name: '::Tag'\nend",
        "identity/app/models/user.rb": "class User < ApplicationRecord\nend",
        "identity/app/models/tag.rb": "class Tag < ApplicationRecord\nend",
        "identity/app/services/signup.rb":
            "class Signup\n def self.call(p)\n  u = User.new(p)\n  u.save!\n  p.delete(:x)\n  p.update(a: 1)\n"
            "  Order.where(user_id: 1).count\n  Order.recent.count\n  model_class.find(1)\n end\nend",
        "sales/app/services/report.rb":
            "module Report\n def self.rows\n  ActiveRecord::Base.connection.select_all(<<~SQL.squish)\n"
            "   SELECT * FROM orders JOIN \"users\" ON 1 = 1 JOIN #{t} x ON 1 = 1\n  SQL\n end\n"
            " def self.purge\n  Order.connection.execute('DELETE FROM users WHERE ' + cond)\n end\n"
            " def self.go\n  Signup.call({})\n  Order.where(id: 1).update_all(state: 2)\n end\nend",
    }
    for f, text in src.items():
        idx.add_file(f, text)
    sc = Scanner(idx, ["orders", "items", "users", "tags"], lambda f: f.split("/")[0], None)
    for f, text in sorted(src.items()):
        sc.scan(f, text)
    sc.hop()
    fks = fks_schema_rb("db/schema.rb", 'x\n  add_foreign_key "items", "orders"\n')
    assert fks == {("items", "orders"): ("db/schema.rb", 2)}, fks
    links = {(x["from_table"], x["to_table"], x["level"], x["polymorphic"]) for x in sc.links(fks)}
    assert links == {
        ("items", "orders", "fk", False),               # the constraint itself
        ("items", "orders", "fk", False),               # belongs_to :order
        ("orders", "items", "fk", False),               # has_many :items, same pair
        ("orders", "users", "association-only", False),  # belongs_to :user
        ("items", "tags", "association-only", False),    # class_name
        ("orders", "tags", "association-only", False),   # through :items
        ("orders", None, "association-only", True)}, links
    assert sc.query == {
        ("identity/app/services/signup.rb", 7, "orders", "orm"),
        ("sales/app/services/report.rb", 3, "orders", "raw"),
        ("sales/app/services/report.rb", 3, "users", "raw"),
        ("sales/app/services/report.rb", 12, "orders", "orm")}, sc.query
    assert sc.unresolved_query == 2, sc.unresolved_query  # model_class.find, JOIN #{t}
    assert sc.write == {
        ("sales/app/models/order.rb", 7, "orders", "orm", 0),         # implicit self
        ("sales/app/models/order.rb", 8, "orders", "orm", 0),         # bare identifier
        ("identity/app/services/signup.rb", 4, "users", "orm", 0),    # typed local
        ("sales/app/services/report.rb", 8, "users", "raw", 0),       # DELETE FROM, concatenated
        ("sales/app/services/report.rb", 11, "users", "orm", 1),      # one hop into Signup.call
        ("sales/app/services/report.rb", 12, "orders", "orm", 0)}, sc.write
    assert sc.unresolved_write == 1, sc.unresolved_write  # p.update(a: 1); p.delete(:x) is not a site
    # migrations: references with a constraint, a removed key, a renamed table, a down body
    class Fake:
        src = {"db/migrate/1_a.rb": "class A < ActiveRecord::Migration[7.0]\n def change\n"
                                    "  create_table :items do |t|\n   t.references :order, foreign_key: true\n"
                                    "   t.references :owner, foreign_key: { to_table: :users }\n"
                                    "   t.references :plain\n  end\n  add_foreign_key :tags, :users\n end\nend",
               "db/migrate/2_b.rb": "class B < ActiveRecord::Migration[7.0]\n def up\n"
                                    "  remove_foreign_key :tags, :users\n  rename_table :users, :people\n"
                                    "  add_reference :tags, :item, foreign_key: true\n end\n"
                                    " def down\n  add_foreign_key :tags, :orders\n end\nend"}
        files, read = list(src), src.get
    got, dyn = fks_migrations(Fake, G.Inflector())
    assert got == {("items", "orders"): ("db/migrate/1_a.rb", 4),
                   ("items", "people"): ("db/migrate/1_a.rb", 5),
                   ("tags", "items"): ("db/migrate/2_b.rb", 5)} and dyn == 0, (got, dyn)
    print("selftest ok")


if __name__ == "__main__":
    sys.setrecursionlimit(20000)
    a = sys.argv[1:]
    if a == ["--selftest"]:
        selftest()
    elif "--mutate" in a and len(a) - a.index("--mutate") == 3 and a.index("--mutate") in (1, 2) \
            and a[0] in G.ADAPTERS:
        i = a.index("--mutate")
        mutate(a[0], a[1] if i == 2 else None, a[i + 1], a[i + 2])
    elif a and a[0] in G.ADAPTERS and len(a) == 1 + bool(G.ADAPTERS[a[0]].get("staged")):
        run(*a)
    else:
        raise SystemExit(f"usage: python3.13 {SCRIPT} <repo> [stage] [--mutate <src-dir> <dst-dir>] | --selftest")
