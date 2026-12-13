#!/usr/bin/env python3
"""Data-family extractor (instrument I5), Magento resource models.

Definitions: analysis/SMELL-RULEBOOKS.md, Part 3, rows "Magento resource
models" and "Doctrine DBAL and other SQL builders" of the I5 table. Writes the
links and sites of data/raw/<repo>/smells/data.json (contract in the docstring
of scripts/smells_data.py); the rates are computed there, not here.

Reused from scripts/smells_gate_php.py: the repository reader with the frozen
module matcher, the magento2 adapter, and the model chain regexes (_init calls,
class constants, EAV entity_model pairs). The table list is the one of gate.json.

Forms read (text of the unit only, no data flow):
  links        constraint of type foreign in db_schema.xml -> level "fk".
               No association is declared in this data layer.
  query, orm   create() on a typed collection factory; a call that starts a
               chain on a typed collection or resource model; load*() and
               getCollection() on a typed model; from() and join*() of the
               select builder with a table argument.
  query, raw   FROM and JOIN in a string literal passed to query, fetch*, exec,
               rawQuery, rawFetchRow, multiQuery on a connection.
  write, orm   save() and delete() on a typed model, resource model or
               collection; insert, insertOnDuplicate, insertMultiple, update,
               delete on a connection with a table argument.
  write, raw   INTO, UPDATE, DELETE FROM in such a string literal.

Usage:
  python3.13 scripts/smells_data_magento.py <repo>
  python3.13 scripts/smells_data_magento.py --mutate <src-dir> <dst-dir>
  python3.13 scripts/smells_data_magento.py --selftest
"""
import bisect
import collections
import copy
import json
import os
import re
import shutil
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smells_gate_php as G  # noqa: E402

SCRIPT = "scripts/smells_data_magento.py"
DATA_LAYER = "Magento resource models (with the row of SQL builders for the select builder and raw SQL)"

# Framework base classes: a first-party class that descends from one is a
# model, a resource model, or a collection.
ROOTS = {
    "Magento\\Framework\\Model\\AbstractModel": "model",
    "Magento\\Framework\\Model\\ResourceModel\\Db\\AbstractDb": "resource",
    "Magento\\Framework\\Model\\ResourceModel\\AbstractResource": "resource",
    "Magento\\Eav\\Model\\Entity\\AbstractEntity": "resource",
    "Magento\\Framework\\Model\\ResourceModel\\Db\\Collection\\AbstractCollection": "collection",
    "Magento\\Framework\\Data\\Collection\\AbstractDb": "collection",
    "Magento\\Eav\\Model\\Entity\\Collection\\AbstractCollection": "collection",
}
CONN_TYPES = {"Magento\\Framework\\DB\\Adapter\\AdapterInterface", "Magento\\Framework\\DB\\Adapter\\Pdo\\Mysql"}
CONN = ("conn",)
CONN_GET = re.compile(r"_?get(Entity|Write|Read)?(Connection|Adapter)")
WRITE_CONN = {"insert", "insertOnDuplicate", "insertMultiple", "update", "delete"}
UNIQUE_CONN = {"insertOnDuplicate", "insertMultiple"}  # names only the connection has
EXEC = {"query", "fetchAll", "fetchRow", "fetchOne", "fetchCol", "fetchPairs", "fetchAssoc",
        "rawQuery", "rawFetchRow", "multiQuery", "exec"}
FROM_JOIN = {"from", "join", "joinLeft", "joinInner", "joinRight", "joinFull", "joinCross", "joinNatural"}
# calls on a typed resource model or collection that read no row
NOT_A_QUERY = {"getConnection", "getTable", "getMainTable", "getIdFieldName", "getEntityType", "getTypeId",
               "beginTransaction", "commit", "rollBack", "addCommitCallback", "getSelect", "getResource"}
# Setup patches and the install, upgrade and recurring scripts are the migrations of this framework.
MIGRATION = re.compile(r"/Setup/(Patch/|(Install|Upgrade|Recurring|Uninstall)\w*\.php$)")
OUT = object()  # a table name that is not in the table list

