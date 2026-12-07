#!/usr/bin/env python3
"""Smell study eligibility gates G-3 (table ownership) and G-4 (application
shell) for the .NET and Elixir repositories of the frozen corpus.

Implements analysis/SMELL-RULEBOOKS.md Part 1. Structure only: which tables are
declared, which file declares each table's model, which module that file maps
to, which file creates each table (Amendment 8, step 3 of the ownership
chain), and which application-shell files exist. No relation, key, query, or write
site is read. Everything is read from the pinned tree with git (ls-tree, grep,
show); the clone is never changed.

Usage (from the repository root):
  python3.13 scripts/smells_gate_dotnet_elixir.py <repo>      # a key of ADAPTERS
  python3.13 scripts/smells_gate_dotnet_elixir.py --selftest  # Entity Framework reader, ownership chain
Writes data/raw/<repo>/smells/gate.json (calibration references: the `out` of
their adapter).
"""
import csv
import fnmatch
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from git_cci import match_module  # noqa: E402  (the canonical map matcher)

SCRIPT = "scripts/smells_gate_dotnet_elixir.py"

# ---------------------------------------------------------------------------
# Per-repository adapters: explicit configuration, no judgment at run time.
# ---------------------------------------------------------------------------
ADAPTERS = {
    "plausible": {
        "repo": "plausible/analytics",
        "kind": "elixir",
        # Rulebook source order: a schema dump kept in the repository comes
        # first. Two dumps are kept: PostgreSQL (application database) and
        # ClickHouse (event, session, and imported-statistics tables).
        "dumps": ["priv/repo/structure.sql", "priv/ingest_repo/structure.sql"],
        # The ClickHouse dump is counted: it declares SQL tables that hold the
        # product's persisted data and is none of the store kinds the rulebook
        # rules out (search, index, cache, document). The PostgreSQL-only
        # values are reported in caveats.
        "primary_dump": "priv/repo/structure.sql",
        # Migration history (Ecto, both stores), job-queue internals (Oban),
        # and the table of a third-party feature-flag library (FunWithFlags).
        "bookkeeping": ["schema_migrations", "oban_jobs", "oban_peers",
                        "fun_with_flags_toggles"],
        # Rulebook G-4, Elixir row.
        "shell_globs": ["lib/plausible/application.ex",
                        "lib/plausible_web/endpoint.ex",
                        "lib/plausible_web/router.ex",
                        "config/*.exs"],
        "shell_note": "application.ex, the web endpoint, the root router, and "
                      "config/*.exs; config/** is outside the module map, the "
                      "three lib files map to the residual module",
        "comment": "#",
    },
    "orchardcore": {
        "repo": "OrchardCMS/OrchardCore",
        "kind": "dotnet-yessql",
        "bookkeeping": [],
        # Rulebook G-4, .NET row: the host projects that assemble the modules.
        # Every C# file of a host project is Program.cs, Startup.cs, or an
        # extension class. Project templates and test hosts are not hosts of
        # this application. The Aspire orchestration project launches the CMS
        # host next to a container and references no module, so it is not
        # counted (see caveats).
        "shell_globs": ["src/OrchardCore.Cms.Web/*.cs",
                        "src/OrchardCore.Mvc.Web/*.cs"],
        "shell_not_counted": ["src/OrchardCore.AspireHost/*.cs"],
        "shell_note": "C# files of the two web host projects "
                      "(src/OrchardCore.Cms.Web, src/OrchardCore.Mvc.Web); both "
                      "are outside the module map",
        "comment": "//",
    },
}

# ---------------------------------------------------------------------------
# Calibration references (.NET, Entity Framework Core). Not in data/repos.csv:
# repository name and pinned SHA come from the reference's metrics.json.
# `hosts` are the host project directories (rulebook G-4, .NET row);
# `not_hosts` are other entry-point projects, reported and not counted.
# ---------------------------------------------------------------------------
EF_SHELL_NOTE = ("Program.cs, Startup.cs, and the files declaring an extension "
                 "class (a static class with a `this` parameter) in the host "
                 "project(s) ")
