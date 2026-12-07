#!/usr/bin/env python3.13
"""Smell study eligibility gates G-3 (table ownership) and G-4 (application
shell) for the JVM repositories, per analysis/SMELL-RULEBOOKS.md Part 1.

Usage: python3.13 scripts/smells_gate_jvm.py <repo>
       python3.13 scripts/smells_gate_jvm.py --selftest
Writes data/raw/<repo>/smells/gate.json.

Structure only: which tables are declared, which file declares each one, which
module that file maps to, and which application-shell files exist. No foreign
key, relation target, query, or write site is read or counted. Every file is
read from the pinned SHA through git (ls-tree, grep, show); the clone is never
changed. Stdlib only, deterministic, no network.
"""
import csv
import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from fnmatch import fnmatch
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from git_cci import match_module  # noqa: E402  (the frozen module-assignment rule)

SCRIPT = "scripts/smells_gate_jvm.py"

# Test locations: a mapping declaration here is a test fixture, not application
# state, and an entry point here is not the application shell.
TEST_GLOBS = ["src/test/**", "**/src/test/**", "*/src/test/**", "**/src/test-providers/**",
              "testsuite/**", "tests/**", "**/tests/**", "**/qa/**", "qa/**",
              "test/**", "**/src/testFixtures/**", "**/src/*Test/**"]

# Per-repository adapters. Everything here is an explicit, reviewable decision
# taken from the code at the pinned SHA; nothing below is inferred at run time
# except what the comments say is scanned.
ADAPTERS = {
    "elasticsearch": {
        "repo": "elastic/elasticsearch", "clone": "elasticsearch",
        # No object-relational mapping, DDL, or migration tooling in first-party
        # non-test code (the script re-checks this on every run). State is kept
        # in Lucene indices: a search and index store, which G-3 step 1 rules out.
        "schema": "none",
        "schema_evidence": [
            "server/src/main/java/org/elasticsearch/index/store/Store.java",
            "server/src/main/java/org/elasticsearch/index/engine/InternalEngine.java",
            "server/src/main/java/org/elasticsearch/gateway/PersistedClusterStateService.java",
        ],
        # Launch chain: distribution/src/bin/elasticsearch starts ServerLauncher,
        # which runs ServerCli through CliToolLauncher, which starts the server
        # main class Elasticsearch (bootstrap phases in Bootstrap).
        "shell_evidence": ["distribution/src/bin/elasticsearch"],
        "shell_candidates": [
            "distribution/tools/server-launcher/src/main/java/org/elasticsearch/server/launcher/ServerLauncher.java",
            "distribution/tools/cli-launcher/src/main/java/org/elasticsearch/launcher/CliToolLauncher.java",
            "distribution/tools/server-cli/src/main/java/org/elasticsearch/server/cli/ServerCli.java",
            "server/src/main/java/org/elasticsearch/bootstrap/Elasticsearch.java",
            "server/src/main/java/org/elasticsearch/bootstrap/Bootstrap.java",
        ],
    },
    "keycloak": {
        "repo": "keycloak/keycloak", "clone": "keycloak",
        # No schema dump is kept. The Liquibase changelogs under
        # model/jpa/src/main/resources/META-INF/ are incremental (one file per
        # release, replayed in order), so they are the third source of G-3 step
        # 2; the JPA mapping declarations are the second and are used.
        "schema": "jpa",
        "shell_evidence": ["quarkus/dist/src/main/content/bin/kc.sh"],
        # kc.sh starts KeycloakMain (annotated @QuarkusMain); the JAX-RS root
        # application classes are the root configuration classes.
        "shell_candidates": [
            "quarkus/runtime/src/main/java/org/keycloak/quarkus/runtime/KeycloakMain.java",
            "quarkus/runtime/src/main/java/org/keycloak/quarkus/runtime/integration/jaxrs/QuarkusKeycloakApplication.java",
            "services/src/main/java/org/keycloak/services/resources/KeycloakApplication.java",
        ],
    },
    "ofbiz-framework": {
        "repo": "apache/ofbiz-framework", "clone": "ofbiz",
        # Entities are declared in XML entity-model files registered by each
        # component's ofbiz-component.xml (entity-resource type="model").
        "schema": "ofbiz-entitymodel",
        # Scaffold copied when a new plugin is generated; not a loaded component
        # and its entity-model file does not exist in the repository.
        "component_skip": ["framework/resources/templates/ofbiz-component.xml"],
        # build.gradle: application.mainClass = org.apache.ofbiz.base.start.Start.
        # The bootstrap is the "start" component; its main source package is the
        # shell location (entry point, startup control panel, start config).
        "shell_evidence": ["build.gradle"],
        "shell_candidates": [],
        "shell_dirs": ["framework/start/src/main/java/"],
    },
    # Group D calibration reference (instrument check, not a corpus repository).
    "spring-modulith-with-ddd": {
        "repo": "xsreality/spring-modulith-with-ddd",
        "clone": "spring-modulith-with-ddd",
        # Not a row of data/repos.csv: the SHA is the one the frozen module map pins.
        "pin": "module-map",
        # No schema dump and no migration files at the pinned SHA; the JPA
        # mapping declarations are the first source that exists.
        "schema": "jpa",
        # pom.xml: spring-boot-maven-plugin with no mainClass set, so the build
        # starts the single class with a main method (@SpringBootApplication).
        "shell_evidence": ["pom.xml"],
        # The entry point and the one @Configuration class in the root package,
        # outside the three module packages.
        "shell_candidates": [
            "src/main/java/example/LibraryApplication.java",
            "src/main/java/example/LibraryWebSecurityConfiguration.java",
        ],
    },
}


