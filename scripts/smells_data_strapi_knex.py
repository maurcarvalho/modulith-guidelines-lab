#!/usr/bin/env python3
"""Data-family extractor (I5) for two TypeScript/JavaScript data layers:
strapi (Strapi query interfaces) and backstage (knex query builder).

Implements analysis/SMELL-RULEBOOKS.md Part 3 ("Common terms", "I5 by data
layer") and writes the data.json contract of scripts/smells_data.py. The table
list and the owners come from data/raw/<repo>/smells/gate.json; the adapter
configuration, the frozen matcher and the migration helpers are imported from
the gate scripts. No rate is computed here.

Forms matched.

Strapi (row "Strapi" of the I5 table):
  link        an attribute of `type: 'relation'` with a `target` in a schema
              object of a listed table; level association-only; a relation kind
              that starts with `morph` is polymorphic (no target table)
  query site  `X.query(uid)` where X is `strapi`, `db`, or ends in `.strapi` or
              `.db`; `X.documents(uid)` where X is or ends in `strapi`;
              `entityService.<method>(uid, ...)`; unless the method that follows
              is a write method
  write site  the same calls followed by create, createMany, update, updateMany,
              delete, deleteMany, clone, publish, unpublish, discardDraft
  uid         a string literal, or an upper-case constant bound to one string
              literal (same file first, else the one value in the repository)

knex query builder (backstage):
  link        level fk: `.references(c).inTable('t')`, `.references('t.c')`,
              `foreign(c).references(...)` and raw `REFERENCES t` inside
              createTable / alterTable / table blocks of the `up` function of a
              migration set, replayed in file order with dropForeign,
              dropColumn, dropTable, renameTable and raw DROP CONSTRAINT
  query site  `H('t')` where H is, or ends in, one of HANDLES; `.from('t')`,
              `.table('t')`, the join methods of JOINS with a table literal
  write site  the same builder chain when it calls insert, update, delete, del,
              truncate, or onConflict(...).merge; `.into('t')`;
              `.batchInsert('t', ...)`

Both: a raw SQL literal is the first argument of `.raw(...)` or of a method
whose name ends in `Raw`; tables are the identifiers after FROM, JOIN, INTO,
UPDATE and DELETE FROM. Kind is `raw`; INTO, UPDATE and DELETE FROM are writes.

  python3.13 scripts/smells_data_strapi_knex.py <repo> [--tree <dir>]
  python3.13 scripts/smells_data_strapi_knex.py --mutate <src-dir> <dst-dir>
  python3.13 scripts/smells_data_strapi_knex.py --selftest

Without --tree every file is read from the pinned tree (git cat-file at the SHA
of data/repos.csv) and data/raw/<repo>/smells/data.json is written. With --tree
the files of that directory are read (mutation check) and <dir>/data.json is
written.
"""
import csv
import json
import os
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from git_cci import match_module  # noqa: E402
import smells_gate_tsjs_a as gate_a  # noqa: E402
import smells_gate_tsjs_b as gate_b  # noqa: E402
from smells_gate_tsjs_a import CODE_EXT, is_excluded, strip_comments, up_segment  # noqa: E402

SCRIPT = "scripts/smells_data_strapi_knex.py"

ADAPTERS = {
    "strapi": {
        "layer": "strapi", "gate": gate_b,
        # uid = prefix + info.singularName for a content type without a literal
        # uid (packages/core/core/src/loaders: admin::<name>, plugin::<plugin>.<name>).
        "uid_prefix": [
            ("packages/core/admin/", "admin::"),
            ("packages/core/upload/", "plugin::upload."),
            ("packages/core/content-releases/", "plugin::content-releases."),
            ("packages/core/review-workflows/", "plugin::review-workflows."),
            ("packages/plugins/i18n/", "plugin::i18n."),
            ("packages/plugins/users-permissions/", "plugin::users-permissions."),
        ],
    },
    "backstage": {"layer": "knex", "gate": gate_a},
}

# Files that are not counted beyond the excludes of the frozen map (Common terms).
SKIP_RE = re.compile(r"(^|/)(__tests__|__mocks__|__fixtures__|__testUtils__|tests?|e2e|e2e-tests|"
                     r"migrations)/|\.(test|spec)\.|\.d\.ts$|(^|/)setupTests\.")

HANDLES = {"knex", "db", "tx", "trx", "database", "client", "dbOrTx"}
JOINS = {"join", "innerJoin", "leftJoin", "leftOuterJoin", "rightJoin", "rightOuterJoin",
         "fullOuterJoin", "crossJoin"}
TABLE_METHODS = {"from", "table", "into", "batchInsert"} | JOINS
KNEX_WRITES = {"insert", "update", "delete", "del", "truncate"}
STRAPI_WRITES = {"create", "createMany", "update", "updateMany", "delete", "deleteMany",
                 "clone", "publish", "unpublish", "discardDraft"}
