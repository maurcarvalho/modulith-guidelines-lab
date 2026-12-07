#!/usr/bin/env python3
"""Smell study eligibility gate, PHP ecosystem: G-3 table ownership and
G-4 application shell (analysis/SMELL-RULEBOOKS.md, Part 1).

Structure only. The script reads which tables are declared, which file declares
each table's model or entity class, which file declares or creates the table
itself, which module those files map to (the ownership chain of Amendment 8),
and which application-shell files exist. It never resolves the target of a relation,
never reads a foreign key, a query, or a write site, and never runs the
measured application.

Table list source, first that exists (rulebook G-3 step 2), fixed per repository
in ADAPTERS below:
  - magento2: declarative schema files kept in the repository (`db_schema.xml`).
  - sylius:   Doctrine XML mapping declarations (`*.orm.xml`).
  - shopware: entity definition classes of the data abstraction layer.
  - koel:     Eloquent model classes.
  - modular-monolith-laravel (calibration reference, not in the corpus):
              Eloquent model classes.

Usage:
  python3.13 scripts/smells_gate_php.py <repo>      # writes data/raw/<repo>/smells/gate.json
  python3.13 scripts/smells_gate_php.py --selftest
"""
import collections
import csv
import fnmatch
import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from git_cci import match_module  # noqa: E402  (the canonical module matcher)

SCRIPT = "scripts/smells_gate_php.py"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# G-4, rulebook row "Laravel and Symfony". Paths are anchored at the repository
# root. Only PHP files count as shell code files.
SHELL_GLOBS = ["bootstrap/*.php", "app/Providers/*.php", "routes/*.php",
               "src/Kernel.php", "config/*.php", "public/index.php"]
TEST_SEGMENT = re.compile(r"(^|/)(tests?|Tests?|spec|specs|fixtures?|_files)(/|$)")

# Per-repository adapters. Everything here is a recorded structural decision.
#   kind            which table-list reader runs
#   schema_source   value written to table_ownership.schema_source
#   create_globs    files that may create a table (migrations, bootstrap script),
#                   in priority order; read for step 3 of the ownership chain
#   bookkeeping     framework bookkeeping tables removed from the list (G-3 step 2)
#   shell_analogs   composition files outside the rulebook locations; reported
#                   in app_shell.note with their size, never counted
#   git_only        read every file with git show at the pinned SHA, never from
#                   the working tree
ADAPTERS = {
    "koel": {
        "kind": "eloquent",
        "schema_source": "orm-mapping: Eloquent model classes (no schema dump in the repository)",
        # Framework base classes whose non-abstract first-party children are tables.
        "model_bases": {"Model", "Authenticatable", "Pivot", "MorphPivot"},
        # Class name -> table, for a name neither declared nor regular. Empty:
        # the one pivot class declares its table with #[Table('podcast_user')].
        "table_overrides": {},
        "bookkeeping": ["migrations", "jobs", "failed_jobs", "job_batches",
                        "sessions", "cache", "cache_locks"],
        "migrations_dir": "database/migrations/",
        "create_globs": ["database/migrations/*.php"],
        "shell_analogs": ["artisan", "server.php"],
    },
    # Calibration reference (group D), not a corpus repository: its SHA comes
    # from data/raw/<repo>/metrics.json, not from data/repos.csv.
    "modular-monolith-laravel": {
        "kind": "eloquent",
        "schema_source": "orm-mapping: Eloquent model classes (no schema dump in the repository)",
        "model_bases": {"Model", "Authenticatable", "Pivot", "MorphPivot"},
        "table_overrides": {},
        "bookkeeping": ["migrations", "jobs", "failed_jobs", "job_batches",
                        "sessions", "cache", "cache_locks"],
        # framework migrations plus one migration directory per module
        "migrations_dir": ("database/migrations/",
                           "src/Inventory/Infrastructure/Database/Migrations/",
                           "src/Order/Infrastructure/Database/Migrations/",
                           "src/Payment/Infrastructure/Database/Migrations/",
                           "src/Shipping/Infrastructure/Database/Migrations/"),
        "create_globs": ["database/migrations/*.php", "src/*/Infrastructure/Database/Migrations/*.php"],
        "git_only": True,
        "shell_analogs": ["artisan", "server.php", "app/Http/Kernel.php", "app/Console/Kernel.php",
                          "src/*/Providers/*.php", "src/*/routes.php"],
        "shell_caveat": "Rule ambiguity (G-4): the rulebook row lists app/Providers/, routes/, and "
                        "src/Kernel.php at the repository root. Each module also ships its own service "
                        "providers (src/<Module>/Providers/) and route file (src/<Module>/routes.php), "
                        "and the framework kernels are app/Http/Kernel.php and app/Console/Kernel.php. "
                        "Read literally none of these is at a listed location, so none is shell; they "
                        "are listed in app_shell.note and not counted. The frozen map excludes "
                        "bootstrap/, config/, routes/, and public/ as framework scaffolding, not as "
                        "examples or development-only hosts, so the files there are counted "
                        "(Amendment 2), as on the corpus repositories.",
    },
    "sylius": {
        "kind": "doctrine-xml",
        "schema_source": "orm-mapping: Doctrine XML mapping declarations (*.orm.xml; no schema dump in the repository)",
        "mapping_glob": "src/Sylius/Bundle/*/Resources/config/doctrine/model/*.orm.xml",
        "psr4": [("Sylius\\", "src/Sylius/")],
        "create_globs": ["src/Sylius/Bundle/*/Migrations/*.php"],
        "bookkeeping": ["doctrine_migration_versions", "messenger_messages", "sessions"],
        "shell_analogs": [],
    },
    "shopware": {
        "kind": "shopware-dal",
        "schema_source": "orm-mapping: entity definition classes of the data abstraction layer "
                         "(ENTITY_NAME constants and #[Entity] attributes)",
        # src/Core/schema.sql is not a schema dump: it creates two tables that
        # must exist before the migrations run (plugin, migration). Every other
        # table is created by a migration, so the first source that exists is
        # the mapping declarations.
        "not_a_dump": "src/Core/schema.sql",
        # the bootstrap script runs before every migration
        "create_globs": ["src/Core/schema.sql", "src/*/Migration/V*/*.php"],
        "definition_bases": {"EntityDefinition", "MappingEntityDefinition",
                             "EntityTranslationDefinition"},
        "bookkeeping": ["migration", "messenger_messages", "sessions"],
        "shell_analogs": ["src/Core/Kernel.php", "src/Core/Framework/Adapter/Kernel/HttpKernel.php"],
        "shell_caveat": "Rule ambiguity (G-4): the kernel class is src/Core/Kernel.php, in the residual "
                        "module, not at the listed location src/Kernel.php. Read literally it is not "
                        "shell; it is listed in app_shell.note and not counted.",
    },
    "magento2": {
        "kind": "magento-declarative",
        "schema_source": "declarative-schema: db_schema.xml files kept in the repository (one per module, plus app/etc)",
        "psr4": [("Magento\\Framework\\", "lib/internal/Magento/Framework/"),
                 ("Magento\\", "app/code/Magento/")],
        # patch_list is the migration history of the setup framework; session is
        # the database session store of the framework.
        "bookkeeping": ["patch_list", "setup_module", "session"],
        # rulebook row "Magento" (Amendment 2)
        "shell_globs": ["app/bootstrap.php", "app/autoload.php", "app/etc/*.php",
                        "pub/index.php", "pub/cron.php", "pub/get.php", "pub/static.php",
                        "pub/health_check.php", "setup/index.php"],
        "shell_analogs": [],
    },
}

