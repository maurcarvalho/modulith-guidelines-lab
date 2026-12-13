#!/usr/bin/env python3.13
"""Data-family extractor (instrument I5) for the JVM data layers: JPA and
Hibernate, and the OFBiz entity engine. Definitions: analysis/SMELL-RULEBOOKS.md
Part 3 (Common terms, the two rows of "I5 by data layer", DC4, DC1, DC5).

  python3.13 scripts/smells_data_jvm.py <repo>
  python3.13 scripts/smells_data_jvm.py <repo> --tree <git-dir> <out-dir>
  python3.13 scripts/smells_data_jvm.py --mutate <src-dir> <dst-dir>
  python3.13 scripts/smells_data_jvm.py --selftest

The first form reads the pinned SHA of workdir/<clone> through git and writes
data/raw/<repo>/smells/data.json (contract: scripts/smells_data.py), next to
the gate.json whose table list it uses. --mutate exports the pinned tree of
<src-dir> to <dst-dir>, injects one known violation per detector into new
files of one named module, and commits the copy; --tree runs the extractor on
such a copy, writes its gate.json and data.json to <out-dir>, and checks the
injected sites. Links and sites only: no ownership is applied and no rate is
computed here. Adapter, matcher, table list, and entity resolution come from
scripts/smells_gate_jvm.py. Stdlib only, deterministic, no network.
"""
import json
import re
import subprocess
import sys
from collections import Counter
from fnmatch import fnmatch
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import smells_gate_jvm as G  # noqa: E402
from git_cci import match_module  # noqa: E402

SCRIPT = "scripts/smells_data_jvm.py"
# Test locations beyond the gate's list: OFBiz test suites (testdef) and test
# packages kept under the main source root.
EXTRA_TEST_GLOBS = ["**/testdef/**", "**/test/**"]
MANIFEST = "zz_mutation_manifest.json"

TOK = re.compile(r'"""[\s\S]*?"""|\'\'\'[\s\S]*?\'\'\'|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\''
                 r"|//[^\n]*|/\*[\s\S]*?\*/")
