#!/usr/bin/env python3
"""Data-family extractor (instrument I5: links, query sites, write sites) for
the .NET and Elixir repositories of the smell study: Entity Framework Core,
YesSql index tables, and Ecto.

Implements analysis/SMELL-RULEBOOKS.md Part 3 (Common terms, the three rows of
"I5 by data layer", DC4, DC1, DC5). Writes the data.json contract described in
scripts/smells_data.py; that script computes the rates. Adapter configuration,
module matcher, table list, and the Entity Framework mapping reader come from
scripts/smells_gate_dotnet_elixir.py and its gate.json. The clone is only read
(git ls-tree, git show, git grep, git archive).

Usage (from the repository root):
  python3.13 scripts/smells_data_dotnet_elixir.py <repo> [stage]
  python3.13 scripts/smells_data_dotnet_elixir.py --mutate <src-dir> <dst-dir>
  python3.13 scripts/smells_data_dotnet_elixir.py --selftest
<repo> is a key of the gate adapters; a staged reference takes its stage
number (evolutionary-architecture 4). Output: data/raw/<repo>/smells/data.json
(staged: next to that stage's gate.json).

--mutate copies the pinned tree of workdir clone <src-dir> to <dst-dir>, adds
one new file with one known violation per detector inside an existing named
module, runs the extractor on the pinned tree and on the copy, and prints only
the comparison of the injected sites (instrument check, not recall).
"""
import json
import os
import re
import subprocess
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smells_gate_dotnet_elixir as gate  # noqa: E402
from tree_sitter_language_pack import get_parser  # noqa: E402

sys.setrecursionlimit(10000)
SCRIPT = "scripts/smells_data_dotnet_elixir.py"
LAYER = {"dotnet-efcore": "Entity Framework Core", "dotnet-yessql": "YesSql index tables",
         "elixir": "Ecto"}
PH = "\x00"  # stands for an interpolated or unreadable piece of a SQL text
CS, EX = get_parser("csharp"), get_parser("elixir")


# ---------------------------------------------------------------------------
# Source trees: the pinned tree through git, a directory (mutated copy), or a
# dict (selftest).
# ---------------------------------------------------------------------------
class Src:
    def __init__(self, files, read):
        self.files, self.read = sorted(files), read


def git_src(clone, sha):
    return Src(gate.git(clone, "ls-tree", "-r", "--name-only", sha).splitlines(),
               lambda p: gate.show(clone, sha, p))


def dir_src(root):
    files = [os.path.relpath(os.path.join(d, f), root) for d, _, fs in os.walk(root) for f in fs]

    def read(p):
        with open(os.path.join(root, p), encoding="utf-8", errors="replace") as fh:
            return fh.read().lstrip("﻿")
    return Src(files, read)


SKIP_DIR = re.compile(r"(?i)^(tests?|specs?|(data_?)?migrations?|node_modules|vendor|deps|obj|bin|wwwroot)$")
SKIP_CAMEL = re.compile(r"(?:^|[._-]|(?<=[a-z0-9]))Tests?(?:$|[._-]|(?=[A-Z]))")
SKIP_FILE = re.compile(r"(?:Tests?|Migrations?|ModelSnapshot|\.Designer|\.g|\.generated)\.cs$"
                       r"|_test\.exs?$|(?:^|/)data_migration\.ex$")


def skipped(path):
    """Common terms: tests, generated or vendored code, and migrations."""
    *dirs, _ = path.split("/")
    return bool(SKIP_FILE.search(path)) or any(SKIP_DIR.match(d) or SKIP_CAMEL.search(d) for d in dirs)


def line_of(text, pos):
    return text.count("\n", 0, pos) + 1


# ---------------------------------------------------------------------------
# Output: sites and links against the table list of the gate.
# ---------------------------------------------------------------------------
def table_matcher(tables):
    """SQL identifier -> table of the list, or None. Compared in lowercase with
    separators and quoting removed. A schema-qualified identifier needs the
    same schema or a listed name with no literal schema; otherwise the name
    must be unique in the list."""
    idx = []
    for t in tables:
        schema, _, name = t.rpartition(".")
        idx.append((gate.norm(schema) if re.fullmatch(r"\w+", schema) else None, gate.norm(name), t))

    def match(ident):
        parts = [gate.norm(p) for p in ident.split(".")]
        schema, name = (parts[-2] if len(parts) > 1 else None), parts[-1]
        exact = [t for s, n, t in idx if n == name and s is not None and s == schema]
        loose = [t for s, n, t in idx if n == name and (s is None or schema is None)]
        return exact[0] if len(exact) == 1 else loose[0] if len(loose) == 1 else None
    return match


class Out:
    def __init__(self, tables, module_of):
        self.tables, self.match, self.module_of = set(tables), table_matcher(tables), module_of
        self.links, self.q, self.w = [], [], []
        self.uq, self.uw, self.counts = Counter(), Counter(), Counter()

    def site(self, write, f, line, table, kind, reason):
        """One site. A table that is None or not in the list makes it
        unresolved; unresolved sites are counted for named modules only, the
        population of the resolved share."""
        if table in self.tables:
            rec = {"file": f, "line": line, "module": self.module_of(f), "table": table, "kind": kind}
            (self.w if write else self.q).append(dict(rec, hop=0) if write else rec)
        elif self.module_of(f):
            (self.uw if write else self.uq)["not-in-table-list" if table else reason] += 1
        else:
            self.counts["unresolved_sites_outside_named_modules"] += 1

    def link(self, a, b, level, f, line):
        if a in self.tables and b in self.tables:
            self.links.append({"from_table": a, "to_table": b, "level": level,
                               "polymorphic": False, "file": f, "line": line})
        else:
            self.counts["links_with_an_end_outside_the_table_list"] += 1

    def levels(self, fks):
        """An association is `fk` when a constraint joins the same two tables."""
        pairs = {frozenset((ln["from_table"], ln["to_table"])) for ln in fks}
        for ln in self.links:
            if frozenset((ln["from_table"], ln["to_table"])) in pairs:
                ln["level"] = "fk"
        self.links += fks


# ---------------------------------------------------------------------------
# Raw SQL literal (Common terms).
# ---------------------------------------------------------------------------
SQL_TABLE = re.compile(r"(?i)\b(DELETE\s+FROM|INSERT\s+INTO|MERGE\s+INTO|INTO|UPDATE|FROM|JOIN)\s+"
                       r"((?:[\[\"`]?[\w\x00#$]+[\]\"`]?\.)*[\[\"`]?[\w\x00#$]+[\]\"`]?)")
SQL_CTE = re.compile(r"(?i)\b(\w+)\s+AS\s+(?:NOT\s+MATERIALIZED\s+|MATERIALIZED\s+)?\(")
SQL_STOP = {"set", "select", "only", "lateral", "values", "unnest", "skip", "of", "nowait"}


def sql_sites(out, f, line, text, default_write):
    """Sites of one execution call from its SQL text. FROM and JOIN name query
    sites; INTO, UPDATE, and DELETE FROM name write sites."""
    if not re.search(r"[A-Za-z]", text.replace(PH, "")):
        return out.site(default_write, f, line, None, "raw", "no-sql-literal")
    ctes = {c.lower() for c in SQL_CTE.findall(text)}
    seen = set()
    for m in SQL_TABLE.finditer(text):
        ident = re.sub(r"[\[\]\"`]", "", m.group(2))
        before = text[:m.start()].split()
        if (ident.lower() in SQL_STOP | ctes or text[m.end():].lstrip().startswith("(")
                or (m.group(1).upper() == "UPDATE" and before and before[-1].upper() in ("FOR", "KEY", "DO"))):
            continue
        write = m.group(1).upper() not in ("FROM", "JOIN")
        if (write, ident) not in seen:
            seen.add((write, ident))
            if PH in ident:
                out.site(write, f, line, None, "raw", "interpolated-table-name")
            else:
                out.site(write, f, line, out.match(ident) or ident, "raw", "")