ADAPTERS.update({
    "modular-monolith-with-ddd": {
        "kind": "dotnet-efcore",
        "metrics": "data/raw/modular-monolith-with-ddd/metrics.json",
        # Rulebook source order: a schema dump kept in the repository comes
        # first. The SQL database project keeps one CREATE TABLE script per table.
        "dump": "src/Database/CompanyName.MyMeetings.Database/Structure/*/Tables/*.sql",
        "bookkeeping": ["app.MigrationsJournal"],  # migration history of the migrator
        "hosts": ["src/API/CompanyName.MyMeetings.API/"],
        "not_hosts": {"src/Database/DatabaseMigrator/": "the database migration runner"},
        "shell_note": EF_SHELL_NOTE + "src/API/CompanyName.MyMeetings.API",
        "notes": [
            "Every table sits in a SQL schema named after one module (administration, "
            "meetings, payments, registrations, users) or in the shared schema app. Steps 1 "
            "and 2 of the ownership chain do not read the SQL schema name; step 3 "
            "(Amendment 8) reads it only for a table that no file declares. One module is event "
            "sourced and reads its tables through SQL text, and the internal command and "
            "outbox tables of every module map one entity class of the shared kernel "
            "(src/BuildingBlocks, outside every named module)."],
    },
    "booking-modular-monolith": {
        "kind": "dotnet-efcore",
        "metrics": "data/raw/booking-modular-monolith/metrics.json",
        "hosts": ["src/Api/src/"],
        "not_hosts": {"src/Aspire/src/AppHost/": "the development-time orchestration host",
                      "src/Aspire/src/ServiceDefaults/": "a shared defaults library, not a host"},
        "shell_note": EF_SHELL_NOTE + "src/Api/src",
        "notes": [
            "The frozen map lists four infrastructure nodes (BuildingBlocks, Api, "
            "ServiceDefaults, AppHost) under `modules` next to the four domain modules and "
            "has no residual. The gate treats every listed node as a named module: a table "
            "whose entity class is in BuildingBlocks counts as owned, BuildingBlocks counts "
            "as an owning module, and the host project is inside the node Api (Amendment 2).",
            "One domain module keeps its state in an event store and a document store, "
            "which are not relational schemas; it owns no table. Document-store read models "
            "of the other modules are not read.",
            "The database provider applies a snake-case naming convention at run time; "
            "table names here are the ToTable arguments as written."],
    },
    "abp": {
        "kind": "dotnet-efcore",
        "metrics": "data/raw/abp/metrics.json",
        # A framework and its modules; the host application is left to the
        # adopter. The map's `graph_exclude` names the per-module harness trees.
        "hosts": [],
        "not_hosts": {"modules/*/host/": "per-module development hosts (harness trees of the frozen map)",
                      "modules/*/app/": "per-module applications (harness trees of the frozen map)",
                      "modules/*/demo/": "per-module demos (harness trees of the frozen map)",
                      "templates/": "project templates for adopters (excluded by the frozen map)"},
        "shell_note": "no host project: the repository ships a framework and modules",
        "notes": [
            "Shell: the repository ships a framework and application modules; the host "
            "application is left to the adopter. Runnable hosts exist only under "
            "modules/*/host, modules/*/app, and modules/*/demo, which the frozen map lists "
            "as harness trees (`graph_exclude`), and under templates/, which the frozen map "
            "excludes. Amendment 2 leaves files under paths that the frozen map excludes as "
            "examples or development-only hosts uncounted, so no shell file is counted. "
            "Ambiguous: `graph_exclude` is a second list beside `exclude`, and some trees "
            "under modules/*/app are deployable applications of one module rather than "
            "development-only hosts. The counts of the uncounted entry points follow.",
            "Document-store (MongoDB) mappings of the same modules are not relational "
            "and are not read. The table prefix and schema of each module are run-time "
            "settings and are kept as written."],
    },
    "dotnet-starter-kit": {
        "kind": "dotnet-efcore",
        "metrics": "data/raw/dotnet-starter-kit/metrics.json",
        "hosts": ["src/Host/FSH.Starter.Api/"],
        "not_hosts": {"src/Host/FSH.Starter.DbMigrator/": "the database migration runner",
                      "src/Host/FSH.Starter.AppHost/": "the development-time orchestration host",
                      "src/Tools/CLI/": "a command-line tool"},
        "shell_note": EF_SHELL_NOTE + "src/Host/FSH.Starter.Api",
        "notes": [
            "Shell: the frozen map excludes src/Host as the composition root, not as an "
            "example or development-only host, so the host project is read (Amendment 2).",
            "The inbox and outbox mapping classes sit in src/BuildingBlocks, which the "
            "frozen map excludes, and take the schema of the calling module at run time. "
            "The table list holds one InboxMessages and one OutboxMessages entry, from the "
            "DbSet properties of the one module that declares them."],
    },
})
for _n, _ch, _hosts, _apphosts in (
        (1, "Chapter-1-initial-architecture/", ["Src/Fitnet/"], ["Src/Fitnet.AppHost/"]),
        (2, "Chapter-2-modules-separation/", ["Src/Fitnet/"], ["Src/Fitnet.AppHost/"]),
        (3, "Chapter-3-microservice-extraction/",
         ["Fitnet/Src/Fitnet/", "Fitnet.Contracts/Src/Fitnet.Contracts/"],
         ["Fitnet/Src/Fitnet.AppHost/", "Fitnet.Contracts/Src/Fitnet.Contracts.AppHost/"]),
        (4, "Chapter-4-applying-tactical-domain-driven-design/",
         ["Fitnet/Src/Fitnet/", "Fitnet.Contracts/Src/Fitnet.Contracts/"],
         ["Fitnet/Src/AppHost/", "Fitnet.Contracts/Src/AppHost/"])):
    ADAPTERS[f"evolutionary-architecture-ch{_n}"] = {
        "kind": "dotnet-efcore",
        "clone": "evolutionary-architecture",
        "out": f"evolutionary-architecture/chapter-{_n}",
        "metrics": f"data/raw/evolutionary-architecture/chapter-{_n}/metrics.json",
        "scope": _ch,  # one stage per chapter directory; the other chapters are not read
        "hosts": [_ch + h for h in _hosts],
        "not_hosts": {_ch + h: "the development-time orchestration host" for h in _apphosts},
        "shell_note": EF_SHELL_NOTE + ", ".join(_ch + h.rstrip("/") for h in _hosts),
        "notes": ["One stage of a staged reference: only files under " + _ch + " are read."] + [
            "Shell: at this stage the application is one project and the modules are "
            "folders inside it, so the host project is the whole application. On the "
            "literal reading every extension class of that project is shell, including "
            "the registration and endpoint-mapping classes inside module folders "
            "(Amendment 2 counts a file at a designated location wherever it sits). The "
            "files outside every named module are reported below."] * (_n == 1) + [
            "Shell: this stage has two deployables, the modular application and one "
            "module extracted to a service of its own; the frozen map keeps the extracted "
            "service as a named module. Both host projects are read, so one Program.cs "
            "sits inside a named module (Amendment 2).",
            "One module registers the inbox and outbox entities of a third-party "
            "messaging library through library calls (AddInboxStateEntity, "
            "AddOutboxMessageEntity, AddOutboxStateEntity). They are declared by no ToTable "
            "call, DbSet property, or configuration class, so the mapping reader does not "
            "list them; they are messaging internals of a third-party library."] * (_n >= 3),
    }


def git(clone, *args):
    r = subprocess.run(["git", "-C", clone, *args], capture_output=True, text=True)
    if r.returncode not in (0, 1):  # git grep exits 1 on no match
        sys.exit(f"git {' '.join(args)} failed: {r.stderr}")
    return r.stdout


def show(clone, sha, path):
    return git(clone, "show", f"{sha}:{path}").lstrip("﻿")


def is_excluded(path, excludes):
    return any(fnmatch.fnmatch(path, g) for g in excludes)


def loc(text, comment):
    """Non-blank, non-comment lines. Line comments and C-style block comments
    only; documentation strings (Elixir heredocs) count as code."""
    if comment == "//":
        text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return sum(1 for ln in text.splitlines()
               if ln.strip() and not ln.strip().startswith(comment))


# ---------------------------------------------------------------------------
# Elixir: tables from the kept structure dumps, owners from Ecto schemas.
# ---------------------------------------------------------------------------
CREATE_TABLE = re.compile(
    r"^CREATE (?:UNLOGGED )?TABLE (?:IF NOT EXISTS )?(?:[\w\"]+\.)?\"?(\w+)\"?", re.M)
ECTO_SCHEMA = re.compile(r"^(.+?):\d+:(\s*)schema \"(\w+)\"", re.M)


ECTO_EVENT = re.compile(r"\b(create(?:_if_not_exists)?|drop(?:_if_exists)?|rename)[\s(]+table\(\s*[:\"](\w+)"
                        r"[^()]*\)?(?:\s*,\s*to:\s*table\(\s*[:\"](\w+))?")


def ecto_created(clone, sha, tree):
    """table -> the migration file that creates it (Amendment 9, reading 4):
    the first `create table(` since its last drop, in path order (file names
    start with a timestamp), followed through `rename table(a), to: table(b)`.
    shortcut: a file is read up to its first `def down`, so a rollback written
    above `def up` hides the file's calls; none is, reorder the cut if one is."""
    state = {}
    for f in sorted(p for p in tree if "/migrations/" in p and p.endswith(".exs")):
        text = re.sub(r"^\s*#.*$", "", show(clone, sha, f), flags=re.M).split("def down")[0]
        for op, t, to in ECTO_EVENT.findall(text):
            if op.startswith("create"):
                state.setdefault(t, f)
            elif op.startswith("drop"):
                state.pop(t, None)
            elif to and t in state:
                state[to] = state.pop(t)
    return state


