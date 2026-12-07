#!/usr/bin/env python3
"""Smell study eligibility gates G-3 (table ownership) and G-4 (application shell)
for four TypeScript/JavaScript repositories: backstage, documenso, ghost, kibana.

Implements analysis/SMELL-RULEBOOKS.md Part 1 ("Common rules", G-3, G-4). Structure
only: which tables exist, which file declares each table's model, which file
declares the table itself (ownership chain of Amendments 8 and 9), which module those
files map to, and which application-shell files exist. No foreign key, relation,
query, or write site is read.

Every file is read from the pinned tree (git ls-tree / git show at the SHA of
data/repos.csv), never from the working tree. The clone is not modified.

Usage:  python3.13 scripts/smells_gate_tsjs_a.py <repo>
        python3.13 scripts/smells_gate_tsjs_a.py --self-check
Output: data/raw/<repo>/smells/gate.json
"""
import csv
import fnmatch
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from git_cci import match_module  # noqa: E402  (canonical module assignment)

SCRIPT = "scripts/smells_gate_tsjs_a.py"
CODE_EXT = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs")

# Relational drivers and mapping libraries looked for in package.json files when
# an adapter claims that no relational schema exists (kibana).
RELATIONAL_DEPS = {
    "knex", "typeorm", "sequelize", "@prisma/client", "prisma", "objection",
    "bookshelf", "drizzle-orm", "kysely", "@mikro-orm/core", "pg", "mysql",
    "mysql2", "sqlite3", "better-sqlite3", "mssql", "oracledb", "mariadb",
}