# ---------------------------------------------------------------------------
# C#: comments blanked with the syntax tree; raw SQL through the tree.
# ---------------------------------------------------------------------------
RAW_EF = re.compile(r"^(FromSql(Raw|Interpolated)?|ExecuteSql(Raw|Interpolated)?(Async)?|SqlQuery(Raw)?)$")
RAW_DAPPER = re.compile(r"^(Query(First|Single)?(OrDefault)?|QueryMultiple|Execute(Scalar|Reader)?)(Async)?$")
CS_UNIT = {"method_declaration", "constructor_declaration", "local_function_statement",
           "accessor_declaration", "operator_declaration"}
CS_STR = {"string_literal", "verbatim_string_literal", "raw_string_literal"}


def cs_parse(text):
    """(text with comments blanked, one character per byte; invocation nodes;
    source bytes)."""
    b = text.encode()
    buf, calls, stack = bytearray(b), [], [CS.parse(b).root_node]
    while stack:
        n = stack.pop()
        if n.type == "comment":
            for i in range(n.start_byte, n.end_byte):
                if buf[i] != 10:
                    buf[i] = 32
            continue
        if n.type == "invocation_expression":
            calls.append(n)
        stack.extend(n.children)
    return buf.decode("latin-1"), calls, b


def tx(n, b):
    return b[n.start_byte:n.end_byte].decode("utf-8", "replace") if n is not None else ""


def descend(n, types):
    stack = [n]
    while stack:
        c = stack.pop()
        if c.type in types:
            yield c
        stack.extend(reversed(c.children))


def up(n, types):
    while n.parent is not None and n.type not in types:
        n = n.parent
    return n


def cs_sql(n, b, scopes, seen=()):
    """SQL text of an expression: literals as written, concatenation piece by
    piece, a name through its literal assignments in the unit, else in the
    class. Anything else is an unreadable piece."""
    t = n.type
    if t == "argument":
        return cs_sql(n.named_children[-1], b, scopes, seen)
    if t in CS_STR:
        s = tx(n, b)
        if t == "verbatim_string_literal":
            return s[2:-1].replace('""', '"')
        return re.sub(r"\\.", lambda m: '"' if m.group() == '\\"' else " ", s.strip('"'))
    if t == "interpolated_string_expression":
        verbatim = "@" in tx(n, b)[:2]
        return "".join(PH if c.type == "interpolation" else
                       tx(c, b).replace('""', '"') if verbatim else tx(c, b)
                       for c in n.children if c.type in ("interpolation", "string_content", "escape_sequence"))
    if t in ("binary_expression", "parenthesized_expression"):
        return "".join(cs_sql(c, b, scopes, seen) for c in n.named_children)
    if t == "identifier" and tx(n, b) not in seen:
        name = tx(n, b)
        for scope in scopes:
            pieces = []
            for d in descend(scope, {"variable_declarator", "assignment_expression"}):
                kids = d.named_children
                if len(kids) >= 2 and kids[0].type == "identifier" and tx(kids[0], b) == name:
                    pieces.append(cs_sql(kids[-1], b, scopes, seen + (name,)))
            if pieces:
                return " ".join(pieces)
    return PH


def cs_raw(out, f, calls, b, dapper):
    for call in calls:
        fn = call.child_by_field_name("function")
        args = call.child_by_field_name("arguments")
        if fn is None or fn.type != "member_access_expression" or args is None or not args.named_children:
            continue
        name = fn.child_by_field_name("name")
        name = tx(name.named_children[0] if name.type == "generic_name" else name, b)
        if RAW_EF.match(name) or (dapper and RAW_DAPPER.match(name)):
            unit = up(call, CS_UNIT)
            text = cs_sql(args.named_children[0], b, (unit, up(unit, {"class_declaration"})))
            write = name.startswith("Execute") and not re.match("Execute(Scalar|Reader)", name)
            sql_sites(out, f, call.start_point[0] + 1, text, write)


# ---------------------------------------------------------------------------
# Entity Framework Core.
# ---------------------------------------------------------------------------
EF_WRITE = re.compile(r"^(Add(Range)?(Async)?|Update|Remove(Range)?|Execute(Update|Delete)(Async)?)$")
EF_NOT_QUERY = {"Attach", "AttachRange", "Entry", "GetType", "Equals", "ToString", "GetHashCode"}
EF_ACCESS = re.compile(r"\b(\w+)\s*\.\s*([A-Z]\w*)\s*\.\s*([A-Z]\w*)\s*(?:<[^<>()]*>\s*)?\(")
EF_IN = re.compile(r"\bin\s+(\w+)\s*\.\s*([A-Z]\w*)\b(?!\s*[.(<])")
EF_SET = re.compile(r"\b\w+\s*\.\s*Set\s*<\s*([\w.]+)\s*>\s*\(\s*\)(?:\s*\.\s*([A-Z]\w*))?")
EF_CTX_WRITE = re.compile(r"\b(\w+)\s*\.\s*(?:Add(?:Range)?(?:Async)?|Update|Remove(?:Range)?)\s*\(\s*"
                          r"(?:new\s+([\w.]+)|(\w+)\s*[,)])?")
EF_BULK = re.compile(r"\.\s*Execute(?:Update|Delete)(?:Async)?\s*\(")
EF_HAS = re.compile(r"\.\s*Has(?:One|Many)\s*<\s*([\w.]+)\s*>\s*\(")
CS_CLASS = re.compile(r"\b(?:class|interface)\s+(\w+)([^{;]*)")
SNAP_ENTITY = re.compile(r"modelBuilder\.Entity\(\s*\"([^\"]+)\"")
SNAP_TABLE = re.compile(r"\bb(\d*)\.ToTable\(\s*\"([^\"]+)\"(?:\s*,\s*\"([^\"]+)\")?")
SNAP_ONE = re.compile(r"\bb\.HasOne\(\s*\"([^\"]+)\"")
SQL_FK = re.compile(r"(?i)\bREFERENCES\s+((?:[\[\"]?\w+[\]\"]?\.)?[\[\"]?\w+[\]\"]?)")
EF_TOKENS = re.compile(r"DbSet|Context|\.Set<|Sql|Dapper|\.Has(One|Many)<")


def decl_type(code, name, pos):
    """Declared type of a name: the nearest `Type name` before the use (field,
    property, parameter, local), else a `name = ...<Type>()` service lookup or
    `name = new Type`. shortcut: the whole file is searched, not the class; a
    name declared with two types in one file takes the nearest one above."""
    hits = [m for m in re.finditer(r"(?<![\w.])([A-Z][\w.]*(?:<[^;(){}=]*>)?)\??\s+" + re.escape(name)
                                   + r"\b(?!\s*\()", code)]
    before = [m for m in hits if m.start() < pos]
    if hits:
        return (before[-1] if before else hits[0]).group(1)
    m = (re.search(r"\b" + re.escape(name) + r"\s*=\s*[^;]*?\b(?:GetRequiredService|GetService)\s*<\s*([\w.]+)\s*>", code)
         or re.search(r"\b" + re.escape(name) + r"\s*=\s*new\s+([\w.]+)", code))
    return m.group(1) if m else None