TOKEN_RE = re.compile(r"'(?:\\.|[^'\\])*'|\"(?:\\.|[^\"\\])*\"|/\*.*?\*/|//[^\n]*|#(?!\[)[^\n]*", re.S)
STR_RE = re.compile(r"'(?:\\.|[^'\\])*'|\"(?:\\.|[^\"\\])*\"", re.S)
FUNC_RE = re.compile(r"\bfunction\s+&?(\w+)\s*\(")
CALL_RE = re.compile(r"\??->\s*(\w+)\s*\(")
PARAM_RE = re.compile(r"(\??[\w\\|]+)\s+&?(?:\.\.\.)?\$(\w+)")
TYPED_PROP_RE = re.compile(r"\b(?:private|protected|public|readonly|static|var)\s+(\??[\w\\|]+)\s+\$(\w+)")
DOC_PROP_RE = re.compile(r"@var\s+([\w\\|]+)(?:(?!\*/).)*\*/\s*(?:(?:private|protected|public|static|readonly|var)\s+)+\$(\w+)", re.S)
DOC_LOCAL_RE = re.compile(r"@var\s+([\w\\|]+)\s+\$(\w+)")
CTOR_ASSIGN_RE = re.compile(r"\$this->(\w+)\s*=\s*\$(\w+)\s*(?:;|\?:|\?\?)")
CONN_PROP_RE = re.compile(r"\$this->(\w+)\s*=\s*[^;]*->\s*_?get(?:Entity|Write|Read)?(?:Connection|Adapter)\([^();]*\)\s*;")
ASSIGN_RE = re.compile(r"\$(\w+)\s*=(?![=>])\s*([^;]*);")
NEW_RE = re.compile(r"new\s+([\w\\]+)")
# shortcut: the first table after each keyword only (FROM a, b reads a), upgrade if comma joins matter
SQL_RE = re.compile(r"\b(DELETE\s+FROM|FROM|JOIN|INTO|UPDATE)\s+[`\"]?(\x00\d+\x00|\{?\$[\w>\-]+\}?|\w+)", re.I)
TAG_RE = re.compile(r"<table\b[^>]*?\bname=\"(\w+)\"|<constraint\b([^>]*)>", re.S)


# ---------------------------------------------------------------- text helpers

def blank_comments(src):
    """Same offsets, comments replaced by spaces; string literals are kept."""
    return TOKEN_RE.sub(lambda m: m.group(0) if m.group(0)[0] in "'\"" else re.sub(r"[^\n]", " ", m.group(0)), src)


def scan(s, i, stops):
    """Index of the first character of `stops`, or of an unmatched closing bracket, at depth 0 from i."""
    depth, n = 0, len(s)
    while i < n:
        c = s[i]
        if c in "'\"":
            m = STR_RE.match(s, i)
            i = m.end() if m else i + 1
            continue
        if c in "([{":
            depth += 1
        elif c in ")]}":
            if depth == 0:
                return i
            depth -= 1
        elif depth == 0 and c in stops:
            return i
        i += 1
    return n


def receiver(s, p):
    """The receiver expression that ends at index p (the arrow of a call), as
    (root variable, [(segment name, is a call)]), or None when it does not
    start at a variable."""
    segs, i = [], p
    while True:
        while i > 0 and s[i - 1].isspace():
            i -= 1
        call = False
        if i > 0 and s[i - 1] == ")":
            depth, i = 0, i - 1
            while i >= 0:
                if s[i] == ")":
                    depth += 1
                elif s[i] == "(":
                    depth -= 1
                    if depth == 0:
                        break
                i -= 1
            if i < 0:
                return None
            call = True
            while i > 0 and s[i - 1].isspace():
                i -= 1
        j = i
        while j > 0 and (s[j - 1].isalnum() or s[j - 1] == "_"):
            j -= 1
        if j == i:
            return None
        if j > 0 and s[j - 1] == "$":
            return None if call else ("$" + s[j:i], segs[::-1])
        k = j
        while k > 0 and s[k - 1].isspace():
            k -= 1
        if s[k - 2:k] != "->":
            return None
        segs.append((s[j:i], call))
        i = k - 3 if s[k - 3:k - 2] == "?" else k - 2


def last_call(e):
    """(receiver, method, argument text) when the expression e is one call chain ending in a call."""
    if not e.endswith(")"):
        return None
    depth = 0
    for i in range(len(e) - 1, -1, -1):
        if e[i] == ")":
            depth += 1
        elif e[i] == "(":
            depth -= 1
            if depth == 0:
                break
    m = re.search(r"\??->\s*(\w+)\s*$", e[:i])
    if not m:
        return None
    recv = receiver(e, m.start())
    # the chain must be the whole expression
    return (recv, m.group(1), e[i + 1:-1]) if recv and e.lstrip().startswith(recv[0]) else None


# ---------------------------------------------------------------- class bindings

