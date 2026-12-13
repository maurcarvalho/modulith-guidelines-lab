#!/usr/bin/env python3
"""Data-family extractor (I5) for the Shopware data abstraction layer, plus the
Doctrine DBAL row for raw access (analysis/SMELL-RULEBOOKS.md, Part 3).

Writes the links, query sites, and write sites of the data.json contract in
scripts/smells_data.py. It computes no rate and reads no owner. The adapter,
the module matcher, and the table list reader come from scripts/smells_gate_php.py.

Forms read:
  association   new FkField / ManyToOneAssociationField / OneToManyAssociationField /
                OneToOneAssociationField / ManyToManyAssociationField in an entity
                definition or an entity extension; the matching attributes of an
                attribute entity
  foreign key   CONSTRAINT ... FOREIGN KEY ... REFERENCES in the migrations and the
                bootstrap schema, replayed in migration order with drops
  query (orm)   search, searchIds, aggregate on an entity repository
  write (orm)   create, update, upsert, delete on an entity repository
  query (raw)   from, join, leftJoin, innerJoin, rightJoin with a table argument;
                FROM and JOIN in a SQL literal passed to an execution call
  write (raw)   insert, update, delete with a table argument; INTO, UPDATE,
                DELETE FROM in a SQL literal passed to an execution call
A repository names its entity through the service configuration (XML and PHP):
the argument `<entity>.repository` at the position of a constructor parameter.

Usage:
  python3.13 scripts/smells_data_shopware.py shopware           # -> data/raw/shopware/smells/data.json
  python3.13 scripts/smells_data_shopware.py shopware --tree D  # read tree D instead, -> D/data.json
  python3.13 scripts/smells_data_shopware.py --mutate SRC DST   # copy SRC to DST with injected violations
  python3.13 scripts/smells_data_shopware.py --selftest
"""
import collections
import fnmatch
import json
import os
import re
import shutil
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from smells_gate_php import ADAPTERS, ROOT, TEST_SEGMENT, Repo, php_header, read_shopware, resolve  # noqa: E402

SCRIPT = "scripts/smells_data_shopware.py"
DATA_LAYER = "Shopware data abstraction layer; Doctrine DBAL"

# field class -> (index of the target argument, index of the mapping argument)
ASSOC = {"FkField": (2, None), "ManyToOneAssociationField": (2, None),
         "OneToManyAssociationField": (1, None), "OneToOneAssociationField": (3, None),
         "ManyToManyAssociationField": (1, 2)}
ATTR_RE = re.compile(r"#\[(ForeignKey|ManyToOne|OneToMany|OneToOne|ManyToMany)\(\s*[^)]*?entity:\s*'(\w+)'")
EXT_RE = re.compile(r"function\s+getEntityName\(\)[^{]*\{\s*return\s+(?:'(\w+)'|(\w+)::ENTITY_NAME)"
                    r"|function\s+getDefinitionClass\(\)[^{]*\{\s*return\s+(\w+)::class")
REPO_TYPES = {"EntityRepository", "SalesChannelRepository"}
DBAL_TYPES = {"Connection", "QueryBuilder"}
REPO_ID = re.compile(r"^(?:sales_channel\.)?(\w+)\.repository$")
ORM_Q, ORM_W = {"search", "searchIds", "aggregate"}, {"create", "update", "upsert", "delete"}
EXEC_W = {"executeStatement", "executeUpdate"}
EXEC = EXEC_W | {"executeQuery", "prepare", "fetchOne", "fetchAssociative", "fetchNumeric",
                 "fetchAllAssociative", "fetchAllAssociativeIndexed", "fetchAllKeyValue",
                 "fetchAllNumeric", "fetchFirstColumn", "iterateAssociative",
                 "iterateAssociativeIndexed", "iterateKeyValue", "iterateNumeric", "iterateColumn"}
JOINS = {"join", "leftJoin", "innerJoin", "rightJoin"}
HOLE = "\x00"  # stands for a piece of a SQL literal that is not literal text
# shortcut: the first table after each keyword only (FROM a, b reads a), upgrade
# if comma joins turn out to matter.
SQL_RE = re.compile(r"(?<![\w`])(DELETE\s+FROM|FROM|JOIN|INTO|UPDATE)\s+[`\"']?(\w+|[\x00%])(\x00?)", re.I)
MIG_RE = re.compile(
    r"(CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?|ALTER\s+TABLE\s+|DROP\s+TABLE\s+(?:IF\s+EXISTS\s+)?)[`\"]?(\w+|[^\s`\w])"
    r"|(?:CONSTRAINT\s+`?([\w.]+)`?\s+)?FOREIGN\s+KEY\s*(?:`[\w.]+`\s*)?\(([^)]*)\)\s*REFERENCES\s+[`\"]?(\w+)?"
    r"|DROP\s+FOREIGN\s+KEY\s+`?([\w.]+)`?"
    r"|dropForeignKeyIfExists\(\s*\$\w+\s*,\s*'(\w+)'\s*,\s*(?:'([\w.]+)')?"
    r"|dropTableIfExists\(\s*\$\w+\s*,\s*'(\w+)'", re.I)