STR = re.compile(r'"""[\s\S]*?"""|\'\'\'[\s\S]*?\'\'\'|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'')
SQL_T = re.compile(r"\b(DELETE\s+FROM|FROM|JOIN|INTO|UPDATE)\s+([`\"\[]?[\w.]+)", re.I)


def blank(text):
    return re.sub(r"[^\n]", " ", text)


def strip(src):
    """Blank out comments, keep string literals, keep every offset.
    shortcut: Groovy slashy and dollar-slashy strings are read as code; upgrade
    to a syntax tree if one ever holds a quote or a comment marker."""
    return TOK.sub(lambda m: m.group() if m.group()[0] in "\"'" else blank(m.group()), src)


def line(code, pos):
    return code.count("\n", 0, pos) + 1


def lit(arg):
    """The text of arg when it is exactly one string literal, else None."""
    if not STR.fullmatch(arg):
        return None
    q = 3 if arg[:3] in ('"""', "'''") else 1
    return arg[q:-q]


def span(code, i, first):
    """Argument text from i (just after an opening parenthesis): the first
    argument, or all of them."""
    depth, j = 0, i
    while j < len(code):
        c = code[j]
        m = STR.match(code, j) if c in "\"'" else None
        if m:
            j = m.end()
            continue
        if c in "([{":
            depth += 1
        elif c in ")]}":
            if not depth:
                break
            depth -= 1
        elif c == "," and first and not depth:
            break
        j += 1
    return code[i:j].strip()


def sql_tables(args, names, dotted=True):
    """[(name, is_write)] for the identifiers after FROM, JOIN, INTO, UPDATE,
    and DELETE FROM in the string literals of args (read piece by piece) that
    are keys of names (lowercase -> listed name). dotted: a schema prefix is
    removed (SQL); otherwise a dotted identifier is a path, not a name (JPQL)."""
    out = []
    for piece in STR.finditer(args):
        for m in SQL_T.finditer(piece.group()):
            ident = m.group(2).strip('`"[')
            if "." in ident and not dotted:
                continue
            ident = ident.split(".")[-1].lower()
            if ident in names:
                out.append((names[ident], m.group(1).upper() not in ("FROM", "JOIN")))
    return out


HEAD = re.compile(r"[\w>\]]\s+(\w+)\s*\([^;{}]*\)\s*(?:throws\s+[\w\s.,]+)?$")
NOT_UNIT = {"if", "for", "while", "switch", "catch", "synchronized", "try", "do"}


def units(code):
    """[(start, end)] of method and function declarations (header and body).
    shortcut: found by braces and a header pattern, not a syntax tree; a
    constructor without a modifier and a closure are part of the enclosing unit."""
    b = STR.sub(lambda m: m.group()[0] + blank(m.group()[1:-1]) + m.group()[-1], code)
    out, stack, last = [], [], 0
    for m in re.finditer(r"[;{}]", b):
        i = m.start()
        if m.group() == "{":
            h = HEAD.search(b[last:i])
            ok = bool(h and h.group(1) not in NOT_UNIT and not re.search(
                r"\b(new|return|else|throw)\s*$", b[last:last + h.start(1)]))
            stack.append((last, ok))
        elif m.group() == "}" and stack:
            start, ok = stack.pop()
            if ok:
                out.append((start, i + 1))
        last = i + 1
    return out


def unit_of(us, n, pos):
    best = (0, n)
    for a, b in us:
        if a <= pos < b and b - a < best[1] - best[0]:
            best = (a, b)
    return best


class Sink:
    def __init__(self, modules, excludes, residual):
        self.modules, self.excludes, self.residual = modules, excludes, residual
        self.memo, self.links, self.q, self.w = {}, [], [], []
        self.unres, self.n = [0, 0], Counter()

    def module(self, path):
        m = match_module(path, self.modules, self.excludes, self.memo)
        return None if m == self.residual else m

    def site(self, write, path, ln, table, kind, **extra):
        if table is None:  # unresolved: counted for named modules, as the resolved ones are
            if self.module(path):
                self.unres[write] += 1
            else:
                self.n["unresolved_sites_outside_named_modules"] += 1
            return
        row = {"file": path, "line": ln, "module": self.module(path), "table": table, "kind": kind}
        if write:
            row["hop"] = 0
        row.update(extra)
        (self.w if write else self.q).append(row)

    def link(self, path, ln, a, b, level, polymorphic=False):
        self.links.append({"from_table": a, "to_table": b, "level": level,
                           "polymorphic": polymorphic, "file": path, "line": ln})


# ------------------------------------------------------- OFBiz entity engine

MTAG = re.compile(r"<(entity|extend-entity|view-entity|relation)(?=[\s>/])([^>]*)>")
XTAG = re.compile(r"<(/?simple-method|entity-one|entity-and|entity-condition|create-value|"
                  r"store-value|remove-value|make-value|find-by-primary-key)(?=[\s>/])([^>]*)>")
DELEG = r"(?:[dD]elegator|getDelegator\(\))\s*\.\s*"
RE_FROM = re.compile(r"(\.\s*|(?<![\w.]))from\(\s*")
RE_FIND = re.compile(DELEG + r"find\w*\(\s*")
RE_DW = re.compile(DELEG + r"(?:create|store|remove)\w*\(\s*")
RE_VW = re.compile(r"\b(\w+)\s*\??\.\s*(?:create|createOrStore|store|remove)\(\s*\)")
RE_SQL = re.compile(r"\b(?:prepareStatement|executeQuery|executeUpdate)\(\s*(?!\))")
BIND = re.compile(r"\b(\w+)\s*=(?!=)\s*(?:[^;={}\n]|\n\s*[.?])*?"
                  r"\b(makeValue|makeValidValue|from|find\w*)\(\s*([\"'])(\w+)\3")


def xml_text(text):
    return re.sub(r"<!--.*?-->", lambda m: blank(m.group()), text, flags=re.S)


def attr(attrs, name):
    m = re.search(r'(?<![\w-])%s\s*=\s*"([^"]*)"' % name, attrs)
    return m.group(1) if m else None


def ofbiz_model(path, text, ent, views, sink=None):
    """One entity-model file. Without a sink: fill ent {entity name: table} and
    views (first definition kept, as in the gate). With a sink: emit one link
    per relation element whose two ends are tables."""
    text, cur = xml_text(text), None
    for m in MTAG.finditer(text):
        tag, attrs = m.group(1), m.group(2)
        if tag != "relation":
            cur = attr(attrs, "entity-name")
            if sink is None and tag == "entity":
                ent.setdefault(cur, attr(attrs, "table-name") or G.java_name_to_db_name(cur))
            elif sink is None and tag == "view-entity":
                views.add(cur)
        elif sink is not None:
            kind, to = attr(attrs, "type"), attr(attrs, "rel-entity-name")
            if cur not in ent or to not in ent:
                sink.n["relations_with_an_end_that_is_not_a_table"] += 1
                continue
            fk = kind == "one" and attr(attrs, "fk-name") is not None
            sink.n[f"relations_type_{kind}" + ("_without_fk_name" if kind == "one" and not fk else "")] += 1
            sink.link(path, line(text, m.start()), ent[cur], ent[to], "fk" if fk else "association-only")


def ofbiz_resolver(ent, views, sink):
    def tbl(name):
        if name in ent:
            return ent[name]
        sink.n["view_entity_sites" if name in views else "sites_naming_no_listed_entity"] += 1
        return None
    return tbl


def ofbiz_code(path, code, groovy, sink, tbl, sqlnames, known):
    """Query and write sites of one Java or Groovy source (comments stripped)."""
    us, binds = units(code), {}

    def bound(pos, var):
        u = unit_of(us, len(code), pos)
        if u not in binds:
            d = binds[u] = {}
            for m in BIND.finditer(code, u[0], u[1]):
                d.setdefault(m.group(1), set()).add(
                    (m.group(4), "makeValue" if m.group(2).startswith("make") else "query"))
        got = sorted(d for d in binds[u].get(var, ()))
        return got[0] if len({e for e, _ in got}) == 1 else None

    for m in RE_FROM.finditer(code):
        name = lit(span(code, m.end(), True))
        ctx = code[max(0, m.start() - 300):m.start()].rsplit(";", 1)[-1]
        layer = (groovy and not m.group(1)) or re.search(r"EntityQuery|select\(|[dD]elegator", ctx)
        if name in known or layer:  # other from() calls (JSON.from, Instant.from) are not sites
            sink.site(False, path, line(code, m.start()), tbl(name) if name is not None else None, "orm")
    for m in RE_FIND.finditer(code):
        name = lit(span(code, m.end(), True))
        sink.site(False, path, line(code, m.start()), tbl(name) if name is not None else None, "orm")
    for m in RE_DW.finditer(code):
        arg = span(code, m.end(), True)
        made = re.match(r"(?:[\w.()]+\.)?make(?:Valid)?Value\(\s*([\"'])(\w+)\1", arg)
        got = ((lit(arg), "literal") if lit(arg) is not None else (made.group(2), "makeValue") if made
               else bound(m.start(), arg) if re.fullmatch(r"\w+", arg) else None)
        sink.site(True, path, line(code, m.start()), tbl(got[0]) if got else None, "orm",
                  via=got[1] if got else None)
    for m in RE_VW.finditer(code):
        got = bound(m.start(), m.group(1))
        u = unit_of(us, len(code), m.start())
        if got or re.search(r"\bGenericValue\s+%s\b" % m.group(1), code[u[0]:u[1]]):
            sink.site(True, path, line(code, m.start()), tbl(got[0]) if got else None, "orm",
                      via=got[1] if got else None)
    for m in RE_SQL.finditer(code):
        found = sql_tables(span(code, m.end(), False), sqlnames)
        for table, write in found or [(None, False)]:
            sink.site(write, path, line(code, m.start()), table, "raw")


def ofbiz_xml(path, text, sink, tbl):
    """Query and write sites of one XML file (minilang, screen, form, menu,
    tree, or service actions). The unit of a write is its simple-method."""
    text, unit, binds, writes = xml_text(text), 0, {}, []
    for m in XTAG.finditer(text):
        tag, attrs = m.group(1), m.group(2)
        name, field = attr(attrs, "entity-name"), attr(attrs, "value-field")
        if tag.endswith("simple-method"):
            unit = 0 if tag[0] == "/" else m.start() + 1
            continue
        if tag in ("make-value", "entity-one", "find-by-primary-key") and name and field:
            binds.setdefault((unit, field), set()).add(
                (name, "makeValue" if tag == "make-value" else "query"))
        if tag.startswith("entity-"):
            ok = name is not None and "${" not in name
            sink.site(False, path, line(text, m.start()), tbl(name) if ok else None, "orm")
        elif tag.endswith("-value") and tag != "make-value":
            writes.append((m.start(), unit, field))
    for pos, unit, field in writes:
        got = sorted(binds.get((unit, field), ()))
        got = got[0] if len({e for e, _ in got}) == 1 and "${" not in got[0][0] else None
        sink.site(True, path, line(text, pos), tbl(got[0]) if got else None, "orm",
                  via=got[1] if got else None)


def run_ofbiz(cfg, sha, tree, files, read, sink, tables):
    _, models, _ = G.ofbiz_tables(cfg["clone"], sha, set(tree), cfg["component_skip"])
    ent, views = {}, set()
    for p in models:
        ofbiz_model(p, read(p), ent, views)
    if set(ent.values()) != set(tables):
        sys.exit("entity names do not resolve to the table list of gate.json")
    for p in models:
        ofbiz_model(p, read(p), ent, views, sink)
    tbl = ofbiz_resolver(ent, views, sink)
    sqlnames, known = {t.lower(): t for t in tables}, set(ent) | views
    for p in files:
        if p.endswith(".xml"):
            text = read(p)
            if "<entitymodel" not in text:  # a view definition is not a site
                ofbiz_xml(p, text, sink, tbl)
        elif p.endswith((".java", ".groovy")):
            ofbiz_code(p, strip(read(p)), p.endswith(".groovy"), sink, tbl, sqlnames, known)
    return [
        "OFBiz entity engine. Links (DC4): one link per relation element of an entity or "
        "extend-entity in a registered entity-model file, when both ends are tables. Level fk "
        "only for type one with an fk-name attribute, as the I5 row says; type one without "
        "fk-name, one-nofk, and many are association-only (counts.relations_type_*). The "
        "entity engine also creates a constraint for a type one relation without a name; that "
        "is not counted as fk. A relation to or from a view-entity is not a link.",
        "Query sites read: from(\"E\") after EntityQuery or select in Java, from('E') in Groovy "
        "(bare or dotted), delegator.find*(\"E\", ...), and entity-one, entity-and, "
        "entity-condition elements in every non-test XML file that is not an entity-model "
        "file. A from() call with no entity query in its statement and no entity name as "
        "literal is not a site.",
        "Rule reading: a site that names a view-entity is unresolved (a view has no table of "
        "its own; its member entities are declared in another file). Counted in "
        "counts.view_entity_sites. A literal that names no listed entity or view is also "
        "unresolved (counts.sites_naming_no_listed_entity). An entity name that is not a "
        "literal (variable, interpolation) is unresolved.",
        "Write sites read: delegator.create*, store*, remove* with an argument, and the "
        "no-argument create(), createOrStore(), store(), remove() on a value; create-value, "
        "store-value, remove-value in XML. The entity comes from a literal first argument "
        "(via literal), a makeValue(\"E\") in the argument or assigned to the variable in the "
        "same unit (via makeValue), or, as a reading of the receiver rule of the Common "
        "terms, a query that names E assigned to the variable in the same unit (via query: "
        "from, find*, entity-one, find-by-primary-key). The literal I5 row covers via literal "
        "and via makeValue only; the via key lets either reading be computed. A variable "
        "assigned from two entities in its unit, or from none, is unresolved.",
        "A no-argument create(), store(), or remove() on a receiver that is neither bound in "
        "its unit nor declared GenericValue in its unit is not counted at all (the receiver "
        "may be any object), so unresolved writes are under-counted in untyped Groovy.",
        "Raw SQL: string literals passed to prepareStatement, executeQuery, executeUpdate. A "
        "call whose argument holds no listed table name is one unresolved query site, also "
        "when the statement may be a write.",
        "Units: Java and Groovy methods found by braces and a header pattern; a site outside "
        "every method (a Groovy script body) has the whole file as its unit. XML: the "
        "enclosing simple-method, else the whole file.",
        "Not read: entity-auto services (service definitions with default-entity-name), "
        "entity-options and auto-fields in forms, find-by-and, get-related, entity-count, "
        "remove-by-and, store-list, remove-list in minilang, FreeMarker templates, entity "
        "ECA rules, seed and demo data files, getRelated traversals, EntityListIterator and "
        "DynamicViewEntity queries, writes through a list filled element by element "
        "(storeAll(list) resolves only when the list is assigned from one query).",
        "Tests: the gate's test globs plus **/testdef/** and **/test/** (test packages under "
        "the main source root). framework/testtools is a named module of the map and is read.",
        "Hop 1 is not implemented: every write site is hop 0.",
    ]


# ----------------------------------------------------------- JPA and Hibernate

REL = re.compile(r"@(ManyToOne|OneToMany|OneToOne|ManyToMany|Any|ManyToAny)\b")
ANNOT = re.compile(r"@[\w.]+\s*(\((?:[^()]|\((?:[^()]|\([^()]*\))*\))*\))?")
DECL = re.compile(r"\s*(?:(?:private|protected|public|final|transient|static)\s+)*"
                  r"([\w.]+)\s*(<[^;=(]*>)?(?:\[\])?\s+\w+\s*(?:$|=|\()")
QUERY_M = re.compile(r"(find|get|exists|count|read|query|search|stream)")
WRITE_M = re.compile(r"(save|delete|remove|insert|update)")
EM_TYPES = {"EntityManager", "Session"}
JDBC_TYPES = {"JdbcTemplate", "NamedParameterJdbcTemplate", "JdbcOperations"}


def jpa_links(path, code, cls2table, sink):
    """Association annotations of one entity file (the first class, as in the gate)."""
    me = cls2table.get(G.CLASS_RE.search(code).group(1))
    for m in REL.finditer(code):
        end = code.find(";", m.end())
        chunk = code[m.start():end if end > 0 else len(code)]
        ln = line(code, m.start())
        if m.group(1) in ("Any", "ManyToAny"):
            sink.link(path, ln, me, None, "association-only", True)
            continue
        d = DECL.match(ANNOT.sub("", chunk))
        target = re.search(r"targetEntity\s*=\s*([\w.]+)\.class", chunk)
        target = (target.group(1) if target else
                  re.findall(r"[\w.]+", d.group(2))[-1] if d and d.group(2) else d.group(1) if d else "")
        to = cls2table.get(target.split(".")[-1])
        if me is None or to is None:
            sink.n["associations_with_an_end_that_is_not_a_table"] += 1
            continue
        sink.link(path, ln, me, to, "association-only" if "NO_CONSTRAINT" in chunk else "fk")


def jpa_repo(code, cls2table):
    """(repository name, bound entity) of a repository interface, else None."""
    m = re.search(r"\binterface\s+(\w+)\s+extends\s+([^{]+)\{", code)
    e = m and re.search(r"\w*Repository\w*\s*<\s*([\w.]+)", m.group(2))
    e = e and e.group(1).split(".")[-1]
    return (m.group(1), e) if e in cls2table else None


def jpa_strings(path, code, ctx, sink):
    """Sites written as a query string at its declaration: @Query, @NamedQuery.
    Returns {method or query name: [(table, is_write, kind)]}."""
    out = {}
    for m in re.finditer(r"@(Query|NamedQuery|NamedNativeQuery)\s*\(", code):
        args = span(code, m.end(), False)
        native = m.group(1) == "NamedNativeQuery" or re.search(r"nativeQuery\s*=\s*true", args)
        found = (sql_tables(args, ctx["sql"]) if native else
                 [(ctx["cls"][e], w) for e, w in sql_tables(args, ctx["jpql"], False)])
        for table, write in found or [(None, False)]:
            sink.site(write, path, line(code, m.start()), table, "raw" if native else "orm")
        if m.group(1) == "Query":
            name = re.compile(r"(?<![@\w.])(\w+)\s*\(").search(code, m.end() + len(args))
        else:
            name = re.search(r"\bname\s*=\s*\"([^\"]+)\"", args)
        if name:
            out[name.group(1)] = [(t, w, "raw" if native else "orm") for t, w in found]
    return out


def jpa_sites(path, code, ctx, sink):
    """Call sites of one source: bound repositories, the entity manager, JDBC.
    shortcut: a receiver's declared type is looked up in the whole file, not in
    its unit; a name declared with two types in one file is unresolved. Upgrade
    to unit scopes if a corpus repository uses this data layer."""
    types = {}
    for m in re.finditer(r"\b([A-Z]\w*)(?:<[^;(){}]*>)?\s+(\w+)\s*(?=[;,)=:])", code):
        types.setdefault(m.group(2), set()).add(m.group(1))
    one = lambda v: next(iter(types[v])) if len(types.get(v, ())) == 1 else None  # noqa: E731
    for m in re.finditer(r"\b(\w+)\s*(\.|::)\s*(\w+)\s*(\(?)", code):
        var, meth = m.group(1), m.group(3)
        kinds = types.get(var, set())
        ln, args = line(code, m.start()), span(code, m.end(), False) if m.group(4) else ""
        if kinds & set(ctx["repos"]):
            t = ctx["cls"][ctx["repos"][one(var)]] if one(var) in ctx["repos"] else None
            declared = ctx["queries"].get(meth)
            if declared is not None:  # a method with a query string: the string decides
                for table, write, kind in declared or [(None, False, "orm")]:
                    sink.site(write, path, ln, table, kind)
            elif WRITE_M.match(meth) or QUERY_M.match(meth):
                sink.site(bool(WRITE_M.match(meth)), path, ln, t, "orm")
        elif kinds & EM_TYPES and m.group(4):
            if meth == "find":
                e = re.match(r"([\w.]+)\.class", args)
                sink.site(False, path, ln, e and ctx["cls"].get(e.group(1).split(".")[-1]), "orm")
            elif meth in ("createQuery", "createNativeQuery"):
                native = meth == "createNativeQuery"
                found = (sql_tables(args, ctx["sql"]) if native else
                         [(ctx["cls"][e], w) for e, w in sql_tables(args, ctx["jpql"], False)])
                for table, write in found or [(None, False)]:
                    sink.site(write, path, ln, table, "raw" if native else "orm")
            elif meth == "createNamedQuery":
                for table, write, kind in ctx["queries"].get(lit(span(code, m.end(), True)) or "") \
                        or [(None, False, "orm")]:
                    sink.site(write, path, ln, table, kind)
            elif meth in ("persist", "merge", "remove"):
                new = re.match(r"new\s+([\w.]+)", args)
                e = new.group(1).split(".")[-1] if new else one(args) if re.fullmatch(r"\w+", args) else None
                sink.site(True, path, ln, ctx["cls"].get(e), "orm")
        elif kinds & JDBC_TYPES and m.group(4) and re.match(r"query|update|batchUpdate|execute", meth):
            for table, write in sql_tables(args, ctx["sql"]) or [(None, False)]:
                sink.site(write, path, ln, table, "raw")


def run_jpa(cfg, sha, tree, files, read, sink, tables):
    clone = cfg["clone"]
    ddl = [p for p in (l.split(":", 1)[1] for l in G.git(
        clone, "grep", "-l", "-i", "-E", r"foreign key|addForeignKeyConstraint", sha, "--",
        "*.sql", "*.xml").splitlines()) if not is_test(p)]
    if ddl:
        sys.exit(f"DDL files declare foreign keys; reading them is not implemented: {ddl}")
    rows, _, info = G.jpa_tables(clone, sha)
    facts = {p: G.jpa_class(read(p)) for p in
             [p for _, p in rows if p] + info["single_table_children"]}
    cls2table = {facts[p]["cls"]: t for t, p in rows if p}
    for _ in facts:  # single-table children take the table of their superclass
        for f in facts.values():
            if f["cls"] not in cls2table and f["sup"] in cls2table:
                cls2table[f["cls"]] = cls2table[f["sup"]]
    if not set(cls2table.values()) <= set(tables):
        sys.exit("entity classes do not resolve to the table list of gate.json")
    java = {p: strip(read(p)) for p in files if p.endswith(".java")}
    ctx = {"cls": cls2table, "sql": {t.lower(): t for t in tables},
           "jpql": {c.lower(): c for c in cls2table}, "repos": {}, "queries": {}}
    for p, code in java.items():
        repo = jpa_repo(code, cls2table)
        if repo:
            ctx["repos"][repo[0]] = repo[1]
        ctx["queries"].update(jpa_strings(p, code, ctx, sink))
    for p, code in java.items():
        if p in facts:
            jpa_links(p, code, cls2table, sink)
        jpa_sites(p, code, ctx, sink)
    sink.n["bound_repositories"] = len(ctx["repos"])
    return [
        "JPA and Hibernate. Links (DC4): one link per @ManyToOne, @OneToMany, @OneToOne, or "
        "@ManyToMany in an entity file whose target (targetEntity, else the last type "
        "argument, else the declared type) is an entity with a table. Level fk unless the "
        "declaration names ConstraintMode.NO_CONSTRAINT, as the I5 row says; whether the "
        "schema is generated from the mapping at all is not checked. A many-to-many is one "
        "link between the two entity tables. @Any and @ManyToAny are polymorphic. The script "
        "stops when a non-test .sql or .xml file declares a foreign key (the DDL clause of "
        "the row is not implemented); none exists here.",
        "Query sites read: a call (or method reference) on a receiver whose declared type is "
        "a repository interface bound to an entity, for methods starting with find, get, "
        "exists, count, read, query, search, stream; an @Query, @NamedQuery, or "
        "@NamedNativeQuery string at its declaration; find(X.class), createQuery, "
        "createNamedQuery, createNativeQuery on a receiver typed EntityManager or Session; "
        "JdbcTemplate calls with an SQL literal (raw). Rule reading: a repository method "
        "that carries a query string is one site at the declaration and one site per call.",
        "Write sites read: save*, delete*, remove*, insert*, update* on a bound repository; "
        "persist, merge, remove with an argument that is new X(...) or a name declared with "
        "an entity type; JPQL or SQL UPDATE, DELETE, and INSERT strings.",
        "Receiver types are looked up in the whole file, not the unit (a field, a "
        "constructor parameter, a parameter, or a local); a name declared with two types in "
        "one file is unresolved. A value declared with var is unresolved.",
        "Not read: the Criteria API and specifications, derived query methods that are never "
        "called, XML mapping files, receivers reached through a getter, entity classes "
        "nested in another class, @MappedSuperclass and @Embeddable associations.",
        "Hop 1 is not implemented: every write site is hop 0.",
    ]


# ------------------------------------------------------------------- driver

def is_test(path):
    return G.is_test(path) or any(fnmatch(path, g) for g in EXTRA_TEST_GLOBS)


def extract(name, clone, out_dir, gate=None):
    cfg = dict(G.ADAPTERS[name], clone=str(clone))
    mm = json.loads((ROOT / "data" / "module-maps" / f"{name}.json").read_text())
    modules, excludes, residual = mm["modules"], mm.get("exclude", []), mm.get("residual")
    if gate is None:  # a mutated copy: its own table list, by the gate's own function
        sha = G.git(clone, "rev-parse", "HEAD").strip()
        tree = G.git(clone, "ls-tree", "-r", "--name-only", sha).splitlines()
        gate = {"repo": cfg["repo"], "sha": sha, "table_ownership": G.table_ownership(
            cfg, sha, set(tree), modules, excludes, residual, [])}
        (out_dir / "gate.json").write_text(json.dumps(gate, indent=1) + "\n")
    sha = gate["sha"]
    tree = G.git(clone, "ls-tree", "-r", "--name-only", sha).splitlines()
    tables = [t["table"] for t in gate["table_ownership"]["tables"]]
    files = sorted(p for p in tree if p.endswith((".java", ".groovy", ".xml"))
                   and not is_test(p) and not any(fnmatch(p, g) for g in excludes))
    read = lambda p: G.git(clone, "show", f"{sha}:{p}")  # noqa: E731
    sink = Sink(modules, excludes, residual)
    layer, run = (("OFBiz entity engine", run_ofbiz) if cfg["schema"] == "ofbiz-entitymodel"
                  else ("JPA and Hibernate", run_jpa))
    caveats = run(cfg, sha, tree, files, read, sink, tables)
    assert all(s["table"] in tables for s in sink.q + sink.w)
    key = lambda r: (r["file"], r["line"], json.dumps(r, sort_keys=True))  # noqa: E731
    named = lambda rows: sum(1 for r in rows if r["module"])  # noqa: E731
    share = lambda n, u: None if n + u == 0 else round(n / (n + u), 4)  # noqa: E731
    counts = dict(sorted(sink.n.items()), files_scanned=len(files),
                  links_fk=sum(l["level"] == "fk" for l in sink.links),
                  links_association_only=sum(l["level"] == "association-only" for l in sink.links),
                  query_sites=len(sink.q), query_sites_in_named_modules=named(sink.q),
                  write_sites=len(sink.w), write_sites_in_named_modules=named(sink.w),
                  resolved_query_share=share(named(sink.q), sink.unres[0]),
                  resolved_write_share=share(named(sink.w), sink.unres[1]))
    data = {"repo": cfg["repo"], "sha": sha, "data_layer": layer, "residual": residual,
            "links": sorted(sink.links, key=key), "query_sites": sorted(sink.q, key=key),
            "unresolved_query_sites": sink.unres[0], "write_sites": sorted(sink.w, key=key),
            "unresolved_write_sites": sink.unres[1], "counts": counts, "script": SCRIPT,
            "caveats": caveats + ["Unresolved counts cover files in named modules only, as the "
                                  "resolved share does; the rest is in counts."]}
    (out_dir / "data.json").write_text(json.dumps(data, indent=1) + "\n")
    print(name, json.dumps({**counts, "unresolved_query_sites": sink.unres[0],
                            "unresolved_write_sites": sink.unres[1]}))
    if MANIFEST in tree:  # a mutated copy: every injected item must be in the output
        want, ok = json.loads(read(MANIFEST)), True
        for w in want:
            rows = data[w.pop("in")]
            hit = any(all(r.get(k) == v for k, v in w.items()) for r in rows)
            ok &= hit
            print("injected", "detected" if hit else "MISSED", json.dumps(w, sort_keys=True))
        if not ok:
            sys.exit("mutation check failed")


# ------------------------------------------------------------------ mutator

MUT_OFBIZ = {
    "applications/party/entitydef/zz_mutation_entitymodel.xml": """<?xml version="1.0" encoding="UTF-8"?>
<entitymodel>
    <entity entity-name="ZzMutationProbe" package-name="org.apache.ofbiz.party.zz">
        <field name="probeId" type="id"/>
        <field name="orderId" type="id"/>
        <prim-key field="probeId"/>
        <relation type="one-nofk" rel-entity-name="OrderHeader">
            <key-map field-name="orderId"/>
        </relation>
    </entity>
</entitymodel>
""",
    "applications/party/src/main/java/org/apache/ofbiz/party/zz/ZzMutation.java": """package org.apache.ofbiz.party.zz;

public class ZzMutation {
    public static void run(Delegator delegator, SQLProcessor sqlP) throws Exception {
        GenericValue found = EntityQuery.use(delegator).from("OrderHeader").queryFirst();
        sqlP.prepareStatement("SELECT ORDER_ID FROM ORDER_ITEM " + "WHERE QUANTITY > 1");
        GenericValue made = delegator.makeValue("OrderRole");
        made.create();
    }
}
""",
    "applications/party/src/main/groovy/org/apache/ofbiz/party/zz/ZzMutation.groovy": """Map zzMutation() {
    GenericValue product = from('Product').where(productId: 'x').queryOne()
    GenericValue made = makeValue('ProductPrice', parameters)
    made.create()
    return success()
}
""",
    "applications/party/minilang/zz/ZzMutation.xml": """<?xml version="1.0" encoding="UTF-8"?>
<simple-methods>
    <simple-method method-name="zzMutation">
        <entity-one entity-name="Facility" value-field="facility"/>
        <make-value entity-name="Shipment" value-field="newEntity"/>
        <create-value value-field="newEntity"/>
    </simple-method>
</simple-methods>
""",
}
WANT_OFBIZ = [
    {"in": "links", "file": "applications/party/entitydef/zz_mutation_entitymodel.xml",
     "from_table": "ZZ_MUTATION_PROBE", "to_table": "ORDER_HEADER", "level": "association-only"},
    {"in": "query_sites", "file": "applications/party/src/main/java/org/apache/ofbiz/party/zz/ZzMutation.java",
     "module": "party", "table": "ORDER_HEADER", "kind": "orm", "line": 5},
    {"in": "query_sites", "file": "applications/party/src/main/java/org/apache/ofbiz/party/zz/ZzMutation.java",
     "module": "party", "table": "ORDER_ITEM", "kind": "raw", "line": 6},
    {"in": "write_sites", "file": "applications/party/src/main/java/org/apache/ofbiz/party/zz/ZzMutation.java",
     "module": "party", "table": "ORDER_ROLE", "kind": "orm", "line": 8},
    {"in": "query_sites", "file": "applications/party/src/main/groovy/org/apache/ofbiz/party/zz/ZzMutation.groovy",
     "module": "party", "table": "PRODUCT", "kind": "orm", "line": 2},
    {"in": "write_sites", "file": "applications/party/src/main/groovy/org/apache/ofbiz/party/zz/ZzMutation.groovy",
     "module": "party", "table": "PRODUCT_PRICE", "kind": "orm", "line": 4},
    {"in": "query_sites", "file": "applications/party/minilang/zz/ZzMutation.xml",
     "module": "party", "table": "FACILITY", "kind": "orm", "line": 4},
    {"in": "write_sites", "file": "applications/party/minilang/zz/ZzMutation.xml",
     "module": "party", "table": "SHIPMENT", "kind": "orm", "line": 6},
]
MUT_JPA = {
    "src/main/java/example/catalog/domain/ZzMutationLink.java": """package example.catalog.domain;

@Entity
@Table(name = "zz_mutation_link")
public class ZzMutationLink {
    @Id
    private Long id;
    @ManyToOne
    @JoinColumn(name = "book_id", foreignKey = @ForeignKey(ConstraintMode.NO_CONSTRAINT))
    private example.borrow.domain.Book book;
}
""",
    "src/main/java/example/catalog/application/ZzMutationSites.java": """package example.catalog.application;

public class ZzMutationSites {
    private final BookRepository books;
    private final EntityManager em;
    private final JdbcTemplate jdbc;

    public void run(Hold hold) {
        books.findAll();
        jdbc.queryForList("SELECT id FROM borrow_holds");
        em.remove(hold);
    }
}
""",
}
WANT_JPA = [
    {"in": "links", "file": "src/main/java/example/catalog/domain/ZzMutationLink.java",
     "from_table": "zz_mutation_link", "to_table": "borrow_books", "level": "association-only"},
    {"in": "query_sites", "file": "src/main/java/example/catalog/application/ZzMutationSites.java",
     "module": "catalog", "table": "borrow_books", "kind": "orm", "line": 9},
    {"in": "query_sites", "file": "src/main/java/example/catalog/application/ZzMutationSites.java",
     "module": "catalog", "table": "borrow_holds", "kind": "raw", "line": 10},
    {"in": "write_sites", "file": "src/main/java/example/catalog/application/ZzMutationSites.java",
     "module": "catalog", "table": "borrow_holds", "kind": "orm", "line": 11},
]


def mutate(src, dst):
    name = next(n for n, c in G.ADAPTERS.items() if c["clone"] == src.name)
    ofbiz = G.ADAPTERS[name]["schema"] == "ofbiz-entitymodel"
    sha = json.loads((ROOT / "data" / "raw" / name / "smells" / "gate.json").read_text())["sha"]
    dst.mkdir(parents=True)
    sh = lambda cmd: subprocess.run(cmd, shell=True, check=True, cwd=dst)  # noqa: E731
    subprocess.run(f"git -C '{src}' archive {sha} | tar -x -C '{dst}'", shell=True, check=True)
    for path, text in (MUT_OFBIZ if ofbiz else MUT_JPA).items():
        assert not (dst / path).exists()
        (dst / path).parent.mkdir(parents=True, exist_ok=True)
        (dst / path).write_text(text)
    if ofbiz:  # an entity-model file is read only when its component registers it
        comp = dst / "applications/party/ofbiz-component.xml"
        reg = '<entity-resource type="model" reader-name="main" loader="main" ' \
              'location="entitydef/zz_mutation_entitymodel.xml"/>\n</ofbiz-component>'
        comp.write_text(comp.read_text().replace("</ofbiz-component>", reg))
    (dst / MANIFEST).write_text(json.dumps(WANT_OFBIZ if ofbiz else WANT_JPA, indent=1) + "\n")
    sh("git init -q && git add -A -f && git -c user.name=mutation "
       "-c user.email=mutation@example.invalid commit -q -m mutation")
    print(f"{name}: mutated copy at {dst}")


def selftest():
    sink = Sink({"a": ["a/**"], "b": ["b/**"], "rest": ["*"]}, (), "rest")
    # OFBiz: one fk, one association, queries, a raw query, writes, unresolved sites
    ent, views = {}, set()
    model = ('<entitymodel><entity entity-name="OrderHeader"><!-- <relation type="one" '
             'fk-name="NO" rel-entity-name="Party"/> -->\n<relation type="one" fk-name="OH_P" '
             'rel-entity-name="Party"/>\n<relation type="many" rel-entity-name="OrderItem"/>'
             '<relation type="one" rel-entity-name="SomeView"/></entity>'
             '<entity entity-name="Party" table-name="PTY"/><entity entity-name="OrderItem"/>'
             '<view-entity entity-name="SomeView"/></entitymodel>')
    ofbiz_model("b/m.xml", model, ent, views)
    assert ent == {"OrderHeader": "ORDER_HEADER", "Party": "PTY", "OrderItem": "ORDER_ITEM"}
    ofbiz_model("b/m.xml", model, ent, views, sink)
    assert [(l["to_table"], l["level"], l["line"]) for l in sink.links] == [
        ("PTY", "fk", 2), ("ORDER_ITEM", "association-only", 3)]
    tbl = ofbiz_resolver(ent, views, sink)
    java = strip('''class S {
    public static Map<String, Object> f(Delegator delegator, String n) throws GenericEntityException {
        // EntityQuery.use(delegator).from("Party")
        GenericValue oh = EntityQuery.use(delegator).from("OrderHeader").where("a", 1).queryOne();
        delegator.findOne("Party", true);
        EntityQuery.use(delegator).from(n).queryList();
        EntityQuery.use(delegator).from("SomeView").queryList();
        JSON.from("OrderItem2"); Instant.from(n);
        sqlP.prepareStatement("SELECT * FROM order_item oi " + "JOIN PTY p ON 1=1");
        oh.store();
        GenericValue v = delegator.makeValue("OrderItem");
        delegator.create(v);
        delegator.removeByAnd("Party", m);
        delegator.storeAll(list);
    }
    void g(GenericValue oh) { oh.remove(); x.remove(); }
}''')
    ofbiz_code("a/S.java", java, False, sink, tbl, {"order_item": "ORDER_ITEM", "pty": "PTY"},
               set(ent) | views)
    assert [(s["line"], s["table"], s["kind"]) for s in sink.q] == [
        (4, "ORDER_HEADER", "orm"), (5, "PTY", "orm"), (9, "ORDER_ITEM", "raw"), (9, "PTY", "raw")]
    assert [(s["line"], s["table"], s["via"]) for s in sorted(sink.w, key=lambda s: s["line"])] == [
        (10, "ORDER_HEADER", "query"), (12, "ORDER_ITEM", "makeValue"), (13, "PTY", "literal")]
    assert sink.unres == [2, 2] and sink.n["view_entity_sites"] == 1  # from(n), view; storeAll, g
    sink.q.clear(), sink.w.clear()
    ofbiz_code("a/s.groovy", strip("def f() {\n x = from('Party').queryOne()\n x?.remove()\n"
                                   " y = select('a')\n  .from(\"OrderItem\").queryFirst()\n}"),
               True, sink, tbl, {}, set(ent))
    assert [(s["line"], s["table"]) for s in sink.q + sink.w] == [(2, "PTY"), (5, "ORDER_ITEM"), (3, "PTY")]
    sink.q.clear(), sink.w.clear()
    ofbiz_xml("a/x.xml", '<simple-method method-name="a"><make-value entity-name="Party" '
              'value-field="n"/>\n<create-value value-field="n"/></simple-method>\n<simple-method '
              'method-name="b"><entity-one entity-name="OrderItem" value-field="n"/>\n'
              '<entity-and entity-name="${e}"/><store-value value-field="n"/>'
              '<remove-value value-field="z"/><form default-entity-name="Party"/></simple-method>',
              sink, tbl)
    assert [(s["line"], s["table"]) for s in sink.q] == [(3, "ORDER_ITEM")]
    assert [(s["line"], s["table"], s["via"]) for s in sink.w] == [(2, "PTY", "makeValue"),
                                                                 (4, "ORDER_ITEM", "query")]
    assert sink.unres == [3, 3]
    # JPA: association with and without a constraint, repository, JPQL, raw SQL, writes
    sink = Sink({"a": ["a/**"], "b": ["b/**"]}, (), None)
    cls = {"Order": "orders", "User": "users"}
    jpa_links("a/Order.java", strip('''@Entity class Order {
    @ManyToOne(fetch = FetchType.LAZY) @JoinColumn(name = "u") private User user;
    @OneToMany(mappedBy = "o") @JoinColumn(foreignKey = @ForeignKey(ConstraintMode.NO_CONSTRAINT))
    private List<User> watchers = new ArrayList<>();
    @OneToOne private Money price; }'''), cls, sink)
    assert [(l["to_table"], l["level"]) for l in sink.links] == [("users", "fk"), ("users", "association-only")]
    ctx = {"cls": cls, "sql": {"orders": "orders", "users": "users"},
           "jpql": {"order": "Order", "user": "User"}, "repos": {}, "queries": {}}
    repo = strip('interface UserRepository extends CrudRepository<User, Long> {\n'
                 ' @Query("""\n  SELECT u FROM User u JOIN u.orders o\n  """)\n List<User> active();\n'
                 ' @Query(value = "delete from orders", nativeQuery = true) void wipe(); }')
    ctx["repos"].update([jpa_repo(repo, cls)])
    ctx["queries"].update(jpa_strings("b/UserRepository.java", repo, ctx, sink))
    assert ctx["repos"] == {"UserRepository": "User"} and ctx["queries"] == {
        "active": [("users", False, "orm")], "wipe": [("orders", True, "raw")]}
    jpa_sites("a/S.java", strip('''class S { private final UserRepository users; EntityManager em; JdbcTemplate jdbc;
    void f(Order o) { users.findById(1); Optional.of(o).map(users::save); users.active();
      em.persist(o); var x = make(); em.merge(x); em.find(User.class, 1);
      em.createQuery("select o from Order o"); jdbc.update("UPDATE users SET a = 1"); users.flush(); } }'''),
              ctx, sink)
    assert sorted((s["file"], s["table"], s["kind"]) for s in sink.q) == [
        ("a/S.java", "orders", "orm"), ("a/S.java", "users", "orm"), ("a/S.java", "users", "orm"),
        ("a/S.java", "users", "orm"), ("b/UserRepository.java", "users", "orm")]
    assert sorted((s["file"], s["table"], s["kind"]) for s in sink.w) == [
        ("a/S.java", "orders", "orm"), ("a/S.java", "users", "orm"), ("a/S.java", "users", "raw"),
        ("b/UserRepository.java", "orders", "raw")]
    assert sink.unres == [0, 1]  # em.merge(x) with x declared by var
    print("selftest ok")


def main():
    a = sys.argv[1:]
    if a == ["--selftest"]:
        return selftest()
    if len(a) == 3 and a[0] == "--mutate":
        return mutate(Path(a[1]).resolve(), Path(a[2]).resolve())
    if len(a) == 4 and a[0] in G.ADAPTERS and a[1] == "--tree":
        out = Path(a[3]).resolve()
        out.mkdir(parents=True, exist_ok=True)
        return extract(a[0], Path(a[2]).resolve(), out)
    if len(a) != 1 or a[0] not in G.ADAPTERS or G.ADAPTERS[a[0]]["schema"] == "none":
        sys.exit(__doc__)
    out = ROOT / "data" / "raw" / a[0] / "smells"
    extract(a[0], ROOT / "workdir" / G.ADAPTERS[a[0]]["clone"], out,
            json.loads((out / "gate.json").read_text()))


if __name__ == "__main__":
    main()