def ef_entities(clone, sha, cfg, rows, excludes, module_of):
    """entity short name -> [(table, module of its mapping file, class file)],
    from the mapping reader of the gate joined to the gate's table rows."""
    scope = cfg.get("scope", "")
    hits = sorted(p.split(":", 1)[1] for p in gate.git(
        clone, "grep", "-l", "-E", r"\.ToTable[[:space:]]*\(|DbSet[[:space:]]*<|IEntityTypeConfiguration[[:space:]]*<",
        sha, "--", "*.cs").split("\n") if p)
    files = [f for f in hits if f.startswith(scope) and not gate.is_excluded(f, excludes)]
    mapped = gate.ef_tables(clone, sha, files, module_of)
    by_fold = {k.casefold(): k for k in mapped}
    ents = {}
    for r in rows:
        entity, mfile = mapped.get(by_fold.get(r["table"].casefold()), (None, None))
        if entity:
            ents.setdefault(entity.rpartition(".")[2], []).append(
                (r["table"], module_of(mfile), r.get("entity_class_file") or r.get("model_file")))
    return ents


def ef(src, out, ents, scope, dump, module_of, in_map):
    """Links and sites of an Entity Framework Core tree. module_of is the
    frozen matcher (residual included); in_map says a path is not excluded."""
    def table(entity, f):
        c = ents.get((entity or "").rpartition(".")[2], [])
        if len(c) > 1:
            c = [x for x in c if x[1] == module_of(f)]
        return c[0][0] if len(c) == 1 else None

    cs = [f for f in src.files if f.endswith(".cs") and f.startswith(scope)]
    scan = [f for f in cs if not skipped(f) and in_map(f)]
    out.counts["files_scanned"] = len(scan)

    # Classes that hold DbSet members: class -> [(file, {member: entity}, base names)].
    ctx = {}
    for f in cs:
        text = src.read(f)
        if skipped(f) or "DbSet" not in text:
            continue
        text = gate.CS_COMMENT.sub("", text)
        classes = [(m.start(), m.group(1), re.findall(r"\w+", m.group(2))) for m in CS_CLASS.finditer(text)]
        for m in gate.EF_DBSET.finditer(text):
            owner = [c for c in classes if c[0] < m.start()]
            if owner:
                entry = ctx.setdefault(owner[-1][1], {}).setdefault(f, ({}, owner[-1][2]))
                entry[0][m.group(2)] = m.group(1)
    set_names = {p for v in ctx.values() for members, _ in v.values() for p in members}

    def member(cls, prop, f, depth=0):
        """(entity, declaring file) of a DbSet member of a context class,
        through one level of base classes declared in the repository."""
        files = ctx.get(cls, {})
        pick = next((x for x in files if module_of(x) == module_of(f)), next(iter(files), None))
        if pick is None:
            return None
        members, bases = files[pick]
        if prop in members:
            return members[prop], pick
        return next((r for r in (member(bb, prop, f, 1) for bb in bases if not depth) if r), None)

    tokens = re.compile("|".join([EF_TOKENS.pattern] + sorted(map(re.escape, ctx))))  # cheap filter before parsing
    for f in scan:
        text = src.read(f)
        if not tokens.search(text):
            continue
        code, calls, b = cs_parse(text)
        cs_raw(out, f, calls, b, re.search(r"\busing\s+Dapper\b", code))

        def access(pos, write, tbl, reason):
            out.site(write, f, line_of(code, pos), tbl, "orm", reason)
            if not write and tbl and EF_BULK.search(code[pos:code.find(";", pos) + 1]):
                out.site(True, f, line_of(code, pos), tbl, "orm", reason)

        for m in list(EF_ACCESS.finditer(code)) + list(EF_IN.finditer(code)):
            recv, prop = m.group(1), m.group(2)
            op = m.group(3) if m.re is EF_ACCESS else "Where"
            if prop == "Set" or op in EF_NOT_QUERY:
                continue
            typ = (decl_type(code, recv, m.start()) or "").rpartition(".")[2]
            write = bool(EF_WRITE.match(op))
            if typ in ctx:
                hit = member(typ, prop, f)
                if hit:
                    access(m.start(), write, table(*hit), "entity-not-bound-to-one-table")
                elif prop not in ("Database", "ChangeTracker", "Model"):
                    access(m.start(), write, None, "set-member-not-declared-in-repository")
            elif not typ and prop in set_names and re.search(r"(?i)context|db", recv):
                access(m.start(), write, None, "receiver-type-not-declared-in-file")
        for m in EF_SET.finditer(code):
            access(m.start(), bool(m.group(2) and EF_WRITE.match(m.group(2))), table(m.group(1), f),
                   "set-type-argument-is-not-a-mapped-entity")
        for m in EF_CTX_WRITE.finditer(code):
            typ = (decl_type(code, m.group(1), m.start()) or "").rpartition(".")[2]
            if typ in ctx or typ == "DbContext":
                arg = m.group(2) or (decl_type(code, m.group(3), m.start()) if m.group(3) else None) or ""
                hit = [t for t in (table(e, f) for e in re.findall(r"[A-Z]\w*", arg)) if t]
                out.site(True, f, line_of(code, m.start()), hit[0] if hit else None, "orm",
                         "argument-type-not-declared-in-file")
        # Associations declared with a type argument: HasOne<T>(), HasMany<T>().
        binders = [(x.start(), gate.call_end(code, x.end()), x.group(1)) for x in gate.EF_BINDER.finditer(code)]
        for m in EF_HAS.finditer(code):
            inner = [s for s in binders if s[0] < m.start() < s[1] and s[2]]
            before = [x.group(2) for x in gate.EF_CONFIG.finditer(code) if x.start() < m.start()]
            a = table(max(inner)[2] if inner else before[-1] if before else None, f)
            if a and table(m.group(1), f):
                out.link(a, table(m.group(1), f), "association-only", f, line_of(code, m.start()))
            else:
                out.counts["associations_with_an_unresolved_end"] += 1

    # Navigation members: a field or property of an entity class whose type names a mapped entity.
    for short, cands in sorted(ents.items()):
        for tbl, _, cfile in cands:
            if not cfile or cfile not in src.files or skipped(cfile):
                continue
            b = src.read(cfile).encode()
            for cls in descend(CS.parse(b).root_node, {"class_declaration", "record_declaration"}):
                body = cls.child_by_field_name("body")
                if body is None or tx(cls.child_by_field_name("name"), b) != short:
                    continue
                for mem in body.named_children:
                    if re.match(r"(?:\w+\s+)*(?:static|const)\b", tx(mem, b)):
                        continue
                    typ = (mem.child_by_field_name("type") if mem.type == "property_declaration" else
                           next(iter(mem.named_children[-1:]), mem).child_by_field_name("type")
                           if mem.type == "field_declaration" else None)
                    for other in sorted(set(re.findall(r"[A-Z]\w*", tx(typ, b))) if typ is not None else ()):
                        if other in ents and table(other, cfile):
                            out.link(tbl, table(other, cfile), "association-only", cfile, mem.start_point[0] + 1)

    # Database foreign keys: the SQL schema scripts and the model snapshots.
    fks, fk_out = [], Out(out.tables, module_of)
    for f in (x for x in src.files if dump and gate.fnmatch.fnmatch(x, dump)):
        text = src.read(f)
        own = [fk_out.match(".".join(t)) for t in gate.TSQL_TABLE.findall(text)]
        for m in SQL_FK.finditer(text):
            fks.append((own[0] if len(own) == 1 else None,
                        fk_out.match(re.sub(r"[\[\]\"]", "", m.group(1))), f, line_of(text, m.start())))
    for f in (x for x in cs if x.endswith("ModelSnapshot.cs")):
        text = gate.CS_COMMENT.sub(lambda m: re.sub(r"[^\n]", " ", m.group()), src.read(f))
        blocks = [(m.group(1), m.start(), gate.call_end(text, text.index("(", m.start()) + 1))
                  for m in SNAP_ENTITY.finditer(text)]
        named = {}
        for entity, s, e in blocks:
            for m in SNAP_TABLE.finditer(text, s, e):
                if not m.group(1):
                    named.setdefault(entity, fk_out.match(".".join(x for x in (m.group(3), m.group(2)) if x)))
        for entity, s, e in blocks:
            fks += [(named.get(entity), named.get(m.group(1)), f, line_of(text, m.start()))
                    for m in SNAP_ONE.finditer(text, s, e)]
            fks += [(fk_out.match(".".join(x for x in (m.group(3), m.group(2)) if x)), named.get(entity),
                     f, line_of(text, m.start())) for m in SNAP_TABLE.finditer(text, s, e) if m.group(1)]
    for a, c, f, line in fks:
        if a and c and a != c:
            fk_out.link(a, c, "fk", f, line)
        elif not (a and c):
            out.counts["foreign_keys_with_an_end_outside_the_table_list"] += 1
    out.levels(fk_out.links)


