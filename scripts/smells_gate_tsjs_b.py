#!/usr/bin/env python3
"""Smell study eligibility gates G-3 (table ownership) and G-4 (application shell)
for four TypeScript/JavaScript repositories: n8n, outline, strapi, vendure, and
for the TypeScript calibration reference modular-monolith-nodejs (instrument check).

Implements analysis/SMELL-RULEBOOKS.md Part 1 ("Common rules", G-3, G-4). Structure
only: which tables exist, which file declares each table's model, which module that
file maps to, and which application-shell files exist. Join and link tables are
listed by name only; the modules they connect are never read or recorded.

Every file is read from the pinned tree (git ls-tree / git grep / git show at the
SHA of data/repos.csv, or of the frozen metrics.json for the calibration
reference), never from the working tree. The clone is not modified.

Usage:  python3.13 scripts/smells_gate_tsjs_b.py <repo>
        python3.13 scripts/smells_gate_tsjs_b.py --self-check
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
# Same comment stripping, LOC rule and status rule as the first TS/JS batch.
from smells_gate_tsjs_a import git, is_excluded, loc, status_for, strip_comments  # noqa: E402

SCRIPT = "scripts/smells_gate_tsjs_b.py"

# --------------------------------------------------------------------------
# Per-repository adapters (explicit configuration; every choice is a recorded
# decision, not a computed value).
#
# Common to all four: a declaration is searched only in files that the module
# map does not exclude (tests, fixtures, vendored and development-only trees)
# and that no "ignore" glob of the adapter matches. "bookkeeping" rows are
# (table, evidence file, token that must occur in that file, reason).
# --------------------------------------------------------------------------
ADAPTERS = {
    "n8n": {
        "csv_name": "n8n-io/n8n",
        # Source 1: a schema dump kept in the repository. docs/generated/ holds
        # the table documentation that the repository generates from a fully
        # migrated PostgreSQL database; its README is the table index.
        "schema": "dump+typeorm",
        "dump_index": "docs/generated/postgres-schema/README.md",
        "dump_row": r"^\| \[public\.(\w+)\]\(public\.\w+\.md\) \| \d+ \|[^|]*\| BASE TABLE \|$",
        "evidence_extra": ["packages/@n8n/db/scripts/schema-docs.mjs",
                           "packages/@n8n/db/src/entities",
                           "packages/cli/src/modules"],
        "pathspec": ["packages"],
        "ignore": [],
        # Step 3 of the ownership chain: the migrations that the PostgreSQL
        # database of the dump runs, and the database schema of the dump rows.
        "migrations": ["packages/@n8n/db/src/migrations/common/*",
                       "packages/@n8n/db/src/migrations/postgresdb/*"],
        "db_schema": "public",
        "bookkeeping": [
            ("migrations", "packages/@n8n/db/src/connection/db-connection-options.ts",
             "migrationsTableName", "TypeORM migration history table"),
        ],
        # Server entry files and root application module of the two server
        # deployables (main instance and worker share packages/cli).
        "shell_candidates": [
            ("packages/cli/bin/n8n", "server entry file (executable)"),
            ("packages/cli/src/commands/start.ts", "server entry file (start command)"),
            ("packages/cli/src/server.ts", "root application module (server.ts)"),
            ("packages/cli/src/abstract-server.ts", "root application module (base server)"),
            ("packages/cli/src/index.ts", "index.ts of the backend package"),
        ],
        "caveats": [
            "Schema source is the generated schema documentation under "
            "docs/generated/postgres-schema (one page per table, rendered from a "
            "database brought to the fully migrated state). It was read as the "
            "schema dump of the rulebook because it is the repository's own record "
            "of the migrated table set; it is Markdown, not SQL. The SQLite index "
            "under docs/generated/sqlite-schema was not used.",
            "Owners come from TypeORM @Entity declarations. The frozen map has two "
            "modules that hold entities: '@n8n/db' (packages/@n8n/db) and 'n8n' "
            "(packages/cli, which contains the feature directories under "
            "packages/cli/src/modules). The feature directories are not modules of "
            "the frozen map, so owning_modules counts packages, not features.",
            "A @JoinTable decorator is read when its @ManyToMany decorator names "
            "the target as a class reference, an arrow function, or a string. The "
            "string form was not read before the ownership chain; reading it "
            "changes no table list, because the table list is the schema dump.",
            "The data-table feature creates one table per user-defined data table "
            "at run time. Those tables are not in the dump and are not listed.",
            "Shell: the frozen map has no residual and every shell file is inside "
            "the named module 'n8n' (packages/cli); shell by location "
            "(Amendment 2).",
        ],
    },
    "outline": {
        "csv_name": "outline/outline",
        # Source 2: mapping declarations (sequelize-typescript @Table classes).
        # No schema dump is kept; server/migrations is not consulted.
        "schema": "sequelize",
        "evidence_extra": [".sequelizerc", "server/models"],
        "pathspec": ["server", "plugins", "shared"],
        "ignore": [],
        "migrations": ["server/migrations/*"],
        "bookkeeping": [
            ("SequelizeMeta", ".sequelizerc", "migrations-path",
             "sequelize-cli migration history table (library default name)"),
        ],
        "shell_candidates": [
            ("server/index.ts", "server entry file"),
            ("server/routes/index.ts", "root router file"),
        ],
        "caveats": [
            "Every @Table class is under server/models, which the frozen map marks "
            "as the residual module 'core'. No plugin declares a model. Tables are "
            "therefore 'residual', owned_named is 0 and owning_modules is 0.",
            "Document and Template both declare tableName 'documents'. That is one "
            "table; the first declaring file in path order is model_file and both "
            "are kept in model_files.",
            "Tables created by a migration without a model class are not listed, "
            "because the mapping declarations are the first source that exists.",
            "Shell: server/index.ts (server entry) and server/routes/index.ts (root "
            "router mounted by the web service) are in the residual module and "
            "count as shell only because they are at designated locations. "
            "server/services/web.ts and the routers under server/routes/api, auth, "
            "oauth and mcp are not at a designated location and were not counted.",
        ],
    },
    "strapi": {
        "csv_name": "strapi/strapi",
        # Source 2: mapping declarations. Strapi declares tables through schema
        # objects, not classes: content-type schemas (collectionName) and database
        # models (tableName). The declaring schema file is the model file.
        "schema": "strapi",
        "evidence_extra": ["packages/core/core/src/utils/transform-content-types-to-models.ts",
                           "packages/core/database/src/metadata/relations.ts",
                           "packages/core/core/src/loaders/plugins/index.ts"],
        "pathspec": ["packages"],
        "ignore": [
            # Browser code of the admin panel (form and mock data, not server schemas).
            "*/admin/src/*", "*/admin/tests/*", "*/admin/custom.d.ts",
            # Example content types copied into an adopter's new project.
            "packages/cli/create-strapi-app/templates/*",
        ],
        # A plugin content type without collectionName gets
        # `${pluginName}_${singularName}` (packages/core/core/src/loaders/plugins/index.ts).
        "plugin_names": {"packages/plugins/i18n/": "i18n"},
        # packages/core/database/src/utils/identifiers/index.ts: IDENTIFIER_MAX_LENGTH.
        "identifier_max_length": 55,
        "bookkeeping": [
            ("strapi_migrations", "packages/core/database/src/migrations/users.ts",
             "strapi_migrations", "migration history of user migrations"),
            ("strapi_migrations_internal", "packages/core/database/src/migrations/internal.ts",
             "strapi_migrations_internal", "migration history of internal migrations"),
            ("strapi_database_schema", "packages/core/database/src/schema/storage.ts",
             "strapi_database_schema", "schema snapshot used by the schema synchronizer"),
        ],
        "shell_candidates": [
            ("packages/core/strapi/bin/strapi.js", "server entry file (executable)"),
            ("packages/core/strapi/src/index.ts", "index.ts of the backend package"),
            ("packages/core/core/src/Strapi.ts", "root application module (Strapi class)"),
            ("packages/core/core/src/index.ts", "index.ts of the core package"),
            ("examples/getstarted/src/index.js", "entry file of an example host application"),
            ("examples/kitchensink-ts/src/index.ts", "entry file of an example host application"),
            ("examples/complex/src/index.ts", "entry file of an example host application"),
            ("examples/empty/src/index.ts", "entry file of an example host application"),
        ],
        "caveats": [
            "Tables are declared by schema objects, not classes. A schema object is "
            "an object literal (or a schema.json file) with an 'attributes' object "
            "and a top-level 'collectionName', a top-level 'tableName', or an "
            "'info.singularName'. The file holding it is treated as the model, "
            "entity, or schema class file of the rulebook.",
            "Only the tables of the framework's own modules are listed (admin, "
            "upload, content releases, review workflows, internationalization, "
            "users and permissions, and core stores). Tables of an adopter's "
            "content types do not exist in this repository. The example content "
            "types under packages/cli/create-strapi-app/templates are scaffolding "
            "data for new projects and were not counted.",
            "Link tables are not declared by name. Strapi derives them at start-up "
            "from relation attributes (packages/core/database/src/metadata/"
            "relations.ts). The script lists one 'no-model' table per relation "
            "attribute that the owning-side rules of that file turn into a join "
            "table, named <table>_<attribute>_lnk (or _mph for a morphToMany "
            "attribute, <table>_cmps for component attributes). Only the relation "
            "kind and the presence of mappedBy, inversedBy, useJoinTable and "
            "joinTable were read; the target of a relation was not read.",
            "Attributes that other modules add to a content type at run time "
            "(creator fields, review-workflow stage and assignee fields on an "
            "adopter's content types) are not in the schema files and produce no "
            "listed table.",
            "The nested 'collectionName' on the roles attribute of the admin user "
            "schema is not a top-level table declaration and was ignored.",
            "strapi_sessions (admin sessions) and strapi_core_store_settings are "
            "first-party tables of named modules, not tables kept by a third-party "
            "framework, and are kept.",
            "Shell: Strapi is distributed as packages; the adopter creates the "
            "host project. The executable and the root Strapi class, which loads "
            "and assembles the modules, ship in the repository inside named "
            "modules and are shell by location (Amendment 2). The example "
            "applications under examples/ are excluded by the frozen map and are "
            "not counted.",
        ],
    },
    "vendure": {
        "csv_name": "vendure-ecommerce/vendure",
        # Source 2: mapping declarations (TypeORM @Entity classes, default naming
        # strategy, no table prefix). No schema dump is kept.
        "schema": "typeorm",
        "evidence_extra": ["packages/core/src/entity", "packages/core/src/plugin"],
        "pathspec": ["packages"],
        "ignore": [],
        "bookkeeping": [
            ("migrations", "packages/core/src/migrate.ts", "runMigrations",
             "TypeORM migration history table (library default name)"),
        ],
        "shell_candidates": [
            ("packages/core/src/bootstrap.ts", "server entry (bootstrap function)"),
            ("packages/core/src/app.module.ts", "root application module"),
            ("packages/core/src/index.ts", "index.ts of the backend package"),
            ("packages/dev-server/index.ts", "server entry file of the development host"),
            ("packages/dev-server/index-worker.ts", "worker entry file of the development host"),
            ("packages/dev-server/dev-config.ts", "configuration of the development host"),
        ],
        "caveats": [
            "Every entity is declared under packages/core (named module 'core'), "
            "including the entities of the bundled default plugins under "
            "packages/core/src/plugin. owning_modules is 1.",
            "Entity declarations under packages/dev-server (example and test "
            "plugins of the development host), packages/cli (code templates) and "
            "end-to-end test directories are excluded by the frozen map and were "
            "not searched.",
            "Classes marked @ChildEntity share the table of their parent "
            "(single-table inheritance) and create no table.",
            "Join tables come from @JoinTable decorators on many-to-many "
            "relations (the decorator on the one-to-many 'lines' property of "
            "Refund creates no table in TypeORM and is skipped). None is named; the name "
            "is derived with the default TypeORM rule snake_case(<owner table>_"
            "<property>_<target table>). Only the table name was derived; the "
            "modules a join table connects were not read.",
            "Join tables that Vendure creates at start-up for custom fields of "
            "type relation depend on the adopter's configuration and are not "
            "listed.",
            "search_index_item, cache_item, cache_tag, job_record, "
            "job_record_buffer and scheduled_task_record are relational tables of "
            "first-party default plugins and are kept; the rulebook excludes "
            "search and cache stores and third-party job libraries, not "
            "relational tables of first-party code. The session table is a "
            "first-party entity and is kept.",
            "Shell: Vendure is distributed as packages; the adopter writes the "
            "host project. bootstrap.ts and app.module.ts, which assemble the "
            "modules, ship inside the named module 'core' and are shell by "
            "location (Amendment 2). packages/dev-server is a private development "
            "host that the frozen map excludes; it is not counted.",
        ],
    },
    # Calibration reference (group D), run as an instrument check of the gate. It
    # is not a row of data/repos.csv; the SHA is read from the frozen metrics.json.
    "modular-monolith-nodejs": {
        "csv_name": "mgce/modular-monolith-nodejs",
        "sha_json": "data/raw/modular-monolith-nodejs/metrics.json",
        # Source 2: mapping declarations (MikroORM @Entity classes and EntitySchema
        # objects). No schema dump is kept; the migrations are not the source.
        "schema": "mikroorm",
        # The reader names a table as its entity, which holds only under this
        # naming strategy; the token must occur in the file.
        "naming": ("src/app/travelhoop/src/config/db-config.ts",
                   "namingStrategy: EntityCaseNamingStrategy"),
        "evidence_extra": ["src/app/travelhoop/src/config/db-config.ts",
                           "src/modules/booking/src/infrastructure/mikro-orm/entity-schemas",
                           "src/modules/couch/src/core/entities",
                           "src/modules/review/src/core/entities",
                           "src/modules/user/src/core/entities",
                           "src/shared/infrastructure/src/mikro-orm/entity-schema"],
        "pathspec": ["src"],
        "ignore": [],
        "migrations": ["src/app/travelhoop/src/migrations/*"],
        "bookkeeping": [
            ("mikro_orm_migrations", "src/app/travelhoop/src/config/db-config.ts",
             "mikro_orm_migrations", "MikroORM migration history table"),
        ],
        # Two deployables (docker/Dockerfile, docker/Dockerfile.scheduler).
        "shell_candidates": [
            ("src/app/travelhoop/src/server.ts", "server entry file (server.ts)"),
            ("src/app/travelhoop/src/app.ts",
             "root application module (builds the Express application, mounts the "
             "modules, and registers the root route)"),
            ("src/app/scheduler/src/index.ts", "index.ts of the scheduler package"),
        ],
        "caveats": [
            "Instrument check on a calibration reference, not a corpus repository. "
            "The SHA comes from data/raw/modular-monolith-nodejs/metrics.json.",
            "Schema source is the second of the rulebook order (mapping "
            "declarations): the repository keeps no schema dump. The MikroORM "
            "migrations under src/app/travelhoop/src/migrations were not used to "
            "build the table list.",
            "Two declaration styles are read: classes decorated with @Entity (user, "
            "couch, review) and EntitySchema objects (booking). The table name is "
            "the entity name, because db-config.ts sets EntityCaseNamingStrategy; "
            "the script asserts that setting and supports no other strategy.",
            "Ambiguity (file declaring the class): for an EntitySchema table the "
            "mapping object and the domain class are in two files. model_file is "
            "the file of the EntitySchema object, which is the declaration that "
            "names the table. Both files are in the module 'booking', so the owner "
            "is the same under either reading.",
            "The EntitySchema objects CouchBooking and UnavailableBooking extend "
            "Booking, which declares a discriminator column (single-table "
            "inheritance); they share the Booking table and create no table. "
            "AggregateRoot (module 'infrastructure') is marked abstract and creates "
            "no table.",
            "Pivot tables of many-to-many relations are not derived by the reader; "
            "a file with such a relation would be listed as an unresolved "
            "declaration. None was found.",
            "Shell: the frozen map has no residual; every shell file is inside the "
            "named module 'app' or 'scheduler' and is shell by location "
            "(Amendment 2).",
            "Ambiguity (root application module): only files at the named locations "
            "of the Node and TypeScript row were counted. container.ts and "
            "module.loader.ts of src/app/travelhoop also assemble the application "
            "(dependency container, run-time module discovery) but are not a server "
            "entry file, a root application module file, a package index, or a root "
            "router file, and were not counted. There is no separate root router "
            "file; each module mounts its own router through app.ts.",
            "Ambiguity (empty file): src/app/scheduler/src/index.ts is the index.ts "
            "of the scheduler deployable and is an empty file at the pinned SHA. It "
            "is counted by location and adds 0 lines of code; without it the shell "
            "is 2 files with the same lines of code. The scheduler is started by "
            "cron on src/app/scheduler/src/jobs/finish-bookings.job.ts, which is "
            "not at a designated location and was not counted.",
        ],
    },
}


# --------------------------------------------------------------------------
# Naming rules
# --------------------------------------------------------------------------
def typeorm_snake(s):
    """snakeCase of TypeORM (src/util/StringUtils.ts), used by DefaultNamingStrategy."""
    s = re.sub(r"([A-Z])([A-Z])([a-z])", r"\1_\2\3", s)
    return re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", s).lower()


def lodash_snake(s):
    # shortcut: covers ASCII letters and digits only, which is all the schema
    # attribute names use; upgrade if a name with other characters appears.
    return "_".join(w.lower() for w in re.findall(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])|\d+", s))


def balanced(src, i):
    """src[i] is '('; return the index just past its matching ')'."""
    depth, j = 0, i
    while j < len(src):
        c = src[j]
        if c in "'\"`":
            k = j + 1
            while k < len(src) and src[k] != c:
                k += 2 if src[k] == "\\" else 1
            j = k
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return j + 1
        j += 1
    raise ValueError("unbalanced parenthesis")


# --------------------------------------------------------------------------
# TypeORM
# --------------------------------------------------------------------------
ENTITY_RE = re.compile(r"@(Entity|ChildEntity)\s*\(")
CLASS_AFTER_RE = re.compile(
    r"\s*(?:@\w+\s*\((?:[^()]|\([^()]*\))*\)\s*)*(?:export\s+)?(?:default\s+)?"
    r"(?:abstract\s+)?class\s+(\w+)")
CLASS_RE = re.compile(r"\bclass\s+(\w+)")
JOIN_RE = re.compile(r"@JoinTable\s*\(")
# The target is a class reference, an arrow function returning one, or the
# class name as a string.
M2M_RE = re.compile(r"@ManyToMany\s*\(\s*(?:\(?\s*\w*\s*\)?\s*=>\s*)?['\"]?(\w+)")
PROP_RE = re.compile(r"(\w+)\s*[!?]?:\s*[^:;()]*$")


def typeorm_scan(sources):
    """sources: {path: text}. Returns (entities, joins, problems).

    entities: {table: [declaring files]}; joins: {table: declaring file} for
    @JoinTable declarations (named, or derived with the default naming rule).
    """
    entities, class_table, pending, problems = {}, {}, [], []
    for path in sorted(sources):
        src = strip_comments(sources[path])
        for m in ENTITY_RE.finditer(src):
            end = balanced(src, m.end() - 1)
            args = src[m.end():end - 1].strip()
            cm = CLASS_AFTER_RE.match(src, end)
            if not cm:
                problems.append(f"{path}: @{m.group(1)} not followed by a class")
                continue
            if m.group(1) == "ChildEntity":
                continue  # shares the parent's table
            nm = re.match(r"['\"]([\w.]+)['\"]", args) or \
                re.match(r"\{\s*name:\s*['\"]([\w.]+)['\"]", args)
            table = nm.group(1) if nm else typeorm_snake(cm.group(1))
            entities.setdefault(table, []).append(path)
            class_table[cm.group(1)] = table
        for m in JOIN_RE.finditer(src):
            end = balanced(src, m.end() - 1)
            pending.append((path, src, m.start(), src[m.end():end - 1], end))
    joins = {}
    for path, src, start, args, end in pending:
        member = src[src.rfind(";", 0, start) + 1:src.find(";", end)]
        nm = re.search(r"\bname:\s*['\"]([\w.]+)['\"]", args.split("joinColumn")[0])
        if nm and M2M_RE.search(member):
            joins.setdefault(nm.group(1), path)
            continue
        owners = CLASS_RE.findall(src[:start])
        target, prop = M2M_RE.search(member), PROP_RE.search(member.strip())
        if not target:
            continue  # TypeORM builds a join table only for a many-to-many relation
        if not (owners and prop and owners[-1] in class_table
                and target.group(1) in class_table):
            problems.append(f"{path}: unnamed @JoinTable could not be named")
            continue
        joins.setdefault(typeorm_snake(
            f"{class_table[owners[-1]]}_{prop.group(1)}_{class_table[target.group(1)]}"), path)
    return entities, joins, problems


# --------------------------------------------------------------------------
# MikroORM (decorated classes and EntitySchema objects)
# --------------------------------------------------------------------------
MIKRO_TABLE_RE = re.compile(r"\b(?:tableName|collection):\s*['\"](\w+)['\"]")


def mikroorm_scan(sources):
    """sources: {path: text}. Returns ({table: [declaring files]}, problems).

    The table is named as the entity (EntityCaseNamingStrategy) unless the
    declaration names it. Abstract entities and single-table-inheritance
    children create no table.

    shortcut: pivot tables of many-to-many relations are reported as problems,
    not derived; add the derivation when a repository with one is read.
    """
    from tree_sitter_language_pack import get_parser
    parser = get_parser("typescript")
    entities, schemas, problems = {}, {}, []
    for path in sorted(sources):
        src = strip_comments(sources[path])
        if re.search(r"ManyToMany|['\"]m:n['\"]", src):
            problems.append(f"{path}: many-to-many relation, pivot table not derived")
        for m in ENTITY_RE.finditer(src):
            end = balanced(src, m.end() - 1)
            args = src[m.end():end - 1]
            cm = CLASS_AFTER_RE.match(src, end)
            if not cm:
                problems.append(f"{path}: @Entity not followed by a class")
            elif not re.search(r"\babstract:\s*true|\bdiscriminatorValue:", args):
                nm = MIKRO_TABLE_RE.search(args)
                entities.setdefault(nm.group(1) if nm else cm.group(1), []).append(path)
        if "EntitySchema" in src:
            for obj in js_objects(parser.parse(src.encode()).root_node):
                if isinstance(obj, dict) and isinstance(obj.get("name"), str) \
                        and isinstance(obj.get("properties"), dict):
                    schemas[obj["name"]] = (path, obj)
    for name in sorted(schemas):
        path, obj = schemas[name]
        if obj.get("abstract") is True:
            continue
        if "extends" in obj:
            parent = schemas.get(obj["extends"]) if isinstance(obj["extends"], str) else None
            if parent is None:
                problems.append(f"{path}: parent schema of {name} not found")
            elif "discriminatorColumn" in parent[1]:
                continue  # single-table inheritance: shares the parent's table
        table = obj.get("tableName") or obj.get("collection") or name
        entities.setdefault(table, []).append(path)
    return entities, problems


# --------------------------------------------------------------------------
# sequelize-typescript
# --------------------------------------------------------------------------
TABLE_DECORATOR_RE = re.compile(r"@Table\s*\(")


def sequelize_scan(sources):
    entities, problems = {}, []
    for path in sorted(sources):
        src = strip_comments(sources[path])
        for m in TABLE_DECORATOR_RE.finditer(src):
            args = src[m.end():balanced(src, m.end() - 1) - 1]
            nm = re.search(r"\btableName:\s*['\"](\w+)['\"]", args)
            if nm:
                entities.setdefault(nm.group(1), []).append(path)
            else:
                problems.append(f"{path}: @Table without a literal tableName")
    return entities, problems


# --------------------------------------------------------------------------
# Strapi schema objects
# --------------------------------------------------------------------------
def js_value(node):
    """Literal value of a syntax-tree node; anything that is not a literal is None."""
    t = node.type
    if t == "object":
        out = {}
        for pair in node.named_children:
            if pair.type != "pair":
                continue  # spread elements and methods carry no literal schema
            key = pair.child_by_field_name("key")
            name = key.text.decode().strip("'\"")
            out[name] = js_value(pair.child_by_field_name("value"))
        return out
    if t == "string":
        return node.text.decode()[1:-1]
    if t in ("true", "false"):
        return t == "true"
    if t in ("as_expression", "satisfies_expression", "parenthesized_expression"):
        return js_value(node.named_children[0])
    return None


def js_objects(node):
    if node.type == "object":
        yield js_value(node)
    for child in node.children:
        yield from js_objects(child)


def is_schema(obj):
    return isinstance(obj, dict) and isinstance(obj.get("attributes"), dict) and (
        isinstance(obj.get("collectionName"), str) or isinstance(obj.get("tableName"), str)
        or (isinstance(obj.get("info"), dict) and isinstance(obj["info"].get("singularName"), str)))


def strapi_link_tables(table, attributes):
    """Join tables that packages/core/database/src/metadata/relations.ts creates."""
    out, problems = [], []
    for name, attr in attributes.items():
        if not isinstance(attr, dict):
            continue
        kind = attr.get("type")
        if kind in ("component", "dynamiczone"):
            out.append(f"{table}_cmps")
            continue
        if kind != "relation":
            continue
        join = attr.get("joinTable")
        if isinstance(join, dict) and isinstance(join.get("name"), str):
            out.append(join["name"])
            continue
        if attr.get("useJoinTable") is False:
            continue
        rel = attr.get("relation")
        bidirectional = "mappedBy" in attr or "inversedBy" in attr
        owner = not bidirectional or "inversedBy" in attr
        if rel == "morphToMany":
            out.append(f"{lodash_snake(table)}_{lodash_snake(name)}_mph")
        elif rel in ("morphToOne", "morphOne", "morphMany"):
            pass
        elif (rel == "manyToOne" or (rel in ("oneToOne", "manyToMany") and owner)
              or (rel == "oneToMany" and not bidirectional)):
            out.append(f"{lodash_snake(table)}_{lodash_snake(name)}_lnk")
        elif rel not in ("oneToOne", "manyToMany", "oneToMany"):
            problems.append(f"{table}.{name}: relation kind {rel!r} not handled")
    return sorted(set(out)), problems


def strapi_scan(sources, cfg):
    from tree_sitter_language_pack import get_parser
    parsers = {}
    entities, links, problems = {}, {}, []
    for path in sorted(sources):
        if path.endswith(".json"):
            objs = [json.loads(sources[path])]
        else:
            lang = "typescript" if path.endswith(".ts") else "javascript"
            parsers.setdefault(lang, get_parser(lang))
            objs = js_objects(parsers[lang].parse(sources[path].encode()).root_node)
        for obj in objs:
            if not is_schema(obj):
                continue
            table = obj.get("collectionName") or obj.get("tableName")
            if not isinstance(table, str):
                prefix = next((v for k, v in cfg["plugin_names"].items()
                               if path.startswith(k)), None)
                if prefix is None:
                    problems.append(f"{path}: schema without collectionName or tableName")
                    continue
                table = f"{prefix}_{obj['info']['singularName']}".lower()
            entities.setdefault(table, []).append(path)
            found, probs = strapi_link_tables(table, obj["attributes"])
            problems += probs
            for link in found:
                links.setdefault(link, path)
                if len(link) > cfg["identifier_max_length"]:
                    problems.append(f"{link}: longer than the identifier limit, Strapi "
                                    "stores a shortened name")
    return entities, links, problems


# --------------------------------------------------------------------------
# Ownership chain (Amendment 8)
# --------------------------------------------------------------------------
NAME_EXPR = r"((?:\$\{[^}]*\}|[^\s(,])+)"
CREATE_TABLE_RE = re.compile(
    r"\bcreateTable\(\s*([^,)\s]+)|\bcreate\s+table\s+(?:if\s+not\s+exists\s+)?" + NAME_EXPR,
    re.I)
RENAME_TABLE_RE = re.compile(
    r"\brenameTable\(\s*([^,)\s]+)\s*,\s*([^,)\s]+)|"
    r"\balter\s+table\s+" + NAME_EXPR + r"\s+rename\s+to\s+" + NAME_EXPR, re.I)
PREFIX = r"\$\{\w*[pP]refix\}"


def resolve(ident, src, depth=0):
    """String literal behind an identifier or expression of a migration file:
    a quoted name, escape.tableName(...) of one, a template holding only a
    table prefix and a name, or an identifier assigned one of these in the
    same file. None when it is anything else.

    shortcut: the assignment is looked up by the last segment of the
    identifier, anywhere in the file; upgrade to scope-aware resolution if two
    tables of one file share a variable name.
    """
    ident = ident.strip()
    m = re.fullmatch(r"['\"`](?:" + PREFIX + r")?(?:(\w+)|\$\{([\w.]+)\})['\"`]", ident) \
        or re.fullmatch(r"escape\.tableName\(\s*(?:['\"](\w+)['\"]|([\w.]+))\s*\)", ident)
    if m:
        return m.group(1) or resolve(m.group(2), src, depth + 1)
    if depth > 3 or not re.fullmatch(r"[\w.]+", ident):
        return None
    found = (resolve(m.group(1), src, depth + 1) for m in re.finditer(
        r"\b" + ident.split(".")[-1] + r"\s*[:=]\s*"
        r"(['\"`][^'\"`]*['\"`]|escape\.tableName\([^)]*\)|[\w.]+)", src))
    return next((t for t in found if t), None)


def table_name(expr, src, call):
    """Table named by the argument of a creation, drop, or rename statement, or
    None. A quoted name or a name in SQL text is literal (a table prefix
    interpolation is dropped). An identifier (the argument of a call, or a lone
    interpolation in SQL text) is resolved in the same file."""
    e = re.sub("^" + PREFIX, "", expr.replace("\\", "").strip("'\"`;,)"))
    # a trailing interpolation after the name is an SQL suffix (for example CASCADE)
    lone = re.fullmatch(r"\$\{([^}]*)\}(?:\$\{\w+\})*", e)
    if lone or (call and e == expr):
        e = resolve(lone.group(1) if lone else e, src) or ""
    return e if re.fullmatch(r"\w+", e) else None


DROP_TABLE_RE = re.compile(
    r"\bdropTable\(\s*([^,)\s]+)|\bdrop\s+table\s+(?:if\s+exists\s+)?" + NAME_EXPR, re.I)
DOWN_RE = re.compile(r"\basync\s+down\s*\(|\bdown\s*:\s*(?:async\b|function\b|\()|^\s*down\s*\(", re.M)


def without_down(src):
    """src without the body of its first `down` method (the reverse migration).

    shortcut: braces are counted without reading strings, and the parameter
    list must be parenthesized; parse the file if a migration breaks either.
    """
    m = DOWN_RE.search(src)
    if not m:
        return src
    i = src.find("{", balanced(src, src.index("(", m.start())))
    depth, j = 0, i
    while i >= 0 and j < len(src):
        depth += {"{": 1, "}": -1}.get(src[j], 0)
        j += 1
        if depth == 0:
            return src[:m.start()] + src[j:]
    return src[:m.start()]


def migration_creates(sources):
    """sources: {path: text} of migration files. Returns ({table: file}, unresolved).

    The migrations are replayed in file-name order, statements in source
    order: the file is the first one that creates the table since its last
    drop, followed through renames (Amendment 9, reading 4). A creation of a
    name that already exists changes nothing.

    The body of the `down` method of a file is not replayed.
    """
    created, unresolved = {}, []
    for path in sorted(sources, key=lambda p: (os.path.basename(p), p)):
        src = strip_comments(sources[path])
        up = without_down(src)
        events = sorted(
            [(m.start(), kind, m) for kind, rx in (("create", CREATE_TABLE_RE),
                                                   ("drop", DROP_TABLE_RE),
                                                   ("rename", RENAME_TABLE_RE))
             for m in rx.finditer(up)], key=lambda e: e[0])
        for _, kind, m in events:
            exprs = [g for g in m.groups() if g]
            names = [table_name(g, src, bool(m.group(1))) for g in exprs]
            if None in names:
                unresolved.append(f"{path}: {kind} {' '.join(exprs)}")
            elif kind == "create":
                created.setdefault(names[0], path)
            elif kind == "drop":
                created.pop(names[0], None)
            elif names[0] in created:
                created[names[1]] = created.pop(names[0])
    return created, unresolved


def schema_module(schema, modules, residual):
    """The one named module whose name equals a database schema name, compared
    in lowercase with separators removed; None when there is none or several."""
    def norm(s):
        return re.sub(r"[^a-z0-9]", "", s.lower())
    same = [m for m in modules if m != residual and norm(m) == norm(schema)]
    return same[0] if len(same) == 1 else None


def own_chain(found, residual):
    """found: [(basis, module)] for the steps that found a declaration, in step
    order. Returns (module, status, owner_basis, conflicts): the first named
    module owns the table; a later step naming another named module is a
    conflict (other module, other basis) and the earlier step stands."""
    named = [(b, m) for b, m in found if status_for(m, residual) == "named"]
    if not named:
        if not found:
            return None, "no-model", None, []
        return found[0][1], status_for(found[0][1], residual), None, []
    basis, mod = named[0]
    return mod, "named", basis, [(m, b) for b, m in named[1:] if m != mod]


# --------------------------------------------------------------------------
# Driver
# --------------------------------------------------------------------------
MARKERS = {
    "typeorm": (r"@(Entity|ChildEntity|JoinTable)[[:space:]]*\(", ("*.ts",)),
    "sequelize": (r"@Table[[:space:]]*\(", ("*.ts",)),
    "mikroorm": (r"@Entity[[:space:]]*\(|new[[:space:]]+EntitySchema", ("*.ts",)),
    "strapi": (r"collectionName|tableName|singularName", ("*.ts", "*.js", "*.json")),
}


def run(repo):
    cfg = ADAPTERS[repo]
    repo_dir = os.path.join("workdir", repo)
    if "sha_json" in cfg:  # calibration reference, not a row of data/repos.csv
        sha = json.load(open(cfg["sha_json"]))["sha"]
    else:
        with open("data/repos.csv", newline="") as fh:
            sha = next(r["sha"] for r in csv.DictReader(fh) if r["name"] == cfg["csv_name"])
    head_verified = git(repo_dir, "rev-parse", "HEAD").strip() == sha
    mm = json.load(open(f"data/module-maps/{repo}.json"))
    modules, excludes, residual = mm["modules"], tuple(mm.get("exclude", [])), mm.get("residual")
    fileset = set(git(repo_dir, "ls-tree", "-r", "--name-only", sha).splitlines())

    def show(path):
        return git(repo_dir, "show", f"{sha}:{path}")

    def module_of(path):
        return match_module(path, modules, excludes)

    caveats = list(cfg["caveats"])
    if not head_verified:
        caveats.append("The clone HEAD differs from the pinned SHA; every file was "
                       "read from the pinned tree with git show.")

    # ---- G-3 ----
    kind = cfg["schema"].split("+")[-1]
    pattern, exts = MARKERS[kind]
    hits = git(repo_dir, "grep", "-l", "-E", pattern, sha, "--",
               *cfg["pathspec"]).splitlines()
    hits = [h.split(":", 1)[1] for h in hits]
    searched = sorted(
        p for p in hits
        if any(fnmatch.fnmatch(p, e) for e in exts) and not p.endswith(".d.ts")
        and not is_excluded(p, excludes) and not is_excluded(p, cfg["ignore"]))
    sources = {p: show(p) for p in searched}
    joins = {}
    if kind == "typeorm":
        entities, joins, problems = typeorm_scan(sources)
    elif kind == "sequelize":
        entities, problems = sequelize_scan(sources)
    elif kind == "mikroorm":
        path, token = cfg["naming"]
        assert token in show(path), (path, token)
        entities, problems = mikroorm_scan(sources)
    else:
        entities, joins, problems = strapi_scan(sources, cfg)
    caveats += [f"Unresolved declaration: {p}." for p in problems]

    evidence = list(cfg["evidence_extra"])
    if cfg["schema"].startswith("dump"):
        source = "schema-dump (generated schema documentation); owners from TypeORM entities"
        evidence.insert(0, cfg["dump_index"])
        names = re.findall(cfg["dump_row"], show(cfg["dump_index"]), re.M)
        assert names and len(names) == len(set(names))
        orphans = sorted(set(entities) - set(names))
        if orphans:
            caveats.append("Entity classes whose table is not in the schema dump and is "
                           "not counted: " + ", ".join(
                               f"{t} ({entities[t][0]})" for t in orphans) + ".")
    else:
        source = {"typeorm": "orm-entities (TypeORM @Entity classes and @JoinTable declarations)",
                  "sequelize": "orm-models (sequelize-typescript @Table classes)",
                  "mikroorm": "orm-entities (MikroORM @Entity classes and EntitySchema "
                              "declarations)",
                  "strapi": "schema-declarations (Strapi content-type schemas and database "
                            "models; link tables derived from relation attributes)"}[kind]
        names = sorted(set(entities) | set(joins))

    excluded_bookkeeping = []
    for table, path, token, reason in cfg["bookkeeping"]:
        assert token in show(path), (path, token)
        excluded_bookkeeping.append(f"{table} ({reason}; {path})")
    book = {b[0] for b in cfg["bookkeeping"]}

    # Step 3 sources (Amendment 8): the declaration of a table that has no
    # class (joins), else the migration that creates the table, else the
    # database schema name.
    mig_all = sorted(p for p in fileset
                     if any(fnmatch.fnmatch(p, g) for g in cfg.get("migrations", [])))
    mig = [p for p in mig_all if not is_excluded(p, excludes)]
    created, unresolved = migration_creates({p: show(p) for p in mig})
    caveats.append(
        "Ownership chain (Amendment 8). Step 1 is the file this script already "
        "read as the declaration of the table's model, entity, or schema object. "
        "Step 2 finds no file: no declaration here binds a table to a class from "
        "a file other than the one step 1 reads. Step 3 reads, in order: the "
        "declaration that puts a table without a class in the table list (a "
        "@JoinTable decorator, or the schema object whose relation or component "
        "attribute makes the framework derive the link table), which is the "
        "declarative schema file of a link table (Amendment 9, reading 2); then "
        "the creating migration; then the database schema name. A source whose "
        "file is outside every named module is passed over and the next one is "
        "tried (Amendment 9, reading 1). The file step 1 reads is not offered "
        "again at step 3.")
    if not cfg.get("migrations"):
        caveats.append("Ownership chain: the repository keeps no migration that "
                       "creates a listed table; step 3 has no migration source.")
    elif not mig:
        caveats.append(f"Ownership chain: the {len(mig_all)} files under "
                       f"{', '.join(cfg['migrations'])} are excluded by the frozen map "
                       "and were not read, like every other excluded file; step 3 "
                       "has no migration source.")
    else:
        caveats.append(
            f"Ownership chain: {len(mig)} migration files read ({', '.join(cfg['migrations'])}); "
            f"{len(unresolved)} creation, drop, or rename statements name the table "
            "through an expression the reader does not resolve and are skipped. "
            "Creations, drops and renames are replayed in file-name order, so the "
            "creating migration is the first one that creates the table since its "
            "last drop, followed through renames (Amendment 9, reading 4). The "
            "body of the down method of a file is not replayed.")
    if "db_schema" in cfg:
        caveats.append(
            f"Ownership chain: the tables sit in the database schema "
            f"'{cfg['db_schema']}'; the named module with that name is "
            f"{schema_module(cfg['db_schema'], modules, residual)!r}.")

    tables, conflicts = [], []
    for table in sorted(names):
        if table in book:
            continue
        files = entities.get(table)
        found = []
        entry = {"table": table, "model_file": None}
        if files:
            assert all(f in fileset for f in files)
            entry["model_file"] = files[0]
            found.append(("entity-class", module_of(files[0])))
        # Sources of step 3 in order; one whose file is outside every named
        # module is passed over (Amendment 9, reading 1).
        step3 = [(f, module_of(f)) for f in (joins.get(table), created.get(table)) if f]
        if "db_schema" in cfg and schema_module(cfg["db_schema"], modules, residual):
            step3.append((None, schema_module(cfg["db_schema"], modules, residual)))
        declared = next((x for x in step3 if status_for(x[1], residual) == "named"),
                        step3[0] if step3 else None)
        if declared:
            found.append(("schema-declaration", declared[1]))
        entry["module"], entry["status"], entry["owner_basis"], other = \
            own_chain(found, residual)
        if files and len(files) > 1:
            entry["model_files"] = files
            assert len({module_of(f) for f in files}) == 1, files
        if found and found[-1][0] == "schema-declaration":
            entry["declared_in"], entry["declared_in_module"] = declared
        conflicts += [{"table": table, "module": entry["module"], "other_module": m,
                       "other_basis": b} for m, b in other]
        tables.append(entry)

    count = {s: sum(1 for t in tables if t["status"] == s)
             for s in ("named", "residual", "no-model", "unmapped")}
    total = len(tables)
    assert total == sum(count.values())
    narrow = [t["module"] for t in tables
              if t["owner_basis"] in ("entity-class", "mapping-declaration")]
    owners = [t["module"] for t in tables if t["status"] == "named"]
    dominant = [m for m in sorted(set(owners)) if owners.count(m) * 2 > len(owners)]
    ownership = {
        "relational_schema": True,
        "schema_source": source,
        "evidence": evidence,
        "tables_total": total,
        "owned_named": count["named"],
        "residual": count["residual"],
        "no_model": count["no-model"],
        "unmapped": count["unmapped"],
        "owned_share": round(count["named"] / total, 4) if total else 0.0,
        "owning_modules": len(set(owners)),
        "owned_named_narrow": len(narrow),
        "owned_share_narrow": round(len(narrow) / total, 4) if total else 0.0,
        "owning_modules_narrow": len(set(narrow)),
        "owner_conflicts": len({c["table"] for c in conflicts}),
        "owner_conflict_tables": conflicts,
        "dominant_owner": dominant[0] if dominant else None,
        "excluded_bookkeeping": excluded_bookkeeping,
        "tables": tables,
    }

    # ---- G-4 (same decision rule as scripts/smells_gate_tsjs_a.py) ----
    shell_paths, rejected, in_named, shell_loc = [], [], [], 0
    for path, role in cfg["shell_candidates"]:
        if path not in fileset:
            rejected.append(f"{path} (absent at the pinned SHA)")
        elif is_excluded(path, excludes):
            rejected.append(f"{path} ({role}; excluded by the module map, "
                            f"{loc(show(path))} lines of code)")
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
    print(repo, len(searched), "files searched",
          {k: v for k, v in ownership.items()
           if k not in ("tables", "evidence", "owner_conflict_tables")},
          {k: v for k, v in app_shell.items() if k != "note"})


def self_check():
    assert typeorm_snake("ProductVariantPrice") == "product_variant_price"
    assert typeorm_snake("product_channels_channel") == "product_channels_channel"
    assert lodash_snake("stageRequiredToPublish") == "stage_required_to_publish"
    ents, joins, probs = typeorm_scan({
        "a.ts": "@Entity()\nexport class Channel {}\n"
                "@Entity({ name: 'things' })\n@Index(['a'])\nexport class Thing {\n"
                "  @Column() a: string;\n"
                "  @ManyToMany(type => Channel, c => c.things)\n  @JoinTable()\n"
                "  channels: Channel[];\n"
                "  @ManyToMany('Channel')\n  @JoinTable({ name: 'named_join', "
                "joinColumn: { name: 'x' } })\n  more: Channel[];\n"
                "  @OneToMany(type => Channel, c => c.t)\n  @JoinTable()\n  lines: Channel[];\n}\n"
                "// @Entity('ghost')\n@ChildEntity()\nexport class Sub extends Thing {}\n"})
    assert ents == {"channel": ["a.ts"], "things": ["a.ts"]} and not probs, (ents, probs)
    assert joins == {"things_channels_channel": "a.ts", "named_join": "a.ts"}, joins
    assert sequelize_scan({"m.ts": '@Table({\n  tableName: "t1", modelName: "x" })\nclass X {}'}) \
        == ({"t1": ["m.ts"]}, [])
    ents, probs = mikroorm_scan({
        "u.ts": "@Entity()\nexport class User {}\n@Entity({ tableName: 'people' })\n"
                "export class Person {}\n@Entity({ abstract: true })\n"
                "export abstract class Base {}\n// @Entity()\n// class Gone {}\n",
        "s.ts": "export const a = new EntitySchema<P<Q>>({ name: 'Root', abstract: true,"
                " properties: { id: { type: X } } });\n"
                "export const b = new EntitySchema<B>({ name: 'Booking',"
                " discriminatorColumn: 'd', properties: { name: { type: 'string' } } });\n"
                "export const c = new EntitySchema<C, B>({ name: 'Kid', class: Kid as any,"
                " extends: 'Booking', properties: {} });\n"
                "export const d = new EntitySchema<D>({ name: 'Couch', extends: 'Root',"
                " properties: {} });\n"})
    assert ents == {"User": ["u.ts"], "people": ["u.ts"], "Booking": ["s.ts"],
                    "Couch": ["s.ts"]} and not probs, (ents, probs)
    assert mikroorm_scan({"m.ts": "@Entity()\nclass A { @ManyToMany() b; }"})[1]
    links, probs = strapi_link_tables("up_users", {
        "role": {"type": "relation", "relation": "manyToOne", "inversedBy": "users"},
        "users": {"type": "relation", "relation": "oneToMany", "mappedBy": "role"},
        "createdBy": {"type": "relation", "relation": "oneToOne", "useJoinTable": False},
        "related": {"type": "relation", "relation": "morphToMany"},
        "blocks": {"type": "dynamiczone"}, "name": {"type": "string"}})
    assert links == ["up_users_cmps", "up_users_related_mph", "up_users_role_lnk"] and not probs
    assert is_schema({"info": {"singularName": "locale"}, "attributes": {}})
    assert not is_schema({"collectionName": "x"})
    # Ownership chain, step 3 (Amendment 8).
    created, unresolved = migration_creates({
        "m/1-a.js": "module.exports = { up: async (q) => {\n"
                    "this.addSql('create table \"First\" (\"id\" uuid);');\n"
                    "// create table \"gone\" (id int)\n"
                    "await q.createTable(\n  \"atlases\", {});\n"
                    "await q.createTable('old', {});\n"
                    "await q.renameTable(\"atlases\", \"collections\");\n"
                    "}, down: async (q) => { await q.dropTable('First'); } };\n",
        "m/2-b.ts": "async up() {\nawait createTable('late');\n"
                    "q(`CREATE TABLE \"${tablePrefix}tmp_old\" (id int)`);\n"
                    "q(`DROP TABLE ${escape.tableName('old')}${cascade}`);\n"
                    "q(`ALTER TABLE \"${tablePrefix}tmp_old\" RENAME TO \"${tablePrefix}old\"`);\n"
                    "const names = { link: 'a_b' };\nconst esc = escape.tableName(names.link);\n"
                    "q(`CREATE TABLE ${esc} (id int)`);\n"
                    "q(`CREATE TABLE IF NOT EXISTS First (id int)`);\n"
                    "q(`CREATE TABLE ${escape.tableName(other)} (id int)`);\n}\n"
                    "async down({ b: { dropTable } }: C) { if (x) { await dropTable('late'); } }\n"
                    "async helper() { await createTable('after_down'); }\n"})
    assert created == {"First": "m/1-a.js", "collections": "m/1-a.js", "late": "m/2-b.ts",
                       "old": "m/2-b.ts", "a_b": "m/2-b.ts",
                       "after_down": "m/2-b.ts"}, created
    assert unresolved == ["m/2-b.ts: create ${escape.tableName(other)}"], unresolved
    assert schema_module("User_Access", {"user-access": [], "core": []}, "core") == "user-access"
    assert schema_module("core", {"user-access": [], "core": []}, "core") is None
    assert own_chain([], "core") == (None, "no-model", None, [])
    assert own_chain([("entity-class", "core"), ("schema-declaration", None)], "core") \
        == ("core", "residual", None, [])
    assert own_chain([("entity-class", None), ("schema-declaration", "a")], "core") \
        == ("a", "named", "schema-declaration", [])
    assert own_chain([("entity-class", "a"), ("schema-declaration", "b")], "core") \
        == ("a", "named", "entity-class", [("b", "schema-declaration")])
    assert own_chain([("entity-class", "a"), ("schema-declaration", "a")], "core")[3] == []
    print("self-check ok")


if __name__ == "__main__":
    if len(sys.argv) != 2 or (sys.argv[1] != "--self-check" and sys.argv[1] not in ADAPTERS):
        sys.exit(f"usage: python3.13 {SCRIPT} <{'|'.join(ADAPTERS)}> | --self-check")
    self_check() if sys.argv[1] == "--self-check" else run(sys.argv[1])