NS_RE = re.compile(r"^namespace\s+([\w\\]+)\s*;", re.M)
USE_RE = re.compile(r"^use\s+([\w\\]+)(?:\s+as\s+(\w+))?\s*;", re.M)
CLASS_RE = re.compile(r"^((?:abstract\s+|final\s+|readonly\s+)*)class\s+(\w+)(?:\s+extends\s+([\w\\]+))?", re.M)


# ---------------------------------------------------------------- repository

class Repo:
    def __init__(self, name, git_only=False):
        self.name, self.git_only = name, git_only
        self.dir = os.path.join(ROOT, "workdir", name)
        row = None
        with open(os.path.join(ROOT, "data", "repos.csv"), newline="") as fh:
            for r in csv.DictReader(fh):
                if r["url"].rstrip("/").rsplit("/", 1)[-1].removesuffix(".git").lower() == name:
                    row = r
        mp = json.load(open(os.path.join(ROOT, "data", "module-maps", name + ".json")))
        frozen = os.path.join(ROOT, "data", "raw", name, "metrics.json")
        if row is None and os.path.exists(frozen):  # calibration reference: SHA of the frozen metrics
            m = json.load(open(frozen))
            row = {"name": m["repo"], "sha": m["sha"]}
        if row is None:
            sys.exit("no repos.csv row or frozen metrics.json for " + name)
        self.full_name, self.sha = row["name"], row["sha"]
        self.modules, self.excludes = mp["modules"], mp.get("exclude", [])
        self.residual = mp.get("residual")
        head = self._git("rev-parse", "HEAD").strip()
        self.head_verified = head == self.sha
        self.files = self._git("ls-tree", "-r", "--name-only", self.sha).split("\n")
        self.files = sorted(f for f in self.files if f)
        self.fileset = set(self.files)
        self._mc, self._mc_noex = {}, {}

    def _git(self, *args):
        return subprocess.check_output(["git", "-C", self.dir, *args], text=True)

    def read(self, path):
        if self.head_verified and not self.git_only:  # the working tree is the pinned tree
            with open(os.path.join(self.dir, path), encoding="utf-8", errors="replace") as fh:
                return fh.read()
        return self._git("show", self.sha + ":" + path)

    def module(self, path):
        """Module of a file: exclude globs first, then first matching glob."""
        return match_module(path, self.modules, self.excludes, self._mc)

    def in_named_module(self, path):
        m = match_module(path, self.modules, (), self._mc_noex)
        return m is not None and m != self.residual

    def excluded(self, path):
        return any(fnmatch.fnmatch(path, g) for g in self.excludes)

    def php_files(self):
        return [f for f in self.files if f.endswith(".php") and not self.excluded(f)]

    def status(self, path):
        m = self.module(path)
        if m is None:
            return None, "unmapped"
        return m, ("residual" if m == self.residual else "named")