# ---------------------------------------------------------------------------
# YesSql index tables.
# ---------------------------------------------------------------------------
YS_QUERY = re.compile(r"\.\s*Query\s*<((?:[^<>(){};]|<[^<>]*>)*)>\s*\(")
YS_INDEX = re.compile(r"\.\s*QueryIndex\s*<\s*([\w.]+)\s*>\s*\(")
YS_FOR = re.compile(r"\.\s*For\s*<\s*([\w.]+)\s*(?:,[^<>]*)?>\s*\(\s*\)")
YS_TOKENS = re.compile(r"Query\w*\s*<|\.For\s*<|Dapper|Sql")


def yessql(src, out, in_map):
    scan = [f for f in src.files if f.endswith(".cs") and not skipped(f) and in_map(f)]
    out.counts["files_scanned"] = len(scan)
    for f in scan:
        text = src.read(f)
        if not YS_TOKENS.search(text):
            continue
        code, calls, b = cs_parse(text)
        cs_raw(out, f, calls, b, re.search(r"\busing\s+Dapper\b", code))
        for m in YS_QUERY.finditer(code):
            args = re.sub(r"<[^<>]*>", "", m.group(1)).split(",")
            if len(args) == 2:  # Query<T>() reads documents and names no index table
                out.site(False, f, line_of(code, m.start()), args[1].strip().rpartition(".")[2], "orm", "")
        for m in YS_INDEX.finditer(code):
            out.site(False, f, line_of(code, m.start()), m.group(1).rpartition(".")[2], "orm", "")
        for m in YS_FOR.finditer(code):
            if re.search(r"\.\s*Map\s*\(", code[m.end():code.find(";", m.end()) + 1]):
                out.site(True, f, line_of(code, m.start()), m.group(1).rpartition(".")[2], "orm", "")


# ---------------------------------------------------------------------------
# Ecto.
# ---------------------------------------------------------------------------
EX_DEF = {"def", "defp", "defmacro", "defmacrop"}
EX_ASSOC = {"belongs_to", "has_one", "has_many", "many_to_many"}
EX_READ = {"get", "get!", "get_by", "get_by!", "all", "one", "one!", "exists?", "aggregate"}
EX_WRITE_STRUCT = {"insert", "insert!", "update", "update!", "delete", "delete!",
                   "insert_or_update", "insert_or_update!"}
EX_WRITE_QUERY = {"insert_all", "update_all", "delete_all"}
EX_QUERY_FN = {"where", "or_where", "select", "select_merge", "order_by", "limit", "offset", "join",
               "preload", "group_by", "having", "or_having", "distinct", "exclude", "lock", "subquery",
               "update", "windows", "with_cte", "first", "last", "reverse_order", "union", "union_all"}
EX_FK_DUMP = re.compile(r"ALTER TABLE (?:ONLY )?(?:\w+\.)?\"?(\w+)\"?\s+ADD CONSTRAINT \S+ FOREIGN KEY "
                        r"\([^)]*\) REFERENCES (?:\w+\.)?\"?(\w+)\"?")
EX_FK_MIG = re.compile(r"\b(?:create|alter)(?:_if_not_exists)?[\s(]+table\(\s*[:\"](\w+)|\breferences\(\s*[:\"](\w+)")


def ex_call(n, b):
    """(target text, positional arguments) of a call node."""
    target = n.child_by_field_name("target")
    args = next((c for c in n.children if c.type == "arguments"), None)
    return (tx(target, b) if target is not None else "",
            [c for c in args.named_children if c.type != "keywords"] if args is not None else [])


def ex_op(n, b):
    op = n.child_by_field_name("operator") if n.type == "binary_operator" else None
    return tx(op, b) if op is not None else None


def ex_modules(root, b):
    """[(defmodule node, full name)], nested names joined; and the schema
    source of each module: full name -> table."""
    mods, schemas = [], {}

    def walk(n, module):
        if n.type == "call":
            t, pos = ex_call(n, b)
            if t == "defmodule" and pos:
                module = (module + "." if module else "") + tx(pos[0], b)
                mods.append((n, module))
            elif t == "schema" and module and pos and pos[0].type == "string":
                schemas.setdefault(module, "".join(tx(c, b) for c in pos[0].children if c.type == "quoted_content"))
        for c in n.children:
            walk(c, module)
    walk(root, None)
    return mods, schemas