class Bindings:
    """Which class is a model, a resource model or a collection, and its table.
    Same reading as the gate (read_magento): _init('<table>', '<id>') and the
    EAV entity_model pairs bind a resource model; _init(<Resource>::class) binds
    a model; _init(<Model>::class, <Resource>::class) binds a collection. A
    class with no binding of its own takes the binding of its parent class."""

    def __init__(self, srcs):
        self.parent = {}
        self.init_table = collections.defaultdict(set)
        self.init_res = collections.defaultdict(set)
        self._kind, self._table = {}, {}
        for f, src in srcs.items():
            ns, uses, classes = G.php_header(src)
            if not classes:
                continue
            fq = (ns + "\\" if ns else "") + classes[0][1]
            if classes[0][2]:
                self.parent[fq] = G.resolve(classes[0][2], ns, uses)
            if not f.startswith(("app/code/", "lib/internal/")) or ("_init(" not in src and "'entity_model'" not in src):
                continue
            consts = dict(G.CONST_RE.findall(src))

            def cls_arg(a):
                a = a.strip()
                if a.endswith("::class"):
                    return G.resolve(a[:-7], ns, uses)
                if re.fullmatch(r"['\"]\\{0,2}[A-Z][\w\\]+['\"]", a):
                    return a.strip("'\"").replace("\\\\", "\\").lstrip("\\")
                return None

            for m in G.INIT_RE.finditer(src):
                a, b = m.group(1).strip(), m.group(2)
                if b is None:
                    if cls_arg(a):
                        self.init_res[fq].add(cls_arg(a))
                    continue
                lit = re.fullmatch(r"'([a-z0-9_]+)'", a)
                cst = re.fullmatch(r"(?:self|static)::(\w+)", a)
                table = lit.group(1) if lit else consts.get(cst.group(1)) if cst else None
                if table:
                    self.init_table[fq].add(table)
                elif cls_arg(a) and cls_arg(b):
                    self.init_res[fq].add(cls_arg(b))
            for m in G.EAV_RE.finditer(src):
                t = re.search(r"'table'\s*=>\s*'(\w+)'", m.group(2))
                if t:
                    self.init_table[G.resolve(m.group(1), ns, uses)].add(t.group(1))

    def kind(self, fq):
        seen, c = [], fq
        while c and c not in ROOTS and c not in self._kind and c not in seen:
            seen.append(c)
            c = self.parent.get(c)
        k = ROOTS.get(c) or self._kind.get(c)
        for s in seen:
            self._kind[s] = k
        return k

    def table(self, fq, depth=0):
        """The one table of a class, or None (not bound, or bound to more than one)."""
        if fq in self._table:
            return self._table[fq]
        t = None
        if depth < 20:
            if self.init_table.get(fq):
                t = next(iter(self.init_table[fq])) if len(self.init_table[fq]) == 1 else None
            elif self.init_res.get(fq):
                t = self.table(next(iter(self.init_res[fq])), depth + 1) if len(self.init_res[fq]) == 1 else None
            elif fq in self.parent:
                t = self.table(self.parent[fq], depth + 1)
        self._table[fq] = t
        return t

    def classify(self, fq):
        """("model"|"resource"|"collection", table, created here), ("factory", kind, table), CONN, or None."""
        fq = fq.removesuffix("\\Proxy")
        if fq in CONN_TYPES:
            return CONN
        if self.kind(fq):
            return (self.kind(fq), self.table(fq), False)
        if fq.endswith("Factory") and self.kind(fq[:-7]):
            return ("factory", self.kind(fq[:-7]), self.table(fq[:-7]))
        return None


# ---------------------------------------------------------------- sites of one file

class Ctx:
    pass


def rtype(recv, cx):
    if recv is None:
        return None
    root, segs = recv
    t = cx.this if root == "$this" else cx.locals.get(root[1:])
    for i, (name, call) in enumerate(segs):
        if not call:
            t = cx.props.get(name) if root == "$this" and i == 0 else None
        elif CONN_GET.fullmatch(name):
            t = CONN
        elif name == "create" and t and t[0] == "factory":
            t = (t[1], t[2], True)
        elif name in ("getResource", "_getResource") and t and t[0] in ("model", "collection"):
            t = ("resource", t[1], False)
        else:
            t = None
    return t


def table_expr(e, cx):
    """Table named by an argument: a table of the list, OUT, or None (unresolved)."""
    e = e.strip()
    m = re.fullmatch(r"(?:\[|array\s*\()\s*(?:[^,\]]*?=>)?\s*(.+?)\s*[\])]", e, re.S)
    if m:  # [alias => table]
        e = m.group(1)
    m = re.fullmatch(r"(['\"])(\w+)\1", e)
    if m:
        return m.group(2) if m.group(2) in cx.tables else OUT
    m = re.fullmatch(r"(?:self|static)::(\w+)", e)
    if m:
        name = cx.consts.get(m.group(1))
        return None if name is None else name if name in cx.tables else OUT
    m = re.fullmatch(r"\$(\w+)", e)
    if m:
        return cx.aliases.get(m.group(1))
    call = last_call(e)
    if call:
        recv, name, arg = call
        if name in ("getTable", "getTableName"):
            return table_expr(arg[:scan(arg, 0, ",")], cx)
        if name == "getMainTable":
            t = rtype(recv, cx)
            return t[1] if t and t != CONN and t[0] != "factory" else None
    return None