PREFILTER = {
    "knex": re.compile(r"\b(from|into|table|batchInsert|\w*[jJ]oin|\w*[rR]aw|"
                       + "|".join(sorted(HANDLES)) + r")\s*(<[^(;]*>)?\("),
    "strapi": re.compile(r"\b(query|documents|entityService|\w*[rR]aw)\b"),
}
CONST_RE = re.compile(r"\bconst\s+([A-Z][A-Z0-9_]*)\s*(?::[^=;]+)?=\s*(['\"`])([^'\"`$\\\n]*)\2")
SQL_RE = re.compile(r"\b(delete\s+from|from|join|into|update)\s+(\x00|\?\??|[`\"\[]?[\w.]+)", re.I)
WRAPPERS = ("as_expression", "satisfies_expression", "parenthesized_expression",
            "non_null_expression", "type_assertion")

_parsers = {}


def parse(path, text):
    from tree_sitter_language_pack import get_parser
    lang = "tsx" if path.endswith(".tsx") else \
        "typescript" if path.endswith((".ts", ".mts", ".cts")) else "javascript"
    if lang not in _parsers:
        _parsers[lang] = get_parser(lang)
    return _parsers[lang].parse(text.encode()).root_node


def walk(node):
    yield node
    for child in node.children:
        yield from walk(child)


def txt(node):
    return node.text.decode()


def unwrap(node):
    while node is not None and node.type in WRAPPERS and node.named_children:
        node = node.named_children[0]
    return node


def same(a, b):
    return a is not None and b is not None and \
        (a.start_byte, a.end_byte, a.type) == (b.start_byte, b.end_byte, b.type)


def callee(call):
    """(function node, name) of a call; name is the property or the identifier."""
    fn = call.child_by_field_name("function")
    if fn is None:
        return None, None
    if fn.type == "await_expression" and fn.named_children:
        fn = fn.named_children[0]  # the grammar reads `await f<T>(x)` as (await f)<T>(x)
    if fn.type == "member_expression":
        return fn, txt(fn.child_by_field_name("property")).lstrip("#")
    return fn, txt(fn) if fn.type == "identifier" else None


def arguments(call):
    args = call.child_by_field_name("arguments")
    if args is None or args.type != "arguments":
        return []  # tagged template
    return [a for a in args.named_children if a.type != "comment"]


def last_name(node):
    """Identifier, or the last property of a member expression."""
    node = unwrap(node)
    if node is None:
        return None
    if node.type == "member_expression":
        return txt(node.child_by_field_name("property")).lstrip("#")
    return txt(node) if node.type in ("identifier", "this") else None


class Consts:
    """Upper-case constants bound to one string literal."""

    def __init__(self, sources):
        self.by_file, self.all, self.hits = {}, {}, 0
        for path, text in sources.items():
            for name, _, value in CONST_RE.findall(text):
                self.by_file.setdefault(path, {}).setdefault(name, set()).add(value)
                self.all.setdefault(name, set()).add(value)

    def get(self, name, path):
        local = self.by_file.get(path, {}).get(name)
        values = local if local else self.all.get(name, ())
        self.hits += len(values) == 1
        return next(iter(values)) if len(values) == 1 else None


def lit(node, consts, path):
    """String value of a literal node or of a constant; None otherwise."""
    node = unwrap(node)
    if node is None:
        return None
    if node.type == "string" or (node.type == "template_string" and not any(
            c.type == "template_substitution" for c in node.children)):
        return txt(node)[1:-1]
    if node.type == "identifier" and re.fullmatch(r"[A-Z][A-Z0-9_]*", txt(node)):
        return consts.get(txt(node), path)
    return None


def flatten(node, consts, path):
    """Text of a raw SQL argument; \\x00 marks a part that is not a literal."""
    node = unwrap(node)
    if node is None:
        return None
    if node.type == "template_string":
        return "".join("\x00" if c.type == "template_substitution" else
                       txt(c) if c.type == "string_fragment" else " "
                       for c in node.children[1:-1])
    if node.type == "binary_expression" and txt(node.child_by_field_name("operator")) == "+":
        parts = [flatten(node.child_by_field_name(s), consts, path) for s in ("left", "right")]
        return None if parts == [None, None] else "".join("\x00" if p is None else p for p in parts)
    return lit(node, consts, path)


def sql_tables(sql):
    """(role, table or None) per table keyword of a raw SQL literal."""
    for m in SQL_RE.finditer(sql):
        role = "query" if m.group(1).lower() in ("from", "join") else "write"
        ident = m.group(2)
        yield role, None if ident[0] in "\x00?" else ident.strip('`"[]').split(".")[-1]


def chain(call):
    """(method names of the builder chain around a call, root node of the chain)."""
    names, cur = set(), call
    while True:  # inward: receivers
        fn, name = callee(cur)
        if fn is None or fn.type != "member_expression":
            root = fn
            break
        names.add(name)
        obj = unwrap(fn.child_by_field_name("object"))
        if obj is None or obj.type != "call_expression":
            root = obj
            break
        cur = obj
    cur = call
    while cur.parent is not None:  # outward: methods called on the result
        p = cur.parent
        if p.type == "member_expression" and same(p.child_by_field_name("object"), cur):
            names.add(txt(p.child_by_field_name("property")))
        elif not (p.type == "call_expression" and same(p.child_by_field_name("function"), cur)) \
                and p.type != "parenthesized_expression":
            break
        cur = p
    return names, root