def ecto_file(f, text, schemas, out):
    b = text.encode()
    root = EX.parse(b).root_node
    aliases = {name.rpartition(".")[2]: name for _, name in ex_modules(root, b)[0]}
    for n in descend(root, {"call"}):
        t, pos = ex_call(n, b)
        if t == "alias" and pos:
            full = tx(pos[0], b)
            kw = next((c for c in descend(n, {"pair"}) if tx(c, b).startswith("as:")), None)
            if pos[0].type == "dot" and getattr(pos[0].child_by_field_name("right"), "type", "") == "tuple":
                left = tx(pos[0].child_by_field_name("left"), b)
                for a in pos[0].child_by_field_name("right").named_children:
                    aliases[tx(a, b).rpartition(".")[2]] = left + "." + tx(a, b)
            elif pos[0].type == "alias":
                aliases[tx(kw.named_children[-1], b) if kw is not None else full.rpartition(".")[2]] = full

    def schema_of(n, module):
        """Table of a schema module written as an alias, else None."""
        s = tx(n, b)
        if n.type not in ("alias", "identifier", "dot") or not re.fullmatch(r"(__MODULE__|[A-Z]\w*)(\.[A-Z]\w*)*", s):
            return None
        head, _, rest = s.partition(".")
        head = module if head == "__MODULE__" else aliases.get(head, head)
        return schemas.get((head or "") + ("." + rest if rest else ""))

    def plain(n):
        if n.type == "string" and not any(c.type == "interpolation" for c in n.children):
            return "".join(tx(c, b) for c in n.children if c.type == "quoted_content")

    def assigned(unit, name):
        """(left, right) of every match in the unit with the name on one side."""
        for d in descend(unit, {"binary_operator"}):
            if ex_op(d, b) == "=":
                left, right = d.child_by_field_name("left"), d.child_by_field_name("right")
                if tx(left, b) == name or tx(right, b) == name:
                    yield left, right

    def queryable(n, unit, module, depth=0):
        """(table, through a from expression?) of a query written in the unit."""
        if n is None or depth > 4:
            return None
        if schema_of(n, module) or plain(n):
            return schema_of(n, module) or plain(n), False
        if ex_op(n, b) == "|>":
            return queryable(n.child_by_field_name("left"), unit, module, depth)
        if n.type == "call":
            t, pos = ex_call(n, b)
            if t in ("from", "Ecto.Query.from") and pos and ex_op(pos[0], b) == "in":
                r = queryable(pos[0].child_by_field_name("right"), unit, module, depth)
                return (r[0], True) if r else None
            if pos and (t in EX_QUERY_FN or (t.startswith("Ecto.Query.") and t[11:] in EX_QUERY_FN)):
                return queryable(pos[0], unit, module, depth)
        if n.type == "identifier":
            for left, right in assigned(unit, tx(n, b)):
                r = queryable(right, unit, module, depth + 1) if tx(left, b) == tx(n, b) else None
                if r:
                    return r
        return None

    def struct(n, unit, module, depth=0):
        """Table of the struct, changeset module, or schema named for a value."""
        if n is None or depth > 4:
            return None
        if n.type == "map":
            s = next((c for c in n.children if c.type == "struct"), None)
            return schema_of(s.named_children[0], module) if s is not None and s.named_children else None
        if ex_op(n, b) == "|>":
            return (struct(n.child_by_field_name("left"), unit, module, depth)
                    or struct(n.child_by_field_name("right"), unit, module, depth))
        if n.type == "call":
            target, (_, pos) = n.child_by_field_name("target"), ex_call(n, b)
            if target is not None and target.type == "dot" and schema_of(target.child_by_field_name("left"), module):
                return schema_of(target.child_by_field_name("left"), module)
            return next((r for r in (struct(a, unit, module, depth) for a in pos) if r), None)
        if n.type == "identifier":
            for left, right in assigned(unit, tx(n, b)):
                other = left if tx(right, b) == tx(n, b) else right
                r = struct(other, unit, module, depth + 1) if other.type != "identifier" else None
                if r:
                    return r
        return None

    def sql(n, unit, seen=()):
        if n is None:
            return PH
        if n.type in ("string", "sigil"):
            return "".join(PH if c.type == "interpolation" else " " if c.type == "escape_sequence" else tx(c, b)
                           for c in n.children if c.type in ("interpolation", "escape_sequence", "quoted_content"))
        if ex_op(n, b) == "<>":
            return sql(n.child_by_field_name("left"), unit, seen) + sql(n.child_by_field_name("right"), unit, seen)
        name = tx(n, b)
        if n.type == "identifier" and name not in seen:
            pieces = [sql(right, unit, seen + (name,)) for left, right in assigned(unit, name) if tx(left, b) == name]
            return " ".join(pieces) if pieces else PH
        if n.type == "unary_operator" and name.startswith("@"):  # module attribute
            for d in descend(root, {"unary_operator"}):
                operand = d.named_children[-1]
                if operand.type == "call" and ex_call(operand, b)[0] == name[1:] and ex_call(operand, b)[1]:
                    return sql(ex_call(operand, b)[1][0], unit, seen)
        return PH

    def walk(n, module, unit, schema):
        if n.type == "call":
            t, pos = ex_call(n, b)
            line = n.start_point[0] + 1
            target = n.child_by_field_name("target")
            parent = n.parent
            piped = (parent.child_by_field_name("left") if ex_op(parent, b) == "|>"
                     and parent.child_by_field_name("right").start_byte == n.start_byte else None)
            arg = piped if piped is not None else pos[0] if pos else None
            if t == "defmodule" and pos:
                module, unit = (module + "." if module else "") + tx(pos[0], b), n
            elif t in EX_DEF:
                unit = n
            elif t == "schema" and module and pos and plain(pos[0]) is not None:
                schema = plain(pos[0])
            elif t in EX_ASSOC and schema:
                if len(pos) < 2:
                    out.counts["through_associations_not_counted"] += 1
                elif schema_of(pos[1], module):
                    out.link(schema, schema_of(pos[1], module), "association-only", f, line)
                else:
                    out.counts["associations_with_an_unresolved_end"] += 1
            elif t in ("from", "Ecto.Query.from") and pos and ex_op(pos[0], b) == "in":
                right = pos[0].child_by_field_name("right")
                if right.type in ("alias", "string") or tx(right, b).startswith("__MODULE__"):
                    out.site(False, f, line, schema_of(right, module) or plain(right), "orm",
                             "source-is-not-a-schema-module")
            elif target is not None and target.type == "dot":
                left, fn = tx(target.child_by_field_name("left"), b), tx(target.child_by_field_name("right"), b)
                if left.endswith("Adapters.SQL") and fn in ("query", "query!"):
                    sql_sites(out, f, line, sql(pos[1] if len(pos) > 1 else None, unit), False)
                elif re.fullmatch(r"([A-Z]\w*\.)*\w*Repo", left):
                    if fn in ("query", "query!"):
                        sql_sites(out, f, line, sql(arg, unit), False)
                    elif fn in EX_READ | EX_WRITE_QUERY:
                        r = queryable(arg, unit, module)
                        if fn in EX_WRITE_QUERY or not (r and r[1]):  # a from expression is its own query site
                            out.site(fn in EX_WRITE_QUERY, f, line, r[0] if r else None, "orm",
                                     "query-not-built-in-the-unit")
                    elif fn in EX_WRITE_STRUCT:
                        out.site(True, f, line, struct(arg, unit, module), "orm",
                                 "struct-or-schema-not-named-in-the-unit")
        for c in n.children:
            walk(c, module, unit, schema)
    walk(root, None, root, None)


def ecto(src, out, in_map):
    ex = [f for f in src.files if f.endswith(".ex") and in_map(f)]
    schemas = {}
    for f in ex:
        text = src.read(f)
        if "schema" in text:
            b = text.encode()
            for mod, tbl in ex_modules(EX.parse(b).root_node, b)[1].items():
                schemas.setdefault(mod, tbl)
    scan = [f for f in ex if not skipped(f)]
    out.counts["files_scanned"] = len(scan)
    for f in scan:
        ecto_file(f, src.read(f), schemas, out)
    # Database foreign keys: the structure dumps and `references(:t)` in migrations.
    # shortcut: dropped constraints are not replayed; a constraint dropped by a
    # later migration still counts. Replay drops if a reference ever drops one.
    fk_out = Out(out.tables, out.module_of)
    for f in (x for x in src.files if x.endswith("structure.sql")):
        text = src.read(f)
        for m in EX_FK_DUMP.finditer(text):
            fk_out.link(m.group(1), m.group(2), "fk", f, line_of(text, m.start()))
    for f in (x for x in src.files if "/migrations/" in x and x.endswith(".exs")):
        text, current = src.read(f), None
        for m in EX_FK_MIG.finditer(text):
            if m.group(1):
                current = m.group(1)
            elif current:
                fk_out.link(current, m.group(2), "fk", f, line_of(text, m.start()))
    out.counts["foreign_keys_with_an_end_outside_the_table_list"] = fk_out.counts[
        "links_with_an_end_outside_the_table_list"]
    out.levels([ln for ln in fk_out.links if ln["from_table"] != ln["to_table"]])
    return schemas