def git(clone, *args):
    r = subprocess.run(["git", "-C", str(ROOT / "workdir" / clone), *args],
                       capture_output=True, text=True)
    if r.returncode not in (0, 1):  # 1 = git grep without a match
        sys.exit(f"git {' '.join(args)} failed: {r.stderr}")
    return r.stdout


def is_test(path):
    return any(fnmatch(path, g) for g in TEST_GLOBS)


def strip_comments(src):
    """Blank out // and /* */ comments, keeping string and char literals.
    shortcut: Java text blocks are treated as ordinary strings; upgrade to a
    syntax tree if a shell or entity file ever holds comment markers in one."""
    out, i, n = [], 0, len(src)
    while i < n:
        c = src[i]
        if c in "\"'":
            j = i + 1
            while j < n and src[j] != c and src[j] != "\n":
                j += 2 if src[j] == "\\" else 1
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


# ---------------------------------------------------------------- schema: JPA

CLASS_RE = re.compile(r"\bclass\s+(\w+)(?:\s+extends\s+([\w.]+))?")
NAME_ARG = r"\(\s*(?:[^()]*?\bname\s*=\s*)\"([^\"]+)\""


def jpa_class(src):
    """Class-level facts of one source file: (class, superclass, is_entity,
    table name or None, entity name or None, declares @Inheritance)."""
    code = strip_comments(src)
    m = CLASS_RE.search(code)
    if not m:
        return None
    head = code[:m.start()]  # annotations above the first class declaration
    table = re.search(r"@Table\s*" + NAME_ARG, head)
    ename = re.search(r"@Entity\s*" + NAME_ARG, head)
    return {
        "cls": m.group(1), "sup": (m.group(2) or "").split(".")[-1],
        "entity": bool(re.search(r"@Entity\b", head)),
        "table": table.group(1) if table else None,
        "ename": ename.group(1) if ename else None,
        "inherit": bool(re.search(r"@Inheritance\b", head)),
        "code": code,
    }


def jpa_tables(clone, sha):
    files = [p for p in git(clone, "grep", "-l", "-E", "@Entity([^A-Za-z]|$)",
                            sha, "--", "*.java").splitlines()]
    files = sorted(p.split(":", 1)[1] for p in files)
    skipped = [p for p in files if is_test(p)]
    facts = {}
    for p in files:
        if p in skipped:
            continue
        f = jpa_class(git(clone, "show", f"{sha}:{p}"))
        if f and f["entity"]:
            facts[p] = f
    by_cls = {f["cls"]: f for f in facts.values()}
    tables, secondary, no_table = {}, {}, []
    for p, f in sorted(facts.items()):
        sup = by_cls.get(f["sup"])
        # Single-table inheritance child: an entity without its own @Table whose
        # superclass is an entity that does not declare another strategy.
        if not f["table"] and sup and not re.search(
                r"InheritanceType\.(JOINED|TABLE_PER_CLASS)", sup["code"]):
            no_table.append(p)
            continue
        tables.setdefault(f["table"] or f["ename"] or f["cls"], p)
        # Tables that exist only through a mapping annotation on a field or a
        # class (join, collection, secondary). Only the table name is read.
        for m in re.finditer(r"@(?:JoinTable|CollectionTable|SecondaryTable)\s*"
                             + NAME_ARG, f["code"], re.S):
            secondary.setdefault(m.group(1), p)
    rows = [(t, p) for t, p in tables.items()]
    rows += [(t, None) for t in secondary if t not in tables]
    return rows, sorted({str(Path(p).parent) for p in tables.values()}), {
        "entity_files": len(facts), "skipped_test_files": skipped,
        "single_table_children": no_table,
        "no_model_declared_in": {t: p for t, p in sorted(secondary.items())
                                 if t not in tables},
        "db_schema_attrs": sum(bool(DB_SCHEMA_RE.search(f["code"])) for f in facts.values()),
    }