_PARSER = None


def parse(src):
    global _PARSER
    if _PARSER is None:
        from tree_sitter_language_pack import get_parser
        _PARSER = get_parser("php")
    return _PARSER.parse(src.encode("utf-8")).root_node


def text(n):
    return n.text.decode("utf-8", "replace")


def walk(n, types):
    stack = [n]
    while stack:
        n = stack.pop()
        if n.type in types:
            yield n
        stack.extend(reversed(n.children))


def args(call):
    a = next((c for c in call.children if c.type == "arguments"), None)
    return [c.named_children[-1] for c in a.named_children if c.type == "argument" and c.named_children] if a else []


def line(n):
    return n.start_point[0] + 1


def short_type(n):
    t = next(walk(n, {"named_type"}), None)
    return text(t).rsplit("\\", 1)[-1] if t else None


def var_name(n):
    return text(n).lstrip("$")


# ---------------------------------------------------------------- foreign keys

def foreign_keys(sources):
    """{(table, constraint name): (referenced table, file, line)} after replaying
    (file, text) pairs in order, and the count of constraints whose table or
    target is not literal text."""
    fks, dynamic = {}, 0
    for f, src in sources:
        cur = None
        for m in MIG_RE.finditer(src):
            if m.group(1):
                cur = m.group(2) if re.fullmatch(r"\w+", m.group(2)) else None
                if m.group(1).upper().startswith("DROP") and cur:
                    fks = {k: v for k, v in fks.items() if k[0] != cur}
            elif m.group(6):
                fks.pop((cur, m.group(6)), None)
            elif m.group(7):
                fks.pop((m.group(7), m.group(8)), None)
            elif m.group(9):
                fks = {k: v for k, v in fks.items() if k[0] != m.group(9)}
            elif cur and m.group(5):
                name = m.group(3) or re.sub(r"[\s`]", "", m.group(4))
                fks[(cur, name)] = (m.group(5), f, src.count("\n", 0, m.start()) + 1)
            else:
                dynamic += 1
    return fks, dynamic


# ---------------------------------------------------------------- SQL literals

def pieces(n, strvars, depth=0):
    """Literal text of an expression as a list of str, None for anything else."""
    t = n.type
    if t in ("string_content", "nowdoc_string", "escape_sequence"):
        return [text(n)]
    if t in ("string", "encapsed_string", "heredoc", "nowdoc", "heredoc_body", "nowdoc_body"):
        return [p for c in n.named_children if c.type not in ("heredoc_start", "heredoc_end")
                for p in pieces(c, strvars, depth)]
    if t == "binary_expression" and any(c.type == "." for c in n.children):
        return pieces(n.named_children[0], strvars, depth) + pieces(n.named_children[-1], strvars, depth)
    if t == "parenthesized_expression":
        return pieces(n.named_children[0], strvars, depth)
    if t == "function_call_expression" and text(n.children[0]) == "sprintf" and args(n):
        return pieces(args(n)[0], strvars, depth)
    if t == "variable_name" and depth == 0 and var_name(n) in strvars:  # assigned a literal in the same unit
        return [p for e in strvars[var_name(n)] for p in pieces(e, strvars, 1) + [" "]]
    return [None]


def sql_tables(parts, tables):
    """[(table or None, 'query' | 'write')] of a SQL literal; None is an
    interpolated table name."""
    sql = "".join(HOLE if p is None else p for p in parts)
    out = []
    for m in SQL_RE.finditer(sql):
        kw = m.group(1).upper()
        if kw == "UPDATE" and re.search(r"(KEY|FOR|ON)\s+$", sql[:m.start()], re.I):
            continue  # ON DUPLICATE KEY UPDATE, FOR UPDATE, ON UPDATE CASCADE
        kind = "query" if kw in ("FROM", "JOIN") else "write"
        if m.group(2) in (HOLE, "%") or m.group(3):
            out.append((None, kind))
        elif m.group(2) in tables:
            out.append((m.group(2), kind))
    return out


# ---------------------------------------------------------------- extraction