# --------------------------------------------------------------------------
# Site readers. Each yields (line, role, kind, name, state) with role
# query | write, kind orm | raw, name a table name (knex) or uid (strapi), and
# state ok | unresolved.
# --------------------------------------------------------------------------
def raw_sites(root, consts, path):
    for call in walk(root):
        if call.type != "call_expression":
            continue
        fn, name = callee(call)
        args = arguments(call)
        if fn is None or fn.type != "member_expression" or not name or not args \
                or not (name == "raw" or name.endswith("Raw")):
            continue
        sql = flatten(args[0], consts, path)
        for role, table in sql_tables(sql or ""):
            yield call.start_point[0] + 1, role, "raw", table, "ok" if table else "unresolved"


def knex_sites(root, consts, path):
    for call in walk(root):
        if call.type != "call_expression":
            continue
        fn, name = callee(call)
        args = arguments(call)
        if not name or not args:
            continue
        handle = name in HANDLES
        method = fn.type == "member_expression" and name in TABLE_METHODS
        if not (handle or method):
            continue
        names, root_node = chain(call)
        anchored = handle or bool(names & HANDLES) or last_name(root_node) in HANDLES
        if name in ("into", "batchInsert") or (name not in JOINS and (
                names & KNEX_WRITES or {"onConflict", "merge"} <= names)):
            role = "write"
        else:
            role = "query"
        line, arg = call.start_point[0] + 1, unwrap(args[0])
        if arg.type == "object":  # alias form {alias: 'table'}
            values = [lit(p.child_by_field_name("value"), consts, path)
                      for p in arg.named_children if p.type == "pair"]
            found = [("orm", v) for v in values if v]
        elif arg.type == "call_expression" and (callee(arg)[1] or "").lower().endswith("raw"):
            sql = flatten(arguments(arg)[0], consts, path) if arguments(arg) else None
            first = re.match(r"\s*[`\"\[]?([\w.]+)", sql or "")
            found = [("raw", first.group(1))] if first else []
        else:
            value = lit(arg, consts, path)
            found = [("orm", value)] if value else []
        if not found:
            if anchored:
                yield line, role, "orm", None, "unresolved"
            continue
        for kind, value in found:
            table = (value.split() or [""])[0].strip('`"[]').split(".")[-1]
            yield line, role, kind, table, "ok" if anchored else "ok-unanchored"


def strapi_sites(root, consts, path):
    for call in walk(root):
        if call.type != "call_expression":
            continue
        fn, name = callee(call)
        args = arguments(call)
        if fn is None or fn.type != "member_expression" or not args:
            continue
        receiver = last_name(fn.child_by_field_name("object"))
        if (name == "query" and receiver in ("strapi", "db")) or \
                (name == "documents" and receiver == "strapi"):
            p = call.parent
            follows = txt(p.child_by_field_name("property")) if p is not None \
                and p.type == "member_expression" and same(p.child_by_field_name("object"), call) \
                else None
        elif receiver == "entityService":
            follows = name
        else:
            continue
        uid = lit(args[0], consts, path)
        yield (call.start_point[0] + 1, "write" if follows in STRAPI_WRITES else "query",
               "orm", uid, "ok" if uid else "unresolved")


# --------------------------------------------------------------------------
# Links
# --------------------------------------------------------------------------
def js_dict(node, consts, path):
    """Object literal as a dict; strings and constants resolved; '__line__' kept."""
    node = unwrap(node)
    if node is None:
        return None
    if node.type == "object":
        out = {"__line__": node.start_point[0] + 1}
        for pair in node.named_children:
            if pair.type == "pair":
                key = txt(pair.child_by_field_name("key")).strip("'\"")
                out[key] = js_dict(pair.child_by_field_name("value"), consts, path)
        return out
    if node.type in ("true", "false"):
        return node.type == "true"
    return lit(node, consts, path)


def strapi_schemas(sources, cfg, gate_cfg, consts):
    """[(path, table, uid, attributes)] for every schema object the gate reads."""
    out = []
    for path in sorted(sources):
        text = sources[path]
        if path.endswith(".d.ts") or is_excluded(path, gate_cfg["ignore"]) \
                or not re.search(r"collectionName|tableName|singularName", text):
            continue
        if path.endswith(".json"):
            try:
                objs = [json.loads(text)]
            except ValueError:
                continue
        else:
            objs = [js_dict(n, consts, path) for n in walk(parse(path, text)) if n.type == "object"]
        for obj in objs:
            if not gate_b.is_schema(obj):
                continue
            table = obj.get("collectionName") or obj.get("tableName")
            info = obj.get("info") if isinstance(obj.get("info"), dict) else {}
            singular = info.get("singularName") or obj.get("singularName")
            if not isinstance(table, str):  # same rule as the gate (strapi_scan)
                prefix = next((v for k, v in gate_cfg["plugin_names"].items()
                               if path.startswith(k)), None)
                if prefix is None:
                    continue
                table = f"{prefix}_{singular}".lower()
            uid = obj.get("uid") if isinstance(obj.get("uid"), str) else None
            if uid is None and isinstance(singular, str):
                prefix = next((v for k, v in cfg["uid_prefix"] if path.startswith(k)), None)
                uid = prefix + singular if prefix else None
            out.append((path, table, uid, obj["attributes"]))
    return out