# --------------------------------------------------------------------------
# Per-repository adapters (explicit configuration; every choice is a recorded
# decision, not a computed value).
# --------------------------------------------------------------------------
ADAPTERS = {
    "documenso": {
        "csv_name": "documenso/documenso",
        # Source 1 of the rulebook: a schema definition kept in the repository.
        "schema": "prisma",
        "prisma_schema": "packages/prisma/schema.prisma",
        "prisma_migrations": "packages/prisma/migrations",
        # Created by the Prisma migration engine, not declared in the schema file.
        "bookkeeping_implicit": ["_prisma_migrations"],
        "bookkeeping_declared": {},
        # Node and TypeScript shell locations: server entry, root application
        # module, root router of each deployable.
        "shell_candidates": [
            ("apps/remix/server/main.js", "server entry file"),
            ("apps/remix/server/router.ts", "root router file"),
            ("apps/remix/app/entry.server.tsx", "server entry file"),
            ("apps/remix/app/root.tsx", "root application module"),
            ("apps/remix/app/routes.ts", "root router file"),
        ],
        "caveats": [
            "The Prisma schema is one file, so the file declaring every model is "
            "packages/prisma/schema.prisma and every table maps to the named module "
            "'prisma'. owning_modules is 1 by construction of the data layer.",
            "Amendment 8: a Prisma model block is both the entity class (step 1) and "
            "the declaration of the table in a declarative schema file (step 3), in "
            "the same file. Step 1 decides every table; step 3 names the same module, "
            "so the narrow and the full reading are equal and no conflict can occur.",
            "Amendment 9, reading 2: a Prisma implicit many-to-many relation makes a "
            "join table with no model, named with a leading underscore; its "
            "declarative schema file would be the schema file that declares the "
            "relation. The script reads every migration.sql under "
            "packages/prisma/migrations and stops if one creates such a table; none "
            "does, so the model list is the full table list.",
            "Session, Account, VerificationToken, BackgroundJob and BackgroundJobTask "
            "are first-party models of the application (own authentication and own "
            "job runner), not internals of a third-party library, and are kept.",
            "Shell: the module map has no residual and every shell file (the Hono "
            "server entry, the root router, the React Router root and entry files) "
            "is inside the named module 'remix'; shell by location (Amendment 2). "
            "apps/openpage-api is a Next.js application with no server entry file "
            "of its own; it is also a named module.",
        ],
    },
    "ghost": {
        "csv_name": "TryGhost/Ghost",
        # Source 1: the schema definition file that Ghost creates its tables from.
        "schema": "ghost-schema-js",
        "schema_file": "ghost/core/core/server/data/schema/schema.js",
        # Bookshelf model declarations are searched in every first-party code
        # file of the repository that the module map does not exclude.
        "model_marker": "Model.extend(",
        # Second source of step 3 (Amendment 9, reading 1). The init script
        # creates every table of schema.js on a new installation.
        "migrations_root": "ghost/core/core/server/data/migrations/",
        "init_migration": "ghost/core/core/server/data/migrations/init/1-create-tables.js",
        # Created by the knex-migrator library, not declared in schema.js.
        "bookkeeping_implicit": ["migrations", "migrations_lock"],
        "bookkeeping_declared": {},
        "shell_candidates": [
            ("ghost/core/index.js", "index file of the backend package"),
            ("ghost/core/ghost.js", "server entry file"),
            ("ghost/core/core/boot.js", "root application module (boot sequence)"),
            ("ghost/core/core/app.js", "root application module (root Express app)"),
            ("ghost/core/core/server/web/parent/app.js", "root router file (parent app)"),
            ("ghost/core/core/server/web/parent/backend.js", "root router file (backend mounts)"),
            ("ghost/core/core/server/web/parent/frontend.js", "root router file (frontend mounts)"),
        ],
        "caveats": [
            "Every Bookshelf model file is under ghost/core, which the frozen map "
            "marks as the residual module 'core'. Tables with a model are therefore "
            "'residual', not 'named'.",
            "Amendments 8 and 9: the declarative schema file of step 3 is schema.js, "
            "in the residual module 'core', so that source is passed over and the "
            "creating migration is tried next ('created_in', 'created_in_module'). "
            "A table with no model keeps the status of the earliest step that found "
            "a file: step 3 found schema.js, so it is 'residual' under the full "
            "reading ('no-model' under the narrow reading).",
            "Creating migration (Amendment 9, reading 4): the script does not replay "
            "drops or renames for this repository. It takes the first file in version "
            "order, among the code files the map does not exclude, that names the "
            "table in an addTable(, createTable( or recreateTable( call with a "
            "literal name, and the init script 1-create-tables.js (which creates "
            "every table of schema.js) when no file does. The exact file can "
            "therefore differ from the true creating migration; the module does not, "
            "unless a caveat below says that candidates lie in more than one module.",
            "Amendment 9, reading 2: join tables are declared in schema.js like every "
            "other table, and the association declarations (belongsToMany) are in "
            "the model files under ghost/core, the residual. Either file gives the "
            "same module, so the association file is not recorded separately.",
            "Named database schemas (third source of step 3): schema.js and the "
            "migrations name tables without a database schema, so it does not apply.",
            "A model is recognized by a top-level 'tableName' property (four-space "
            "indentation) in a file that calls Model.extend(. Nested 'tableName' "
            "keys (relation and filter configuration) are ignored.",
            "The 'sessions' table has a first-party model and a first-party session "
            "store; it is application state, not a table kept by a framework, and is "
            "kept. The 'jobs' table belongs to the first-party job service and is "
            "kept.",
            "Shell ambiguity: Ghost has no file named main, server or app.module. "
            "The rulebook locations were mapped to the package index and CLI entry "
            "(index.js, ghost.js), the boot sequence and root Express application "
            "(core/boot.js, core/app.js), and the three files of core/server/web/"
            "parent that build the parent application and mount the backend and "
            "frontend applications (root router). All are in the residual module "
            "and count as shell only because they are at these locations.",
        ],
    },
    "backstage": {
        "csv_name": "backstage/backstage",
        # Source 3: no schema dump and no mapping declarations exist, so the knex
        # migrations are replayed by name. Each directory below is one migration
        # set with its own database or its own migration history table, so table
        # names are scoped per directory.
        "schema": "knex-migrations",
        "migration_dirs": [
            "packages/backend-defaults/migrations/auth",
            "packages/backend-defaults/migrations/scheduler",
            "plugins/app-backend/migrations",
            "plugins/auth-backend/migrations",
            "plugins/catalog-backend-module-incremental-ingestion/migrations",
            "plugins/catalog-backend/migrations",
            "plugins/events-backend/migrations",
            "plugins/notifications-backend-module-slack/migrations",
            "plugins/notifications-backend/migrations",
            "plugins/scaffolder-backend/migrations",
            "plugins/search-backend-module-pg/migrations",
            "plugins/user-settings-backend/migrations",
        ],
        # Not a database migration set (storage object-name migration helpers).
        "migration_dirs_ignored": ["plugins/techdocs-node/src/stages/publish/migrations"],
        "bookkeeping_implicit": ["knex_migrations", "knex_migrations_lock"],
        # (migration dir, table) -> reason. The auth-backend 'sessions' table is
        # the store of the third-party connect-session-knex library; the migration
        # says its name and columns are dictated by that library.
        "bookkeeping_declared": {
            ("plugins/auth-backend/migrations", "sessions"):
                "session store table of the third-party connect-session-knex library",
        },
        "shell_candidates": [
            ("packages/backend/src/index.ts", "index file of the backend package"),
            ("packages/app/src/index.tsx", "entry file of the frontend deployable"),
            ("packages/app/src/App.tsx", "root application module"),
            ("packages/app-legacy/src/index.tsx", "entry file of the legacy frontend deployable"),
            ("packages/app-legacy/src/App.tsx", "root application module"),
        ],
        "caveats": [
            "No object-relational mapping is used: tables are created by knex "
            "migrations and read through query-builder calls. No model, entity or "
            "schema class exists for any table, so every table is 'no-model' under "
            "the narrow reading. Amendment 8, step 3: no declarative schema file "
            "exists, so the table belongs to the module of the migration that creates "
            "it ('declared_in', 'declared_in_module').",
            "Amendment 8, creating migration: where a table was dropped and created "
            "again, the latest creation is the creating one; where it was renamed, "
            "the migration that created it under the old name is the creating one "
            "(a rename is a later alteration).",
            "Amendment 8, named database schemas: the migrations place no table in a "
            "named database schema (each plugin has its own database or history "
            "table), so the third source of step 3 does not apply.",
            "Some plugins keep TypeScript row types (for example a tables.ts file "
            "with Db...Row types). A row type is not a model, entity or schema "
            "class under the most literal reading and was not used as the owner.",
            "Each migration directory is a separate set (one database per plugin, "
            "or a separate history table), so the same table name can occur in two "
            "sets. Each occurrence is one table; the 'schema_scope' key gives the "
            "set.",
            "Replay reads the 'up' function of each migration in file-name order "
            "and applies create, rename and drop statements in textual order. Both "
            "branches of a database-engine conditional are applied; they name the "
            "same tables.",
            "Views are not tables and are not listed. Temporary tables created "
            "outside migrations at run time are not listed.",
            "plugins/search-backend-module-pg/migrations declares a 'documents' "
            "table that serves as a search index, and plugins/app-backend declares "
            "'static_assets_cache'. Both are relational tables declared by "
            "migrations and are kept; the rulebook excludes search and cache "
            "stores, not relational tables used for those purposes.",
            "The scheduler table of packages/backend-defaults is first-party "
            "framework code of this repository, not a third-party job library, and "
            "is kept.",
            "Shell: the repository ships example deployables (packages/backend, "
            "packages/app, packages/app-legacy). The frozen map names each of them "
            "as a module and has no residual, so their entry files are inside named "
            "modules; they are shell by location (Amendment 2).",
            "The only file with a shell-like name that no module glob matches is "
            ".storybook/main.ts, a component-catalog build configuration; it does "
            "not assemble the application and is not at a designated location.",
        ],
    },
    "kibana": {
        "csv_name": "elastic/kibana",
        # Application state is kept in Elasticsearch (saved objects), a document
        # and search store. The script verifies the absence of a relational layer
        # mechanically (see relational_absence_check).
        "schema": "none",
        "evidence": [
            "package.json",
            "src/core/packages/saved-objects/server/src/saved_objects_type.ts",
            "src/core/packages/saved-objects/migration-server-internal/src/kibana_migrator.ts",
        ],
        "bookkeeping_implicit": [],
        "bookkeeping_declared": {},
        "shell_candidates": [
            ("src/cli/kibana/dist.js", "server entry file (distribution)"),
            ("src/cli/kibana/dev.js", "server entry file (development)"),
            ("src/cli/kibana/cli.js", "server entry file (command line program)"),
            ("src/cli/serve/serve.js", "server entry file (serve command, calls the core bootstrap)"),
            ("src/core/packages/root/server-internal/src/bootstrap.ts", "root application module (bootstrap)"),
            ("src/core/packages/root/server-internal/src/root/index.ts", "root application module (Root)"),
            ("src/core/packages/root/server-internal/src/server.ts", "root application module (Server)"),
        ],
        "caveats": [
            "No relational schema: persistent state is Elasticsearch saved objects "
            "and indices. The script found no relational driver or mapping library "
            "in any package.json and no .sql or .prisma file outside the excluded "
            "paths. Table fields are zero and the list is empty.",
            "Shell: the frozen map names its residual 'kibana-tooling-residual' but "
            "gives it no glob; files that no module glob matches are that residual. "
            "The src/cli entry files are in it and are at a designated location "
            "(server entry file), so they are shell. The root application classes "
            "(bootstrap, Root, Server) are inside the named module '@kbn/core'; they "
            "are shell by location (Amendment 2).",
            "Only the main Kibana server deployable was examined. Entry files of "
            "auxiliary command line tools under src/cli (keystore, plugin, setup, "
            "health gateway and others) were not counted.",
        ],
    },
}


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
def git(repo_dir, *args):
    return subprocess.run(["git", "-C", repo_dir, *args], check=True,
                          capture_output=True, text=True, errors="replace").stdout