class Extractor:
    def __init__(self, repo, tables, class_table):
        self.repo, self.tables, self.class_table = repo, tables, class_table
        self.classes = {}                              # fqcn -> class facts
        self.di = collections.defaultdict(dict)        # fqcn -> {argument position or name: entity or None}
        self.assoc = []                                # (from_table, to_table, mapping table, file, line)
        self.q, self.w = set(), set()
        self.n = collections.Counter()

    # -- service configuration: which repository sits at which constructor position
    def bind(self, cls, key, service_id):
        m = REPO_ID.match(service_id or "")
        if m:
            d = self.di[cls.lstrip("\\")]
            d[key] = m.group(1) if d.get(key, m.group(1)) == m.group(1) else None  # two entities: not bound

    def read_xml(self, src):
        for el in ET.fromstring(src.encode("utf-8")).iter():
            if el.tag.rsplit("}", 1)[-1] != "service":
                continue
            cls = el.get("class") or el.get("id") or ""
            for i, a in enumerate(c for c in el if c.tag.rsplit("}", 1)[-1] == "argument"):
                self.bind(cls, a.get("key") if (a.get("key") or "").startswith("$") else i, a.get("id"))

    def read_php_config(self, root, ns, uses):
        for call in walk(root, {"member_call_expression"}):
            if text(call.child_by_field_name("name")) != "args" or not args(call):
                continue
            setter = call.child_by_field_name("object")
            while setter.type == "member_call_expression" and text(setter.child_by_field_name("name")) != "set":
                setter = setter.child_by_field_name("object")
            if setter.type != "member_call_expression" or not args(setter):
                continue
            ident = args(setter)[-1]  # set(id, class): the class is the last argument
            cls = (resolve(text(ident)[:-7], ns, uses) if text(ident).endswith("::class")
                   else text(ident).strip("'\""))
            items = [c for c in args(call)[0].named_children if c.type == "array_element_initializer"]
            for i, item in enumerate(items):
                m = re.fullmatch(r"service\(\s*'([\w.]+)'\s*\)", text(item))
                if m:
                    self.bind(cls, i, m.group(1))

    # -- pass 1: class facts and association fields
    def read_file(self, f, src):
        root = parse(src)
        ns, uses, _ = php_header(src)
        if "->args(" in src and "service(" in src:
            self.read_php_config(root, ns, uses)
        for c in walk(root, {"class_declaration", "trait_declaration"}):
            name = text(c.child_by_field_name("name"))
            base = next((b for b in c.children if b.type == "base_clause"), None)
            body = c.child_by_field_name("body")
            facts = {"file": f, "node": c, "ns": ns, "uses": uses, "props": {}, "ctor": None, "alias": {},
                     "parent": resolve(text(base.named_children[0]), ns, uses) if base else None}
            for m in body.named_children:
                if m.type == "property_declaration":
                    for p in walk(m, {"property_element"}):
                        facts["props"][var_name(p.named_children[0])] = short_type(m)
                elif m.type == "method_declaration" and text(m.child_by_field_name("name")) == "__construct":
                    facts["ctor"] = []
                    for p in m.child_by_field_name("parameters").named_children:
                        if p.type not in ("simple_parameter", "property_promotion_parameter"):
                            continue
                        pn = var_name(p.child_by_field_name("name"))
                        facts["ctor"].append(pn)
                        if p.type == "property_promotion_parameter":
                            facts["props"][pn] = short_type(p)
                            facts["alias"][pn] = pn
                    for a in walk(m, {"assignment_expression"}):
                        left, right = a.child_by_field_name("left"), a.child_by_field_name("right")
                        if text(left).startswith("$this->") and right.type == "variable_name":
                            facts["alias"][text(left)[7:]] = var_name(right)
            self.classes[(ns + "\\" if ns else "") + name] = facts
        self.read_associations(f, src, root, ns, uses)

    def table_of(self, n, facts):
        """Table named by an argument: a string literal, X::class or X::ENTITY_NAME
        of a definition class, or either inside an escape() call. None: not named."""
        if n.type == "string":
            return text(n)[1:-1].strip("`")
        if n.type == "scoped_call_expression" and text(n.child_by_field_name("name")) == "escape" and len(args(n)) == 1:
            return self.table_of(args(n)[0], facts)
        if n.type == "class_constant_access_expression" and text(n.named_children[-1]) in ("class", "ENTITY_NAME"):
            cls = text(n.named_children[0])
            fq = facts.get("self") if cls in ("self", "static") else resolve(cls, facts["ns"], facts["uses"])
            return self.class_table.get(fq)
        return None

    def read_associations(self, f, src, root, ns, uses):
        frm = self.repo_tables_by_file.get(f)
        facts = {"ns": ns, "uses": uses}
        if frm is None and re.search(r"\bextends\s+EntityExtension\b", src):
            m = EXT_RE.search(src)
            if m:
                frm = m.group(1) or self.class_table.get(resolve(m.group(2) or m.group(3), ns, uses))
        attr = re.search(r"^#\[Entity\(\s*'(\w+)'", src, re.M)
        if attr:
            for m in ATTR_RE.finditer(src):
                self.assoc.append((attr.group(1), m.group(2), None, f, src.count("\n", 0, m.start()) + 1))
        for n in walk(root, {"object_creation_expression"}):
            kind = text(n.named_children[0]).rsplit("\\", 1)[-1] if n.named_children else ""
            if kind not in ASSOC:
                continue
            if frm is None:
                self.n["association_fields_outside_a_definition"] += 1
                continue
            ti, mi = ASSOC[kind]
            a = args(n)
            to = self.table_of(a[ti], facts) if len(a) > ti else None
            if to is None:
                self.n["association_fields_target_not_named"] += 1
                continue
            self.assoc.append((frm, to, self.table_of(a[mi], facts) if mi and len(a) > mi else None, f, line(n)))

    # -- pass 2: sites
    def chain(self, fq):
        seen = []
        while fq in self.classes and fq not in seen:
            seen.append(fq)
            fq = self.classes[fq]["parent"]
        return [self.classes[c] for c in seen]

    def class_context(self, fq):
        """(property -> type, property -> bound entity) of a class, with what it inherits."""
        chain = self.chain(fq)
        types = {}
        for c in reversed(chain):
            types.update(c["props"])
        bound = {}
        ctor = next((c for c in chain if c["ctor"] is not None), None)
        if ctor:
            byname = {}
            for key, ent in self.di.get(fq, {}).items():
                if isinstance(key, int) and key < len(ctor["ctor"]):
                    byname[ctor["ctor"][key]] = ent
                elif isinstance(key, str):
                    byname[key.lstrip("$")] = ent
            bound = {p: byname[v] for p, v in ctor["alias"].items() if v in byname}
        return types, bound

    def emit(self, kind, f, ln, table, write, hole):
        """One site. table None: unresolved. A table outside the list is not a site."""
        mod = self.repo.module(f)
        mod = None if mod == self.repo.residual else mod
        what = "write" if write else "query"
        if table is None or hole:
            self.n["unresolved_%s_%s" % (what, "named" if mod else "residual")] += 1
        elif table in self.tables:
            row = (f, ln, mod, table, kind) + ((0,) if write else ())
            (self.w if write else self.q).add(row)
        else:
            self.n["%s_sites_outside_the_table_list" % what] += 1

    def scan_class(self, fq):
        facts = dict(self.classes[fq], self=fq)
        f = facts["file"]
        types, bound = self.class_context(fq)
        raw_ok = facts["raw_ok"]
        for unit in facts["node"].child_by_field_name("body").named_children:
            if unit.type != "method_declaration":
                continue
            ptypes = {var_name(p.child_by_field_name("name")): short_type(p)
                      for p in unit.child_by_field_name("parameters").named_children
                      if p.type in ("simple_parameter", "property_promotion_parameter")}
            strvars, repovars = collections.defaultdict(list), {}

            def recv(o):
                if o.type == "member_access_expression" and text(o.child_by_field_name("object")) == "$this":
                    p = text(o.child_by_field_name("name"))
                    t = types.get(p)
                    return ("repo", bound.get(p)) if t in REPO_TYPES else ("dbal", None) if t in DBAL_TYPES else None
                if o.type == "variable_name":
                    v = var_name(o)
                    if v in repovars:
                        return "repo", repovars[v]
                    t = ptypes.get(v)
                    return ("repo", None) if t in REPO_TYPES else ("dbal", None) if t in DBAL_TYPES else None
                if o.type == "member_call_expression" and text(o.child_by_field_name("name")) == "getRepository":
                    return "repo", (self.table_of(args(o)[0], facts) if args(o) else None)
                return None

            for a in walk(unit, {"assignment_expression", "augmented_assignment_expression"}):
                left, right = a.child_by_field_name("left"), a.child_by_field_name("right")
                if left.type != "variable_name":
                    continue
                r = recv(right)
                if r and r[0] == "repo":
                    repovars[var_name(left)] = r[1]
                elif any(p is not None for p in pieces(right, {}, 1)):
                    strvars[var_name(left)].append(right)
            for call in walk(unit, {"member_call_expression", "nullsafe_member_call_expression"}):
                name_node = call.child_by_field_name("name")
                name, a, ln = text(name_node), args(call), line(name_node)
                r = recv(call.child_by_field_name("object"))
                if r and r[0] == "repo":
                    if name in ORM_Q or name in ORM_W:
                        self.emit("orm", f, ln, r[1], name in ORM_W, False)
                    continue
                if not raw_ok or not a:
                    continue
                if name in EXEC:
                    parts = pieces(a[0], strvars)
                    if all(p is None for p in parts):
                        self.emit("raw", f, ln, None, name in EXEC_W, True)
                    for table, kind in sorted(set(sql_tables(parts, self.tables)), key=str):
                        self.emit("raw", f, ln, table, kind == "write", False)
                elif name == "from" or (name in JOINS and len(a) > 1):
                    self.emit("raw", f, ln, self.table_of(a[0 if name == "from" else 1], facts), False, False)
                elif name in ("insert", "update", "delete") and a[0].type != "array_creation_expression":
                    table = self.table_of(a[0], facts)
                    if table is not None or r:  # a non-literal table counts only on a typed DBAL receiver
                        self.emit("raw", f, ln, table, True, False)