def elixir_tables(clone, sha, cfg, excludes):
    dump_tables = {d: sorted(set(CREATE_TABLE.findall(show(clone, sha, d))))
                   for d in cfg["dumps"]}
    # table -> [(excluded?, indentation, path)] over every Ecto schema
    # declaration; embedded schemas declare no table and do not match.
    decl = {}
    out = git(clone, "grep", "-n", "-E", '^[[:space:]]*schema "', sha, "--", "*.ex")
    for path, indent, table in ECTO_SCHEMA.findall(out):
        path = path.split(":", 1)[1]
        decl.setdefault(table, []).append((is_excluded(path, excludes), len(indent), path))
    for v in decl.values():
        # Several files may declare one table (a data-migration module that
        # nests a private copy of a schema). Deterministic choice: a file
        # inside the map first, then the least-indented declaration (the
        # top-level module of its file), then path order.
        v.sort()
    return dump_tables, decl


# ---------------------------------------------------------------------------
# .NET on a document store: tables are the index tables that per-module
# migration classes create; owners are the files declaring the index classes.
# ---------------------------------------------------------------------------
TABLE_CALL = re.compile(
    r"\b(Create|Drop)(?:Map|Reduce)?(?:Index)?Table(?:Async)?\s*"
    r"(?:<\s*([\w.]+)\s*>\s*\(|\(\s*\"(\w+)\")")


def yessql_tables(clone, sha, excludes):
    """Replay create and drop calls by name. Key: index type (or literal table
    name) plus the collection expression as written. A key exists when its
    last event in source order is a create."""
    files = git(clone, "grep", "-l", "-E",
                r"(Create|Drop)(Map|Reduce)?(Index)?Table(Async)?[[:space:]]*(<|\([[:space:]]*\")",
                sha, "--", "*.cs").split()
    state = {}  # (name, collection) -> (alive, migration_file)
    for f in sorted(p.split(":", 1)[1] for p in files):
        if is_excluded(f, excludes):  # test projects create fixture tables
            continue
        src = show(clone, sha, f)
        for m in TABLE_CALL.finditer(src):
            i, depth = src.index("(", m.start()) + 1, 1
            while depth:
                depth += (src[i] == "(") - (src[i] == ")")
                i += 1
            c = re.search(r"\bcollection:\s*([\w.]+)", src[m.start():i])
            coll = c.group(1) if c and c.group(1) != "null" else None
            key, was = (m.group(2) or m.group(3), coll), state.get((m.group(2) or m.group(3), coll))
            # Amendment 9, reading 4: the first create since the last drop.
            state[key] = (m.group(1) == "Create", was[1] if was and was[0] else f)
    alive = {k: f for k, (ok, f) in state.items() if ok}
    names = [n for n, _ in alive]
    assert len(names) == len(set(names)), "one index type alive in two collections"
    return {n: f for (n, _), f in alive.items()}


def class_files(clone, sha, names, excludes):
    """name -> best file declaring `class <name>`: inside the map first, then
    a declaration deriving from an index base class, then path order."""
    pat = r"\bclass (" + "|".join(sorted(names)) + r")\b"
    # git grep uses POSIX ERE (no \b); the Python pattern re-checks each hit.
    out = git(clone, "grep", "-n", "-E", "class (" + "|".join(sorted(names)) + ")",
              sha, "--", "*.cs")
    found = {}
    for line in out.splitlines():
        path, _, text = line.split(":", 1)[1].split(":", 2)
        m = re.search(pat, text)
        if not m:
            continue
        is_index = bool(re.search(r":\s*(Map|Reduce)Index\b", text))
        found.setdefault(m.group(1), []).append((is_excluded(path, excludes), not is_index, path))
    return {n: sorted(v) for n, v in found.items()}


# ---------------------------------------------------------------------------
# .NET with Entity Framework Core: tables from the mapping declarations
# (ToTable calls, DbSet properties, entity type configurations); owners are
# the files declaring the mapped entity classes.
# ---------------------------------------------------------------------------
EF_BINDER = re.compile(r"\b(?:Entity|OwnsMany|OwnsOne)\s*(?:<\s*([\w.]+)[^()]*?>)?\s*\(")
EF_CONFIG = re.compile(r"\b(IEntityTypeConfiguration|EntityTypeBuilder)\s*<\s*([\w.]+)")
EF_DBSET = re.compile(r"\bDbSet\s*<\s*([\w.]+)[^;{}()]*?>\s+(\w+)\s*(?:\{|=>|;)")
EF_TOTABLE = re.compile(r"\.ToTable\s*\(")
CS_COMMENT = re.compile(r"/\*.*?\*/|//[^\n]*", re.S)
CS_TYPE = r"\b(?:class|record|struct)\s+(%s)\b"
TSQL_TABLE = re.compile(r"^\s*CREATE\s+TABLE\s+\[?(\w+)\]?\.\[?(\w+)\]?", re.M | re.I)
EF_EVENT = re.compile(r'\.(Create|Drop|Rename)Table\s*\(\s*name:\s*"(\w+)"\s*(?:,\s*schema:\s*"(\w+)"\s*)?'
                      r'(?:,\s*newName:\s*"(\w+)"\s*)?(?:,\s*newSchema:\s*"(\w+)")?')
EXT_CLASS = re.compile(r"\bstatic\s+(?:partial\s+)?class\b.*?\(\s*this\s+\w", re.S)


def call_end(src, i):
    """Index just past the parenthesis closing the one that opens before i.
    shortcut: parentheses inside string literals are counted; none occur in
    the mapping files read. Use a tokenizer if one does."""
    depth = 1
    while depth:
        depth += (src[i] == "(") - (src[i] == ")")
        i += 1
    return i


def ef_arg(expr):
    """A table or schema argument as a name: a string literal or nameof()
    gives its text, any other expression is kept as written."""
    expr = " ".join(expr.split())
    m = re.fullmatch(r'"([^"]*)"', expr) or re.fullmatch(r"nameof\((?:\w+\.)*(\w+)\)", expr)
    return m.group(1) if m else expr


def ef_sites(src):
    """Mapping declarations of one C# source text.
    Returns (tables, entities): tables = [(label, entity or None)] for every
    ToTable call that names a table, the entity being the type argument of the
    innermost enclosing Entity<T>(, OwnsMany<T>(, or OwnsOne<T>( call, else of
    the nearest preceding IEntityTypeConfiguration<T> or EntityTypeBuilder<T>;
    entities = [(entity, table name by convention)] for DbSet<T> properties
    (property name) and IEntityTypeConfiguration<T> classes (type name)."""
    src = CS_COMMENT.sub("", src)
    spans = [(m.start(), call_end(src, m.end()), m.group(1)) for m in EF_BINDER.finditer(src)]
    configs = [(m.start(), m.group(2)) for m in EF_CONFIG.finditer(src)]
    tables = []
    for m in EF_TOTABLE.finditer(src):
        args, depth, cur = [], 0, ""
        for ch in src[m.end():call_end(src, m.end()) - 1]:
            depth += (ch in "([{") - (ch in ")]}")
            if ch == "," and not depth:
                args.append(cur)
                cur = ""
            else:
                cur += ch
        args = [a for a in args + [cur] if a.strip() and "=>" not in a]
        if not args:  # ToTable(t => ...) configures the table and does not name it
            continue
        inner = [s for s in spans if s[0] < m.start() < s[1]]
        before = [c for c in configs if c[0] < m.start()]
        entity = max(inner)[2] if inner else before[-1][1] if before else None
        label = ".".join(ef_arg(a) for a in reversed(args[:2]))  # schema.table
        tables.append((label, entity))
    entities = [(m.group(1), m.group(2)) for m in EF_DBSET.finditer(src)]
    entities += [(m.group(2), m.group(2).rpartition(".")[2])
                 for m in EF_CONFIG.finditer(src) if m.group(1) == "IEntityTypeConfiguration"]
    return tables, entities