def raw_sql(arg, cx):
    """[(is a write, table | OUT | None)] for the tables of a raw SQL literal, read piece by piece."""
    sql, exprs, i = "", [], 0
    while i < len(arg):
        j = scan(arg, i, ".")
        p = arg[i:j].strip()
        if len(p) > 1 and p[0] in "'\"" and p[-1] == p[0]:
            sql += p[1:-1]
        else:
            sql += "\x00%d\x00" % len(exprs)
            exprs.append(p)
        i = j + 1
    out = []
    for m in SQL_RE.finditer(sql):
        tok = m.group(2)
        if tok[0] == "\x00":
            t = table_expr(exprs[int(tok.strip("\x00"))], cx)
        elif "$" in tok:
            t = None  # an interpolated table name
        else:
            t = tok if tok in cx.tables else OUT
        out.append((m.group(1).upper() not in ("FROM", "JOIN"), t))
    return out


def types_of(t, ns, uses, bind):
    for p in t.lstrip("?").split("|"):
        if p.lower() != "null":
            c = bind.classify(G.resolve(p, ns, uses))
            if c:
                return c
    return None


def scan_file(src, bind, tables):
    """([(is a write, line, table, kind)], unresolved queries, unresolved writes, sites outside the list)."""
    code = blank_comments(src)
    ns, uses, classes = G.php_header(src)
    cx = Ctx()
    cx.tables, cx.consts = tables, dict(G.CONST_RE.findall(src))
    cx.this = bind.classify((ns + "\\" if ns else "") + classes[0][1]) if classes else None
    funcs = [(0, None)] + [(m.start(), m.group(1)) for m in FUNC_RE.finditer(code)]
    # units: the text before the first function, then each function up to the next one
    units = [(a, b, name) for (a, name), (b, _) in zip(funcs, funcs[1:] + [(len(code), None)])]

    def params(a, name):
        head = code[a:scan(code, code.find("(", a) + 1, "")] if name else ""
        return {m.group(2): types_of(m.group(1), ns, uses, bind) for m in PARAM_RE.finditer(head)}

    # typed properties, constructor parameters, and properties set from a connection getter
    cx.props = {}
    for m in list(DOC_PROP_RE.finditer(src)) + list(TYPED_PROP_RE.finditer(code)):
        t = types_of(m.group(1), ns, uses, bind)
        if t:
            cx.props.setdefault(m.group(2), t)
    for a, b, name in units:
        if name == "__construct":
            ctor = params(a, name)
            for m in CTOR_ASSIGN_RE.finditer(code, a, b):
                if ctor.get(m.group(2)):
                    cx.props.setdefault(m.group(1), ctor[m.group(2)])
    for m in CONN_PROP_RE.finditer(code):
        cx.props.setdefault(m.group(1), CONN)

    lines = [m.start() for m in re.finditer("\n", code)]
    sites, unresolved, outside = set(), [0, 0], 0

    def emit(write, pos, table, kind):
        nonlocal outside
        if table is None:
            unresolved[write] += 1
        elif table is OUT:
            outside += 1
        else:
            sites.add((write, bisect.bisect_left(lines, pos) + 1, table, kind))

    for a, b, name in units:
        cx.locals = {k: v for k, v in params(a, name).items() if v}
        for m in DOC_LOCAL_RE.finditer(src, a, b):
            t = types_of(m.group(1), ns, uses, bind)
            if t:
                cx.locals.setdefault(m.group(2), t)
        # local variables: a type from `new` or a typed factory, a connection, or one table name.
        # shortcut: the first typed assignment of a variable wins, upgrade if reassignment matters
        cx.aliases, seen = {}, collections.defaultdict(set)
        for m in ASSIGN_RE.finditer(code, a, b):
            var, rhs = m.group(1), m.group(2).strip()
            seen[var].add(table_expr(rhs, cx))
            cx.aliases = {v: next(iter(s)) for v, s in seen.items()
                          if len(s) == 1 and None not in s}
            n = NEW_RE.match(rhs)
            call = last_call(rhs)
            t = (bind.classify(G.resolve(n.group(1), ns, uses)) if n
                 else CONN if call and CONN_GET.fullmatch(call[1])
                 else rtype((call[0][0], call[0][1] + [(call[1], True)]), cx) if call else None)
            if t:
                cx.locals.setdefault(var, t)
        for m in CALL_RE.finditer(code, a, b):
            name = m.group(1)
            j = scan(code, m.end(), ",")
            arg = code[m.end():j].strip()
            if name in FROM_JOIN:
                if arg:
                    emit(0, m.start(), table_expr(arg, cx), "orm")
                continue
            recv = receiver(code, m.start())
            t = rtype(recv, cx)
            if (t == CONN and name in WRITE_CONN) or name in UNIQUE_CONN:
                emit(1, m.start(), table_expr(arg, cx), "orm")
            elif t == CONN:
                if name in EXEC and arg[:1] in ("'", '"'):
                    for write, table in raw_sql(arg, cx):
                        emit(write, m.start(), table, "raw")
            elif t and t[0] == "factory":
                if t[1] == "collection" and name == "create":
                    emit(0, m.start(), t[2], "orm")
            elif t:
                kind, table, created = t
                simple = recv[0] != "$this" or bool(recv[1])
                simple = simple and not any(c for _, c in recv[1]) and not created
                if name in ("save", "delete"):
                    emit(1, m.start(), table, "orm")
                elif kind == "model":
                    if name.startswith("load") or name == "getCollection":
                        emit(0, m.start(), table, "orm")
                elif name == "load" and kind == "resource":
                    emit(0, m.start(), table, "orm")
                elif simple and name not in NOT_A_QUERY:  # a call that starts a chain on a typed receiver
                    emit(0, m.start(), table, "orm")
            elif name in ("save", "delete") and not arg and code[j:j + 1] == ")":
                unresolved[1] += 1  # active-record write on a receiver with no declared type
    return sorted(sites), unresolved[0], unresolved[1], outside