def site_file(f, cfg):
    """Sites are read outside tests and migrations (excluded paths never reach here)."""
    return not (TEST_SEGMENT.search(f) or f.startswith("src/Core/Migration/")
                or any(fnmatch.fnmatch(f, g) for g in cfg["create_globs"]))


def extract(repo, cfg):
    caveats = []
    raw, _, _ = read_shopware(repo, cfg, [])
    tables = sorted(t for t in raw if t not in cfg["bookkeeping"])
    by_file = {f: t for t in tables for f in raw[t]["cands"]}
    class_table = {}
    for f, t in by_file.items():
        ns, _, classes = php_header(repo.read(f))
        for _, cls, _ in classes:
            class_table[(ns + "\\" if ns else "") + cls] = t
    ex = Extractor(repo, set(tables), class_table)
    ex.repo_tables_by_file = by_file
    files = repo.php_files()
    for f in files:
        ex.read_file(f, repo.read(f))
    for f in repo.files:
        if f.endswith(".xml") and f.startswith("src/") and not repo.excluded(f):
            src = repo.read(f)
            if "<service" in src:
                ex.read_xml(src)
    for fq in sorted(ex.classes):
        f = ex.classes[fq]["file"]
        if site_file(f, cfg):
            src = repo.read(f)
            ex.classes[fq]["raw_ok"] = "Doctrine\\DBAL" in src or "\\Dbal\\" in src
            ex.scan_class(fq)
    scanned = sum(1 for f in files if site_file(f, cfg))

    # foreign keys, in the order the gate replays the creating files
    globs = cfg["create_globs"]
    hits = sorted((i, os.path.basename(f), f) for f in repo.files for i, g in enumerate(globs) if fnmatch.fnmatch(f, g))
    fks, dynamic = foreign_keys((f, repo.read(f)) for _, _, f in hits)
    tset = set(tables)
    fk_pairs = {frozenset((t, ref)) for (t, _), (ref, _, _) in fks.items()}
    fk_dir = {(t, ref) for (t, _), (ref, _, _) in fks.items()}
    links = [{"from_table": t, "to_table": ref, "level": "fk", "polymorphic": False, "file": f, "line": ln}
             for (t, _), (ref, f, ln) in fks.items() if t in tset and ref in tset]
    for frm, to, mapping, f, ln in ex.assoc:
        if frm not in tset or to not in tset:
            ex.n["association_fields_outside_the_table_list"] += 1
            continue
        constrained = ((mapping, frm) in fk_dir and (mapping, to) in fk_dir) if mapping \
            else frozenset((frm, to)) in fk_pairs
        links.append({"from_table": frm, "to_table": to, "level": "fk" if constrained else "association-only",
                      "polymorphic": False, "file": f, "line": ln})
    links.sort(key=lambda r: (r["file"], r["line"], r["from_table"], r["to_table"], r["level"]))
    qs = [dict(zip(("file", "line", "module", "table", "kind"), r)) for r in sorted(ex.q, key=str)]
    ws = [dict(zip(("file", "line", "module", "table", "kind", "hop"), r)) for r in sorted(ex.w, key=str)]
    counts = {"files_scanned": scanned, "php_files_parsed": len(files), "migration_files_read": len(hits),
              "tables": len(tables), "links_fk": sum(r["level"] == "fk" for r in links),
              "links_association_only": sum(r["level"] == "association-only" for r in links),
              "constraints_in_migrations": len(fks),
              "constraints_outside_the_table_list": sum(1 for (t, _), (ref, _, _) in fks.items()
                                                        if t not in tset or ref not in tset),
              "constraints_with_a_dynamic_table": dynamic,
              "query_sites": len(qs), "query_sites_orm": sum(r["kind"] == "orm" for r in qs),
              "query_sites_named_module": sum(r["module"] is not None for r in qs),
              "write_sites": len(ws), "write_sites_orm": sum(r["kind"] == "orm" for r in ws),
              "write_sites_named_module": sum(r["module"] is not None for r in ws),
              "services_with_a_bound_repository": len(ex.di)}
    counts.update(sorted(ex.n.items()))
    caveats += [
        "Repository binding: the PHP type of a repository is the same for every entity, so the entity comes from "
        "the service configuration (XML service elements and PHP set(...)->args([...]) calls): the argument "
        "'<entity>.repository' or 'sales_channel.<entity>.repository' at the position of a constructor parameter, "
        "followed to the promoted or assigned property. A class configured twice with two entities at one position, "
        "a repository typed parameter of another method, a repository property of a class that is not a configured "
        "service (an abstract parent), and getRepository with a non-literal argument are unresolved.",
        "A receiver counts as a repository only when its declared type is EntityRepository or SalesChannelRepository, "
        "or it is the result of getRepository(...) used directly or assigned to a variable in the same unit.",
        "Raw access is read only in files that import Doctrine DBAL or the layer's own Dbal namespace. Execution "
        "calls: " + ", ".join(sorted(EXEC)) + ". A variable argument resolves when the same unit assigns it string "
        "literals (read piece by piece); otherwise the site is unresolved, a write for executeStatement and "
        "executeUpdate and a query for every other call.",
        "One site per call and table. In a SQL literal FROM and JOIN are query sites; INTO, UPDATE, and DELETE FROM "
        "are write sites and not query sites. Only the first table after each keyword is read. A table name outside "
        "the table list is not a site and is counted under *_sites_outside_the_table_list.",
        "from, join, insert, update, delete: the table argument is a string literal, X::ENTITY_NAME or X::class of a "
        "definition class, or one of these inside escape(). A non-literal argument is unresolved for from and join; "
        "for insert, update, delete only when the receiver is typed Connection or QueryBuilder.",
        "unresolved_query_sites and unresolved_write_sites count sites in named modules only, to match the "
        "denominator of the resolved share; the residual ones are in counts.",
        "Link level: an association is fk when a migration constraint joins its two tables in either direction; a "
        "many-to-many association is one link between the two entity tables and is fk when its mapping table has a "
        "constraint to both. Each constraint between two listed tables is also emitted as its own fk link. "
        "Constraints are replayed in migration order with DROP FOREIGN KEY, dropForeignKeyIfExists, DROP TABLE, and "
        "dropTableIfExists; table renames are not followed.",
        "Only the five field classes of the rulebook row are read. TranslationsAssociationField, ParentFkField, "
        "ParentAssociationField, ChildrenAssociationField, NonUuidFkField, and ReferenceVersionField are not, and the "
        "fields a translation definition inherits from its base class are not; their constraints still appear from "
        "the migrations. Fields added by an entity extension are attributed to the extended entity's table.",
        "The data abstraction layer has no polymorphic association; none is emitted.",
        "Hop 1 is not implemented: every write site is hop 0. Sites outside a class or trait method are not read. "
        "MultiInsertQueryQueue (addInsert), RetryableQuery, and the write commands issued inside the layer itself "
        "(EntityWriter, indexers building SQL from definitions) are not read beyond the forms above.",
    ]
    return {"repo": repo.full_name, "sha": repo.sha, "data_layer": DATA_LAYER, "residual": repo.residual,
            "links": links, "query_sites": qs, "unresolved_query_sites": ex.n["unresolved_query_named"],
            "write_sites": ws, "unresolved_write_sites": ex.n["unresolved_write_named"],
            "counts": counts, "script": SCRIPT, "caveats": caveats}, tables