# ------------------------------------- ownership chain (Amendment 8, steps 2-3)

DB_SCHEMA_RE = re.compile(r"@(?:Table|JoinTable|CollectionTable|SecondaryTable)\s*"
                          r"\([^()]*\b(?:schema|catalog)\s*=", re.S)
CREATE_RES = [re.compile(r"<createTable\b[^>]*\btableName=\"(\w+)\"", re.S),
              re.compile(r"\bcreate\s+table\s+(?:if\s+not\s+exists\s+)?[`\"\[]?(?:\w+\.)?(\w+)", re.I)]
RENAME_RES = [re.compile(r"<renameTable\b[^>]*\boldTableName=\"(\w+)\"[^>]*\bnewTableName=\"(\w+)\"", re.S),
              re.compile(r"<renameTable\b[^>]*\bnewTableName=\"(?P<n>\w+)\"[^>]*\boldTableName=\"(?P<o>\w+)\"", re.S)]


def created_tables(texts):
    """{table name in lowercase: sorted files that create it}, from Liquibase
    createTable elements and SQL CREATE TABLE statements in texts {path: text}.
    A renamed table goes back to the files that created its first name; later
    alterations are not read.
    shortcut: a name freed by a rename and created again keeps both creating
    files; upgrade to a replay in changelog order if they ever sit in
    different modules (table_ownership stops when they do)."""
    made, renames = {}, []
    for path, text in sorted(texts.items()):
        text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
        for rx in CREATE_RES:
            for m in rx.finditer(text):
                made.setdefault(m.group(1).lower(), set()).add(path)
        renames += [m.group(1, 2) for m in RENAME_RES[0].finditer(text)]
        renames += [m.group("o", "n") for m in RENAME_RES[1].finditer(text)]
    for _ in renames:  # enough passes for a chain of renames
        for old, new in renames:
            if old.lower() in made:
                made.setdefault(new.lower(), set()).update(made[old.lower()])
    return {t: sorted(fs) for t, fs in made.items()}


def jpa_declarations(clone, sha):
    """Step 2 and step 3 sources of a JPA repository: (mapping files, {table in
    lowercase: files that create it}). Test locations are skipped as fixtures."""
    grep = lambda pat, *spec: sorted(  # noqa: E731
        p for p in (l.split(":", 1)[1] for l in git(
            clone, "grep", "-l", "-i", "-E", pat, sha, "--", *spec).splitlines())
        if not is_test(p))
    mapping = grep(r"<(entity-mappings|hibernate-mapping)", "*.xml")
    made = created_tables({p: git(clone, "show", f"{sha}:{p}")
                           for p in grep(r"create ?table", "*.xml", "*.sql")})
    return mapping, made


def owner_chain(found, modules, excludes, residual):
    """Amendment 8. found = [(basis, file or None)] in step order. Returns
    (status, module, basis, [(other named module, its basis)]): the first step
    whose file is in a named module decides; a later step naming another named
    module is a conflict; with no owner, the earliest file found gives the
    status."""
    status, module, basis, others = "no-model", None, None, []
    for b, path in found:
        if path is None:
            continue
        m = match_module(path, modules, excludes)
        named = m is not None and m != residual
        if basis is None and named:
            status, module, basis = "named", m, b
        elif basis is None and status == "no-model":
            status, module = ("unmapped" if m is None else "residual"), m
        elif basis is not None and named and m != module:
            others.append((m, b))
    return status, module, basis, others