def fk_links(path, src):
    src = re.sub(r"<!--.*?-->", lambda m: re.sub(r"[^\n]", " ", m.group(0)), src, flags=re.S)
    out, cur = [], None
    for m in TAG_RE.finditer(src):
        if m.group(1):
            cur = m.group(1)
            continue
        at = dict(re.findall(r'([\w:]+)="([^"]*)"', m.group(2)))
        if at.get("xsi:type") == "foreign" and at.get("disabled") != "true":
            out.append({"from_table": at.get("table") or cur, "to_table": at.get("referenceTable"),
                        "level": "fk", "polymorphic": False, "file": path,
                        "line": src.count("\n", 0, m.start()) + 1})
    return out


# ---------------------------------------------------------------- repository run

CAVEATS = [
    "Associations: this data layer declares none (I5 row); only foreign constraints of db_schema.xml are "
    "emitted, at level fk. A constraint with disabled=\"true\" is not a link. No polymorphic link exists.",
    "Rule interpretation (query site, 'a collection or resource model bound to a table'): a site is "
    "create() on a property, parameter or local typed as the factory of a bound collection; a call that "
    "starts a chain on a receiver typed as a collection or a resource model (every method except save, "
    "delete and accessors that read no row), so two statements on one injected collection are two sites; "
    "load*() and getCollection() on a typed model. A custom resource model method that writes is "
    "therefore read as a query site.",
    "Rule interpretation (types): a type is a typed property, a property with a @var annotation, a "
    "constructor parameter assigned to a property, a method parameter, a local @var annotation, or a "
    "local assigned from `new X` or from create() on a typed factory (the framework idiom for `new`). "
    "A class binds to a table as in the gate (the _init chain and EAV entity_model pairs); a class with "
    "no binding of its own takes the binding of its parent class. Interface types and service "
    "repositories bind to no table in the text and yield no site (under-approximation).",
    "Rule interpretation (table argument): resolved forms are a string literal, a self:: or static:: "
    "constant of the same file, getTable('t') and getTableName('t'), getMainTable() on $this or a typed "
    "receiver, and a local variable whose every assignment in the unit is one of these and names the "
    "same table. Any other argument is unresolved. A literal that names no table of the gate list "
    "(temporary tables, bookkeeping tables) is neither a site nor unresolved; it is counted in "
    "counts.outside_table_list.",
    "Rule interpretation (connection): insert, update and delete count only on a connection receiver: an "
    "expression ending in a connection getter, a property or variable typed as the adapter, or one "
    "assigned from a connection getter. insertOnDuplicate and insertMultiple count on any receiver. "
    "from() and join*() count on any receiver, so a subselect or variable argument is unresolved. Writes "
    "through the connection and the select builder are kind orm; kind raw is a raw SQL literal only.",
    "Rule interpretation (unresolved writes): save() and delete() with no argument on a receiver with no "
    "resolvable type are counted unresolved; a typed model, resource model or collection bound to no "
    "single table is unresolved too.",
    "Raw SQL: only a literal written at the execution call is read (concatenation piece by piece); SQL "
    "held in a variable is not a site. Only the first table after each keyword is read.",
    "Not counted: files the module map excludes (tests, vendored, generated), test and fixture "
    "directories, Setup/Patch and the install, upgrade and recurring setup scripts (migrations). "
    "Template files (.phtml) are not read.",
    "hop: every write site is hop 0. One hop (the callee's writes) is not implemented.",
    "Not read: the entity manager (save or delete with an entity argument), deleteFromSelect, "
    "updateFromSelect, insertFromSelect, insertArray, EAV joinField, joinTable and joinAttribute, "
    "typed EAV tables of getTable(['t', 'type']), and tables reached through di.xml virtual types.",
]