def strip_comments(src):
    """Remove // and /* */ comments from JS/TS source, keeping string contents.

    shortcut: regular-expression literals are not recognized, so a literal that
    contains // or a quote can be misread; upgrade to a tree-sitter pass if the
    shell files or migrations ever depend on it.
    """
    out, i, n = [], 0, len(src)
    while i < n:
        c = src[i]
        if c in "'\"`":
            j = i + 1
            while j < n and src[j] != c:
                if src[j] == "\\":
                    j += 1
                elif src[j] == "\n" and c != "`":
                    break
                j += 1
            out.append(src[i:j + 1])
            i = j + 1
        elif src.startswith("//", i):
            while i < n and src[i] != "\n":
                i += 1
        elif src.startswith("/*", i):
            j = src.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append("\n" * src.count("\n", i, j))
            i = j
        else:
            out.append(c)
            i += 1
    return "".join(out)


def loc(src):
    return sum(1 for line in strip_comments(src).splitlines() if line.strip())


def is_excluded(path, excludes):
    return any(fnmatch.fnmatch(path, g) for g in excludes)


def status_for(module, residual):
    if module is None:
        return "unmapped"
    return "residual" if module == residual else "named"


def owner(steps, module_of, residual):
    """Ownership chain (Amendments 8 and 9). steps: (basis, file or None) in
    chain order; a step with several sources repeats its basis, sources in order,
    and a source outside every named module is passed over for the next one.

    Returns (module, status, owner_basis, conflicts); conflicts are the
    (module, basis) of later steps that name a different named module.
    """
    found = [(basis, module_of(f)) for basis, f in steps if f is not None]
    named = {}  # basis -> module of its first source inside a named module
    for b, m in found:
        if status_for(m, residual) == "named":
            named.setdefault(b, m)
    if named:
        (basis, mod), *later = named.items()
        return mod, "named", basis, [(m, b) for b, m in later if m != mod]
    if found:  # no step assigns: status of the earliest step that found a file
        return found[0][1], status_for(found[0][1], residual), None, []
    return None, "no-model", None, []