# ---------------------------------------------------------------------------
CAVEATS = {
    "all": [
        "Sites are emitted for every file inside the frozen map that is not a test, generated, vendored, "
        "or migration file; `module` is null for a file of the residual. Test, generated, vendored, and "
        "migration files are recognized by path: a directory named test(s), spec(s), migration(s), "
        "data_migration(s), node_modules, vendor, deps, obj, bin, or wwwroot; a directory whose name has "
        "the word Test or Tests; a file named *Test(s).cs, *Migration(s).cs, *ModelSnapshot.cs, "
        "*.Designer.cs, *.g.cs, *_test.exs, or data_migration.ex. One-off data migration modules are read "
        "as migrations.",
        "Unresolved sites are counted only in files of named modules, the population of the resolved "
        "share; counts.unresolved_sites_outside_named_modules holds the others. A site whose table is "
        "named but is not in the table list of the gate (a view, a table the list does not hold) is "
        "unresolved with reason not-in-table-list.",
        "Raw SQL literal: the first argument of an execution call, read when it is a string literal, a "
        "concatenation of literals, or a name assigned from literals in the same unit (C#: else a field "
        "of the same class; Elixir: else a module attribute). This reads `a string literal passed to an "
        "execution call` as including a local name bound to the literal in the same unit. Every FROM and "
        "JOIN identifier is one query site and every INTO, UPDATE, and DELETE FROM identifier one write "
        "site, once per call and table. Names of common table expressions, table functions, and the "
        "keyword after FOR UPDATE or DO UPDATE are skipped. A comma-separated table list after FROM gives "
        "its first table only; a column after `EXTRACT(... FROM` or `IS DISTINCT FROM` is read as an "
        "identifier and is unresolved unless it is a table name. A call with no readable literal is one "
        "unresolved site (a write for Execute calls other than ExecuteScalar and ExecuteReader, else a query).",
        "One hop is not implemented: every write site has hop 0. A write that a unit makes through a "
        "function of another module is attributed to the file that holds the write call.",
        "No association form of these three data layers is polymorphic; no polymorphic link is emitted.",
    ],
    "dotnet-efcore": [
        "C# is read without compiling: comments are blanked through the syntax tree, member accesses are "
        "matched with regular expressions, raw SQL calls are read from the syntax tree.",
        "Query site: `receiver.Member.Operator(` where the receiver's declared type (searched in the same "
        "file: field, property, parameter, primary constructor parameter, local, or a service lookup with "
        "a type argument) is a class or interface of the repository that declares `DbSet<X> Member`, "
        "through one level of base classes declared in the repository; `in receiver.Member` of a query "
        "expression or loop; and every `receiver.Set<X>()`. Any method called on the set other than a "
        "write method, Attach, or Entry counts as a query operator, so extension methods of the "
        "repository count. A set member that the class does not declare (inherited from a library "
        "context) and a receiver whose type is not declared in the file but whose name contains `context` "
        "or `db` and whose member has the name of a DbSet member are unresolved.",
        "Write site: Add, AddRange, Update, Remove, RemoveRange, ExecuteUpdate, ExecuteDelete and their "
        "Async forms on a set member or on `Set<X>()`; ExecuteUpdate or ExecuteDelete later in the same "
        "statement as a query site (the statement is then one query site and one write site); and Add, "
        "AddRange, Update, Remove, RemoveRange on a receiver typed as a context of the repository or as "
        "DbContext, with the entity taken from `new X` or from the declared type of the argument. "
        "UpdateRange is not in the rulebook row and is not read. A change to a tracked entity saved by "
        "SaveChanges has no write call and is not a site.",
        "Entity to table: the mapping reader of the gate binds an entity type to each table. A type name "
        "bound to several tables (one class mapped by several modules, or two classes of one name) "
        "resolves to the table mapped in the module of the file, else is unresolved; using directives "
        "are not read.",
        "Association: a field or property of an entity class whose type text names a mapped entity "
        "(navigation), and HasOne<T>() or HasMany<T>() in a mapping. HasOne(x => x.Nav), WithOne, and "
        "WithMany name a navigation member and are counted through that member. Navigation members "
        "inherited from a base class, primary constructor parameters of records, and HasOne(typeof(T)) "
        "or HasOne(\"name\") are not read.",
        "Database foreign key: `the same as generated; migrations and snapshots` is read as: a constraint "
        "exists when the kept schema declares it. Sources: REFERENCES clauses of the CREATE TABLE scripts "
        "of the SQL database project where the adapter has one, and the model snapshot files "
        "(*ModelSnapshot.cs: HasOne calls and owned types kept in a table of their own), which are the "
        "end state of the migrations; the migration files themselves are not replayed. An association "
        "with no constraint between its two tables in those sources is association-only. Snapshot table "
        "names are matched to the table list in lowercase with separators removed.",
    ],
    "dotnet-yessql": [
        "Query site: `.Query<T, TIndex>(` and `.QueryIndex<TIndex>(`; the table is the index type name. "
        "`.Query<T>()` reads documents, names no index table, and is not a site. `.With<TIndex>()` joins "
        "on a second index and is not in the rulebook row, so it is not read. A type argument that is "
        "not a table of the list (a type parameter, an index of another store) is unresolved.",
        "Write site: `.For<TIndex>()` followed by `.Map(` in the same statement, in the file that holds "
        "the index provider. The document write that triggers the map is not a site.",
        "Raw SQL: Dapper calls in files with `using Dapper` and Entity Framework raw calls; a table name "
        "written through the table prefix or the dialect quoting functions is interpolated and unresolved.",
        "No association and no foreign key exists in this data layer: links is empty.",
    ],
    "elixir": [
        "Query site: `from x in Schema` and `from x in \"table\"` (keyword and macro form), and Repo.get, "
        "get!, get_by, get_by!, all, one, one!, exists?, aggregate on a module whose name ends in Repo, "
        "with the schema as first or piped argument, or a query built from a schema in the same unit "
        "through pipes, Ecto.Query functions, and local names. A Repo read of a query built with `from` "
        "in the same unit adds no site, because the `from` is the site. A `from` over a local name, a "
        "function result, a subquery, or an association is a continuation and not a site. Joins "
        "(`join: y in Schema`) are not in the rulebook row and are not read. Repo.preload, reload, "
        "stream, and the project's own Repo functions are not read.",
        "Write site: Repo.insert, update, delete, insert_or_update (and ! forms) where the argument, in "
        "the same unit, is or pipes from a struct literal, a call on a schema module, or a name matched "
        "to one of those (including a `%Schema{} = name` pattern in the function head); insert_all, "
        "update_all, delete_all with a schema, a table string, or a query built in the same unit. "
        "Ecto.Multi operations and the project's audited Repo wrappers are not in the row and are not read.",
        "Raw SQL: Repo.query, Repo.query!, and Ecto.Adapters.SQL.query(!) with the SQL as second argument.",
        "Schema modules are found by `schema \"table\"` inside `defmodule`; aliases are read per file "
        "(alias A.B, alias A.{B, C}, alias A.B, as: C, nested modules, __MODULE__), without scope.",
        "Association: belongs_to, has_one, has_many, many_to_many with a schema module as second "
        "argument, inside a schema block; `through:` associations declare no new link and are counted in "
        "counts only. A many_to_many link joins the two schema tables.",
        "Database foreign key: constraints of the structure dumps and `references(:t)` under `create "
        "table` or `alter table` in migrations, both read (`or` in the row is read as a union because "
        "the dumps are older than the migrations). Dropped constraints are not replayed.",
    ],
}


def load(name):
    cfg = gate.ADAPTERS[name]
    stem = cfg.get("out", name)
    with open(f"data/raw/{stem}/smells/gate.json") as fh:
        g = json.load(fh)
    with open(f"data/module-maps/{name}.json") as fh:
        mm = json.load(fh)
    return cfg, stem, g, mm, f"workdir/{cfg.get('clone', name)}"