def php_header(src):
    """(namespace, alias -> fully qualified name, [(modifiers, class, extends)])."""
    ns = NS_RE.search(src)
    ns = ns.group(1) if ns else ""
    uses = {(m.group(2) or m.group(1).rsplit("\\", 1)[-1]): m.group(1) for m in USE_RE.finditer(src)}
    return ns, uses, CLASS_RE.findall(src)


def resolve(name, ns, uses):
    name = name.strip()
    if name.startswith("\\"):
        return name[1:]
    head, _, rest = name.partition("\\")
    if head in uses:
        return uses[head] + ("\\" + rest if rest else "")
    return (ns + "\\" if ns else "") + name


def class_file(fqcn, psr4, fileset):
    for prefix, base in psr4:
        if fqcn.startswith(prefix):
            p = base + fqcn[len(prefix):].replace("\\", "/") + ".php"
            return p if p in fileset else None
    return None


def deprecated(src):
    m = CLASS_RE.search(src)
    return bool(m and "@deprecated" in src[:m.start()])


def pick(cands, repo, caveat_log, table, prefer_module=None, derived=None):
    """One declaring file per table. Ties in fixed order: a class that extends
    another candidate, a class not marked @deprecated, a class in the module of
    the declaring schema file, then the lexicographically first path."""
    cands = sorted(set(cands))
    if len(cands) == 1:
        return cands[0]
    pool = cands
    if derived:
        d = [c for c in pool if any(derived.get(c) == o for o in pool if o != c)]
        pool = d or pool
    if len(pool) > 1:
        d = [c for c in pool if not deprecated(repo.read(c))]
        pool = d or pool
    if len(pool) > 1 and prefer_module is not None:
        d = [c for c in pool if repo.module(c) == prefer_module]
        pool = d or pool
    caveat_log.append((table, cands, pool[0]))
    return pool[0]


# ---------------------------------------------------------------- ownership chain

# create, drop, or rename of a table by literal name, Laravel schema calls and SQL
CREATE_RE = re.compile(
    r"Schema::(create|drop|dropIfExists|rename)\(\s*'(\w+)'(?:\s*,\s*'(\w+)')?"
    r"|(CREATE|DROP)\s+TABLE\s+(?:IF\s+(?:NOT\s+)?EXISTS\s+)?`?(\w+)`?"
    r"|RENAME\s+TABLE\s+`?(\w+)`?\s+TO\s+`?(\w+)`?"
    r"|ALTER\s+TABLE\s+`?(\w+)`?\s+RENAME\s+(?:TO|AS)\s+`?(\w+)`?", re.I)


def replay(sources, out=None):
    """{table: creating file} after replaying (file, text) pairs in order: the
    first create since the last drop, followed through renames (Amendment 9,
    reading 4). The down() body of a migration is not replayed.
    shortcut: one table per DROP or RENAME statement and literal names only,
    upgrade if a multi-table statement ever decides an owner."""
    out = {} if out is None else out
    for f, src in sources:
        cut = src.find("function down(")
        for m in CREATE_RE.finditer(src[:cut] if cut >= 0 else src):
            op = (m.group(1) or m.group(4) or "rename").lower()
            a, b = m.group(2) or m.group(5) or m.group(6) or m.group(8), m.group(3) or m.group(7) or m.group(9)
            if op == "create":
                out.setdefault(a, f)
            elif op == "rename":
                if a in out and b:
                    out[b] = out.pop(a)
            else:
                out.pop(a, None)
    return out


def creating_files(repo, cfg):
    """{table: creating file}, for step 3 of Amendment 8. Files are replayed in
    the order of create_globs, then by file name (the migration order)."""
    globs = cfg.get("create_globs", [])
    hits = [(i, os.path.basename(f), f) for f in repo.files
            for i, g in enumerate(globs) if fnmatch.fnmatch(f, g)]
    return replay((f, repo.read(f)) for _, _, f in sorted(hits))


def first_named(files, named):
    """Step 3 sources in order (Amendment 9, reading 1): the first file inside a
    named module, else the first file found, else None."""
    files = [f for f in files if f]
    return next((f for f in files if named(f)), files[0] if files else None)


def own(steps, residual):
    """Amendment 8. steps: [(basis, file or None, module or None)] in chain
    order. Returns (module, status, owner_basis, [(other module, other basis)]):
    the first named module wins, later steps naming another named module are
    conflicts; with no named module, the status of the earliest file found."""
    named = [(b, m) for b, f, m in steps if f and m is not None and m != residual]
    if named:
        b0, m0 = named[0]
        return m0, "named", b0, [(m, b) for b, m in named[1:] if m != m0]
    for _, f, m in steps:
        if f:
            return m, ("unmapped" if m is None else "residual"), None, []
    return None, "no-model", None, []


# ---------------------------------------------------------------- readers
# Each reader returns {table: {"cands": candidate class files, "declared_in":
# the reader's declaring file or None}} plus caveats and evidence paths.