# --------------------------------------------------------------------------
# Table list builders. Each returns rows of
#   {"table", "model_file", extra keys...}
# --------------------------------------------------------------------------
def tables_prisma(show, cfg):
    src = show(cfg["prisma_schema"])
    rows = []
    for m in re.finditer(r"^model\s+(\w+)\s*\{(.*?)^\}", src, re.M | re.S):
        mapped = re.search(r'@@map\(\s*"([^"]+)"', m.group(2))
        rows.append({"table": mapped.group(1) if mapped else m.group(1),
                     "model_file": cfg["prisma_schema"],
                     "declared_in": cfg["prisma_schema"]})
    return rows, [cfg["prisma_schema"]], "schema-dump: Prisma schema (packages/prisma/schema.prisma)"


def prisma_implicit_join_tables(show, files, cfg):
    """Tables with a leading underscore that the migrations create and do not drop."""
    live = set()
    for f in sorted(f for f in files if f.startswith(cfg["prisma_migrations"] + "/")
                    and f.endswith(".sql")):
        for m in OPS.finditer(show(f)):
            if m.group("sqlcreate"):
                live.add(m.group("sc"))
            elif m.group("sqldrop"):
                live.discard(m.group("sd"))
    return sorted(t for t in live if t.startswith("_"))


def version_key(path):
    """Sort key that orders version directories numerically (5.9 before 5.10)."""
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", path)]