def main(name, tree=None):
    cfg = dict(ADAPTERS[name])
    repo = Repo(name)
    if tree:  # a copy of the pinned tree, read from disk
        repo.dir, repo.head_verified = tree, True
        repo.files = sorted(os.path.relpath(os.path.join(d, f), tree) for d, _, fs in os.walk(tree) for f in fs)
        repo.fileset = set(repo.files)
    out, tables = extract(repo, cfg)
    if tree:
        dest = tree
    else:
        dest = os.path.join(ROOT, "data", "raw", name, "smells")
        gate = json.load(open(os.path.join(dest, "gate.json")))
        assert gate["sha"] == repo.sha and repo.head_verified, "clone is not at the gate's SHA"
        assert [t["table"] for t in gate["table_ownership"]["tables"]] == tables, "table list differs from gate.json"
    with open(os.path.join(dest, "data.json"), "w") as fh:
        json.dump(out, fh, indent=1)
        fh.write("\n")
    c = out["counts"]
    print("%s files=%d links fk=%d assoc-only=%d query=%d (unresolved %d) write=%d (unresolved %d)"
          % (name, c["files_scanned"], c["links_fk"], c["links_association_only"], c["query_sites"],
             out["unresolved_query_sites"], c["write_sites"], out["unresolved_write_sites"]))