def plural_snake(cls):
    """Laravel default table name: snake case of the plural class name.
    shortcut: regular English plurals only (s, es, ies); an irregular model
    name needs an entry in table_overrides."""
    snake = re.sub(r"(?<!^)(?=[A-Z])", "_", cls).lower()
    if re.search(r"[^aeiou]y$", snake):
        return snake[:-1] + "ies"
    if re.search(r"(s|x|z|ch|sh)$", snake):
        return snake + "es"
    return snake + "s"


def migration_tables(repo, mdir):
    """Tables left by replaying the up() bodies by name. Used only to check the
    model-derived list and to report tables that have no model."""
    live, dynamic = set(), 0
    for f in [f for f in repo.files if f.startswith(mdir) and f.endswith(".php")]:
        src = repo.read(f)
        up = src[src.find("function up("):]
        up = up[:up.find("function down(")] if "function down(" in up else up
        for m in re.finditer(r"Schema::(create|rename|drop|dropIfExists)\(\s*([^,)]+)(?:,\s*([^,)]+))?", up):
            op, a, b = m.group(1), m.group(2).strip(), (m.group(3) or "").strip()
            lit = re.fullmatch(r"'(\w+)'", a)
            if not lit:
                dynamic += 1
                continue
            if op == "create":
                live.add(lit.group(1))
            elif op == "rename":
                live.discard(lit.group(1))
                live.add(b.strip("'"))
            else:
                live.discard(lit.group(1))
    return live, dynamic


def read_eloquent(repo, cfg, caveats):
    tables, evidence, explicit = {}, [], 0
    for f in repo.php_files():
        src = repo.read(f)
        for mods, cls, ext in CLASS_RE.findall(src):
            if "abstract" in mods or ext.rsplit("\\", 1)[-1] not in cfg["model_bases"]:
                continue
            # explicit name: $table property or #[Table('x')] / #[Table(name: 'x')]
            m = (re.search(r"\$table\s*=\s*'(\w+)'", src)
                 or re.search(r"^#\[Table\(\s*(?:name:\s*)?'(\w+)'", src, re.M))
            explicit += bool(m)
            name = cfg["table_overrides"].get(cls) or (m.group(1) if m else plural_snake(cls))
            tables.setdefault(name, {"cands": [], "declared_in": None})["cands"].append(f)
            evidence.append(f)
    live, dynamic = migration_tables(repo, cfg["migrations_dir"])
    missing = sorted(t for t in tables if t not in live)
    if missing:
        caveats.append("Model tables not created by any migration replayed by name (kept in the list): "
                       + ", ".join(missing) + ".")
    extra = sorted(live - set(tables))
    caveats.append(
        "Rule ambiguity (G-3 step 2): the first source that exists is the mapping declarations "
        "(Eloquent models), so the table list holds only tables that have a model class and "
        "no_model is 0 by construction. Replaying the migrations by name leaves %d tables with no "
        "model class, not in the list: %s." % (len(extra), ", ".join(extra))
        + (" %d migration statements use a non-literal table name (third-party permission package) "
           "and are not replayed." % dynamic if dynamic else ""))
    caveats.append("Table names follow the Eloquent convention (snake case plural of the class name) "
                   "unless the class sets $table or a #[Table] attribute name; %d of %d model classes "
                   "set one." % (explicit, sum(len(t["cands"]) for t in tables.values())))
    return tables, sorted(set(evidence)), {}


def read_doctrine_xml(repo, cfg, caveats):
    tables, evidence, by_class, derived = {}, [], {}, {}
    for f in repo.files:
        if not fnmatch.fnmatch(f, cfg["mapping_glob"]) or repo.excluded(f):
            continue
        evidence.append(f)
        for el in ET.fromstring(repo.read(f)):
            kind = el.tag.rsplit("}", 1)[-1]
            if kind not in ("entity", "mapped-superclass"):
                continue
            cls, table = el.get("name"), el.get("table")
            cf = class_file(cls, cfg["psr4"], repo.fileset)
            if table:
                t = tables.setdefault(table, {"cands": [], "declared_in": f})
                if cf:
                    t["cands"].append(cf)
                    by_class[cls] = (table, cf)
            # A join-table element declares a table with no class. Only its name
            # is read; the association it belongs to is not.
            for jt in el.iter():
                if jt.tag.rsplit("}", 1)[-1] == "join-table" and jt.get("name"):
                    tables.setdefault(jt.get("name"), {"cands": [], "declared_in": f})
    fq_of = {cf: cls for cls, (_, cf) in by_class.items()}
    parents = {}
    for cls, (table, cf) in by_class.items():
        ns, uses, classes = php_header(repo.read(cf))
        ext = next((e for _, c, e in classes if c == cls.rsplit("\\", 1)[-1] and e), None)
        if ext:
            parent = resolve(ext, ns, uses)
            parents[cls] = parent
            if parent in by_class:
                derived[cf] = by_class[parent][1]
    shadow = sorted({by_class[p][0] for c, p in parents.items()
                     if p in by_class and by_class[p][0] != by_class[c][0]
                     and len(tables[by_class[p][0]]["cands"]) == 1})
    caveats.append(
        "Every mapping is a Doctrine mapped-superclass: the framework turns a class into an entity "
        "only when the resource configuration registers it. The list takes every table attribute "
        "literally. %d listed tables belong to a class that is the parent of another mapped class "
        "with a different table and may not exist in the assembled application: %s."
        % (len(shadow), ", ".join(shadow)))
    caveats.append("The mapping file sits in a Bundle module and the model class in a Component "
                   "module; the owner is the module of the model class file (G-3 step 3).")
    del fq_of
    return tables, sorted(evidence), derived