def tables_ghost(show, files, excludes, cfg):
    src = strip_comments(show(cfg["schema_file"]))
    body = src[src.index("module.exports"):]
    names = re.findall(r"^ {4}([A-Za-z_][A-Za-z0-9_]*): \{", body, re.M)
    models, creators = {}, {}
    for f in files:
        if not f.endswith(CODE_EXT) or is_excluded(f, excludes):
            continue
        text = show(f)
        for t in re.findall(r"\b(?:addTable|createTable|recreateTable)\(\s*['\"](\w+)['\"]",
                            strip_comments(text)):
            creators.setdefault(t, []).append(f)
        if cfg["model_marker"] not in text:
            continue
        for t in re.findall(r"^ {4}tableName:\s*['\"]([A-Za-z0-9_]+)['\"]", text, re.M):
            models.setdefault(t, []).append(f)
    rows = []
    for t in names:
        declaring = sorted(models.get(t, []))
        created = sorted(creators.get(t, []), key=version_key) or [cfg["init_migration"]]
        row = {"table": t, "model_file": declaring[0] if declaring else None,
               "declared_in": cfg["schema_file"], "created_in": created[0],
               "created_in_candidates": created}
        if len(declaring) > 1:
            row["model_files"] = declaring
        rows.append(row)
    orphans = sorted(set(models) - set(names))
    return rows, [cfg["schema_file"], "ghost/core/core/server/models/"], \
        "schema-dump: schema definition file (ghost/core/core/server/data/schema/schema.js)", orphans


OPS = re.compile(
    r"""(?P<create>\bcreateTable(?:IfNotExists|Like)?\(\s*['"`](?P<c>\w+)['"`])
      |(?P<rename>\brenameTable\(\s*['"`](?P<r1>\w+)['"`]\s*,\s*['"`](?P<r2>\w+)['"`])
      |(?P<drop>\bdropTable(?:IfExists)?\(\s*['"`](?P<d>\w+)['"`])
      |(?P<sqlcreate>\bCREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?["`]?(?P<sc>\w+))
      |(?P<sqldrop>\bDROP\s+TABLE\s+(?:IF\s+EXISTS\s+)?["`]?(?P<sd>\w+))
      |(?P<sqlrename>\bALTER\s+TABLE\s+["`]?(?P<a1>\w+)["`]?\s+RENAME\s+TO\s+["`]?(?P<a2>\w+))
    """, re.X)


def up_segment(src):
    up = re.search(r"exports\.up\s*=|export\s+(?:async\s+)?function\s+up\b", src)
    down = re.search(r"exports\.down\s*=|export\s+(?:async\s+)?function\s+down\b", src)
    if not up:
        return ""
    if down and down.start() > up.start():
        return src[up.start():down.start()]
    return src[up.start():]


def replay(migrations):
    """migrations: list of (path, source) in file-name order -> {table: creating path}."""
    live = {}
    for path, src in migrations:
        for m in OPS.finditer(up_segment(strip_comments(src))):
            if m.group("create") or m.group("sqlcreate"):
                live[m.group("c") or m.group("sc")] = path
            elif m.group("drop") or m.group("sqldrop"):
                live.pop(m.group("d") or m.group("sd"), None)
            else:
                old, new = (m.group("r1"), m.group("r2")) if m.group("rename") \
                    else (m.group("a1"), m.group("a2"))
                if old in live:  # a rename is an alteration: the creating file stays
                    live[new] = live.pop(old)
    return live