def strapi_links(schemas, uid_table, tables):
    links, skipped = [], {"target_not_literal": 0, "target_not_listed": 0}
    for path, table, _, attributes in schemas:
        if table not in tables:
            continue
        for name, attr in attributes.items():
            if not isinstance(attr, dict) or attr.get("type") != "relation":
                continue
            link = {"from_table": table, "to_table": None, "level": "association-only",
                    "polymorphic": str(attr.get("relation", "")).startswith("morph"),
                    "file": path, "line": attr.get("__line__", 1)}
            if not link["polymorphic"]:
                if not isinstance(attr.get("target"), str):
                    skipped["target_not_literal"] += 1
                    continue
                link["to_table"] = uid_table.get(attr["target"])
                if link["to_table"] is None:
                    skipped["target_not_listed"] += 1
                    continue
            links.append(link)
    return links, skipped


RAW_FK_RE = re.compile(r"(?:FOREIGN\s+KEY\s*\(\s*[\"`]?(\w+)[\"`]?\s*\)\s*)?REFERENCES\s+[\"`]?(\w+)", re.I)
RAW_TABLE_RE = re.compile(r"\b(?:ALTER|CREATE)\s+TABLE\s+(?:IF\s+(?:NOT\s+)?EXISTS\s+)?[\"`]?(\w+)", re.I)
RAW_DROP_RE = re.compile(r"DROP\s+CONSTRAINT\s+(?:IF\s+EXISTS\s+)?[\"`]?(\w+)", re.I)


def knex_fks(migrations):
    """Replay the foreign keys of one migration set.
    migrations: [(path, source)] in file order -> [{from, col, to, file, line}]."""
    consts, links = Consts({}), []

    def drop(pred):
        links[:] = [ln for ln in links if not pred(ln)]

    def cols(node):
        node = unwrap(node)
        if node is not None and node.type == "array":
            return [lit(e, consts, "") for e in node.named_children]
        return [lit(node, consts, "")]

    def visit(node, ctx, path, offset):
        if node.type != "call_expression":
            for child in node.children:
                visit(child, ctx, path, offset)
            return
        fn, name = callee(node)
        args = arguments(node)
        a0 = lit(args[0], consts, "") if args else None
        if fn is not None:
            visit(fn, ctx, path, offset)  # earlier calls of the chain first
        line = node.start_point[0] + 1 + offset
        if name in ("createTable", "createTableIfNotExists", "alterTable", "table") and a0:
            ctx = a0
        elif name == "renameTable" and a0 and len(args) > 1:
            new = lit(args[1], consts, "")
            for ln in links:
                ln["from"], ln["to"] = (new if ln[k] == a0 else ln[k] for k in ("from", "to"))
        elif name in ("dropTable", "dropTableIfExists") and a0:
            drop(lambda ln: a0 in (ln["from"], ln["to"]))
        elif name in ("dropForeign", "dropColumn", "dropColumns") and ctx and args:
            gone = {c for a in args for c in cols(a)}
            drop(lambda ln: ln["from"] == ctx and ln["col"] in gone)
        elif name in ("inTable", "references") and ctx and a0:
            calls, cur = [], node  # receivers: foreign(col), else the column builder call
            while cur is not None and cur.type == "call_expression":
                f, n = callee(cur)
                calls.append((n, cols(arguments(cur)[0])[0] if arguments(cur) else None))
                cur = unwrap(f.child_by_field_name("object")) if f is not None \
                    and f.type == "member_expression" else None
            col = next((c for n, c in calls if n == "foreign"), calls[-1][1])
            outer = chain(node)[0]
            if name == "inTable":
                links.append({"from": ctx, "col": col, "to": a0, "file": path, "line": line})
            elif "." in a0 and "inTable" not in outer:
                links.append({"from": ctx, "col": col, "to": a0.split(".")[0],
                              "file": path, "line": line})
        elif name and (name == "raw" or name.endswith("Raw")) and args:
            sql = flatten(args[0], consts, "") or ""
            marks = [(m.start(), m.group(1)) for m in RAW_TABLE_RE.finditer(sql)]

            def table_at(pos):
                before = [t for p, t in marks if p < pos]
                return before[-1] if before else None
            for m in RAW_DROP_RE.finditer(sql):
                t = table_at(m.start())
                drop(lambda ln: ln["from"] == t and f"{t}_{ln['col']}_foreign" == m.group(1))
            for m in RAW_FK_RE.finditer(sql):
                if table_at(m.start()):
                    links.append({"from": table_at(m.start()), "col": m.group(1),
                                  "to": m.group(2), "file": path, "line": line})
        for a in args:
            visit(a, ctx, path, offset)

    for path, src in migrations:
        stripped = strip_comments(src)
        seg = up_segment(stripped)
        if seg:
            visit(parse("m.js", seg), None, path, stripped[:stripped.find(seg)].count("\n"))
    return links