def read_shopware(repo, cfg, caveats):
    tables, evidence, pending, names, skipped = {}, [], [], {}, []
    for f in repo.php_files():
        src = repo.read(f)
        m = re.search(r"^#\[Entity\(\s*'(\w+)'", src, re.M)
        if m:  # attribute entity: the entity class itself is the declaration
            tables.setdefault(m.group(1), {"cands": [], "declared_in": None})["cands"].append(f)
            evidence.append(f)
            if re.search(r"^\s*#\[Translations\b", src, re.M):
                # the compiler derives <entity>_translation; no class declares it
                tables.setdefault(m.group(1) + "_translation", {"cands": [], "declared_in": f})
            continue
        for mods, cls, ext in CLASS_RE.findall(src):
            if ext.rsplit("\\", 1)[-1] not in cfg["definition_bases"]:
                continue
            if "abstract" in mods:
                continue
            lit = re.search(r"const\s+ENTITY_NAME\s*=\s*'(\w+)'\s*;", src)
            ref = re.search(r"const\s+ENTITY_NAME\s*=\s*(\w+)::ENTITY_NAME\s*\.\s*'(\w+)'\s*;", src)
            if lit:
                names.setdefault(cls, set()).add(lit.group(1))
                pending.append((f, lit.group(1), None))
            elif ref:
                pending.append((f, ref.group(2), ref.group(1)))
            else:
                skipped.append(f)
    for f, name, ref in pending:
        if ref:
            base = names.get(ref, set())
            if len(base) != 1:
                sys.exit("cannot resolve ENTITY_NAME reference in " + f)
            name = next(iter(base)) + name
        tables.setdefault(name, {"cands": [], "declared_in": None})["cands"].append(f)
        evidence.append(f)
    caveats.append(
        "%s holds two bootstrap tables (plugin, migration) and is not a schema dump; every other "
        "table is created by a migration, so the table list comes from the mapping declarations. "
        "Tables created only by migrations, with no entity definition, are not in the list."
        % cfg["not_a_dump"])
    caveats.append(
        "%d definition classes carry no literal entity name (runtime-defined custom entities) and "
        "declare no table at the pinned SHA: %s." % (len(skipped), ", ".join(sorted(skipped))))
    caveats.append("Mapping and translation definitions are classes, so join and translation tables "
                   "are owned by the module of their definition file. Translation tables of "
                   "attribute entities have no class and are no-model.")
    return tables, sorted(set(evidence)), {}


INIT_RE = re.compile(r"->_init\(\s*([^,()]+?)\s*(?:,\s*([^,()]*?))?\s*\)", re.S)
CONST_RE = re.compile(r"const\s+(\w+)\s*=\s*['\"](\w+)['\"]")
EAV_RE = re.compile(r"'entity_model'\s*=>\s*([\w\\]+)::class(.*?)(?='entity_model'|\Z)", re.S)