def ef_tables(clone, sha, files, module_of):
    """label -> (entity, mapping file) over the mapping files. A DbSet<T> or
    configuration class adds a table by convention only when no ToTable call
    in the same module binds an entity of that name."""
    tables, bound, loose = {}, set(), []
    for f in files:
        sites, entities = ef_sites(show(clone, sha, f))
        for label, entity in sites:
            assert label not in tables, f"table {label} named twice: {f}, {tables[label][1]}"
            tables[label] = (entity, f)
            if entity:
                bound.add((module_of(f), entity.rpartition(".")[2]))
        loose += [(entity, default, f) for entity, default in entities]
    for entity, default, f in loose:  # DbSet properties come first within a file
        key = (module_of(f), entity.rpartition(".")[2])
        if key not in bound:
            bound.add(key)
            assert default not in tables, f"table {default} named twice: {f}, {tables[default][1]}"
            tables[default] = (entity, f)
    return tables


def ef_created(clone, sha, scope):
    """[(schema or None, table, file)]: the Entity Framework migration that
    creates each table (Amendment 9, reading 4): the first CreateTable call
    since its last DropTable, in path order (file names start with a
    timestamp), followed through RenameTable. Each file is read up to its Down
    method. Migration files that the frozen map excludes are read too: the
    file exists, and its module is then none."""
    files = sorted(p.split(":", 1)[1] for p in git(
        clone, "grep", "-l", "-E", r"\.CreateTable[[:space:]]*\(", sha, "--", "*.cs").split("\n") if p)
    state = {}
    for f in files:
        if not f.startswith(scope):
            continue
        for m in EF_EVENT.finditer(CS_COMMENT.sub("", show(clone, sha, f)).split("void Down(")[0]):
            op, name, schema, new, new_schema = m.groups()
            key = (schema, name)
            if op == "Create":
                state.setdefault(key, f)
            elif op == "Drop":
                state.pop(key, None)
            elif key in state:
                state[(new_schema or schema, new or name)] = state.pop(key)
    return [(schema, name, f) for (schema, name), f in state.items()]


def cs_namespaces(src):
    """(namespace declared, namespaces visible without qualification)."""
    m = re.search(r"^\s*namespace\s+([\w.]+)", src, re.M)
    ns = m.group(1) if m else ""
    parts = ns.split(".")
    return ns, set(re.findall(r"^\s*using\s+([\w.]+)\s*;", src, re.M)) | {
        ".".join(parts[:i]) for i in range(1, len(parts) + 1)}


def ef_class_files(clone, sha, tables, excludes, module_of):
    """label -> sorted candidates (not visible?, excluded?, other module?, path)
    over the files declaring a class, record, or struct with the entity's name.
    Visible: the candidate's namespace is the mapping file's namespace, one of
    its parents, or one of its using directives; for a qualified entity name,
    the namespace ends with the qualifier."""
    names = sorted({e.rpartition(".")[2] for e, _ in tables.values() if e})
    decl = {}
    if names:
        out = git(clone, "grep", "-n", "-E", "(class|record|struct) +(" + "|".join(names) + ")",
                  sha, "--", "*.cs")
        pat = re.compile(CS_TYPE % "|".join(names))
        for line in out.splitlines():
            path, _, text = line.split(":", 1)[1].split(":", 2)
            m = pat.search(text)
            if m:
                decl.setdefault(m.group(1), set()).add(path)
    found = {}
    for label, (entity, mfile) in tables.items():
        if not entity:
            continue
        qualifier, _, name = entity.rpartition(".")
        visible = cs_namespaces(show(clone, sha, mfile))[1]
        for path in decl.get(name, ()):
            ns = cs_namespaces(show(clone, sha, path))[0]
            seen = (ns == qualifier or ns.endswith("." + qualifier)) if qualifier else ns in visible
            found.setdefault(label, []).append(
                (not seen, is_excluded(path, excludes), module_of(path) != module_of(mfile), path))
    return {k: sorted(v) for k, v in found.items()}


def host_shell(clone, sha, tree, hosts):
    """Rulebook G-4, .NET row, over the C# files of the host projects:
    (shell files, other files)."""
    shell, other = [], []
    for p in sorted(tree):
        if p.endswith(".cs") and any(p.startswith(h) for h in hosts):
            is_shell = (p.rpartition("/")[2] in ("Program.cs", "Startup.cs")
                        or EXT_CLASS.search(CS_COMMENT.sub("", show(clone, sha, p))))
            (shell if is_shell else other).append(p)
    return shell, other