# --------------------------------------------------------------------------
# Driver
# --------------------------------------------------------------------------
def read_sources(repo_dir, sha, tree, exts, excludes):
    """{path: text} for the files with one of the extensions that the map keeps."""
    def keep(p):
        return p.endswith(exts) and not is_excluded(p, excludes)
    if tree:
        out = {}
        for base, dirs, files in os.walk(tree):
            dirs[:] = sorted(d for d in dirs if d not in (".git", "node_modules"))
            for f in sorted(files):
                p = os.path.relpath(os.path.join(base, f), tree)
                if keep(p):
                    with open(os.path.join(tree, p), errors="replace") as fh:
                        out[p] = fh.read()
        return out
    rows = [r.split(None, 3) for r in subprocess.run(
        ["git", "-C", repo_dir, "ls-tree", "-r", sha], check=True, capture_output=True,
        text=True).stdout.splitlines()]
    rows = [(r[2], r[3].split("\t")[-1] if "\t" in r[3] else r[3]) for r in rows]
    rows = [(blob, p) for blob, p in ((r[0], r[1]) for r in rows) if keep(p)]
    raw = subprocess.run(["git", "-C", repo_dir, "cat-file", "--batch"], check=True,
                         input="".join(b + "\n" for b, _ in rows).encode(),
                         capture_output=True).stdout
    out, pos = {}, 0
    for _, p in rows:
        end = raw.index(b"\n", pos)
        size = int(raw[pos:end].split()[2])
        out[p] = raw[end + 1:end + 1 + size].decode(errors="replace")
        pos = end + 1 + size + 1
    return out