def read_magento(repo, cfg, caveats):
    # 1. Table list: every <table> of every first-party db_schema.xml.
    decl = collections.defaultdict(list)  # table -> [(file, declares primary key)]
    evidence = []
    for f in repo.files:
        if os.path.basename(f) != "db_schema.xml" or repo.excluded(f):
            continue
        evidence.append(f)
        for t in ET.fromstring(repo.read(f).encode("utf-8")).iter("table"):
            pk = any(c.get("{http://www.w3.org/2001/XMLSchema-instance}type") == "primary"
                     for c in t.findall("constraint"))
            decl[t.get("name")].append((f, pk))
    # 2. Model chain. A resource model names its main table with
    #    _init('<table>', '<id field>'); an EAV resource model gets its table from
    #    the 'entity_model' / 'table' pair of a setup class. A model names its
    #    resource model with _init(<Resource>::class); a collection names both
    #    with _init(<Model>::class, <Resource>::class).
    table_res = collections.defaultdict(set)   # table -> resource model classes
    res_model = collections.defaultdict(set)   # resource model class -> model classes
    file_of = {}
    for f in repo.php_files():
        if not f.startswith(("app/code/", "lib/internal/")):
            continue
        src = repo.read(f)
        if "_init(" not in src and "'entity_model'" not in src:
            continue
        ns, uses, classes = php_header(src)
        if not classes:
            continue
        fq = (ns + "\\" if ns else "") + classes[0][1]
        consts = dict(CONST_RE.findall(src))

        def cls_arg(a):
            a = a.strip()
            if a.endswith("::class"):
                return resolve(a[:-7], ns, uses)
            if re.fullmatch(r"['\"]\\{0,2}[A-Z][\w\\]+['\"]", a):
                return a.strip("'\"").replace("\\\\", "\\").lstrip("\\")
            return None

        for m in INIT_RE.finditer(src):
            a, b = m.group(1).strip(), m.group(2)
            if b is None:
                r = cls_arg(a)
                if r:
                    res_model[r].add(fq)
                continue
            lit = re.fullmatch(r"'([a-z0-9_]+)'", a)
            cst = re.fullmatch(r"(?:self|static)::(\w+)", a)
            table = lit.group(1) if lit else consts.get(cst.group(1)) if cst else None
            if table:
                table_res[table].add(fq)
            elif cls_arg(a) and cls_arg(b):
                res_model[cls_arg(b)].add(cls_arg(a))
        for m in EAV_RE.finditer(src):
            t = re.search(r"'table'\s*=>\s*'(\w+)'", m.group(2))
            if t:
                table_res[t.group(1)].add(resolve(m.group(1), ns, uses))
    tables, via_resource = {}, []
    for table, files in decl.items():
        pks = sorted(f for f, pk in files if pk)
        declared_in = pks[0] if pks else sorted(f for f, _ in files)[0]
        models = {class_file(mc, cfg["psr4"], repo.fileset)
                  for rc in table_res.get(table, ()) for mc in res_model.get(rc, ())}
        models.discard(None)
        cands = sorted(models)
        if not cands:
            # No model class is bound: the resource model class is the mapping
            # class that declares the table.
            cands = sorted(c for c in (class_file(rc, cfg["psr4"], repo.fileset)
                                       for rc in table_res.get(table, ())) if c)
            if cands:
                via_resource.append(table)
        tables[table] = {"cands": cands, "declared_in": declared_in}
    file_of.clear()
    cfg["_via_resource"] = set(via_resource)
    cfg["_decl"] = {t: v["declared_in"] for t, v in tables.items()}
    caveats.append(
        "Rule ambiguity (G-3 step 3): a table is declared by a module's db_schema.xml and has no "
        "entity class of its own. The owner is read through the model chain: the model class bound "
        "to the resource model whose main table is the table (_init calls, plus the entity_model and "
        "table pairs of EAV setup classes); where no model class is bound, the resource model class "
        "itself. A table with neither has no class; the declaring db_schema.xml, in declared_in, "
        "is step 3 of the ownership chain (Amendment 8).")
    multi = sorted(t for t, files in decl.items() if len(files) > 1)
    caveats.append(
        "%d tables are declared in more than one db_schema.xml (a second module adds columns): %s. "
        "declared_in is the file that declares the primary key." % (len(multi), ", ".join(multi)))
    caveats.append("The frozen graph of this repository was sampled; the table list is the full schema "
                   "(G-3 step 6).")
    return tables, sorted(evidence), {}


READERS = {"eloquent": read_eloquent, "doctrine-xml": read_doctrine_xml,
           "shopware-dal": read_shopware, "magento-declarative": read_magento}


# ---------------------------------------------------------------- G-4 shell

_PARSER = None


def php_loc(src):
    """Non-blank, non-comment lines. Comments come from the PHP syntax tree."""
    global _PARSER
    if _PARSER is None:
        from tree_sitter_language_pack import get_parser
        _PARSER = get_parser("php")
    data = bytearray(src.encode("utf-8"))
    stack = [_PARSER.parse(bytes(data)).root_node]
    while stack:
        n = stack.pop()
        if n.type == "comment":
            for i in range(n.start_byte, n.end_byte):
                if data[i] not in (10, 13):
                    data[i] = 32
        else:
            stack.extend(n.children)
    return sum(1 for line in data.decode("utf-8", "replace").splitlines() if line.strip())


def match_any(path, globs):
    # fnmatch lets * cross a directory separator, so each glob covers its subtree
    return any(fnmatch.fnmatch(path, g) for g in globs)


def app_shell(repo, cfg, caveats):
    # the designated location decides (Amendment 2), not module membership
    globs = cfg.get("shell_globs", SHELL_GLOBS)
    paths = [f for f in repo.files if match_any(f, globs) and not TEST_SEGMENT.search(f)
             and f.endswith(".php")]
    loc = sum(php_loc(repo.read(f)) for f in paths)
    analogs = [f for f in repo.files for g in cfg["shell_analogs"] if fnmatch.fnmatch(f, g)]
    analogs = sorted(set(analogs) - set(paths))
    note = ("Locations of the rulebook row '%s', anchored at the repository root; PHP files only."
            % ("Magento" if "shell_globs" in cfg else "Laravel and Symfony"))
    inside = [f for f in paths if repo.in_named_module(f)]
    if inside:
        note += " %d of the shell files sit inside a named module (counted)." % len(inside)
    if analogs:
        a_loc = sum(php_loc(repo.read(f)) for f in analogs)
        note += (" Not counted, outside the designated locations: %d composition files, %d lines of "
                 "code (%s)." % (len(analogs), a_loc, ", ".join(analogs)))
    dirs = sorted({g.split("*")[0] for g in globs if "*" in g})
    other = [f for f in repo.files if f.startswith(tuple(dirs)) and not f.endswith(".php")]
    if other:
        note += (" %d files of other types at these locations (YAML, XML, keys) are not code files "
                 "and are not counted." % len(other))
    if cfg.get("shell_caveat"):
        caveats.append(cfg["shell_caveat"])
    if not paths:
        note += " No shell code file at the designated locations: no-composition-root."
    return {"exists": bool(paths), "paths": paths, "code_files": len(paths), "loc": loc, "note": note}


# ---------------------------------------------------------------- main

