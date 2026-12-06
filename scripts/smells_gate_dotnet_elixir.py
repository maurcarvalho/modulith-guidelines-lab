#!/usr/bin/env python3
"""Smell study eligibility gates G-3 (table ownership) and G-4 (application
shell) for the .NET and Elixir repositories of the frozen corpus.

Implements analysis/SMELL-RULEBOOKS.md Part 1. Structure only: which tables are
declared, which file declares each table's model, which module that file maps
to, and which application-shell files exist. No relation, key, query, or write
site is read. Everything is read from the pinned tree with git (ls-tree, grep,
show); the clone is never changed.

Usage (from the repository root):
  python3.13 scripts/smells_gate_dotnet_elixir.py <repo>      # orchardcore | plausible
Writes data/raw/<repo>/smells/gate.json.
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
            state[(m.group(2) or m.group(3), coll)] = (m.group(1) == "Create", f)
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
def summarize(rows):
    n = len(rows)
    c = {s: sum(r["status"] == s for r in rows)
         for s in ("named", "residual", "no-model", "unmapped")}
    assert n == sum(c.values())
    return {"tables_total": n, "owned_named": c["named"], "residual": c["residual"],
            "no_model": c["no-model"], "unmapped": c["unmapped"],
            "owned_share": round(c["named"] / n, 4) if n else 0.0,
            "owning_modules": len({r["module"] for r in rows if r["status"] == "named"})}


def owner_row(table, candidates, modules, excludes, residual):
    """Rulebook G-3 step 3 for one table. candidates: sorted tuples whose
    first field is `excluded?` and last field is the declaring path."""
    if not candidates:
        return {"table": table, "model_file": None, "module": None, "status": "no-model"}
    path = candidates[0][-1]
    module = match_module(path, modules, excludes)
    status = "unmapped" if module is None else "residual" if module == residual else "named"
    return {"table": table, "model_file": path, "module": module, "status": status}


def main():
    name = sys.argv[1]
    cfg = ADAPTERS[name]
    clone = f"workdir/{name}"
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
        ]
    else:
        created = yessql_tables(clone, sha, excludes)
        cls = class_files(clone, sha, set(created), excludes)
        rows = []
        for t in sorted(created):
            row = owner_row(t, cls.get(t, []), modules, excludes, residual)
            if row["status"] == "no-model":
                row["declared_in"] = created[t]
                row["declared_in_module"] = match_module(created[t], modules, excludes)
            rows.append(row)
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

    shell = sorted(p for p in tree for g in cfg["shell_globs"] if fnmatch.fnmatch(p, g))
    # The designated location decides (Amendment 2), not module membership.
    caveats.append("Shell lines of code count non-blank lines that are not line "
                   "comments (and, for C#, not inside block comments); documentation "
                   "strings count as code.")

    gate = {
        "repo": cfg["repo"], "sha": sha, "head_verified": head_verified,
        "table_ownership": {
            "relational_schema": bool(rows), "schema_source": schema_source,
            "evidence": evidence, **summarize(rows),
            "excluded_bookkeeping": excluded_bookkeeping, "tables": rows},
        "app_shell": {
            "exists": bool(shell), "paths": shell, "code_files": len(shell),
            "loc": sum(loc(show(clone, sha, p), cfg["comment"]) for p in shell),
            "note": cfg["shell_note"]},
        "script": SCRIPT, "caveats": caveats,
    }
    os.makedirs(f"data/raw/{name}/smells", exist_ok=True)
    with open(f"data/raw/{name}/smells/gate.json", "w") as fh:
        json.dump(gate, fh, indent=1)
        fh.write("\n")
    print(json.dumps({k: v for k, v in gate["table_ownership"].items() if k != "tables"}
                     | {"shell_files": len(shell), "shell_loc": gate["app_shell"]["loc"]},
                     indent=1))


if __name__ == "__main__":
    main()