# ---------------------------------------------------------------- mutation check

MUTANTS = {
    "src/Core/Checkout/SmellMutant/SmellMutantDefinition.php": """<?php declare(strict_types=1);

namespace Shopware\\Core\\Checkout\\SmellMutant;

use Shopware\\Core\\Content\\Product\\ProductDefinition;
use Shopware\\Core\\Framework\\DataAbstractionLayer\\EntityDefinition;
use Shopware\\Core\\Framework\\DataAbstractionLayer\\Field\\ManyToOneAssociationField;
use Shopware\\Core\\Framework\\DataAbstractionLayer\\FieldCollection;

class SmellMutantDefinition extends EntityDefinition
{
    final public const ENTITY_NAME = 'smell_mutant';

    protected function defineFields(): FieldCollection
    {
        return new FieldCollection([
            new ManyToOneAssociationField('product', 'product_id', ProductDefinition::class, 'id', false),
        ]);
    }
}
""",
    "src/Core/Checkout/SmellMutant/SmellMutantService.php": """<?php declare(strict_types=1);

namespace Shopware\\Core\\Checkout\\SmellMutant;

use Doctrine\\DBAL\\Connection;
use Shopware\\Core\\Framework\\Context;
use Shopware\\Core\\Framework\\DataAbstractionLayer\\EntityRepository;
use Shopware\\Core\\Framework\\DataAbstractionLayer\\Search\\Criteria;

class SmellMutantService
{
    public function __construct(
        private readonly Connection $connection,
        private readonly EntityRepository $productRepository,
    ) {
    }

    public function run(Context $context): void
    {
        $this->productRepository->search(new Criteria(), $context);
        $this->connection->fetchAllAssociative('SELECT `id` FROM `product` WHERE `active` = 1');
        $this->productRepository->upsert([['id' => 'x']], $context);
    }
}
""",
    "src/Core/Checkout/DependencyInjection/smell_mutant.xml": """<?xml version="1.0" ?>
<container xmlns="http://symfony.com/schema/dic/services">
    <services>
        <service id="Shopware\\Core\\Checkout\\SmellMutant\\SmellMutantService">
            <argument type="service" id="Doctrine\\DBAL\\Connection"/>
            <argument type="service" id="product.repository"/>
        </service>
    </services>
</container>
""",
}
# what the run on the mutated copy must emit (file suffix, table, kind)
EXPECT = {"link": ("SmellMutantDefinition.php", "smell_mutant", "product", "association-only"),
          "orm query": ("SmellMutantService.php", 20, "product", "orm"),
          "raw query": ("SmellMutantService.php", 21, "product", "raw"),
          "orm write": ("SmellMutantService.php", 22, "product", "orm")}