def selftest():
    src = """
    using Shop.Domain;  // ToTable("Commented", "out")
    namespace Shop.Data;
    class Ctx { public DbSet<Order> Orders => Set<Order>(); DbSet<Legacy.Audit> Audits { get; set; }
        DbSet<TEntity> Set<TEntity>() where TEntity : class; }
    class OrderConfig : IEntityTypeConfiguration<Order> {
      public void Configure(EntityTypeBuilder<Order> builder) {
        builder.ToTable("Orders", "shop");
        builder.OwnsMany<OrderLine>("_lines", y => { y.ToTable(nameof(Shop.OrderLine)); y.HasKey("Id"); });
        builder.OwnsOne(x => x.Price, m => m.ToTable(Db.Prefix + "Prices", Db.Schema));
        builder.ToTable(t => t.HasCheckConstraint("c", "x > 0"));
      } }
    static class Ext { static void Map(this ModelBuilder b) { b.Entity<Role>(r => { r.ToTable("Roles"); }); } }
    """
    tables, entities = ef_sites(src)
    assert tables == [("shop.Orders", "Order"), ("OrderLine", "OrderLine"),
                      ('Db.Schema.Db.Prefix + "Prices"', None), ("Roles", "Role")], tables
    assert entities == [("Order", "Orders"), ("Legacy.Audit", "Audits"), ("Order", "Order")], entities
    assert cs_namespaces(src) == ("Shop.Data", {"Shop.Domain", "Shop", "Shop.Data"})
    assert EXT_CLASS.search(src) and not EXT_CLASS.search("static class A { void M(int x) {} }")
    assert TSQL_TABLE.findall("CREATE TABLE meetings.[Meetings]\n(\n);\nGO\n create table [app].[Log] (") == [
        ("meetings", "Meetings"), ("app", "Log")]
    assert loc("// a\n\nint x; /* b\n c */\n", "//") == 1
    # Amendment 8, step 3.
    assert [m.groups() for m in EF_EVENT.finditer(
        'b.CreateTable(\n name: "Orders",\n schema: "shop",\n columns: t => 1); '
        'b.DropTable(name: "Log"); b.RenameTable(name: "A", schema: "s", newName: "B");')] == [
        ("Create", "Orders", "shop", None, None), ("Drop", "Log", None, None, None),
        ("Rename", "A", "s", "B", None)]
    assert ECTO_EVENT.findall('create table(:users, primary_key: false) do\n '
                              'create_if_not_exists(table("logs"))\n alter table(:sites) do\n '
                              'rename table(:logs), to: table(:log)\n rename table(:a), :x, to: :y\n '
                              'drop table(:users)') == [
        ("create", "users", ""), ("create_if_not_exists", "logs", ""), ("rename", "logs", "log"),
        ("rename", "a", ""), ("drop", "users", "")]
    mods = {"User-Access": [], "Shop": [], "Rest": []}
    assert schema_module("user_access", mods, "Rest") == "User-Access"
    assert schema_module("rest", mods, "Rest") is None and schema_module("users", mods, "Rest") is None
    rows = [{"table": "shop.A", "model_file": None, "module": None, "status": "no-model"},
            {"table": "B", "model_file": "x/B.cs", "module": "Shop", "status": "named"},
            {"table": "C", "model_file": "r/C.cs", "module": "Rest", "status": "residual"},
            {"table": "D", "model_file": None, "module": None, "status": "no-model"},
            {"table": "app.E", "model_file": None, "module": None, "status": "no-model"}]
    declared = {"shop.A": [("db/A.sql", None, True), ("database schema shop", "Shop", False)],
                "B": [("db/B.sql", None, True), ("u/1_b.cs", "User-Access", True)],
                "C": [("u/2_c.cs", "User-Access", True)],
                "app.E": [("db/E.sql", None, True), ("database schema app", None, False)]}
    full, conflicts = chain(rows, declared, "Rest")
    # Ordered sources (Amendment 9, reading 1): db/A.sql is outside every
    # named module and is passed over, so the schema name decides shop.A.
    assert [(r["status"], r["module"], r["owner_basis"]) for r in full] == [
        ("named", "Shop", "schema-declaration"), ("named", "Shop", "entity-class"),
        ("named", "User-Access", "schema-declaration"), ("no-model", None, None),
        ("unmapped", None, None)], full
    assert conflicts == [{"table": "B", "module": "Shop", "other_module": "User-Access",
                          "other_basis": "schema-declaration"}]
    assert [r.get("declared_in") for r in full] == [
        "database schema shop", "u/1_b.cs", "u/2_c.cs", None, "db/E.sql"]
    assert rows[0]["status"] == "no-model"  # the narrow rows are not changed
    print("selftest ok")


# ---------------------------------------------------------------------------
def summarize(rows):
    n = len(rows)
    c = {s: sum(r["status"] == s for r in rows)
         for s in ("named", "residual", "no-model", "unmapped")}
    assert n == sum(c.values())
    return {"tables_total": n, "owned_named": c["named"], "residual": c["residual"],
            "no_model": c["no-model"], "unmapped": c["unmapped"],
            "owned_share": round(c["named"] / n, 4) if n else 0.0,
            "owning_modules": len({r["module"] for r in rows if r["status"] == "named"})}


def norm(name):
    """Lowercase with separators removed (Amendment 8, schema-name comparison)."""
    return re.sub(r"[^a-z0-9]", "", name.lower())


def schema_module(schema, modules, residual):
    """The one named module that has the name of a database schema, else None."""
    hits = [m for m in modules if m != residual and norm(m) == norm(schema)]
    return hits[0] if len(hits) == 1 else None


def chain(rows, declared, residual):
    """Amendment 8, step 3, applied to rows that carry steps 1 and 2.
    declared: table -> [(declared_in, module, is a file?)] over the step 3
    sources of the table, in rulebook order. The sources are tried in order
    and one outside every named module is passed over (Amendment 9, reading
    1). Returns (rows of the full reading, conflicts)."""
    out, conflicts = [], []
    for r in rows:
        r = dict(r)
        basis = r.get("owner_basis", "entity-class")
        # A mapping class taken as the declaring class (Amendment 3) is step 1.
        r["owner_basis"] = (("entity-class" if basis == "mapping-class" else basis)
                            if r["status"] == "named" else None)
        cands = declared.get(r["table"], [])
        pick = next((c for c in cands if c[1] is not None and c[1] != residual), None)
        first_file = next((c for c in cands if c[2]), None)
        if cands:
            r["declared_in"], r["declared_in_module"] = (pick or first_file or cands[0])[:2]
        if r["status"] == "named":
            if pick and pick[1] != r["module"]:
                conflicts.append({"table": r["table"], "module": r["module"],
                                  "other_module": pick[1], "other_basis": "schema-declaration"})
        elif pick:
            r.update(module=pick[1], status="named", owner_basis="schema-declaration")
        elif r["status"] == "no-model" and first_file:
            # The earliest step that found a file gives the status.
            r.update(module=first_file[1],
                     status="unmapped" if first_file[1] is None else "residual")
        out.append(r)
    return out, conflicts


def owner_row(table, candidates, modules, excludes, residual):
    """Rulebook G-3 step 3 for one table. candidates: sorted tuples whose
    first field is `excluded?` and last field is the declaring path."""
    if not candidates:
        return {"table": table, "model_file": None, "module": None, "status": "no-model"}
    path = candidates[0][-1]
    module = match_module(path, modules, excludes)
    status = "unmapped" if module is None else "residual" if module == residual else "named"
    return {"table": table, "model_file": path, "module": module, "status": status}