def extract(repo):
    gate = json.load(open(os.path.join(G.ROOT, "data", "raw", repo.name, "smells", "gate.json")))
    tables = {t["table"] for t in gate["table_ownership"]["tables"]}
    links, files = [], repo.php_files()
    schema = [f for f in repo.files if os.path.basename(f) == "db_schema.xml" and not repo.excluded(f)]
    for f in schema:
        links += fk_links(f, repo.read(f))
    srcs = {f: repo.read(f) for f in files}
    bind = Bindings(srcs)
    q, w, uq, uw, outside, scanned = [], [], 0, 0, 0, 0
    for f in files:
        if MIGRATION.search(f) or G.TEST_SEGMENT.search(f):
            continue
        scanned += 1
        sites, a, b, c = scan_file(srcs[f], bind, tables)
        uq, uw, outside = uq + a, uw + b, outside + c
        mod = repo.module(f)
        mod = None if mod == repo.residual else mod
        for write, line, table, kind in sites:
            row = {"file": f, "line": line, "module": mod, "table": table, "kind": kind}
            (w if write else q).append(dict(row, hop=0) if write else row)
    key = lambda r: (r["file"], r["line"], r.get("table") or r.get("from_table"), r.get("kind") or r.get("to_table") or "")
    share = lambda n, u: round(n / (n + u), 4) if n + u else None
    bound = [c for c in list(bind.parent) if bind.kind(c)]
    return {
        "repo": repo.full_name, "sha": repo.sha, "data_layer": DATA_LAYER, "residual": repo.residual,
        "links": sorted(links, key=key), "query_sites": sorted(q, key=key), "unresolved_query_sites": uq,
        "write_sites": sorted(w, key=key), "unresolved_write_sites": uw,
        "counts": {
            "files_scanned": scanned, "schema_files": len(schema), "links_fk": len(links),
            "links_association_only": 0, "links_polymorphic": 0,
            "query_sites": len(q), "query_sites_raw": sum(s["kind"] == "raw" for s in q),
            "write_sites": len(w), "write_sites_raw": sum(s["kind"] == "raw" for s in w),
            "query_resolved_share": share(len(q), uq), "write_resolved_share": share(len(w), uw),
            "outside_table_list": outside,
            "data_classes": len(bound), "data_classes_bound_to_a_table": sum(1 for c in bound if bind.table(c))},
        "script": SCRIPT, "caveats": CAVEATS,
    }, bind


def run(name):
    t0 = time.time()
    repo = G.Repo(name)
    out, _ = extract(repo)
    dest = os.path.join(G.ROOT, "data", "raw", name, "smells", "data.json")
    with open(dest, "w") as fh:
        json.dump(out, fh, indent=1)
        fh.write("\n")
    print(name, json.dumps(out["counts"]), "seconds=%.1f" % (time.time() - t0))


# ---------------------------------------------------------------- mutation check