def run(repo, tree=None):
    cfg = ADAPTERS[repo]
    gate_cfg = cfg["gate"].ADAPTERS[repo]
    layer = cfg["layer"]
    with open("data/repos.csv", newline="") as fh:
        sha = next(r["sha"] for r in csv.DictReader(fh) if r["name"] == gate_cfg["csv_name"])
    mm = json.load(open(f"data/module-maps/{repo}.json"))
    modules, excludes, residual = mm["modules"], tuple(mm.get("exclude", [])), mm.get("residual")
    gate = json.load(open(f"data/raw/{repo}/smells/gate.json"))
    rows = gate["table_ownership"]["tables"]
    by_name = {}
    for t in rows:
        by_name.setdefault(t["table"], []).append(t)

    def module_of(path):
        m = match_module(path, modules, excludes)
        return None if m == residual else m

    exts = CODE_EXT + ((".json",) if layer == "strapi" else ())
    sources = read_sources(os.path.join("workdir", repo), sha, tree, exts, excludes)
    code = {p: s for p, s in sources.items() if p.endswith(CODE_EXT)}
    consts = Consts(code)
    caveats = []
    counts = {"files_scanned": 0, "files_parsed": 0, "files_skipped_as_test_or_migration": 0}

    # ---- links ----
    if layer == "strapi":
        schemas = strapi_schemas(sources, cfg, gate_cfg, consts)
        uid_table = {uid: table for _, table, uid, _ in schemas if uid and table in by_name}
        links, skipped = strapi_links(schemas, uid_table, by_name)
        counts["links_skipped"] = skipped
        counts["uids_mapped"] = len(uid_table)
        no_uid = sorted(t["table"] for t in rows if t.get("model_file")
                        and t["table"] not in uid_table.values())
        if no_uid:
            caveats.append("Listed tables with a schema file and no uid found: " + ", ".join(no_uid) + ".")
    else:
        uid_table, links = None, []
        dropped = 0
        for d in gate_cfg["migration_dirs"]:
            paths = sorted(p for p in code if p.startswith(d + "/") and "/" not in p[len(d) + 1:])
            scope = {t["table"] for t in rows if t.get("schema_scope") == d}
            for ln in knex_fks([(p, code[p]) for p in paths]):
                # target: a table of the same migration set, else the one listed table of that name
                to_scope = d if ln["to"] in scope else \
                    by_name[ln["to"]][0].get("schema_scope") if len(by_name.get(ln["to"], [])) == 1 else None
                if ln["from"] not in scope or to_scope is None:
                    dropped += 1
                    continue
                link = {"from_table": ln["from"], "to_table": ln["to"], "level": "fk",
                        "polymorphic": False, "file": ln["file"], "line": ln["line"]}
                if len(by_name[ln["from"]]) > 1 or len(by_name[ln["to"]]) > 1:
                    link["schema_scope"], link["to_schema_scope"] = d, to_scope
                links.append(link)
        counts["fk_dropped_table_not_listed"] = dropped

    # ---- sites ----
    query_sites, write_sites = [], []
    unresolved = {"query": 0, "write": 0}
    extra = {"unresolved_outside_named_modules": 0, "name_not_in_table_list": 0,
             "ambiguous_table_name": 0, "resolved_through_constant": 0}
    reader = strapi_sites if layer == "strapi" else knex_sites
    consts.hits = 0  # from here on: constants read as literals at call sites
    for path in sorted(code):
        if SKIP_RE.search(path):
            counts["files_skipped_as_test_or_migration"] += 1
            continue
        counts["files_scanned"] += 1
        text = code[path]
        if not PREFILTER[layer].search(text):
            continue
        counts["files_parsed"] += 1
        root = parse(path, text)
        module = module_of(path)
        found = list(reader(root, consts, path)) + list(raw_sites(root, consts, path))
        for line, role, kind, name, state in sorted(found, key=lambda f: (f[0], f[1], f[2], str(f[3]))):
            if state == "unresolved":
                if module:
                    unresolved[role] += 1
                else:
                    extra["unresolved_outside_named_modules"] += 1
                continue
            table = uid_table.get(name) if layer == "strapi" and kind == "orm" else name
            entries = by_name.get(table, [])
            if len(entries) > 1:  # same name in two migration sets: the set of the site's module
                entries = [t for t in entries if t["module"] == module]
                if len(entries) != 1:
                    extra["ambiguous_table_name"] += 1
                    if module:
                        unresolved[role] += 1
                    continue
                scope = entries[0].get("schema_scope")
            elif entries:
                scope = None
            else:
                # a name that is not a listed table; counted only where the call is
                # surely a data-layer call (not for raw SQL keywords or bare methods)
                if kind == "orm" and state == "ok":
                    extra["name_not_in_table_list"] += 1
                continue
            site = {"file": path, "line": line, "module": module, "table": table, "kind": kind}
            if scope:
                site["schema_scope"] = scope
            if role == "write":
                site["hop"] = 0
                write_sites.append(site)
            else:
                query_sites.append(site)
    extra["resolved_through_constant"] = consts.hits
    counts.update(extra)

    def key(s):
        return (s["file"], s["line"], s.get("table") or s.get("from_table"), str(s.get("to_table")), s.get("kind", ""))
    links.sort(key=key)
    query_sites.sort(key=key)
    write_sites.sort(key=key)
    for level in ("fk", "association-only"):
        counts[f"links_{level}"] = sum(ln["level"] == level and not ln["polymorphic"] for ln in links)
    counts["links_polymorphic"] = sum(ln["polymorphic"] for ln in links)
    for label, sites in (("query", query_sites), ("write", write_sites)):
        named = sum(1 for s in sites if s["module"])
        counts[f"{label}_sites"] = len(sites)
        counts[f"{label}_sites_in_named_modules"] = named
        counts[f"{label}_sites_raw"] = sum(s["kind"] == "raw" for s in sites)
        total = named + unresolved[label]
        counts[f"{label}_resolved_share"] = round(named / total, 4) if total else None

    caveats += [
        "Hop 1 is not implemented: every write site is lexical (hop 0).",
        "A site is a query site or a write site, never both: a call followed by a write "
        "method is a write site only.",
        "A name written at a site that is not in the table list (a table of an adopter, a "
        "common table expression, a temporary or bookkeeping table) is neither emitted nor "
        "unresolved; counts.name_not_in_table_list gives the number for data-layer calls.",
        "An upper-case constant bound to one string literal is read as that literal (same "
        "file first, else the single value across the scanned files).",
        "Unresolved sites are counted in named modules only; the others are in "
        "counts.unresolved_outside_named_modules.",
        "Files under a tests, test, e2e, __tests__, __mocks__, __fixtures__ or migrations "
        "directory, .test. and .spec. files, and .d.ts files are not scanned, whether or not "
        "the frozen map excludes them.",
        "Raw SQL: only table names after FROM, JOIN, INTO, UPDATE and DELETE FROM that are in "
        "the table list give a site; a keyword followed by an interpolation or a ? binding is "
        "unresolved.",
    ]
    if layer == "strapi":
        caveats += [
            "Database foreign key: none declared in this data layer; not applicable. Every "
            "link is association-only.",
            "A relation whose kind starts with morph (morphToMany, morphToOne, morphOne, "
            "morphMany) is emitted as polymorphic with no target table.",
            "The uid of a schema is its literal uid, else the prefix of its package plus "
            "info.singularName (adapter table uid_prefix).",
            "Receivers: X.query(uid) with X strapi or db (also as the last property, for "
            "example this.db or strapi.db); a call with no following method is a query site. "
            "Write methods: " + ", ".join(sorted(STRAPI_WRITES)) + ".",
            "knex query-builder calls inside Strapi (for example strapi.db.connection('t')) "
            "are not in the Strapi row and are not read; raw SQL literals are.",
        ]
    else:
        caveats += [
            "Association level: none exists in this data layer; not applicable. Every link is fk.",
            "Foreign keys are replayed over the up function of every migration of a set, both "
            "branches of a database-engine conditional applied in textual order. A target "
            "table is looked up in the same set first, then as the one listed table of that "
            "name.",
            "A table name that two migration sets declare (user_settings) resolves to the set "
            "owned by the module of the site and carries a schema_scope key; a site in any "
            "other module is unresolved. scripts/smells_data.py keys owners by table name "
            "alone and does not read schema_scope.",
            "Builder handles: a call whose callee is, or ends in, one of "
            + ", ".join(sorted(HANDLES)) + ". A method form (.from, .table, .into, joins) with "
            "an argument that is not a literal is unresolved only when the chain starts at "
            "such a handle; otherwise it is not a site.",
            "A builder kept in a variable and written to later is a query site (no data flow).",
        ]
    out = {"repo": gate_cfg["csv_name"], "sha": sha, "data_layer": layer, "residual": residual,
           "links": links, "query_sites": query_sites, "unresolved_query_sites": unresolved["query"],
           "write_sites": write_sites, "unresolved_write_sites": unresolved["write"],
           "counts": counts, "script": SCRIPT, "caveats": caveats}
    dest = os.path.join(tree, "data.json") if tree else f"data/raw/{repo}/smells/data.json"
    with open(dest, "w") as fh:
        json.dump(out, fh, indent=1)
        fh.write("\n")
    print(repo, dest, json.dumps(counts))