def first_source(files, modules, excludes, residual):
    """Amendment 9 reading 1: the sources of step 3 are tried in order and one
    whose file is outside every named module is passed over. Returns the first
    file in a named module, else the first file found, else None."""
    files = [p for p in files if p]
    return next((p for p in files
                 if match_module(p, modules, excludes) not in (None, residual)),
                files[0] if files else None)


# ------------------------------------------------- schema: OFBiz entity models

def java_name_to_db_name(name):
    # org.apache.ofbiz.entity.model.ModelUtil.javaNameToDbName
    return name[0].upper() + "".join(("_" + c if c.isupper() else c.upper())
                                     for c in name[1:])


def ofbiz_tables(clone, sha, tree, skip):
    rows, evidence, info = [], [], {"view_entities": 0, "extend_entities": 0,
                                    "duplicate_entity_names": []}
    seen = {}
    for comp in sorted(p for p in tree if p.endswith("ofbiz-component.xml")):
        if comp in skip:
            continue
        base = comp.rsplit("/", 1)[0]
        for res in ET.fromstring(git(clone, "show", f"{sha}:{comp}")).iter("entity-resource"):
            if res.get("type") != "model":
                continue
            path = f"{base}/{res.get('location')}"
            if path not in tree:
                sys.exit(f"{comp} registers a missing entity model: {path}")
            evidence.append(path)
            model = ET.fromstring(git(clone, "show", f"{sha}:{path}"))
            info["view_entities"] += len(model.findall("view-entity"))
            info["extend_entities"] += len(model.findall("extend-entity"))
            for e in model.findall("entity"):
                name = e.get("entity-name")
                if name in seen:  # the entity engine keeps the last definition
                    info["duplicate_entity_names"].append(name)
                    continue
                seen[name] = path
                rows.append((e.get("table-name") or java_name_to_db_name(name), path))
    return rows, evidence, info


# -------------------------------------------------------------------- gates

def relational_signals(clone, sha, excludes):
    """First-party, non-test files that would declare a relational schema."""
    def keep(paths):
        return sorted(p for p in paths if not is_test(p)
                      and not any(fnmatch(p, g) for g in excludes))
    grep = lambda pat, *spec: [l.split(":", 1)[1] for l in git(  # noqa: E731
        clone, "grep", "-l", "-i", "-E", pat, sha, "--", *spec).splitlines()]
    return {
        "jpa_import_files": keep(grep(r"import (jakarta|javax)\.persistence", "*.java", "*.kt")),
        "create_table_files": keep(grep(r"create table", "*.sql", "*.xml", "*.java")),
    }