def mutate(src, dst):
    """Copy the tracked tree to dst, inject one known violation per detector in
    new files of an existing named module, and compare the injected sites."""
    src, dst = os.path.abspath(src), os.path.abspath(dst)
    assert not dst.startswith(os.path.join(G.ROOT, "workdir")), "the copy must be outside workdir/"
    repo = G.Repo(os.path.basename(src))
    base, bind = extract(repo)
    gate = json.load(open(os.path.join(G.ROOT, "data", "raw", repo.name, "smells", "gate.json")))
    owner = {t["table"]: t["module"] for t in gate["table_ownership"]["tables"] if t["status"] == "named"}
    # host: the first named module that owns a table; target: the first table of
    # another owner that has a bound collection class
    host = next(m for m in sorted(repo.modules) if m in owner.values() and repo.modules[m][0].endswith("/**"))
    own_table = next(t for t in sorted(owner) if owner[t] == host)
    colls = collections.defaultdict(list)
    for c in sorted(bind.parent):
        if bind.kind(c) == "collection" and bind.table(c):
            colls[bind.table(c)].append(c)
    target = next(t for t in sorted(owner) if owner[t] != host and colls[t])
    d = repo.modules[host][0][:-3] + "/SmellMutation"
    php = [
        "<?php", "namespace %s;" % d[len("app/code/"):].replace("/", "\\"), "", "class Injected", "{",
        "    public function __construct(",
        "        private \\Magento\\Framework\\App\\ResourceConnection $resource,",
        "        private \\%sFactory $collectionFactory" % colls[target][0],
        "    ) {", "    }", "", "    public function run()", "    {",
        "        $this->collectionFactory->create();",
        "        $this->resource->getConnection()->select()->from($this->resource->getTableName('%s'));" % target,
        "        $this->resource->getConnection()->fetchAll('SELECT * FROM %s');" % target,
        "        $this->resource->getConnection()->insert($this->resource->getTableName('%s'), []);" % target,
        "    }", "}", ""]
    xml = ['<?xml version="1.0"?>', '<schema xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">', '    <table name="%s">' % own_table,
           '        <constraint xsi:type="foreign" referenceId="SMELL_MUTATION" table="%s" column="x"'
           ' referenceTable="%s" referenceColumn="y" onDelete="CASCADE"/>' % (own_table, target),
           "    </table>", "</schema>", ""]
    if os.path.exists(dst):
        shutil.rmtree(dst)
    for f in repo.files:
        os.makedirs(os.path.dirname(os.path.join(dst, f)), exist_ok=True)
        if os.path.isfile(os.path.join(src, f)):  # a submodule entry or a symlink target may be absent
            shutil.copy2(os.path.join(src, f), os.path.join(dst, f), follow_symlinks=False)
    injected = {d + "/Injected.php": php, d + "/etc/db_schema.xml": xml}
    for f, text in injected.items():
        os.makedirs(os.path.dirname(os.path.join(dst, f)), exist_ok=True)
        with open(os.path.join(dst, f), "w") as fh:
            fh.write("\n".join(text))
    tree = copy.copy(repo)
    tree.dir, tree.head_verified, tree.git_only = dst, True, False
    tree.files = sorted(os.path.relpath(os.path.join(r, f), dst) for r, _, fs in os.walk(dst) for f in fs)
    tree.fileset, tree._mc, tree._mc_noex = set(tree.files), {}, {}
    mut, _ = extract(tree)
    pf, xf = d + "/Injected.php", d + "/etc/db_schema.xml"
    site = lambda n, kind: {"file": pf, "line": n, "module": host, "table": target, "kind": kind}
    expect = {
        "DC4 fk link": ("links", {"from_table": own_table, "to_table": target, "level": "fk",
                                  "polymorphic": False, "file": xf, "line": 4}),
        "DC1 orm query (collection factory)": ("query_sites", site(14, "orm")),
        "DC1 orm query (select builder)": ("query_sites", site(15, "orm")),
        "DC1 raw SQL query": ("query_sites", site(16, "raw")),
        "DC5 write": ("write_sites", dict(site(17, "orm"), hop=0)),
    }
    ok = True
    for label, (key, row) in expect.items():
        hit = row in mut[key]
        ok &= hit
        print("%-36s %s  %s" % (label, "detected" if hit else "MISSED", json.dumps(row)))
    dump = lambda rows: collections.Counter(json.dumps(r, sort_keys=True) for r in rows)
    other = 0
    for key in ("links", "query_sites", "write_sites"):
        other += sum(((dump(base[key]) - dump([r for r in mut[key] if r["file"] not in injected]))
                      + (dump([r for r in mut[key] if r["file"] not in injected]) - dump(base[key]))).values())
        extra = [r for r in mut[key] if r["file"] in injected and r not in [e for k, e in expect.values() if k == key]]
        ok &= not extra
        if extra:
            print("unexpected in injected files:", json.dumps(extra))
    for key in ("unresolved_query_sites", "unresolved_write_sites"):
        other += abs(base[key] - mut[key])
    print("host module %s, target table %s (owner %s); differences outside the injected files: %d"
          % (host, target, owner[target], other))
    sys.exit(0 if ok and other == 0 else 1)


# ---------------------------------------------------------------- selftest