def gate(name):
    cfg = dict(ADAPTERS[name])
    repo = Repo(name, cfg.get("git_only", False))
    caveats = []
    if not repo.head_verified:
        caveats.append("The clone HEAD differs from the pinned SHA; the pinned tree was read with git show.")
    if repo.git_only:
        caveats.append("Calibration reference: the SHA is the one in the frozen metrics.json, and every "
                       "file was read with git show at that SHA, not from the working tree.")
    raw, evidence, derived = READERS[cfg["kind"]](repo, cfg, caveats)
    excluded = sorted(t for t in raw if t in cfg["bookkeeping"])
    creators = creating_files(repo, cfg)
    ties, rows, conflicts = [], [], []
    for table in sorted(raw):
        if table in excluded:
            continue
        info = raw[table]
        decl = info["declared_in"]
        decl_mod = repo.module(decl) if decl else None
        f = pick(info["cands"], repo, ties, table, decl_mod, derived) if info["cands"] else None
        # Amendment 8, step 2: a separate declaration binding the table to its
        # class (Amendment 5). Step 3, sources in order (Amendment 9): the
        # declarative schema file (db_schema.xml, or the association or
        # translation declaration of a table with no class), then the file that
        # creates the table. No database here uses named schemas.
        mapping = decl if cfg["kind"] == "doctrine-xml" and f else None
        declarative = decl if cfg["kind"] == "magento-declarative" or not f else None
        schema = first_named([declarative, creators.get(table)],
                             lambda p: repo.module(p) not in (None, repo.residual))
        steps = [(b, p, repo.module(p) if p else None) for b, p in
                 (("entity-class", f), ("mapping-declaration", mapping), ("schema-declaration", schema))]
        module, status, basis, others = own(steps, repo.residual)
        row = {"table": table, "model_file": f, "module": module, "status": status, "owner_basis": basis}
        if basis == "mapping-declaration":
            row.update(entity_class_file=f, model_file=mapping)
        if declarative and declarative != schema:
            row["named_in"] = declarative  # passed over: outside every named module
        if schema:
            row["declared_in"], row["declared_in_module"] = schema, steps[2][2]
        conflicts += [{"table": table, "decided_module": module, "other_module": m, "other_basis": b}
                      for m, b in others]
        rows.append(row)
    count = collections.Counter(r["status"] for r in rows)
    total = len(rows)
    owners = collections.Counter(r["module"] for r in rows if r["status"] == "named")
    narrow = [r for r in rows if r["owner_basis"] in ("entity-class", "mapping-declaration")]
    dominant = [m for m, n in owners.items() if 2 * n > count["named"]]
    step3 = [r for r in rows if r.get("declared_in")]
    caveats.append(
        "Ownership chain (Amendment 8): %d of %d tables are owned at step 1 or 2 (narrow reading), %d "
        "more at step 3. Step 3 found a file for %d tables, %d of them in a named module. "
        "owner_conflict_tables has one entry per later step that names another named module, so a "
        "table can appear twice; owner_conflicts counts tables."
        % (len(narrow), total, count["named"] - len(narrow), len(step3),
           sum(1 for r in step3 if r["declared_in_module"] not in (None, repo.residual))))
    if cfg.get("create_globs"):
        caveats.append(
            "Amendment 8 step 3 as read by Amendment 9: the sources are tried in order and a source "
            "whose file is outside every named module is passed over. First, the declarative schema "
            "file; for a table with no class of its own that an association or translation "
            "declaration brings into being (a join table of a mapping file, a derived translation "
            "table of an attribute entity), that declaration's file. Second, the creating file: the "
            "first create since the last drop, followed through renames, replaying %s in that order "
            "and then by file name (Schema::create, drop, rename and CREATE, DROP, RENAME TABLE with "
            "literal names; one table per drop or rename statement; down() bodies are not replayed). "
            "A file the module map excludes is outside every named module. No database in this "
            "ecosystem places tables in named schemas, so the third source never applies. A "
            "declarative file that was passed over is kept in named_in."
            % ", ".join(cfg["create_globs"]))
    if ties:
        caveats.append(
            "Rule ambiguity (G-3 step 3): %d tables have more than one declaring class. Fixed tie "
            "order: a class that extends another candidate, a class not marked @deprecated, a class "
            "in the module of the declaring schema file, the first path. Chosen: %s."
            % (len(ties), "; ".join("%s -> %s (of %d)" % (t, c, len(cs)) for t, cs, c in ties)))
    if cfg["kind"] == "magento-declarative":
        via = [r for r in rows if r["table"] in cfg["_via_resource"]]
        v_named = sum(1 for r in via if r["status"] == "named")
        caveats.append(
            "%d tables are owned through a resource model class with no bound model class (%d of them "
            "in a named module). Read as no class instead, the narrow owned_named would be %d of %d."
            % (len(via), v_named, len(narrow) - v_named, total))
    if repo.residual and repo.residual not in repo.modules:
        caveats.append(
            "Rule ambiguity (common rules): the module map names the residual module '%s' without "
            "globs (everything not matched and not excluded). The matcher returns no module for such "
            "a file, so a class there is recorded as unmapped, not residual." % repo.residual)
    caveats.append("Files matched by an exclude glob of the module map (tests, vendored code) are not "
                   "scanned for declarations.")
    shell = app_shell(repo, cfg, caveats)
    assert total == count["named"] + count["residual"] + count["no-model"] + count["unmapped"]
    for r in rows:
        assert r["model_file"] is None or r["model_file"] in repo.fileset, r
    out = {
        "repo": repo.full_name, "sha": repo.sha, "head_verified": repo.head_verified,
        "table_ownership": {
            "relational_schema": total > 0, "schema_source": cfg["schema_source"],
            "evidence": evidence, "tables_total": total, "owned_named": count["named"],
            "residual": count["residual"], "no_model": count["no-model"],
            "unmapped": count["unmapped"],
            "owned_share": round(count["named"] / total, 4) if total else 0.0,
            "owning_modules": len(owners),
            "owned_named_narrow": len(narrow),
            "owned_share_narrow": round(len(narrow) / total, 4) if total else 0.0,
            "owning_modules_narrow": len({r["module"] for r in narrow}),
            "owner_conflicts": len({c["table"] for c in conflicts}), "owner_conflict_tables": conflicts,
            "dominant_owner": dominant[0] if dominant else None,
            "excluded_bookkeeping": excluded, "tables": rows},
        "app_shell": shell, "script": SCRIPT, "caveats": caveats,
    }
    dest = os.path.join(ROOT, "data", "raw", name, "smells")
    os.makedirs(dest, exist_ok=True)
    with open(os.path.join(dest, "gate.json"), "w") as fh:
        json.dump(out, fh, indent=1)
        fh.write("\n")
    t = out["table_ownership"]
    print("%s tables=%d named=%d residual=%d no_model=%d unmapped=%d share=%.4f owners=%d shell=%s files=%d loc=%d"
          % (name, total, t["owned_named"], t["residual"], t["no_model"], t["unmapped"],
             t["owned_share"], t["owning_modules"], shell["exists"], shell["code_files"], shell["loc"]))