def table_ownership(cfg, sha, tree, modules, excludes, residual, caveats):
    clone, kind = cfg["clone"], cfg["schema"]
    out = {"relational_schema": kind != "none", "schema_source": "none",
           "evidence": [], "tables_total": 0, "owned_named": 0, "residual": 0,
           "no_model": 0, "unmapped": 0, "owned_share": 0.0, "owning_modules": 0,
           "owned_named_narrow": 0, "owned_share_narrow": 0.0,
           "owning_modules_narrow": 0, "owner_conflicts": 0,
           "owner_conflict_tables": [], "dominant_owner": None,
           "excluded_bookkeeping": [], "tables": []}
    if kind == "none":
        sig = relational_signals(clone, sha, excludes)
        if sig["jpa_import_files"] or sig["create_table_files"]:
            sys.exit(f"adapter says no relational schema, scan disagrees: {sig}")
        missing = [p for p in cfg["schema_evidence"] if p not in tree]
        if missing:
            sys.exit(f"evidence paths missing at the pinned SHA: {missing}")
        out["evidence"] = cfg["schema_evidence"]
        caveats.append(
            "G-3: no relational schema. The scan of first-party non-test files "
            "(module-map excludes and test directories removed) finds zero files "
            "importing jakarta.persistence or javax.persistence and zero .sql, "
            ".xml, or .java files containing CREATE TABLE. State is persisted in "
            "Lucene indices and the on-disk cluster state (evidence paths), which "
            "the rulebook classes as a search or index store. Gate result: fails "
            "with no-table-ownership-map.")
        return out
    if kind == "jpa":
        rows, evidence, info = jpa_tables(clone, sha)
        out["schema_source"] = "mapping declarations (JPA @Entity classes)"
        caveats.append(
            f"G-3: {info['entity_files']} @Entity files read; @Table(name) gives the "
            "table name. Tables named only by @JoinTable, @CollectionTable, or "
            "@SecondaryTable have no entity class (step 1 finds no file): "
            + json.dumps(info["no_model_declared_in"], sort_keys=True)
            + " (value = the entity file whose annotation names the table).")
        caveats.append("G-3: @Entity files in test locations skipped as fixtures: "
                       + json.dumps(info["skipped_test_files"]))
        caveats.append("G-3: single-table inheritance children (no table): "
                       + json.dumps(info["single_table_children"]))
        mapping, made = jpa_declarations(clone, sha)
        # Loud stops: sources of the chain that no adapted repository has and
        # that this script therefore does not read.
        if mapping:
            sys.exit(f"mapping files found, step 2 is not implemented: {mapping}")
        if info["db_schema_attrs"]:
            sys.exit("a mapping annotation names a database schema or catalog; "
                     "the schema-name clause of step 3 is not implemented")
        declared = {}
        for table, _ in rows:
            files = made.get(table.lower(), [])
            if len({match_module(p, modules, excludes) for p in files}) > 1:
                sys.exit(f"{table} is created in several modules: {files}")
            # Step 3 sources in order: the association declaration of a table
            # with no class (Amendment 9 reading 2), then the creating migration.
            declared[table] = first_source(
                [info["no_model_declared_in"].get(table)] + files[:1],
                modules, excludes, residual)
        caveats.append(
            "G-3 (Amendments 8 and 9): ownership chain. Step 2: no mapping file "
            "exists (zero non-test XML files with an entity-mappings or "
            "hibernate-mapping element), so no table has a mapping declaration. "
            "Step 3 sources are tried in order and a file outside every named "
            "module is passed over. First source: for a table with no class of "
            "its own, the entity file whose @JoinTable, @CollectionTable, or "
            "@SecondaryTable annotation names it is its declarative schema file "
            f"({len(info['no_model_declared_in'])} tables). Second source: the "
            "creating migration or script, the non-test .xml or .sql file with a "
            "Liquibase createTable element or an SQL CREATE TABLE statement for "
            "the table name (compared in lowercase; a renamed table goes back to "
            "the file that created its first name). Changelog order is not "
            "replayed and drops are not read: when several files create one "
            "name, for example a per-database variant or a create after a drop, "
            "the first in path order is taken, and the script stops if such files "
            f"sit in different modules. {len(made)} created names read, "
            f"{sum(t.lower() in made for t, _ in rows)} of {len(rows)} listed "
            "tables have a creating file. The table list is unchanged. No mapping "
            "annotation names a database schema or catalog, so the schema-name "
            "source of step 3 does not apply.")
    else:
        rows, evidence, info = ofbiz_tables(clone, sha, tree, cfg["component_skip"])
        out["schema_source"] = "mapping declarations (XML entity-model files)"
        caveats.append(
            "G-3: entities are declared in XML entity-model files, not classes. "
            "The declaring entity-model file is taken as the model file of rule 3. "
            "Table name = table-name attribute, else the entity engine default "
            "(ModelUtil.javaNameToDbName). Not tables: "
            f"{info['view_entities']} view-entity and {info['extend_entities']} "
            "extend-entity elements. Duplicate entity names (later definition "
            "dropped): " + json.dumps(info["duplicate_entity_names"]) + ".")
        declared = dict(rows)
        caveats.append(
            "G-3 (Amendment 8): ownership chain, rule ambiguity. The entity-model "
            "file stays the step 1 file (entity-class). It is also the only file "
            "that declares the table itself, so the literal reading takes it as "
            "the declarative schema file of step 3 and declared_in repeats it; "
            "step 3 can therefore neither add an owner nor conflict. Step 2: the "
            "entity engine has no separate declaration binding a table to a "
            "class. The pinned tree has no DDL or migration file (the entity "
            "engine creates the tables from the entity models).")
    out["evidence"] = evidence
    owned = {}  # named module -> [tables under the full reading, under the narrow]
    for table, path in sorted(rows):
        status, module, basis, others = owner_chain(
            [("entity-class", path), ("mapping-declaration", None),
             ("schema-declaration", declared[table])], modules, excludes, residual)
        row = {"table": table, "model_file": path, "module": module,
               "status": status, "owner_basis": basis}
        if declared[table]:
            row["declared_in"] = declared[table]
            row["declared_in_module"] = match_module(declared[table], modules, excludes)
        if status == "named":
            n = owned.setdefault(module, [0, 0])
            n[0] += 1
            n[1] += basis != "schema-declaration"
        out["owner_conflict_tables"] += [
            {"table": table, "module": module, "other_module": m, "other_basis": b}
            for m, b in others]
        out["owner_conflicts"] += bool(others)
        out["tables"].append(row)
    count = lambda s: sum(1 for t in out["tables"] if t["status"] == s)  # noqa: E731
    out.update(tables_total=len(out["tables"]), owned_named=count("named"),
               residual=count("residual"), no_model=count("no-model"),
               unmapped=count("unmapped"), owning_modules=len(owned),
               owned_named_narrow=sum(n[1] for n in owned.values()),
               owning_modules_narrow=sum(1 for n in owned.values() if n[1]),
               dominant_owner=next((m for m, n in sorted(owned.items())
                                    if 2 * n[0] > count("named")), None))
    assert out["tables_total"] == (out["owned_named"] + out["residual"]
                                   + out["no_model"] + out["unmapped"])
    assert len({t["table"] for t in out["tables"]}) == out["tables_total"]
    if out["tables_total"]:
        out["owned_share"] = round(out["owned_named"] / out["tables_total"], 4)
        out["owned_share_narrow"] = round(out["owned_named_narrow"] / out["tables_total"], 4)
    return out