def tables_knex(show, files, cfg):
    rows = []
    for d in cfg["migration_dirs"]:
        paths = sorted(f for f in files
                       if f.startswith(d + "/") and "/" not in f[len(d) + 1:]
                       and f.endswith(CODE_EXT))
        live = replay([(p, show(p)) for p in paths])
        for t in sorted(live):
            rows.append({"table": t, "model_file": None,
                         "schema_scope": d, "declared_in": live[t]})
    return rows, list(cfg["migration_dirs"]), \
        "migrations-replayed: knex migration sets, one per plugin or service directory"


def relational_absence_check(show, files, excludes):
    dep_hits, schema_files = [], []
    for f in files:
        if is_excluded(f, excludes):
            continue
        if f.endswith((".sql", ".prisma")):
            schema_files.append(f)
        elif os.path.basename(f) == "package.json":
            try:
                pkg = json.loads(show(f))
            except ValueError:
                continue
            for key in ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies"):
                for dep in (pkg.get(key) or {}):
                    if dep in RELATIONAL_DEPS:
                        dep_hits.append(f"{f}:{dep}")
    return sorted(dep_hits), sorted(schema_files)


# --------------------------------------------------------------------------
def run(repo):
    cfg = ADAPTERS[repo]
    repo_dir = os.path.join("workdir", repo)
    with open("data/repos.csv", newline="") as fh:
        sha = next(r["sha"] for r in csv.DictReader(fh) if r["name"] == cfg["csv_name"])
    head_verified = git(repo_dir, "rev-parse", "HEAD").strip() == sha
    mm = json.load(open(f"data/module-maps/{repo}.json"))
    modules, excludes, residual = mm["modules"], tuple(mm.get("exclude", [])), mm.get("residual")
    files = git(repo_dir, "ls-tree", "-r", "--name-only", sha).splitlines()
    fileset = set(files)

    def show(path):
        return git(repo_dir, "show", f"{sha}:{path}")

    def module_of(path):
        return match_module(path, modules, excludes)

    caveats = list(cfg["caveats"])
    if not head_verified:
        caveats.append("The clone HEAD differs from the pinned SHA; every file was "
                       "read from the pinned tree with git show.")
    excluded_bookkeeping = [f"{t} (implicit, created by the migration library)"
                            for t in cfg["bookkeeping_implicit"]]

    # ---- G-3 ----
    kind = cfg["schema"]
    if kind == "none":
        dep_hits, schema_files = relational_absence_check(show, files, excludes)
        relational = bool(dep_hits or schema_files)
        if relational:
            caveats.append("Relational absence check found: " + "; ".join(dep_hits + schema_files))
        rows, evidence, source = [], cfg["evidence"], "none"
    else:
        relational = True
        if kind == "prisma":
            rows, evidence, source = tables_prisma(show, cfg)
            implicit = prisma_implicit_join_tables(show, files, cfg)
            assert not implicit, f"implicit join tables need an owner rule: {implicit}"
        elif kind == "ghost-schema-js":
            rows, evidence, source, orphans = tables_ghost(show, files, excludes, cfg)
            split = sorted(r["table"] for r in rows
                           if len({module_of(f) for f in r["created_in_candidates"]}) > 1)
            if split:
                caveats.append("Creating-migration candidates lie in more than one "
                               "module for: " + ", ".join(split) + ".")
            creating = sorted({r["created_in"] for r in rows})
            mig = [f for f in files if f.startswith(cfg["migrations_root"]) and f.endswith(CODE_EXT)]
            caveats.append(
                f"Computed: the {len(rows)} tables have {len(creating)} distinct creating "
                f"files, in modules {sorted({str(module_of(f)) for f in creating})}; "
                f"{sum(f.startswith(cfg['migrations_root']) for f in creating)} of them and "
                f"all {len(mig)} code files are under {cfg['migrations_root']}, in modules "
                f"{sorted({str(module_of(f)) for f in mig})}.")
            if orphans:
                caveats.append("Model files declare table names that are not in the schema "
                               "file and are not counted: " + ", ".join(orphans) + ".")
        else:
            rows, evidence, source = tables_knex(show, files, cfg)

    tables, narrow, owner_conflicts = [], [], []
    for row in rows:
        scope_key = (row.get("schema_scope"), row["table"])
        if scope_key in cfg["bookkeeping_declared"]:
            excluded_bookkeeping.append(
                f"{row['table']} ({row.get('schema_scope')}: {cfg['bookkeeping_declared'][scope_key]})")
            continue
        mf = row["model_file"]
        assert mf is None or mf in fileset, mf
        # Ownership chain (Amendments 8 and 9). No adapter has a separate mapping
        # declaration (step 2), so the narrow reading is step 1 alone. Step 3
        # sources in order: declarative schema file or, for knex, the creating
        # migration ('declared_in'); then the creating migration ('created_in').
        steps = [("entity-class", mf), ("schema-declaration", row.get("declared_in")),
                 ("schema-declaration", row.get("created_in"))]
        mod, status, basis, conflicts = owner(steps, module_of, residual)
        entry = {"table": row["table"], "model_file": mf, "module": mod,
                 "status": status, "owner_basis": basis}
        if "model_files" in row:
            entry["model_files"] = row["model_files"]
        if "schema_scope" in row:
            entry["schema_scope"] = row["schema_scope"]
        if "declared_in" in row:
            entry["declared_in"] = row["declared_in"]
            entry["declared_in_module"] = module_of(row["declared_in"])
        if "created_in" in row:
            entry["created_in"] = row["created_in"]
            entry["created_in_module"] = module_of(row["created_in"])
        tables.append(entry)
        narrow.append(owner(steps[:1], module_of, residual))
        owner_conflicts += [{"table": row["table"], "module": mod, "other_module": m,
                             "other_basis": b} for m, b in conflicts]

    count = {s: sum(1 for t in tables if t["status"] == s)
             for s in ("named", "residual", "no-model", "unmapped")}
    total = len(tables)
    assert total == sum(count.values())
    owners = [t["module"] for t in tables if t["status"] == "named"]
    owners_narrow = [m for m, status, _, _ in narrow if status == "named"]
    dominant = [m for m in sorted(set(owners)) if owners.count(m) * 2 > len(owners)]
    ownership = {
        "relational_schema": relational,
        "schema_source": source,
        "evidence": evidence,
        "tables_total": total,
        "owned_named": count["named"],
        "residual": count["residual"],
        "no_model": count["no-model"],
        "unmapped": count["unmapped"],
        "owned_share": round(count["named"] / total, 4) if total else 0.0,
        "owning_modules": len(set(owners)),
        "owned_named_narrow": len(owners_narrow),
        "owned_share_narrow": round(len(owners_narrow) / total, 4) if total else 0.0,
        "owning_modules_narrow": len(set(owners_narrow)),
        "owner_conflicts": len({c["table"] for c in owner_conflicts}),
        "owner_conflict_tables": owner_conflicts,
        "dominant_owner": dominant[0] if dominant else None,
        "excluded_bookkeeping": excluded_bookkeeping,
        "tables": tables,
    }

    # ---- G-4 ----
    shell_paths, rejected, in_named, shell_loc = [], [], [], 0
    for path, role in cfg["shell_candidates"]:
        if path not in fileset:
            rejected.append(f"{path} (absent at the pinned SHA)")
        elif is_excluded(path, excludes):
            rejected.append(f"{path} (excluded by the module map)")
        else:
            # the designated location decides (Amendment 2); membership is reported
            mod = module_of(path)
            shell_paths.append(path)
            shell_loc += loc(show(path))
            if mod is not None and mod != residual:
                in_named.append(f"{path} ('{mod}')")
    note = "Candidates at the Node and TypeScript shell locations: " + \
        "; ".join(f"{p} ({r})" for p, r in cfg["shell_candidates"]) + "."
    if rejected:
        note += " Not shell: " + "; ".join(rejected) + "."
    if in_named:
        note += " Shell files inside a named module (counted): " + "; ".join(in_named) + "."
    if not shell_paths:
        note += " No shell code file at the designated locations: no-composition-root."
    app_shell = {"exists": bool(shell_paths), "paths": shell_paths,
                 "code_files": len(shell_paths), "loc": shell_loc, "note": note}

    out = {"repo": cfg["csv_name"], "sha": sha, "head_verified": head_verified,
           "table_ownership": ownership, "app_shell": app_shell,
           "script": SCRIPT, "caveats": caveats}
    os.makedirs(f"data/raw/{repo}/smells", exist_ok=True)
    with open(f"data/raw/{repo}/smells/gate.json", "w") as fh:
        json.dump(out, fh, indent=1)
        fh.write("\n")
    print(repo, {k: v for k, v in ownership.items() if k not in ("tables", "evidence")},
          {k: v for k, v in app_shell.items() if k != "note"})