def extract(name, src=None):
    cfg, stem, g, mm, clone = load(name)
    modules, excludes, residual = mm["modules"], tuple(mm.get("exclude", [])), mm.get("residual")
    rows = g["table_ownership"]["tables"]

    def full(p):
        return gate.match_module(p, modules, excludes)

    def named(p):
        return None if full(p) == residual else full(p)

    def in_map(p):
        return not gate.is_excluded(p, excludes)

    out = Out([r["table"] for r in rows], named)
    src = src or git_src(clone, g["sha"])
    extra = None
    if cfg["kind"] == "dotnet-efcore":
        extra = ef_entities(clone, g["sha"], cfg, rows, excludes, full)
        ef(src, out, extra, cfg.get("scope", ""), cfg.get("dump"), full, in_map)
    elif cfg["kind"] == "dotnet-yessql":
        yessql(src, out, in_map)
    else:
        extra = ecto(src, out, in_map)
    key = lambda s: (s["file"], s["line"], s["table"] or "", s.get("kind", s.get("level", "")),  # noqa: E731
                     s.get("to_table") or "")
    for ln in out.links:
        ln["table"] = ln["from_table"]
    links = sorted(out.links, key=key)
    for ln in links:
        del ln["table"]
    counts = dict(sorted(out.counts.items())) | {
        "links_fk": sum(ln["level"] == "fk" for ln in links),
        "links_association_only": sum(ln["level"] == "association-only" for ln in links),
        "query_sites": len(out.q), "write_sites": len(out.w),
        "query_sites_in_named_modules": sum(bool(s["module"]) for s in out.q),
        "write_sites_in_named_modules": sum(bool(s["module"]) for s in out.w),
        "unresolved_query_sites_by_reason": dict(sorted(out.uq.items())),
        "unresolved_write_sites_by_reason": dict(sorted(out.uw.items()))}
    data = {"repo": g["repo"], "sha": g["sha"], "data_layer": LAYER[cfg["kind"]], "residual": residual,
            "links": links, "query_sites": sorted(out.q, key=key),
            "unresolved_query_sites": sum(out.uq.values()),
            "write_sites": sorted(out.w, key=key), "unresolved_write_sites": sum(out.uw.values()),
            "counts": counts, "script": SCRIPT, "caveats": CAVEATS["all"] + CAVEATS[cfg["kind"]]}
    return data, extra, f"data/raw/{stem}/smells"


def summary(data):
    c = data["counts"]
    nq, uq = c["query_sites_in_named_modules"], data["unresolved_query_sites"]
    return {k: c.get(k) for k in ("files_scanned", "links_fk", "links_association_only", "query_sites",
                                  "write_sites", "query_sites_in_named_modules", "write_sites_in_named_modules")} | {
        "unresolved_query_sites": uq, "unresolved_write_sites": data["unresolved_write_sites"],
        "resolved_query_share": round(nq / (nq + uq), 4) if nq + uq else None}


# ---------------------------------------------------------------------------
# Mutation check.
# ---------------------------------------------------------------------------
MUT_EF = """// Injected by the mutation check of the data-family extractor.
using Dapper;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;

namespace SmellMutation;

internal class SmellMutationConfiguration : IEntityTypeConfiguration<{ea}>
{{
    public void Configure(EntityTypeBuilder<{ea}> builder)
    {{
        builder.HasOne<{eb}>().WithMany();
    }}
}}

internal class SmellMutationSites
{{
    private readonly DbContext _context;
    private readonly System.Data.IDbConnection _connection;

    public async System.Threading.Tasks.Task Run({eb} item)
    {{
        var rows = await _connection.QueryAsync<int>("SELECT COUNT(*) FROM {sql}");
        var all = _context.Set<{eb}>().Where(x => x != null).ToList();
        _context.Set<{eb}>().Remove(item);
    }}
}}
"""
MUT_YESSQL = """// Injected by the mutation check of the data-family extractor.
using Dapper;
using YesSql;
using YesSql.Indexes;

namespace SmellMutation;

public class SmellMutationIndexProvider : IndexProvider<object>
{{
    public override void Describe(DescribeContext<object> context)
    {{
        context.For<{eb}>().Map(item => new {eb}());
    }}
}}

public class SmellMutationSites
{{
    private readonly ISession _session;
    private readonly System.Data.Common.DbConnection _connection;

    public async System.Threading.Tasks.Task Run()
    {{
        var rows = await _connection.QueryAsync<int>("SELECT COUNT(*) FROM {sql}");
        var all = await _session.Query<object, {eb}>().ListAsync();
        var one = await _session.QueryIndex<{eb}>().FirstOrDefaultAsync();
    }}
}}
"""
MUT_ECTO = """defmodule Plausible.SmellMutation do
  @moduledoc false
  # Injected by the mutation check of the data-family extractor.
  use Ecto.Schema
  import Ecto.Query

  schema "{ta}" do
    belongs_to :smell_mutation_target, {eb}
  end

  def run do
    Plausible.Repo.query!("SELECT count(*) FROM {sql}")
    Plausible.Repo.all(from(x in {eb}))
    Plausible.Repo.delete_all({eb})
  end
end
"""


def mutate(src_dir, dst):
    """Copy the pinned tree, inject one file, run both trees, compare only the
    injected sites."""
    name = os.path.basename(os.path.normpath(src_dir))
    cfg, _, g, mm, clone = load(name)
    assert os.path.abspath(dst).startswith("/private/tmp/") and not os.path.exists(dst), dst
    os.makedirs(dst)
    tar = subprocess.run(["git", "-C", clone, "archive", g["sha"]], capture_output=True, check=True).stdout
    subprocess.run(["tar", "-x", "-C", dst], input=tar, check=True)
    base, extra, _ = extract(name)

    rows = [r for r in g["table_ownership"]["tables"] if r["status"] == "named" and r.get("model_file")]
    if cfg["kind"] == "dotnet-efcore":
        ent = {t: e for e, cands in extra.items() if len(cands) == 1 for t, _, _ in cands}
    elif cfg["kind"] == "elixir":
        by_file = {}
        for mod, tbl in extra.items():
            by_file.setdefault(tbl, []).append(mod)
        ent = {t: mods[0] for t, mods in by_file.items() if len(mods) == 1}
    else:
        ent = {r["table"]: r["table"] for r in rows}
    rows = [r for r in rows if r["table"] in ent and re.fullmatch(r"\w+(\.\w+)?", r["table"])]
    a = min(rows, key=lambda r: (r["module"], r["table"]))  # the module that receives the file
    bb = min((r for r in rows if r["module"] != a["module"]), key=lambda r: r["table"])
    ext = ".ex" if cfg["kind"] == "elixir" else ".cs"
    path = os.path.dirname(a["model_file"]) + ("/smell_mutation" if ext == ".ex" else "/SmellMutation") + ext
    assert gate.match_module(path, mm["modules"], tuple(mm.get("exclude", []))) == a["module"] and not skipped(path)
    template = {"dotnet-efcore": MUT_EF, "dotnet-yessql": MUT_YESSQL, "elixir": MUT_ECTO}[cfg["kind"]]
    with open(os.path.join(dst, path), "w") as fh:
        fh.write(template.format(ea=ent[a["table"]], eb=ent[bb["table"]], ta=a["table"], sql=bb["table"]))

    mut, _, _ = extract(name, dir_src(dst))
    expected = [("query raw", "query_sites", {"table": bb["table"], "module": a["module"], "kind": "raw"}),
                ("query orm", "query_sites", {"table": bb["table"], "module": a["module"], "kind": "orm"}),
                ("write", "write_sites", {"table": bb["table"], "module": a["module"]})]
    if cfg["kind"] != "dotnet-yessql":
        expected.insert(0, ("association", "links", {"from_table": a["table"], "to_table": bb["table"],
                                                     "level": "association-only"}))
    report = {"repo": name, "injected_file": path, "receiving_module": a["module"],
              "target_table": bb["table"], "target_owner": bb["module"], "checks": []}
    for label, key, want in expected:
        hit = [s for s in mut[key] if s["file"] == path and all(s[k] == v for k, v in want.items())]
        report["checks"].append({"violation": label, "expected": want, "detected": bool(hit),
                                 "emitted_in_unmutated_run": any(s["file"] == path for s in base[key])})
    for key in ("links", "query_sites", "write_sites"):
        rest = [s for s in mut[key] if s["file"] != path]
        report[f"{key}_outside_injected_file_unchanged"] = rest == base[key]
        report[f"{key}_in_injected_file"] = sum(s["file"] == path for s in mut[key])
    report["unresolved_unchanged"] = all(base[k] == mut[k] for k in ("unresolved_query_sites", "unresolved_write_sites"))
    print(json.dumps(report, indent=1))
    sys.exit(0 if all(c["detected"] for c in report["checks"]) else 1)