def app_shell(cfg, sha, tree, modules, excludes, residual):
    clone = cfg["clone"]
    cands = list(cfg["shell_candidates"])
    for d in cfg.get("shell_dirs", []):
        cands += sorted(p for p in tree if p.startswith(d)
                        and p.endswith((".java", ".kt", ".groovy")))
    missing = [p for p in cands + cfg["shell_evidence"] if p not in tree]
    if missing:
        sys.exit(f"shell paths missing at the pinned SHA: {missing}")
    shell, inside = [], []
    plain = {}  # own memo: match_module caches by path, not by exclude list
    for p in cands:
        # The designated location decides (Amendment 2). Module membership is
        # reported, read from the plain map (no excludes).
        module = match_module(p, modules, (), plain)
        if is_test(p):
            continue
        shell.append(p)
        if module is not None and module != residual:
            inside.append(f"{p} [{module}]")
    # Cross-check over the whole tree: every non-test entry point (a main
    # method) and the module it falls in.
    mains = [l.split(":", 1)[1] for l in git(
        clone, "grep", "-l", "-E", r"static +void +main *\(", sha, "--",
        "*.java", "*.kt", "*.groovy").splitlines()]
    tally = {"named": 0, "residual": 0, "excluded": 0, "unmapped": 0}
    loose = []
    for p in mains:
        if is_test(p):
            continue
        m = match_module(p, modules, (), plain)
        if any(fnmatch(p, g) for g in excludes):
            tally["excluded"] += 1
        elif m is None:
            tally["unmapped"] += 1
            loose.append(p)
        elif m == residual:
            tally["residual"] += 1
            loose.append(p)
        else:
            tally["named"] += 1
    note = (f"Designated by {', '.join(cfg['shell_evidence'])}. "
            f"Shell files inside named modules (counted): {inside or 'none'}. "
            f"Non-test files with a main method by location: {tally}; "
            f"outside named modules and not excluded: {sorted(loose) or 'none'}.")
    return {"exists": bool(shell), "paths": shell, "code_files": len(shell),
            "loc": sum(loc(git(clone, "show", f"{sha}:{p}")) for p in shell),
            "note": note}