def ef_gate(clone, sha, cfg, tree, modules, excludes, residual, caveats):
    """G-3 for an Entity Framework Core repository. Returns (rows of steps 1
    and 2, excluded bookkeeping, schema source, evidence, step 3 sources,
    step 2 conflicts) and appends caveats."""
    def module_of(path):
        return match_module(path, modules, excludes)

    scope = cfg.get("scope", "")
    hits = sorted(p.split(":", 1)[1] for p in git(
        clone, "grep", "-l", "-E", r"\.ToTable[[:space:]]*\(|DbSet[[:space:]]*<|IEntityTypeConfiguration[[:space:]]*<",
        sha, "--", "*.cs").split("\n") if p)
    files = [f for f in hits if f.startswith(scope) and not is_excluded(f, excludes)]
    skipped = [f for f in hits if f.startswith(scope) and is_excluded(f, excludes)]
    mapped = ef_tables(clone, sha, files, module_of)
    cls = ef_class_files(clone, sha, mapped, excludes, module_of)

    if "dump" in cfg:
        dump_files = sorted(p for p in tree if fnmatch.fnmatch(p, cfg["dump"]))
        dumped = {f"{s}.{t}": f for f in dump_files
                  for s, t in TSQL_TABLE.findall(show(clone, sha, f))}
        by_fold = {k.casefold(): k for k in mapped}
        assert len(by_fold) == len(mapped)
        names = {t: by_fold.get(t.casefold()) for t in dumped}  # dump name -> mapping label
        book = sorted(t for t in dumped if t in cfg["bookkeeping"])
        schema_source = "schema dump (one CREATE TABLE script per table in the SQL database project)"
        evidence = dump_files
    else:
        names, book = {t: t for t in mapped}, []
        schema_source = ("mapping declarations (Entity Framework Core: ToTable calls, DbSet "
                         "properties, and entity type configurations)")
        evidence = sorted({f for _, f in mapped.values()})

    # Amendment 8, step 3 sources per table, in rulebook order: the table's
    # creation script in the database project, else the creating migration,
    # else the module that has the name of the table's database schema.
    created = [] if "dump" in cfg else ef_created(clone, sha, scope)
    declared, no_creator = {}, []

    def creator(t):
        hits = ([c for c in created if norm((c[0] or "") + c[1]) == norm(t)]
                or [c for c in created if norm(c[1]) == norm(t.rpartition(".")[2])])
        return hits[0][2] if len({c[0] for c in hits}) == 1 else None

    rows, alt, basis, conflicts = [], [], {}, []
    for t in sorted(set(names) - set(book)):
        f = dumped[t] if "dump" in cfg else creator(t)
        declared[t] = [(f, module_of(f), True)] if f else []
        if not f:
            no_creator.append(t)
        if re.fullmatch(r"\w+\.\w+", t):
            schema = t.partition(".")[0]
            declared[t].append(("database schema " + schema,
                                schema_module(schema, modules, residual), False))
        label = names[t]
        mfile = mapped[label][1] if label else None
        cands = cls.get(label, []) if label else []
        # Amendment 3: with no entity class declared in the repository, the
        # class that names the table (the mapping class) is the declaring class.
        how = "entity-class" if cands else "mapping-class" if label else "none"
        row = owner_row(t, cands or ([(False, mfile)] if label else []), modules, excludes, residual)
        # Amendment 5: an entity class outside every named module, bound by a
        # mapping declaration inside a named module, is owned by that module.
        if cands and row["status"] != "named":
            by_map = owner_row(t, [(False, mfile)], modules, excludes, residual)
            if by_map["status"] == "named":
                row, how = dict(by_map, entity_class_file=row["model_file"]), "mapping-declaration"
        if label:
            row["mapping_file"] = mfile
            row["owner_basis"] = how
            alt.append(owner_row(t, [(False, mfile)], modules, excludes, residual))
            # Amendment 8, conflict: step 1 decided and step 2 names another module.
            if how == "entity-class" and "named" == row["status"] == alt[-1]["status"] \
                    and row["module"] != alt[-1]["module"]:
                conflicts.append({"table": t, "module": row["module"],
                                  "other_module": alt[-1]["module"],
                                  "other_basis": "mapping-declaration"})
        else:
            alt.append(row)
        basis[how] = basis.get(how, 0) + 1
        rows.append(row)

    def listed(status):
        return ", ".join(r["table"] for r in rows if r["status"] == status) or "none"

    caveats += [
        "Mapping reader: C# source is read with regular expressions, not compiled (no "
        ".NET SDK). A table is every ToTable call that names a table; a DbSet<T> property "
        "or an IEntityTypeConfiguration<T> class adds a table by convention (property name, "
        "else type name) only when no ToTable call in the same module binds an entity of "
        "that name. Tables that the framework would create for entities reached only "
        "through navigation properties, and tables of types mapped by inheritance, are "
        "not seen.",
        "Table names are written as schema.table from the ToTable arguments. A string "
        "literal or nameof() is resolved to its text; any other expression (a constant, a "
        "table prefix) is kept as written and not evaluated.",
        "Owner: the file declaring a class, record, or struct with the name of the entity "
        "type that the mapping binds to the table. Among several declarations: one in a "
        "namespace the mapping file can see (its own namespace and parents, its using "
        "directives, or the qualifier of a qualified name), then one outside the map "
        "exclusions, then one in the module of the mapping file, then path order. Global "
        "using directives are not read. Owner basis counts: " + json.dumps(basis, sort_keys=True) + ".",
        "Amendment 3 is applied to Entity Framework as follows: where the bound entity "
        "type is declared in no file of the repository (a type of a third-party library) "
        "or the mapping names no type, the table belongs to the module of the mapping "
        "class that names it (owner_basis mapping-class). Whether an Entity Framework "
        "configuration class is a `resource class` in the sense of Amendment 3 is a "
        "reading, not stated by the rulebook.",
        "Tables whose entity class is declared outside every named module (status "
        "unmapped): " + listed("unmapped") + ". Tables whose entity class is in the "
        "residual: " + listed("residual") + ". A table whose entity class is outside "
        "every named module and whose mapping class is inside one belongs to the module "
        "of the mapping class (Amendment 5, owner_basis mapping-declaration).",
        "Alternative, not used for the gate: owner = the module of the mapping file "
        "(the class that names the table) for every mapped table: "
        + json.dumps(summarize(alt)) + ".",
        "Mapping files not read because the frozen map excludes them (migration "
        "snapshots and designer files, tests, and other excluded trees): "
        + str(len(skipped)) + " files"
        + ("; outside migration directories: " + ", ".join(
            f for f in skipped if "/Migrations/" not in f and "Migrations." not in f)
           if any("/Migrations/" not in f and "Migrations." not in f for f in skipped) else "")
        + ". Their tables are not in the table list, as in the other adapters of this script.",
    ]
    caveats.append(
        "Ownership chain, step 3 (Amendment 8): "
        + ("the declaring file of a table is its CREATE TABLE script in the SQL database "
           "project: a file that a developer writes and the database project turns into a "
           "table, read as a declarative schema file and not as a generated dump (Amendment 9, "
           "reading 3; Amendment 6 calls the same project a schema dump for the table list, "
           "so this is a reading). The numbered migration scripts of the same project are "
           "not read; they sit in the same project, outside every named module."
           if "dump" in cfg else
           "the declaring file of a table is the Entity Framework migration with the first "
           "CreateTable call for it since its last DropTable, in path order, followed "
           "through RenameTable (" + str(len(created)) + " tables alive after the replay, "
           "migration files that the frozen map excludes included; such a file is outside "
           "every named module). A call is matched to a "
           "table by schema and name, else by name alone when every call with that name has "
           "one schema, compared in lowercase with separators removed; table names that are "
           "not literals cannot match. Tables with no creating migration found: "
           + str(len(no_creator))
           + (" (" + ", ".join(no_creator) + ")" if 0 < len(no_creator) <= 20 else "") + ".")
        + " The database schema of a table is the first part of a schema.table name of two "
        "plain words; it is the last source and is compared with the module names when no "
        "earlier source gives a named module. No table of the list exists because of an "
        "association or collection declaration alone (Amendment 9, reading 2): no "
        "UsingEntity call is in mapped code, and owned collections are bound by ToTable "
        "calls that steps 1 and 2 already read.")
    if "dump" in cfg:
        only_mapped = sorted(set(mapped) - {v for v in names.values() if v})
        caveats += [
            "Table list source: a schema dump kept in the repository comes first in the "
            "rulebook order, and the SQL database project keeps the declared state of every "
            "table as a CREATE TABLE script (" + cfg["dump"] + "). That a database project "
            "is a `schema dump` is a reading; the same project also keeps numbered "
            "migration scripts, which are the third source and are not read. Views and "
            "table types are not tables.",
            "Tables in the dump with no mapping declaration (status no-model): "
            + listed("no-model") + ". They are read and written through SQL text or a "
            "third-party event store, with no entity class.",
            "Tables named by a mapping declaration that the dump does not list: "
            + (", ".join(only_mapped) or "none") + ".",
            "Alternative table list from the mapping declarations alone (second source): "
            + json.dumps(summarize([owner_row(
                t, cls.get(t, []) or [(False, mapped[t][1])], modules, excludes, residual)
                for t in sorted(mapped)])) + ".",
        ]
    else:
        snaps = [p for p in tree if p.startswith(scope) and p.endswith("ModelSnapshot.cs")]
        caveats.append(
            "Table list source: no SQL schema dump is kept. The repository keeps "
            + str(len(snaps)) + " Entity Framework model snapshot files (*ModelSnapshot.cs), "
            "generated C# that the migration tool maintains. They are read as part of the "
            "migrations (third source), not as a schema dump (first source), so the "
            "mapping declarations (second source) are the table list. Whether a model "
            "snapshot is a `schema dump` is ambiguous in the rulebook.")
    return rows, book, schema_source, evidence, declared, conflicts