# --------------------------------------------------------------------------
# Mutation check: one known violation per detector, in new files of a named module.
# --------------------------------------------------------------------------
MUTATIONS = {
    "strapi": {  # module upload; admin_users and admin_roles belong to admin
        "packages/core/upload/server/src/mutation_schema.ts":
            "export default {\n  collectionName: 'upload_folders',\n"
            "  info: { singularName: 'folder' },\n  attributes: {\n"
            "    mutationOwner: { type: 'relation', relation: 'manyToOne', target: 'admin::user' },\n"
            "  },\n};\n",
        "packages/core/upload/server/src/mutation_sites.ts":
            "export const mutation = async () => {\n"
            "  await strapi.db.connection.raw('SELECT id FROM admin_users');\n"
            "  await strapi.db.query('admin::user').findMany({});\n"
            "  await strapi.db.query('admin::role').create({ data: {} });\n};\n",
    },
    "backstage": {  # module scaffolder-backend; the tables below belong to catalog-backend
        "plugins/scaffolder-backend/migrations/99999999999999_mutation.js":
            "exports.up = async function up(knex) {\n"
            "  await knex.schema.alterTable('tasks', table => {\n"
            "    table.string('mutation_ref').references('entity_id').inTable('final_entities');\n"
            "  });\n};\nexports.down = async function down() {};\n",
        "plugins/scaffolder-backend/src/mutation_sites.ts":
            "export const mutation = async (knex: any) => {\n"
            "  await knex.raw('SELECT entity_id FROM refresh_state');\n"
            "  await knex('final_entities').select('entity_id');\n"
            "  await knex('locations').insert({});\n};\n",
    },
}


def mutate(src, dst):
    repo = os.path.basename(os.path.normpath(src))
    assert "/scratchpad/" in os.path.abspath(dst) and not os.path.exists(dst), dst
    shutil.copytree(src, dst, symlinks=True, ignore=shutil.ignore_patterns(".git", "node_modules"))
    for path, text in MUTATIONS[repo].items():
        full = os.path.join(dst, path)
        assert not os.path.exists(full), full
        with open(full, "w") as fh:
            fh.write(text)
    print(f"{repo}: copied to {dst}, injected {sorted(MUTATIONS[repo])}")