def selftest():
    assert loc('a = "//x"; // c\n\n/* b\n c */\nint y; /* d */\n') == 2
    assert java_name_to_db_name("OrderItemShipGroup") == "ORDER_ITEM_SHIP_GROUP"
    f = jpa_class('/* @Table(name="NO") */\n@Entity\n@Table(name = "T_A", '
                  'uniqueConstraints = {})\npublic class A extends B {\n'
                  ' @CollectionTable(name="T_C", joinColumns={})\n Set<String> c; }')
    assert (f["cls"], f["sup"], f["entity"], f["table"]) == ("A", "B", True, "T_A")
    assert jpa_class("@MappedSuperclass\nabstract class S {}")["entity"] is False
    # Amendment 8: a table with no class is owned through the file that creates
    # it; a renamed table goes back to that file; an earlier step stands.
    made = created_tables({"b/db/2.sql": "ALTER TABLE t_a ADD c INT; create table B.T_D (id int);",
                           "a/db/1.xml": '<!-- <createTable tableName="NO"/> -->'
                                         '<createTable tableName="T_OLD"/>'
                                         '<renameTable oldTableName="T_OLD" newTableName="T_A"/>'})
    assert made == {"t_old": ["a/db/1.xml"], "t_a": ["a/db/1.xml"], "t_d": ["b/db/2.sql"]}
    mods = {"a": ["a/**"], "b": ["b/**"], "rest": ["*.java"]}
    chain = lambda e, d: owner_chain([("entity-class", e), ("mapping-declaration", None),  # noqa: E731
                                      ("schema-declaration", d)], mods, (), "rest")
    assert chain(None, "a/db/1.xml") == ("named", "a", "schema-declaration", [])
    assert chain("b/E.java", "a/db/1.xml") == ("named", "b", "entity-class",
                                               [("a", "schema-declaration")])
    assert chain("E.java", "a/db/1.xml") == ("named", "a", "schema-declaration", [])
    assert chain("E.java", "x/y/1.xml") == ("residual", "rest", None, [])
    assert chain(None, "x/y/1.xml") == ("unmapped", None, None, [])
    assert chain(None, None) == ("no-model", None, None, [])
    # Amendment 9: the association declaration comes before the creating
    # migration; a source outside every named module is passed over.
    src = lambda *fs: first_source(fs, mods, (), "rest")  # noqa: E731
    assert src("b/E.java", "a/db/1.xml") == "b/E.java"
    assert src(None, "a/db/1.xml") == "a/db/1.xml"
    assert src("E.java", "a/db/1.xml") == "a/db/1.xml"
    assert src("E.java", "x/y/1.xml") == "E.java" and src(None, None) is None
    print("selftest ok")


def main():
    if sys.argv[1:] == ["--selftest"]:
        return selftest()
    if len(sys.argv) != 2 or sys.argv[1] not in ADAPTERS:
        sys.exit(f"usage: {SCRIPT} <{'|'.join(ADAPTERS)}>")
    name = sys.argv[1]
    cfg = ADAPTERS[name]
    mm = json.loads((ROOT / "data" / "module-maps" / f"{name}.json").read_text())
    if cfg.get("pin") == "module-map":
        sha = mm["sha"]
    else:
        with open(ROOT / "data" / "repos.csv", newline="") as fh:
            sha = next(r for r in csv.reader(fh) if r and r[0] == cfg["repo"])[2]
    head_ok = git(cfg["clone"], "rev-parse", "HEAD").strip() == sha
    modules, excludes, residual = mm["modules"], mm.get("exclude", []), mm.get("residual")
    tree = set(git(cfg["clone"], "ls-tree", "-r", "--name-only", sha).splitlines())
    caveats = []
    if not head_ok:
        caveats.append("Clone HEAD differs from the pinned SHA; every file was "
                       "read from the pinned tree through git show and ls-tree.")
    gate = {
        "repo": cfg["repo"], "sha": sha, "head_verified": head_ok,
        "table_ownership": table_ownership(cfg, sha, tree, modules, excludes,
                                           residual, caveats),
        "app_shell": app_shell(cfg, sha, tree, modules, excludes, residual),
        "script": SCRIPT, "caveats": caveats + CAVEATS[name],
    }
    out = ROOT / "data" / "raw" / name / "smells" / "gate.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(gate, indent=1) + "\n")
    t, s = gate["table_ownership"], gate["app_shell"]
    print(name, {k: t[k] for k in ("relational_schema", "tables_total", "owned_named",
                                   "residual", "no_model", "unmapped", "owned_share",
                                   "owning_modules", "owned_named_narrow",
                                   "owned_share_narrow", "owning_modules_narrow",
                                   "owner_conflicts", "dominant_owner")},
          {k: s[k] for k in ("exists", "code_files", "loc")})