def ef_shell(clone, sha, cfg, tree, modules, excludes, residual, caveats):
    """G-4 for a .NET host project; appends caveats, completes the note."""
    shell, other = host_shell(clone, sha, tree, cfg["hosts"])
    mods = {}
    for p in shell:
        m = match_module(p, modules, excludes) or "no module"
        mods[m] = mods.get(m, 0) + 1
    outside = [p for p in shell if match_module(p, modules, excludes) in (None, residual)]
    if shell:
        cfg["shell_note"] += "; module of the shell files: " + ", ".join(
            f"{m} ({n})" for m, n in sorted(mods.items()))
        caveats.append(
            "Shell: the rulebook names Program.cs, Startup.cs, and the extension classes of "
            "the host project. Other C# files of the host project(s) are not counted: "
            + str(len(other)) + " files, "
            + str(sum(loc(show(clone, sha, p), "//") for p in other)) + " lines. Shell "
            "files outside every named module: " + str(len(outside)) + " files, "
            + str(sum(loc(show(clone, sha, p), "//") for p in outside)) + " lines.")
    for prefix, why in cfg["not_hosts"].items():
        fs = sorted(p for p in tree if fnmatch.fnmatch(p, prefix + "*")
                    and p.rpartition("/")[2] in ("Program.cs", "Startup.cs"))
        caveats.append(
            "Not counted as shell: " + prefix + " (" + why + "): " + str(len(fs))
            + " Program.cs or Startup.cs files, "
            + str(sum(loc(show(clone, sha, p), "//") for p in fs)) + " lines.")
    return shell