def selftest():
    c = Consts({"a.ts": "const USER_UID = 'admin::user';\nexport const T: string = 'tasks';\n"})

    def sites(reader, src, path="a.ts"):
        root = parse(path, src)
        return [s[1:] for s in sorted(list(reader(root, c, path)) + list(raw_sites(root, c, path)))]

    # one association (and a polymorphic one)
    schemas = strapi_schemas(
        {"packages/core/admin/x.ts":
            "export default { collectionName: 'admin_users', info: { singularName: 'user' }, attributes: {} };",
         "packages/core/upload/f.ts":
            "const U = 'admin::user';\nexport default { collectionName: 'files',\n info: { singularName: 'file' },\n"
            " attributes: {\n owner: { type: 'relation', relation: 'manyToOne', target: U },\n"
            " related: { type: 'relation', relation: 'morphToMany' },\n"
            " other: { type: 'relation', relation: 'oneToOne', target: 'api::a.a' } } } as const;"},
        ADAPTERS["strapi"], gate_b.ADAPTERS["strapi"],
        Consts({"packages/core/upload/f.ts": "const U = 'admin::user';"}))
    uid_table = {u: t for _, t, u, _ in schemas}
    assert uid_table == {"admin::user": "admin_users", "plugin::upload.file": "files"}, uid_table
    links, skipped = strapi_links(schemas, uid_table, {"admin_users", "files"})
    assert [(ln["from_table"], ln["to_table"], ln["level"], ln["polymorphic"], ln["line"]) for ln in links] == [
        ("files", "admin_users", "association-only", False, 5), ("files", None, "association-only", True, 6)]
    assert skipped == {"target_not_literal": 0, "target_not_listed": 1}

    # one fk, with a replayed drop and a raw constraint
    fks = knex_fks([
        ("m/1.js", "exports.up = async knex => {\n await knex.schema.createTable('a', t => {\n"
                   "  t.string('b_id').references('id').inTable('b');\n"
                   "  t.foreign('c_id').references('c.id');\n  t.string('d_id').references('d.id'); });\n};\n"
                   "exports.down = async knex => { await knex.schema.alterTable('z', t => "
                   "t.string('q').references('id').inTable('b')); };"),
        ("m/2.js", "exports.up = async knex => {\n await knex.schema.alterTable('a', t => { t.dropForeign(['c_id']); });\n"
                   " await knex.raw(`ALTER TABLE \"a\" DROP CONSTRAINT IF EXISTS \"a_d_id_foreign\",\n"
                   "  ADD CONSTRAINT x FOREIGN KEY (\"d_id\") REFERENCES \"e\"(\"id\")`);\n"
                   " await knex.schema.renameTable('b', 'b2');\n};"),
    ])
    assert sorted((f["from"], f["col"], f["to"], f["file"], f["line"]) for f in fks) == [
        ("a", "b_id", "b2", "m/1.js", 3), ("a", "d_id", "e", "m/2.js", 3)], fks

    # strapi: one orm query (constant uid), one write, one unresolved, one raw
    got = sites(strapi_sites,
                "async function f(uid) {\n await strapi.db.query(USER_UID).findOne({});\n"
                " await strapi.documents('admin::role' as any).update({});\n"
                " await strapi.entityService.findMany('admin::role', {});\n"
                " await db?.query(uid).deleteMany({});\n await strapi.query(uid);\n"
                " await strapi.contentAPI.validate.query(q, s);\n"
                " await strapi.db.connection.raw('select * from admin_users u join `admin_roles` r');\n}")
    assert got == [("query", "orm", "admin::user", "ok"), ("write", "orm", "admin::role", "ok"),
                   ("query", "orm", "admin::role", "ok"), ("write", "orm", None, "unresolved"),
                   ("query", "orm", None, "unresolved"),
                   ("query", "raw", "admin_roles", "ok"), ("query", "raw", "admin_users", "ok")], got

    # knex: queries, writes, unresolved, raw
    got = sites(knex_sites,
                "async function f(tx: Knex, table: string) {\n"
                " await tx<Row>('tasks').where({ id: 1 }).select();\n"
                " await this.db('tasks as t').leftJoin('task_events', 'a', 'b').delete();\n"
                " await tx.insert(rows).into('tasks');\n"
                " await tx.select('*').from(T);\n"
                " await tx('tasks').insert(r).onConflict('id').merge();\n"
                " await tx(table).update({});\n"
                " await tx.batchInsert('tasks', rows, 50);\n"
                " const a = Array.from(xs); const b = path.join('tasks', table); config.get('tasks');\n"
                " await tx.raw(`DELETE FROM tasks WHERE id IN (SELECT id FROM ${table})`);\n"
                " await tx.raw('UPDATE ' + table + ' SET x = 1');\n"
                " await tx('tasks').whereRaw('id in (select task_id from task_events)');\n"
                " await tx.from(tx.raw('tasks, plainto_tsquery(?) query', [q])).select();\n}")
    assert got == [
        ("query", "orm", "tasks", "ok"),
        ("query", "orm", "task_events", "ok"), ("write", "orm", "tasks", "ok"),
        ("write", "orm", "tasks", "ok"),
        ("query", "orm", "tasks", "ok"),
        ("write", "orm", "tasks", "ok"),
        ("write", "orm", None, "unresolved"),
        ("write", "orm", "tasks", "ok"),
        ("query", "orm", "tasks", "ok-unanchored"),
        ("query", "raw", None, "unresolved"), ("write", "raw", "tasks", "ok"),
        ("write", "raw", None, "unresolved"),
        ("query", "orm", "tasks", "ok"), ("query", "raw", "task_events", "ok"),
        ("query", "raw", "tasks", "ok")], got
    print("selftest ok")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["--selftest"]:
        selftest()
    elif len(a) == 3 and a[0] == "--mutate":
        mutate(a[1], a[2])
    elif len(a) == 1 and a[0] in ADAPTERS:
        run(a[0])
    elif len(a) == 3 and a[0] in ADAPTERS and a[1] == "--tree":
        run(a[0], a[2])
    else:
        sys.exit(__doc__)
