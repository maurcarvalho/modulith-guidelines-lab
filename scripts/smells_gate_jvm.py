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
    }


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
            "@SecondaryTable have no entity class and are no-model: "
            + json.dumps(info["no_model_declared_in"], sort_keys=True)
            + " (value = the entity file whose annotation names the table).")
        caveats.append("G-3: @Entity files in test locations skipped as fixtures: "
                       + json.dumps(info["skipped_test_files"]))
        caveats.append("G-3: single-table inheritance children (no table): "
                       + json.dumps(info["single_table_children"]))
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
    out["evidence"] = evidence
    owners = set()
    for table, path in sorted(rows):
        if path is None:
            status, module = "no-model", None
        else:
            module = match_module(path, modules, excludes)
            status = ("unmapped" if module is None else
                      "residual" if module == residual else "named")
        if status == "named":
            owners.add(module)
        out["tables"].append({"table": table, "model_file": path,
                              "module": module, "status": status})
    count = lambda s: sum(1 for t in out["tables"] if t["status"] == s)  # noqa: E731
    out.update(tables_total=len(out["tables"]), owned_named=count("named"),
               residual=count("residual"), no_model=count("no-model"),
               unmapped=count("unmapped"), owning_modules=len(owners))
    assert out["tables_total"] == (out["owned_named"] + out["residual"]
                                   + out["no_model"] + out["unmapped"])
    assert len({t["table"] for t in out["tables"]}) == out["tables_total"]
    if out["tables_total"]:
        out["owned_share"] = round(out["owned_named"] / out["tables_total"], 4)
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
                                   "owning_modules")},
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
        "under a changelog reading (98 tables, owned_share 0.7551, same result).",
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