# ---------------------------------------------------------------------------
def selftest():
    mods = {"Sales": "src/Sales/", "Identity": "src/Identity/"}

    def module_of(p):
        return next((m for m, pre in mods.items() if p.startswith(pre)), None)
    tables = ["sales.Orders", "sales.OrderLines", "identity.Users", "Roles"]
    assert skipped("src/Sales/Tests/A.cs") and skipped("src/Sales.UnitTests/A.cs") and skipped("a/Migrations/X.cs")
    assert skipped("lib/app/data_migration/x.ex") and not skipped("src/Contests/Latest.cs")
    match = table_matcher(tables)
    assert match("[identity].[Users]".replace("[", "").replace("]", "")) == "identity.Users"
    assert match("users") == "identity.Users" and match("dbo.Roles") == "Roles" and match("dbo.Users") is None

    # Entity Framework Core: one association, one foreign key, one ORM query,
    # one raw SQL query, one write, one unresolved site.
    ents = {"Order": [("sales.Orders", "Sales", "src/Sales/Order.cs")],
            "OrderLine": [("sales.OrderLines", "Sales", "src/Sales/Order.cs")],
            "User": [("identity.Users", "Identity", "src/Identity/User.cs")]}
    files = {
        "src/Sales/Order.cs": "class Order { public User Buyer { get; set; } // User Ghost\n"
                              " private List<OrderLine> _lines; }\nclass OrderLine { int Id; }",
        "src/Identity/User.cs": "class User { public string Name { get; set; } }",
        "src/Sales/SalesContext.cs": "class SalesContext : DbContext { public DbSet<Order> Orders { get; set; } }",
        "src/Sales/Handler.cs": """using Dapper;
class Handler {
  private readonly SalesContext _db; private readonly IDbConnection _c;
  async Task Run(Order order, IQueryable<Order> other, string dynamicSql) {
    const string sql = "SELECT u.Name FROM [identity].[Users] u " +
                       $"JOIN sales.v_Orders o ON o.Id = {order.Id}";
    var rows = await _c.QueryAsync<string>(sql);          // raw: Users resolved, the view unresolved
    var open = _db.Orders.Where(o => o.Open).ToList();     // orm query
    _db.Orders.Add(order);                                  // write
    _db.Set<User>().Remove(null);                           // write to another module's table
    await _c.ExecuteAsync(dynamicSql);                      // unresolved write
    // _db.Orders.Remove(order);
  } }""",
        "db/Tables/OrderLines.sql": "CREATE TABLE sales.OrderLines (Id INT,\n"
                                    " CONSTRAINT FK FOREIGN KEY (OrderId) REFERENCES [sales].[Orders] ([Id]))",
    }
    out = Out(tables, module_of)
    ef(Src(files, files.get), out, ents, "", "db/Tables/*.sql", module_of, lambda p: True)
    links = {(ln["from_table"], ln["to_table"], ln["level"], ln["file"]) for ln in out.links}
    assert links == {("sales.Orders", "identity.Users", "association-only", "src/Sales/Order.cs"),
                     ("sales.Orders", "sales.OrderLines", "fk", "src/Sales/Order.cs"),
                     ("sales.OrderLines", "sales.Orders", "fk", "db/Tables/OrderLines.sql")}, links
    assert [(s["line"], s["table"], s["kind"], s["module"]) for s in out.q] == [
        (7, "identity.Users", "raw", "Sales"), (8, "sales.Orders", "orm", "Sales")], out.q
    assert [(s["line"], s["table"], s["kind"], s["hop"]) for s in out.w] == [
        (9, "sales.Orders", "orm", 0), (10, "identity.Users", "orm", 0)], out.w
    assert out.uq == {"not-in-table-list": 1} and out.uw == {"no-sql-literal": 1}, (out.uq, out.uw)

    # YesSql index tables.
    out = Out(["UserIndex"], module_of)
    files = {"src/Sales/A.cs": "class A { void M() { s.Query<User, UserIndex>(x => true); s.Query<User>();\n"
                               " s.QueryIndex<UserIndex>(); s.Query<T, TIndex>();\n"
                               " context.For<UserIndex>()\n  .Map(u => new UserIndex()); } }"}
    yessql(Src(files, files.get), out, lambda p: True)
    assert [(s["line"], s["table"]) for s in out.q] == [(1, "UserIndex"), (2, "UserIndex")], out.q
    assert [(s["line"], s["table"]) for s in out.w] == [(3, "UserIndex")] and out.uq == {"not-in-table-list": 1}

    # Ecto.
    out = Out(["orders", "users", "goals"], module_of)
    files = {
        "src/Identity/user.ex": 'defmodule App.Identity.User do\n  schema "users" do\n  end\nend\n',
        "src/Sales/order.ex": """defmodule App.Sales.Order do
  alias App.Identity.User
  alias App.Repo
  schema "orders" do
    belongs_to :user, User
    has_many :owners, through: [:user, :owners]
  end
  def run(%User{} = user, query) do
    q = from o in __MODULE__, where: o.open
    Repo.all(q)
    User |> where([u], u.id == 1) |> Repo.one()
    App.Repo.get_by(User, id: 1)
    Repo.all(query)
    Repo.query!("SELECT 1 FROM goals g JOIN #{user.table} x ON true")
    Repo.delete(user)
    user |> User.changeset(%{}) |> Repo.update!()
    Repo.delete_all(from g in "goals")
    Repo.insert(query)
  end
end
""",
        "priv/repo/migrations/1_a.exs": "create table(:orders) do\n add :user_id, references(:users)\nend\n",
    }
    ecto(Src(files, files.get), out, lambda p: True)
    assert [(ln["from_table"], ln["to_table"], ln["level"]) for ln in out.links] == [
        ("orders", "users", "fk"), ("orders", "users", "fk")], out.links
    assert [(s["line"], s["table"], s["kind"]) for s in out.q] == [
        (9, "orders", "orm"), (11, "users", "orm"), (12, "users", "orm"), (14, "goals", "raw"),
        (17, "goals", "orm")], out.q
    assert [(s["line"], s["table"]) for s in out.w] == [(15, "users"), (16, "users"), (17, "goals")], out.w
    assert out.uq == {"query-not-built-in-the-unit": 1, "interpolated-table-name": 1}, out.uq
    assert out.uw == {"struct-or-schema-not-named-in-the-unit": 1} and out.counts["through_associations_not_counted"] == 1
    print("selftest ok")


def main():
    args = sys.argv[1:]
    if args == ["--selftest"]:
        return selftest()
    if len(args) == 3 and args[0] == "--mutate":
        return mutate(args[1], args[2])
    if len(args) not in (1, 2) or args[0].startswith("-"):
        sys.exit(__doc__)
    data, _, out = extract(args[0] + (f"-ch{args[1]}" if len(args) == 2 else ""))
    with open(f"{out}/data.json", "w") as fh:
        json.dump(data, fh, indent=1)
        fh.write("\n")
    print(json.dumps(summary(data), indent=1))


if __name__ == "__main__":
    main()