def self_check():
    assert loc("a = 1; // x\n\n/* b\n c */\nu = 'http://x'; /* y */\n") == 2
    assert strip_comments("s = '// not a comment';") == "s = '// not a comment';"
    live = replay([
        ("m/1.js", "exports.up = async k => { await k.schema.createTable('a', t => {});"
                   " await k.schema.createTable(\n 'b', t => {}); };"
                   "exports.down = async k => { await k.schema.dropTable('a'); };"),
        ("m/2.js", "exports.up = async k => { await k.schema.renameTable('a', 'c');"
                   " await k.raw('DROP TABLE IF EXISTS b'); /* createTable('z') */ };"),
    ])
    assert live == {"c": "m/1.js"}, live  # the creating migration, not the rename
    assert status_for(None, "r") == "unmapped" and status_for("r", "r") == "residual" \
        and status_for("x", "r") == "named"
    # Ownership chain (Amendment 8): files under a/ and b/ are named modules, r/ is
    # the residual, anything else is in no module.
    def mod(path):
        return path.split("/")[0] if path[:2] in ("a/", "b/", "r/") else None
    def chain(model, declared):
        return owner([("entity-class", model), ("schema-declaration", declared)], mod, "r")
    assert chain("a/m.js", "b/s.js") == ("a", "named", "entity-class", [("b", "schema-declaration")])
    assert chain("a/m.js", "a/s.js") == ("a", "named", "entity-class", [])
    assert chain(None, "b/1_create.js") == ("b", "named", "schema-declaration", [])
    assert chain("r/m.js", "b/s.js") == ("b", "named", "schema-declaration", [])
    assert chain("x/m.js", "r/s.js") == (None, "unmapped", None, [])
    assert chain(None, "r/s.js") == ("r", "residual", None, [])
    assert chain(None, None) == (None, "no-model", None, [])
    # Amendment 9, reading 1: the sources of step 3 are tried in order, and two
    # sources of the same step are not a conflict.
    def chain3(model, *sources):
        return owner([("entity-class", model)] + [("schema-declaration", f) for f in sources], mod, "r")
    assert chain3(None, "r/schema.js", "b/1_create.js") == ("b", "named", "schema-declaration", [])
    assert chain3(None, "x/schema.js", None, "a/s.js") == ("a", "named", "schema-declaration", [])
    assert chain3(None, "a/schema.js", "b/1_create.js") == ("a", "named", "schema-declaration", [])
    assert chain3("a/m.js", "r/schema.js", "b/1_create.js") == \
        ("a", "named", "entity-class", [("b", "schema-declaration")])
    assert chain3(None, "r/schema.js", "x/1_create.js") == ("r", "residual", None, [])
    assert sorted(["v/5.10/a.js", "v/5.9/b.js", "v/5.9/a.js"], key=version_key) == \
        ["v/5.9/a.js", "v/5.9/b.js", "v/5.10/a.js"]
    print("self-check ok")


if __name__ == "__main__":
    if len(sys.argv) != 2 or (sys.argv[1] != "--self-check" and sys.argv[1] not in ADAPTERS):
        sys.exit(f"usage: python3.13 {SCRIPT} <{'|'.join(ADAPTERS)}> | --self-check")
    self_check() if sys.argv[1] == "--self-check" else run(sys.argv[1])