def selftest():
    assert plural_snake("PlaylistFolder") == "playlist_folders"
    assert plural_snake("Category") == "categories"
    assert plural_snake("QueueState") == "queue_states"
    assert php_loc("<?php\n// a\n\n/* b\n c */\n$x = 1; // d\n# e\n#[Attr]\nclass A {}\n$s = '// no';\n") == 5
    assert resolve("Base\\X", "A\\B", {"Base": "C\\D"}) == "C\\D\\X"
    assert resolve("\\Q\\X", "A", {}) == "Q\\X" and resolve("X", "A\\B", {}) == "A\\B\\X"
    assert match_any("config/packages/a.php", SHELL_GLOBS) and not match_any("src/Core/Kernel.php", SHELL_GLOBS)
    assert TEST_SEGMENT.search("a/tests/b.php") and not TEST_SEGMENT.search("config/latest.php")
    m = INIT_RE.search("$this->_init('cms_page', 'page_id');")
    assert m.group(1) == "'cms_page'" and m.group(2) == "'page_id'"
    # Amendment 8: step 3 owns a table whose class is in the residual; an earlier
    # named step stands and the later one is a conflict; no file is no-model.
    e, s3 = ("entity-class", "a.php", "R"), ("schema-declaration", "m.php", "B")
    assert own([e, ("mapping-declaration", None, None), s3], "R") == ("B", "named", "schema-declaration", [])
    assert own([("entity-class", "a.php", "A"), s3], "R") == ("A", "named", "entity-class", [("B", "schema-declaration")])
    assert own([e, ("schema-declaration", "m.php", None)], "R") == ("R", "residual", None, [])
    assert own([("entity-class", None, None)], "R") == (None, "no-model", None, [])
    assert CREATE_RE.search("CREATE TABLE IF NOT EXISTS `cart` (").group(5) == "cart"
    assert CREATE_RE.search("Schema::create('orders', fn").group(2) == "orders"
    assert not CREATE_RE.search("ALTER TABLE `cart` ADD") and not CREATE_RE.search("ALTER TABLE a RENAME COLUMN b TO c")
    # Amendment 9, reading 4: first create since the last drop, through renames
    r = replay([("1", "CREATE TABLE a ("), ("2", "CREATE TABLE a_new (; DROP TABLE a; RENAME TABLE a_new TO a"),
                ("3", "Schema::create('a', fn); function down() { Schema::dropIfExists('a'); }")])
    assert r == {"a": "2"}
    # Amendment 9, readings 1 and 2: the association file of a table with no
    # class comes before the creating migration; a file outside every named
    # module is passed over
    named = lambda p: p.startswith("mod/")
    assert first_named(["mod/X.orm.xml", "mod2/Migration.php"], named) == "mod/X.orm.xml"
    assert first_named(["shared/X.orm.xml", "mod/Migration.php"], named) == "mod/Migration.php"
    assert first_named(["shared/X.orm.xml", "db/Migration.php"], named) == "shared/X.orm.xml"
    assert first_named([None, None], named) is None
    print("selftest ok")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    if sys.argv[1] == "--selftest":
        selftest()
    elif sys.argv[1] in ADAPTERS:
        gate(sys.argv[1])
    else:
        sys.exit("unknown repo: " + sys.argv[1])