def mutate(src, dst):
    """Copy the files the extractor reads (PHP, XML, SQL under src/) and add the
    mutants as new files in the Core.Checkout module, against a Core.Content table."""
    assert os.path.realpath(dst).startswith("/private/tmp/") and not os.path.exists(dst), dst
    for d, dirs, fs in os.walk(os.path.join(src, "src")):
        dirs[:] = [x for x in dirs if x != "node_modules"]
        for f in fs:
            if f.endswith((".php", ".xml", ".sql")):
                rel = os.path.relpath(os.path.join(d, f), src)
                os.makedirs(os.path.dirname(os.path.join(dst, rel)), exist_ok=True)
                shutil.copyfile(os.path.join(d, f), os.path.join(dst, rel))
    for rel, body in sorted(MUTANTS.items()):
        assert not os.path.exists(os.path.join(dst, rel)), rel
        os.makedirs(os.path.dirname(os.path.join(dst, rel)), exist_ok=True)
        with open(os.path.join(dst, rel), "w") as fh:
            fh.write(body)
    print("mutated copy at %s: %d files added" % (dst, len(MUTANTS)))


def check_mutants(tree):
    """Compare only the injected sites of the run on the mutated copy."""
    d = json.load(open(os.path.join(tree, "data.json")))
    inj = lambda rows: [r for r in rows if "SmellMutant" in r["file"]]
    f, frm, to, level = EXPECT["link"]
    found = {"link": any(r["file"].endswith(f) and (r["from_table"], r["to_table"], r["level"]) == (frm, to, level)
                         for r in inj(d["links"]))}
    for key, rows in (("orm query", d["query_sites"]), ("raw query", d["query_sites"]), ("orm write", d["write_sites"])):
        f, ln, table, kind = EXPECT[key]
        found[key] = any(r["file"].endswith(f) and (r["line"], r["table"], r["kind"], r["module"])
                         == (ln, table, kind, "Core.Checkout") for r in inj(rows))
    extra = len(inj(d["links"])) + len(inj(d["query_sites"])) + len(inj(d["write_sites"])) - 4
    for key, ok in found.items():
        print("%-10s %s" % (key, "detected" if ok else "MISSED"))
    print("other rows in injected files: %d" % extra)
    sys.exit(0 if all(found.values()) and extra == 0 else 1)


# ---------------------------------------------------------------- selftest