def main():
    name = sys.argv[1]
    if name == "--selftest":
        return selftest()
    cfg = ADAPTERS[name]
    clone = f"workdir/{cfg.get('clone', name)}"
    if "metrics" in cfg:  # calibration reference
        with open(cfg["metrics"]) as fh:
            ref = json.load(fh)
        cfg["repo"], sha = ref["repo"], ref["sha"]
    else:
        with open("data/repos.csv") as fh:
            sha = next(r["sha"] for r in csv.DictReader(fh) if r["name"] == cfg["repo"])
    head_verified = git(clone, "rev-parse", "HEAD").strip() == sha
    mm = json.load(open(f"data/module-maps/{name}.json"))
    modules, excludes, residual = mm["modules"], tuple(mm.get("exclude", [])), mm.get("residual")
    tree = set(git(clone, "ls-tree", "-r", "--name-only", sha).splitlines())
    caveats = []

    if cfg["kind"] == "elixir":
        dump_tables, decl = elixir_tables(clone, sha, cfg, excludes)
        book = set(cfg["bookkeeping"])

        def rows_for(tables):
            return [owner_row(t, decl.get(t, []), modules, excludes, residual)
                    for t in sorted(tables)]

        all_tables = {t for ts in dump_tables.values() for t in ts}
        rows = rows_for(all_tables - book)
        created = ecto_created(clone, sha, tree)
        declared = {t: [(f, match_module(f, modules, excludes), True)] for t, f in created.items()}
        conflicts = []
        excluded_bookkeeping = sorted(all_tables & book)
        schema_source = "schema dump (structure.sql of the PostgreSQL and ClickHouse repos)"
        evidence = list(cfg["dumps"])

        pg = summarize(rows_for(set(dump_tables[cfg["primary_dump"]]) - book))
        ecto = summarize(rows_for({t for t in decl if not decl[t][0][0]} - book))
        dump_only = sorted(all_tables - book - set(decl))
        ecto_only = sorted(t for t in set(decl) - all_tables
                           if not decl[t][0][0])
        multi = sorted(t for t, v in decl.items() if len({p for *_, p in v}) > 1)
        caveats += [
            "Table list source: the rulebook takes the first source that exists and a "
            "schema dump exists, so the two kept structure.sql files are the table list. "
            "The dumps are older than the migrations at the pinned SHA (see the git log "
            "dates recorded in commands.sh), so tables created later are missing and "
            "tables dropped later are still listed. This is the literal reading; the "
            "rulebook does not say what to do with a stale dump.",
            "Alternative table list from the mapping declarations (every Ecto `schema "
            "\"table\"` outside the map exclusions, both stores): " + json.dumps(ecto) + ".",
            "Tables in the dumps with no Ecto schema (status no-model): "
            + ", ".join(dump_only) + ".",
            "Tables with an Ecto schema in mapped code that the dumps do not list: "
            + ", ".join(ecto_only) + ".",
            "Column store: the ClickHouse dump (" + ", ".join(
                t for t in dump_tables[cfg["dumps"][1]] if t not in book)
            + ") is included because it declares SQL tables for persisted product data "
            "and is not a search, index, cache, or document store; the rulebook does not "
            "name column stores. CREATE DICTIONARY statements are not tables and are not "
            "counted. PostgreSQL dump only: " + json.dumps(pg) + ".",
            "Bookkeeping: fun_with_flags_toggles is the table of a third-party "
            "feature-flag library; it is excluded by analogy with the rulebook examples, "
            "which do not name it.",
            "Tables declared by more than one schema file (" + ", ".join(multi) + "): the "
            "least-indented declaration wins, which prefers the top-level schema module "
            "over a copy nested inside a data-migration module.",
            "Embedded schemas create no table and are ignored. Schemas under test/ are "
            "outside the map and are never owners.",
            "Ownership chain, step 3 (Amendment 8): the declaring file of a table is the "
            "Ecto migration with the first `create table(` call for it since its last "
            "drop, in path order, followed through `rename table(a), to: table(b)`. The "
            "structure dumps are generated output, not declarative schema files "
            "(Amendment 9, reading 3). Tables created through SQL text are not found. No "
            "table exists because of an association alone (Amendment 9, reading 2): the "
            "one many_to_many association joins through a schema module. Tables of the list with no creating migration found: "
            + (", ".join(sorted(all_tables - book - set(created))) or "none") + ". Modules "
            "of the creating migrations found: " + json.dumps(sorted(
                {str(declared[t][0][1]) for t in all_tables - book if t in declared})) + " "
            "(None: the frozen map excludes the file). Every table is in the default "
            "database schema, so no schema name is compared with the module names.",
        ]
    elif cfg["kind"] == "dotnet-efcore":
        caveats += cfg["notes"]
        rows, excluded_bookkeeping, schema_source, evidence, declared, conflicts = ef_gate(
            clone, sha, cfg, tree, modules, excludes, residual, caveats)
    else:
        created = yessql_tables(clone, sha, excludes)
        cls = class_files(clone, sha, set(created), excludes)
        rows = []
        for t in sorted(created):
            rows.append(owner_row(t, cls.get(t, []), modules, excludes, residual))
        # Amendment 8, step 3: the migration with the first create call of the
        # table since its last drop.
        declared = {t: [(f, match_module(f, modules, excludes), True)] for t, f in created.items()}
        conflicts = []
        excluded_bookkeeping = []
        schema_source = ("migrations replayed by name (index and plain tables created "
                         "through the document store's schema builder)")
        evidence = sorted(set(created.values()))
        cross = sorted(t for t in created if cls.get(t) and
                       match_module(cls[t][0][-1], modules, excludes)
                       != match_module(created[t], modules, excludes))
        caveats += [
            "Persistence is a document store (YesSql) layered on a relational database. "
            "Every aggregate (content items, users, roles, settings, workflows, "
            "deployment plans, OpenID entities, audit events, notifications) is stored "
            "as a serialized document in the generic Document table of its collection. "
            "Those Document tables and the Identifiers table are created by the library "
            "at store initialization, are declared nowhere in the repository, belong to "
            "no module, and are not in the table list. The tables counted here are the "
            "index tables (queryable projections of documents) and one plain table that "
            "module migrations create; they are not the primary application state.",
            "relational_schema is true on the literal reading that migration files "
            "declare relational tables. The rulebook also says document stores are not "
            "relational schemas; which sentence governs a document store that keeps "
            "relational index tables is ambiguous.",
            "Table names are index type names (or the literal name of a plain table). "
            "The physical name adds the tenant table prefix and, for a collection, the "
            "collection name.",
            "Replay: a table exists when the last create or drop call for its (type, "
            "collection) key, in source order inside its migration file, is a create. "
            "Method execution order is not modeled. Only the named `collection:` "
            "argument is read.",
            "Owner: the file declaring a class with the table's name, preferring files "
            "inside the map, then a class deriving from MapIndex or ReduceIndex, then "
            "path order. For a plain table the class with the same name is taken as "
            "its model.",
            "Tables whose index class and creating migration sit in different modules: "
            + (", ".join(cross) or "none") + ". The owner is the class file, as the "
            "rulebook states.",
            "Content-type-specific data lives in documents; a tenant can also add index "
            "tables at run time, which no source file declares.",
            "Ownership chain, step 3 (Amendment 8): the declaring file of a table is the "
            "migration file with the first create call of the table since its last drop "
            "in the replay; renames are not replayed (the schema builder has no rename "
            "call for tables). No table exists because of an association declaration. The document store has no named database schemas, so no schema name "
            "is compared with the module names.",
        ]
        for g in cfg["shell_not_counted"]:
            fs = sorted(p for p in tree if fnmatch.fnmatch(p, g))
            caveats.append(
                "Not counted as shell: " + ", ".join(fs) + " ("
                + str(sum(loc(show(clone, sha, p), cfg["comment"]) for p in fs))
                + " lines), an orchestration project that starts the CMS host and "
                "references no module. Counting it would not change the gate result.")

    for r in rows:
        assert r["model_file"] is None or r["model_file"] in tree, r

    # Amendment 8: `rows` hold steps 1 and 2 (narrow reading); step 3 gives the
    # full reading, which the count keys report.
    narrow = summarize(rows)
    rows, more = chain(rows, declared, residual)
    conflicts = sorted(conflicts + more, key=lambda c: (c["table"], c["other_basis"]))
    owned = [r["module"] for r in rows if r["status"] == "named"]
    caveats += [
        "Ownership chain (Amendment 8): the count keys are the full reading (steps 1 to "
        "3); the `_narrow` keys are steps 1 and 2. Statuses and counts named in the other "
        "caveats are those of steps 1 and 2. A table that no step assigns and whose only "
        "file is a step 3 file takes the status of that file (residual or unmapped).",
        "Ownership chain, step 3 sources (Amendment 9, reading 1): the sources are tried "
        "in order, and a source that finds no file or a file outside every named module is "
        "passed over. `declared_in` is the source that named the module, else the first "
        "file found.",
    ]

    # The designated location decides (Amendment 2), not module membership.
    if cfg["kind"] == "dotnet-efcore":
        shell = ef_shell(clone, sha, cfg, tree, modules, excludes, residual, caveats)
    else:
        shell = sorted(p for p in tree for g in cfg["shell_globs"] if fnmatch.fnmatch(p, g))
    caveats.append("Shell lines of code count non-blank lines that are not line "
                   "comments (and, for C#, not inside block comments); documentation "
                   "strings count as code.")

    gate = {
        "repo": cfg["repo"], "sha": sha, "head_verified": head_verified,
        "table_ownership": {
            "relational_schema": bool(rows), "schema_source": schema_source,
            "evidence": evidence, **summarize(rows),
            "owned_named_narrow": narrow["owned_named"],
            "owned_share_narrow": narrow["owned_share"],
            "owning_modules_narrow": narrow["owning_modules"],
            "owner_conflicts": len(conflicts), "owner_conflict_tables": conflicts,
            "dominant_owner": next((m for m in sorted(set(owned))
                                    if owned.count(m) > len(owned) / 2), None),
            "excluded_bookkeeping": excluded_bookkeeping, "tables": rows},
        "app_shell": {
            "exists": bool(shell), "paths": shell, "code_files": len(shell),
            "loc": sum(loc(show(clone, sha, p), cfg.get("comment", "//")) for p in shell),
            "note": cfg["shell_note"]},
        "script": SCRIPT, "caveats": caveats,
    }
    out = f"data/raw/{cfg.get('out', name)}/smells"
    os.makedirs(out, exist_ok=True)
    with open(f"{out}/gate.json", "w") as fh:
        json.dump(gate, fh, indent=1)
        fh.write("\n")
    print(json.dumps({k: v for k, v in gate["table_ownership"].items() if k != "tables"}
                     | {"shell_files": len(shell), "shell_loc": gate["app_shell"]["loc"]},
                     indent=1))


if __name__ == "__main__":
    main()