def selftest():
    srcs = {
        "app/code/Magento/Cms/Model/ResourceModel/Block.php":
            "<?php\nnamespace Magento\\Cms\\Model\\ResourceModel;\n"
            "class Block extends \\Magento\\Framework\\Model\\ResourceModel\\Db\\AbstractDb\n{\n"
            "    protected function _construct() { $this->_init('cms_block', 'block_id'); }\n"
            "    public function ids() { return $this->getConnection()->select()->from($this->getMainTable()); }\n}\n",
        "app/code/Magento/Cms/Model/Block.php":
            "<?php\nnamespace Magento\\Cms\\Model;\n"
            "class Block extends \\Magento\\Framework\\Model\\AbstractModel\n{\n"
            "    protected function _construct() { $this->_init(ResourceModel\\Block::class); }\n}\n",
        "app/code/Magento/Cms/Model/ResourceModel/Block/Collection.php":
            "<?php\nnamespace Magento\\Cms\\Model\\ResourceModel\\Block;\n"
            "class Collection extends \\Magento\\Framework\\Model\\ResourceModel\\Db\\Collection\\AbstractCollection\n{\n"
            "    protected function _construct() { $this->_init(\\Magento\\Cms\\Model\\Block::class, "
            "\\Magento\\Cms\\Model\\ResourceModel\\Block::class); }\n}\n",
    }
    user = (
        "<?php\nnamespace Magento\\Sales\\Model;\n"                                       # 1-2
        "use Magento\\Cms\\Model\\ResourceModel\\Block\\CollectionFactory;\n"             # 3
        "use Magento\\Cms\\Model\\BlockFactory;\n"                                         # 4
        "class User\n{\n"                                                                  # 5-6
        "    /** @var \\Magento\\Cms\\Model\\ResourceModel\\Block */\n    private $blockResource;\n"  # 7-8
        "    public function __construct(CollectionFactory $cf, BlockFactory $bf, $res)\n"  # 9
        "    { $this->cf = $cf; $this->bf = $bf; $this->res = $res; }\n"                    # 10
        "    public function a($anything)\n    {\n"                                         # 11-12
        "        $this->cf->create()->addFieldToFilter('x', 1);\n"                          # 13 orm query
        "        $this->res->getConnection()->fetchAll('SELECT * FROM cms_block b JOIN ' . $t . ' ON 1');\n"  # 14 raw + unresolved
        "        $block = $this->bf->create();\n        $block->save();\n"                  # 15-16 write
        "        $table = $this->res->getTableName('cms_block');\n"                         # 17
        "        $this->res->getConnection()->update($table, []);\n"                        # 18 write via alias
        "        $anything->save();\n"                                                      # 19 unresolved write
        "        // $this->cf->create();\n"                                                 # 20 comment
        "        $this->blockResource->load($block, 1);\n"                                  # 21 orm query
        "        $this->res->getConnection()->query(\"DELETE FROM `cms_block` WHERE 1\");\n"  # 22 raw write
        "        $select->from(['b' => $this->res->getTableName('tmp_other')]);\n"          # 23 outside the list
        "        $select->joinLeft(['c' => $unknown], 'x');\n"                              # 24 unresolved query
        "        $repo->delete($block);\n    }\n}\n")                                       # 25 not a site
    bind = Bindings(srcs)
    assert bind.classify("Magento\\Cms\\Model\\ResourceModel\\Block\\CollectionFactory") == ("factory", "collection", "cms_block")
    assert bind.classify("Magento\\Cms\\Model\\Block") == ("model", "cms_block", False)
    assert bind.classify("Magento\\Cms\\Api\\BlockRepositoryInterface") is None
    sites, uq, uw, outside = scan_file(user, bind, {"cms_block"})
    assert sites == [(0, 13, "cms_block", "orm"), (0, 14, "cms_block", "raw"), (0, 21, "cms_block", "orm"),
                     (1, 16, "cms_block", "orm"), (1, 18, "cms_block", "orm"), (1, 22, "cms_block", "raw")], sites
    assert (uq, uw, outside) == (2, 1, 1), (uq, uw, outside)
    own = scan_file(srcs["app/code/Magento/Cms/Model/ResourceModel/Block.php"], bind, {"cms_block"})
    assert own == ([(0, 6, "cms_block", "orm")], 0, 0, 0), own
    xml = ('<schema>\n<table name="cms_block_store">\n<!-- <constraint xsi:type="foreign" referenceTable="no"/> -->\n'
           '<constraint xsi:type="primary" referenceId="PRIMARY"/>\n'
           '<constraint xsi:type="foreign" referenceId="A" table="cms_block_store" column="block_id"\n'
           '    referenceTable="cms_block" referenceColumn="block_id" onDelete="CASCADE"/>\n'
           '<constraint xsi:type="foreign" referenceId="B" referenceTable="store" disabled="true"/>\n</table>\n</schema>\n')
    links = fk_links("etc/db_schema.xml", xml)
    assert links == [{"from_table": "cms_block_store", "to_table": "cms_block", "level": "fk",
                      "polymorphic": False, "file": "etc/db_schema.xml", "line": 5}], links
    assert not [ln for ln in links if ln["level"] == "association-only"]  # none declared in this layer
    assert receiver("$this->a->b($x)->c(", 15) == ("$this", [("a", False), ("b", True)])
    assert receiver("foo()->c(", 5) is None
    assert MIGRATION.search("app/code/Magento/Cms/Setup/Patch/Data/X.php") and not MIGRATION.search("app/code/Magento/Sales/Setup/SalesSetup.php")
    print("selftest ok")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["--selftest"]:
        selftest()
    elif len(a) == 3 and a[0] == "--mutate":
        mutate(a[1], a[2])
    elif len(a) == 1 and a[0] in G.ADAPTERS:
        run(a[0])
    else:
        sys.exit(__doc__)