# Fixed caveats: rule readings that the values above depend on.
CAVEATS = {
    "elasticsearch": [
        "G-3: the x-pack SQL plugin is a query language over indices; its only "
        "CREATE TABLE files are test fixtures under x-pack/plugin/sql/qa, which "
        "the module map excludes.",
        "G-4: every entry-point and bootstrap class is inside a named module "
        "(server, tools:server-launcher, tools:cli-launcher, tools:server-cli); "
        "the map has no residual module. They are shell by location "
        "(Amendment 2).",
    ],
    "keycloak": [
        "G-3: schema source ambiguity. The repository keeps Liquibase changelogs "
        "(model/jpa/src/main/resources/META-INF/jpa-changelog-*.xml), but they are "
        "incremental per-release files, not a schema dump, so the mapping "
        "declarations come first in the rulebook order and were used. The "
        "changelogs are not replayed by this script. A separate name-level "
        "cross-check (createTable, renameTable, dropTable names over the non-db2 "
        "changelogs; recorded in commands.sh) gives the same 97 tables plus "
        "JGROUPS_PING, a table that no entity maps and that would be no-model "
        "under a changelog reading (98 tables, owned_share 0.7551, same result). "
        "The shares in this caveat are the narrow reading of Amendment 8.",
        "G-3: Liquibase bookkeeping tables (DATABASECHANGELOG, "
        "DATABASECHANGELOGLOCK) are not mapped by any entity, so they never enter "
        "the list and nothing had to be excluded.",
        "G-3: every entity class is in model/jpa, which the map assigns to the "
        "single named module model. Gate result: owning_modules below 2, fails "
        "with metric-degenerate.",
        "G-4: the entry point (KeycloakMain) and the root application classes "
        "are inside the named modules quarkus and services; the map has no "
        "residual module. They are shell by location (Amendment 2).",
    ],
    "ofbiz-framework": [
        "G-3: nearly all business entities are declared in the datamodel "
        "component, which the map treats as one named module. Ownership by file "
        "location therefore assigns them to datamodel, not to the business "
        "component that uses them.",
        "G-3: no framework bookkeeping exclusion applied. The entity engine and "
        "job scheduler tables (for example SEQUENCE_VALUE_ITEM, JOB_SANDBOX) "
        "belong to first-party framework components that are named modules in "
        "the map, not to a third-party library.",
        "G-3: framework/entity/entitydef/entitymodel_test.xml is registered under "
        "the main reader by its component, so its tables are created in a running "
        "instance and are kept in the list.",
        "G-3: table names ignore the per-datasource name shortening the entity "
        "engine may apply at run time.",
        "G-4: shell = the main Java sources of the start component "
        "(framework/start, residual module root), the package of the main class "
        "that build.gradle declares. Narrower reading: Start.java alone. The XML "
        "component load lists (framework/component-load.xml, "
        "applications/component-load.xml) and the root Gradle build files are "
        "assembly configuration in the residual module but are not classes, so "
        "they are not counted.",
    ],
    "spring-modulith-with-ddd": [
        "Scope: group D calibration reference, run as an instrument check. The "
        "repository is not a row of data/repos.csv, so the pinned SHA is read "
        "from data/module-maps/spring-modulith-with-ddd.json (the same SHA as "
        "the frozen metrics.json). Only G-3 and G-4 are computed.",
        "G-3: schema source. The pinned tree holds no schema dump and no DDL or "
        "migration file; the only .sql files (src/test/resources/borrow.sql, "
        "catalog_books.sql) are INSERT-only test fixtures. The mapping "
        "declarations are therefore the first source that exists. pom.xml "
        "declares an H2 database and application.yaml sets no schema "
        "generation property; the application was not started for this gate.",
        "G-3: framework bookkeeping. pom.xml depends on "
        "spring-modulith-starter-jpa, whose event publication registry keeps "
        "its own table. That table is declared in the third-party library, not "
        "in the repository, so it never enters the list and nothing had to be "
        "excluded. Its run-time presence was not verified.",
        "G-3: the useraccount module declares no entity (UserAccount is a plain "
        "record with no mapping annotation), so it owns no table. Gate "
        "result: owned_share at least 0.5 and owning_modules at least 2, passes.",
        "G-4: rule ambiguity. The JVM row reads 'root configuration classes "
        "outside module packages'. Literal reading applied: classes annotated "
        "@Configuration in the root application package. The pinned tree has "
        "one (LibraryWebSecurityConfiguration); both shell files are in the "
        "residual module app-root. The package-info.java files that carry "
        "Spring Modulith annotations are inside module packages and are not "
        "counted. Gate result: passes.",
    ],
}

if __name__ == "__main__":
    main()