def selftest():
    fks, dyn = foreign_keys([
        ("1.php", "CREATE TABLE `a` (x, CONSTRAINT `fk.a.b` FOREIGN KEY (`b_id`) REFERENCES `b` (`id`));"
                  "ALTER TABLE `a` ADD CONSTRAINT `fk.a.c` FOREIGN KEY (`c_id`) REFERENCES `c` (`id`)"),
        ("2.php", "ALTER TABLE `a` DROP FOREIGN KEY `fk.a.c`; ALTER TABLE `' . $t . '` ADD FOREIGN KEY (x) REFERENCES `b` (id)")])
    assert fks == {("a", "fk.a.b"): ("b", "1.php", 1)} and dyn == 1, fks
    tables = {"a", "b", "product"}
    assert sql_tables(["SELECT 1 FROM `a` LEFT JOIN b ON 1"], tables) == [("a", "query"), ("b", "query")]
    assert sql_tables(["INSERT INTO a (x) VALUES (1) ON DUPLICATE KEY UPDATE b = 1"], tables) == [("a", "write")]
    assert sql_tables(["DELETE FROM `a` WHERE 1"], tables) == [("a", "write")]
    assert sql_tables(["SELECT 1 FROM `", None, "`"], tables) == [(None, "query")]
    assert sql_tables(["UPDATE `a_", None, "` SET x = 1"], tables) == [(None, "write")]
    assert sql_tables(["SELECT 1 FROM other"], tables) == []

    class FakeRepo:
        residual = "shared"

        def module(self, f):
            return "M" if f.startswith("m/") else "shared"

    ex = Extractor(FakeRepo(), tables, {"N\\ADefinition": "a", "N\\BDefinition": "b"})
    ex.repo_tables_by_file = {"m/ADefinition.php": "a"}
    ex.read_xml('<container xmlns="x"><services><service id="N\\S"><argument type="service" id="q"/>'
                '<argument type="service" id="b.repository"/></service></services></container>')
    ex.read_file("m/ADefinition.php", """<?php
namespace N;
class ADefinition extends EntityDefinition {
    protected function defineFields() { return [new FkField('b_id', 'bId', BDefinition::class),
        new ManyToOneAssociationField('b', 'b_id', BDefinition::class, 'id'),
        new OneToManyAssociationField('x', $dynamic, 'a_id')]; }
}""")
    assert [(a[0], a[1]) for a in ex.assoc] == [("a", "b"), ("a", "b")], ex.assoc
    assert ex.n["association_fields_target_not_named"] == 1
    ex.read_file("m/S.php", """<?php
namespace N;
use Doctrine\\DBAL\\Connection;
class S {
    private EntityRepository $other;
    public function __construct(private Connection $c, private EntityRepository $bRepo, EntityRepository $o) { $this->other = $o; }
    public function f($ctx) {
        $this->bRepo->search($criteria, $ctx);
        $this->c->fetchOne('SELECT 1 FROM `a` WHERE 1');
        $this->bRepo->upsert([], $ctx);
        $this->other->search($criteria, $ctx);
        $sql = 'UPDATE a SET x = 1';
        $this->c->executeStatement($sql);
        $this->c->executeStatement($unknown);
        $this->c->insert('product', []);
        $this->c->createQueryBuilder()->from(BDefinition::ENTITY_NAME, 'b')->leftJoin('b', $t, 'x', '1');
        $this->c->delete($table, []);
        $this->mailer->update($id);
    }
}""")
    ex.classes["N\\S"]["raw_ok"] = True
    ex.scan_class("N\\S")
    assert sorted(ex.q) == [("m/S.php", 8, "M", "b", "orm"), ("m/S.php", 9, "M", "a", "raw"),
                            ("m/S.php", 16, "M", "b", "raw")], sorted(ex.q)
    assert sorted(ex.w) == [("m/S.php", 10, "M", "b", "orm", 0), ("m/S.php", 13, "M", "a", "raw", 0),
                            ("m/S.php", 15, "M", "product", "raw", 0)], sorted(ex.w)
    # unresolved: the unbound repository and the non-literal join; the unknown statement and the dynamic delete
    assert ex.n["unresolved_query_named"] == 2 and ex.n["unresolved_write_named"] == 2, ex.n
    ex.read_file("m/services.php", """<?php
namespace N;
return static function ($services) {
    $services->set(T::class)->args([service(Q::class), service('sales_channel.a.repository')])->tag('x');
};""")
    assert ex.di["N\\T"] == {1: "a"}, ex.di
    assert not site_file("src/Core/Migration/V6_3/M.php", ADAPTERS["shopware"]) \
        and site_file("src/Core/Checkout/Cart/X.php", ADAPTERS["shopware"])
    print("selftest ok")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["--selftest"]:
        selftest()
    elif len(a) == 3 and a[0] == "--mutate":
        mutate(a[1], a[2])
    elif len(a) == 2 and a[0] == "--check-mutants":
        check_mutants(a[1])
    elif len(a) == 1 and a[0] in ADAPTERS:
        main(a[0])
    elif len(a) == 3 and a[0] in ADAPTERS and a[1] == "--tree":
        main(a[0], a[2])
    else:
        sys.exit(__doc__)
