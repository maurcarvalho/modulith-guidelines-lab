#!/usr/bin/env python3
"""Smell study eligibility gate, Python ecosystem: G-3 table ownership and
G-4 application shell (analysis/SMELL-RULEBOOKS.md, Part 1).

Structure only. The script reads which tables are declared, which file declares
each table's model, which module that file maps to, and which application-shell
files exist. It never resolves the target of a relation, never reads a query or
a write site, and never imports or runs the measured application.

Table list source: the mapping declarations, parsed with the `ast` module.
  - Django: a top-level class whose base chain reaches a Django model base.
    Abstract, proxy, and unmanaged models declare no table. Multi-table
    inheritance children do. A many-to-many field with no `through` argument
    declares an automatic join table, status `no-model`, named
    `<model table>_<field name>` (or the field's `db_table`). A
    `HistoricalRecords()` attribute (third-party history library) declares a
    history table `<app label>_historical<model>` with no model class in the
    repository, status `no-model`.
  - SQLAlchemy: a top-level class with `__tablename__` and no `__abstract__`.

Table owner: the ownership chain of rulebook Amendments 8 and 9. Step 1 is the
module of the model file. Step 2 (a separate mapping declaration) has no form
in this ecosystem. Step 3 tries its sources in order and takes the first that
names a module: for a table with no class of its own, the file of the field
declaration it exists because of (many-to-many field, HistoricalRecords
attribute); then the file that creates the table (the Django migration,
replayed in dependency order through renames, else an Alembic
`op.create_table` call, else a `.sql` file with CREATE TABLE); then a named
database schema.

Usage:
  python3.13 scripts/smells_gate_python.py <repo>     # writes data/raw/<repo>/smells/gate.json
  python3.13 scripts/smells_gate_python.py --selftest
"""
import ast
import csv
import fnmatch
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from smells_gate import frozen_matcher, glob_re  # noqa: E402  (module assignment, Amendment 1)

SCRIPT = "scripts/smells_gate_python.py"

# Test code declares no application state. Models found under these globs are
# counted and reported in caveats, never listed as tables.
TEST_GLOBS = [
    "tests/**", "test/**", "**/tests/**", "**/test/**", "**/tests.py",
    "**/test_*.py", "**/tests_*.py", "**/*_tests.py", "**/conftest.py",
    "**/testing/**", "**/test_utils/**", "**/testapp/**",
]
SKIP_GLOBS = ["**/migrations/**"]  # migration files declare no model class

# External (third-party or framework) classes that are Django model bases.
# All are abstract unless listed in EXTERNAL_CONCRETE; a first-party child is a
# table either way (multi-table inheritance), so the split is informative only.
EXTERNAL_MODEL_BASES = {
    "Model", "AbstractUser", "AbstractBaseUser", "PermissionsMixin",
    "AbstractBaseSession", "MP_Node", "MPTTModel", "ClusterableModel",
    "TimeStampedModel", "PolymorphicModel", "SoftDeletableModel",
}
# Automatic many-to-many tables contributed by external abstract bases.
EXTERNAL_M2M = {
    "PermissionsMixin": ["groups", "user_permissions"],
    "AbstractUser": ["groups", "user_permissions"],
}

# Per-repository adapters. Everything here is a recorded structural decision.
#   extra_test_globs   non-application trees beyond TEST_GLOBS
#   extra_model_bases  external model bases specific to the repository
#   settings_files     files whose INSTALLED_APPS literals name third-party apps
#   shell              candidate shell files: (path or glob, role, evidence)
#   caveats            fixed, repository-specific caveats
ADAPTERS = {
    "datatracker": {
        "extra_test_globs": ["**/factories.py"],
        "extra_model_bases": set(),
        "settings_files": ["ietf/settings.py"],
        "shell": [
            # settings module: ietf/wsgi.py sets DJANGO_SETTINGS_MODULE=ietf.settings
            ("ietf/settings.py", "settings module", "ietf/wsgi.py"),
            # ROOT_URLCONF = 'ietf.urls' in ietf/settings.py
            ("ietf/urls.py", "root URL configuration", "ietf/settings.py"),
            ("ietf/wsgi.py", "wsgi.py", "ietf/settings.py"),
            ("ietf/manage.py", "manage.py", "ietf/manage.py"),
        ],
        "caveats": [
            "Shell: ietf/settings_test.py and ietf/settings_testcrawl.py are test settings "
            "and are not counted; ietf/doc/settings.py is an app-local file inside the doc "
            "module, not the settings module.",
        ],
    },
    "home-assistant": {
        "extra_test_globs": [],
        "extra_model_bases": set(),
        "settings_files": [],
        "shell": [
            # async_setup_hass() builds and returns the HomeAssistant instance
            ("homeassistant/bootstrap.py", "top-level application factory",
             "homeassistant/bootstrap.py"),
        ],
        "caveats": [
            "Shell: not a Django project. The only Python shell location that applies is the "
            "top-level application factory, read as homeassistant/bootstrap.py "
            "(async_setup_hass builds the application object and loads the integrations). "
            "The process entry point homeassistant/__main__.py and homeassistant/runner.py "
            "are not on the Python location list and are not counted; this is a rule "
            "ambiguity. All three files sit in the residual module.",
            "Bookkeeping: the recorder tables schema_changes and migration_changes hold "
            "migration history but are declared by first-party model classes, not by a "
            "framework, so they are kept in the table list.",
            "The frozen graph was sampled; the table list is the full schema (G-3 rule 6).",
        ],
    },
    "posthog": {
        "extra_test_globs": [],
        # abstract models of the third-party OAuth provider app, subclassed in
        # posthog/models/oauth.py
        "extra_model_bases": {"AbstractApplication", "AbstractAccessToken", "AbstractIDToken",
                              "AbstractRefreshToken", "AbstractGrant"},
        "settings_files": ["posthog/settings/web.py"],
        "shell": [
            ("manage.py", "manage.py", "manage.py"),
            # DJANGO_SETTINGS_MODULE=posthog.settings (manage.py); a package
            ("posthog/settings/*.py", "settings package", "manage.py"),
            # ROOT_URLCONF = "posthog.urls" in posthog/settings/web.py
            ("posthog/urls.py", "root URL configuration", "posthog/settings/web.py"),
            ("posthog/wsgi.py", "wsgi.py", "posthog/settings/web.py"),
            ("posthog/asgi.py", "asgi.py", "posthog/asgi.py"),
        ],
        "caveats": [
            "Scope: the table list is the Django mapping declarations (the first source that "
            "exists under G-3 rule 2). Excluded: the ClickHouse column store, whose tables "
            "are DDL text built in Python strings (posthog/clickhouse/, posthog/models/*/sql.py, "
            "products/*/backend/**/sql.py) with no mapping class; and the SQL migrations of "
            "the in-repo satellite services under rust/ and nodejs/, which are outside the "
            "module map scope. Whether the ClickHouse DDL counts as a relational schema for "
            "application state is a rule ambiguity; it has no model file, so every such table "
            "would be no-model.",
        ],
    },
    "wagtail": {
        "extra_test_globs": ["wagtail/project_template/**"],
        # abstract models of the third-party search library, subclassed in
        # wagtail/search/models.py
        "extra_model_bases": {"AbstractIndexEntry", "AbstractSQLiteFTSIndexEntry"},
        "settings_files": [],
        "shell": [],
        "caveats": [
            "Shell: the repository ships a library. No settings module, root URL "
            "configuration, wsgi.py, asgi.py, or manage.py exists outside test code. "
            "wagtail/test/settings.py and wagtail/test/urls.py are test code. "
            "wagtail/project_template/ is a scaffold rendered for the adopter by the start "
            "command (manage.py-tpl, placeholder project_name package); it is read as the "
            "host application left to the adopter and is not counted. wagtail/urls.py is an "
            "includable URL module inside the core module, not a root URL configuration. "
            "Counting the scaffold instead would be a different reading of the rule.",
            "Tables: models under wagtail/test/ and wagtail/project_template/ are test or "
            "scaffold code and are not listed. No production INSTALLED_APPS exists in the "
            "repository, so no third-party app list is derived.",
            "Tables: wagtailsearch_indexentry_fts is declared inside a conditional that is "
            "true only when the SQLite search backend is available; it is listed because the "
            "source declares it.",
        ],
    },
    "zulip": {
        "extra_test_globs": [],
        "extra_model_bases": set(),
        "settings_files": ["zproject/computed_settings.py"],
        "shell": [
            ("manage.py", "manage.py", "manage.py"),
            # DJANGO_SETTINGS_MODULE=zproject.settings (manage.py, zproject/wsgi.py)
            ("zproject/settings.py", "settings module", "manage.py"),
            # ROOT_URLCONF = "zproject.urls" in zproject/computed_settings.py
            ("zproject/urls.py", "root URL configuration", "zproject/computed_settings.py"),
            ("zproject/wsgi.py", "wsgi.py", "zproject/computed_settings.py"),
        ],
        "caveats": [
            "Shell: the settings module is read literally as zproject/settings.py, a short "
            "facade that star-imports sibling modules. The star-import closure is reported in "
            "app_shell.note and is not counted in code_files or loc; this is a rule ambiguity "
            "(module versus the files it is assembled from).",
        ],
    },
}


def git(repo_dir, *args):
    return subprocess.run(["git", "-C", repo_dir, *args], check=True,
                          capture_output=True, text=True, errors="replace").stdout


def any_glob(path, globs):
    return any(fnmatch.fnmatch(path, g) for g in globs)


def match_module_path_aware(path, modules, excludes):
    if any(r.match(path) for r in excludes):
        return None
    for name, regs in modules:
        if any(r.match(path) for r in regs):
            return name
    return None


def dotted(path):
    p = path[:-3]
    if p.endswith("/__init__"):
        p = p[: -len("/__init__")]
    return p.replace("/", ".")


def const_str(node, consts=None):
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if consts and isinstance(node, ast.Name):
        return consts.get(node.id)
    return None


def expr_dotted(node):
    """`a.b.C` -> ['a', 'b', 'C']; subscripts (Generic[T]) are unwrapped."""
    if isinstance(node, ast.Subscript):
        node = node.value
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
        return parts[::-1]
    return None


class Module:
    def __init__(self, path, tree):
        self.path = path
        self.name = dotted(path)
        self.pkg = self.name if path.endswith("/__init__.py") else self.name.rpartition(".")[0]
        self.imports = {}   # local name -> (module, attr or None)
        self.stars = []     # modules star-imported
        self.classes = {}   # class name -> ClassDef
        self.consts = {}    # module-level NAME = "string"
        for node in tree.body:
            self._visit(node)

    def _abs(self, level, mod):
        if not level:
            return mod or ""
        base = self.pkg.split(".") if self.pkg else []
        base = base[: len(base) - (level - 1)] if level > 1 else base
        return ".".join(base + ([mod] if mod else []))

    def _visit(self, node):
        if isinstance(node, ast.ClassDef):
            self.classes[node.name] = node
        elif isinstance(node, ast.Import):
            for a in node.names:
                if a.asname:
                    self.imports[a.asname] = (a.name, None)
                else:
                    root = a.name.split(".")[0]
                    self.imports[root] = (root, None)
        elif isinstance(node, ast.ImportFrom):
            mod = self._abs(node.level, node.module)
            for a in node.names:
                if a.name == "*":
                    self.stars.append(mod)
                else:
                    self.imports[a.asname or a.name] = (mod, a.name)
        elif isinstance(node, ast.Assign) and len(node.targets) == 1 \
                and isinstance(node.targets[0], ast.Name):
            v = const_str(node.value)
            if v is not None:
                self.consts[node.targets[0].id] = v
        elif isinstance(node, (ast.If, ast.Try)):
            # imports and classes guarded by TYPE_CHECKING or try/except
            for sub in node.body + getattr(node, "orelse", []):
                self._visit(sub)


class Index:
    def __init__(self, modules, model_bases):
        self.mods = {m.name: m for m in modules}
        self.model_bases = model_bases
        self._is_model = {}

    def lookup(self, modname, name, depth=0):
        """Resolve `name` in module `modname` to ('int', Module, ClassDef) or
        ('ext', module name, name)."""
        m = self.mods.get(modname)
        if m is None or depth > 12:
            return ("ext", modname, name)
        if name in m.classes:
            return ("int", m, m.classes[name])
        if name in m.imports:
            mod, attr = m.imports[name]
            if attr is None:
                return ("ext", mod, name)
            return self.lookup(mod, attr, depth + 1)
        for star in m.stars:
            r = self.lookup(star, name, depth + 1)
            if r[0] == "int":
                return r
        return ("ext", modname, name)

    def resolve_base(self, m, node):
        parts = expr_dotted(node)
        if not parts:
            return None
        if len(parts) == 1:
            return self.lookup(m.name, parts[0])
        root = parts[0]
        if root in m.imports:
            mod, attr = m.imports[root]
            base = mod if attr is None else (mod + "." + attr if mod else attr)
            return self.lookup(".".join([base] + parts[1:-1]), parts[-1])
        return ("ext", ".".join(parts[:-1]), parts[-1])

    def bases(self, m, cls):
        return [r for r in (self.resolve_base(m, b) for b in cls.bases) if r]

    def is_model(self, m, cls):
        key = (m.name, cls.name)
        if key not in self._is_model:
            self._is_model[key] = False  # cycle guard
            res = False
            for b in self.bases(m, cls):
                if b[0] == "int":
                    res = res or self.is_model(b[1], b[2])
                else:
                    res = res or b[2] in self.model_bases
            self._is_model[key] = res
        return self._is_model[key]


def own_meta(cls):
    for node in cls.body:
        if isinstance(node, ast.ClassDef) and node.name == "Meta":
            return node
    return None


def meta_own_value(cls, key):
    meta = own_meta(cls)
    if meta is None:
        return None
    for node in meta.body:
        if isinstance(node, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == key for t in node.targets):
            return node.value
    return None


def is_abstract(cls):
    v = meta_own_value(cls, "abstract")  # never inherited
    return isinstance(v, ast.Constant) and v.value is True


def meta_value(idx, m, cls, key, depth=0):
    """Meta option as Django sees it: the class's own Meta, else (when the class
    has no Meta or its Meta subclasses a parent Meta) the Meta of an abstract
    parent. Returns (value node, declaring Module) or (None, None)."""
    v = meta_own_value(cls, key)
    if v is not None:
        return v, m
    meta = own_meta(cls)
    if (meta is None or meta.bases) and depth < 12:
        for b in idx.bases(m, cls):
            if b[0] == "int" and is_abstract(b[2]):
                v, vm = meta_value(idx, b[1], b[2], key, depth + 1)
                if v is not None:
                    return v, vm
    return None, None


HISTORY = object()  # marker: the attribute is a HistoricalRecords() declaration


def m2m_fields(idx, m, cls, seen=None):
    """(name, optional db_table, declaring file) of many-to-many fields with no
    `through`, declared on the class or inherited from abstract parents (the
    file is then the parent's; None for an external parent). Only the field
    name and the presence of `through` are read; the target is not."""
    seen = seen if seen is not None else set()
    if (m.name, cls.name) in seen:
        return []
    seen.add((m.name, cls.name))
    out = []
    for node in cls.body:
        target = value = None
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target, value = node.targets[0], node.value
        elif isinstance(node, ast.AnnAssign):
            target, value = node.target, node.value
        if not (isinstance(target, ast.Name) and isinstance(value, ast.Call)):
            continue
        fn = expr_dotted(value.func)
        kws = {k.arg: k.value for k in value.keywords}
        if fn and fn[-1] == "HistoricalRecords":
            out.append((HISTORY, const_str(kws.get("table_name"), m.consts), m.path))
        if not fn or not fn[-1].endswith("ManyToManyField"):
            continue
        if "through" in kws:
            continue
        out.append((target.id, const_str(kws.get("db_table"), m.consts), m.path))
    for b in idx.bases(m, cls):
        if b[0] == "int":
            if is_abstract(b[2]):
                out += m2m_fields(idx, b[1], b[2], seen)
        else:
            out += [(f, None, None) for f in EXTERNAL_M2M.get(b[2], [])]
    return out


def app_configs(modules):
    """AppConfig subclasses: dotted app name -> label."""
    out = {}
    for m in modules:
        for cls in m.classes.values():
            if not any((expr_dotted(b) or [""])[-1].endswith("Config") for b in cls.bases):
                continue
            vals = {}
            for node in cls.body:
                if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
                    vals[node.targets[0].id] = const_str(node.value)
            if vals.get("name"):
                out[vals["name"]] = vals.get("label") or vals["name"].rpartition(".")[2]
    return out


def default_app_label(modname, configs):
    """Label of the app that contains the module: the longest AppConfig name
    that prefixes it; otherwise the package that holds the `models` module."""
    best = None
    for name in configs:
        if (modname == name or modname.startswith(name + ".")) and \
                (best is None or len(name) > len(best)):
            best = name
    if best:
        return configs[best], "appconfig"
    parts = modname.split(".")
    if "models" in parts[1:]:
        return parts[parts.index("models", 1) - 1], "models-package"
    return (parts[-2] if len(parts) > 1 else parts[0]), "parent-package"


def loc_of(text):
    return sum(1 for ln in text.splitlines() if ln.strip() and not ln.strip().startswith("#"))


def installed_app_literals(tree):
    """String literals inside any assignment to a name containing INSTALLED_APPS."""
    out = []
    for node in ast.walk(tree):
        tgt = None
        if isinstance(node, ast.Assign):
            tgt = node.targets[0]
        elif isinstance(node, (ast.AugAssign, ast.AnnAssign)):
            tgt = node.target
        if isinstance(tgt, ast.Name) and "INSTALLED_APPS" in tgt.id and node.value is not None:
            for sub in ast.walk(node.value):
                s = const_str(sub)
                if s and s not in out:
                    out.append(s)
    return out


def star_closure(idx, path):
    """Same-repository modules reached from `path` through star imports."""
    seen, todo = [], [dotted(path)]
    while todo:
        m = idx.mods.get(todo.pop())
        if m is None or m.path in seen:
            continue
        seen.append(m.path)
        todo += m.stars
    return sorted(set(seen) - {path})


CREATE_RE = re.compile(r'CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?([\w."]+)', re.I)
ALEMBIC_RE = re.compile(r'op\.create_table\(\s*[\'"](\w+)[\'"]')


def sql_tables(text):
    """Names after CREATE TABLE, unquoted, without a schema prefix."""
    return [t.replace('"', "").rpartition(".")[2] for t in CREATE_RE.findall(text)]


def op_arg(call, i, kw):
    for k in call.keywords:
        if k.arg == kw:
            return k.value
    return call.args[i] if len(call.args) > i else None


def flat_ops(node, db=True, state=True):
    """Operation calls of a migration in listed order, each with whether it
    touches the database and the model state (SeparateDatabaseAndState)."""
    if isinstance(node, (ast.List, ast.Tuple)):
        for e in node.elts:
            yield from flat_ops(e, db, state)
    elif isinstance(node, ast.BinOp):
        yield from flat_ops(node.left, db, state)
        yield from flat_ops(node.right, db, state)
    elif isinstance(node, ast.Call):
        name = (expr_dotted(node.func) or [""])[-1]
        if name == "SeparateDatabaseAndState":
            yield from flat_ops(op_arg(node, 0, "database_operations"), db, False)
            yield from flat_ops(op_arg(node, 1, "state_operations"), False, state)
        else:
            yield name, node, db, state


def auto_m2m(node):
    """[db_table or None] for a many-to-many field with no `through`, else None."""
    if not isinstance(node, ast.Call):
        return None
    fn = expr_dotted(node.func)
    kws = {k.arg: k.value for k in node.keywords}
    if not fn or not fn[-1].endswith("ManyToManyField") or "through" in kws:
        return None
    return [const_str(kws.get("db_table"))]


def migration_creators(migs, configs):
    """Table name -> path of the Django migration that creates the table
    (rulebook Amendment 8, step 3). `migs` is [(path, ast tree)]. Migrations
    are replayed in dependency order; only create, rename, delete, and table
    name operations are read. A migration with `replaces` stands in for the
    files it replaces, as on a fresh database. A table created in one app and
    adopted by another through a state-only operation keeps its first file."""
    info = {}  # (app label, migration name) -> (path, class attributes)
    for path, tree in migs:
        parts = path[:-3].split("/")
        cls = next((n for n in tree.body
                    if isinstance(n, ast.ClassDef) and n.name == "Migration"), None)
        if cls is None or len(parts) < 3 or parts[-2] != "migrations":
            continue
        attrs = {n.targets[0].id: n.value for n in cls.body
                 if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)}
        info[(configs.get(".".join(parts[:-2])) or parts[-3], parts[-1])] = (path, attrs)

    def pairs(node):
        return [(const_str(e.elts[0]), const_str(e.elts[1])) for e in getattr(node, "elts", [])
                if isinstance(e, ast.Tuple) and len(e.elts) == 2]

    alias = {}
    for mid in sorted(info):
        for old in pairs(info[mid][1].get("replaces")):
            alias[old] = mid
    for old in alias:
        info.pop(old, None)

    def target(dep):
        for _ in range(12):
            dep = alias.get(dep, dep)
        return dep

    deps = {mid: {target(d) for d in pairs(attrs.get("dependencies"))} & info.keys() - {mid}
            for mid, (_, attrs) in info.items()}
    done, order = set(), []
    while deps:
        ready = sorted(m for m in deps if deps[m] <= done) or sorted(deps)[:1]  # cycle: by name
        for m in ready:
            del deps[m]
        done.update(ready)
        order += ready

    # (label, model) -> {"table": explicit name, "file": creating file,
    #                    "m2m": {field: [explicit name, creating file]}}
    models, orphans = {}, {}

    def names(key, obj):
        t = obj["table"] or "_".join(key)
        return [(t, obj["file"])] + [(n or f"{t}_{f}", p) for f, (n, p) in obj["m2m"].items()]

    for mid in order:
        path, attrs = info[mid]
        for name, call, db, state in flat_ops(attrs.get("operations")):
            if name == "RunSQL":
                for sub in ast.walk(op_arg(call, 0, "sql") or ast.Pass()) if db else ():
                    for t in sql_tables(const_str(sub) or ""):
                        orphans.setdefault(t, path)
                continue
            first = "model_name" if name.endswith("Field") else \
                "old_name" if name == "RenameModel" else "name"
            key = (mid[0], (const_str(op_arg(call, 0, first)) or "").lower())
            second = const_str(op_arg(call, 1, "name" if name != "RenameField" else "old_name"))
            if name == "CreateModel":
                opts = op_arg(call, 2, "options")
                o = dict(zip(map(const_str, opts.keys), opts.values)) \
                    if isinstance(opts, ast.Dict) else {}
                real = not any(isinstance(o.get(k), ast.Constant) and o[k].value is v
                               for k, v in (("proxy", True), ("managed", False)))
                obj = {"table": const_str(o.get("db_table")),
                       "file": path if db and real else None, "m2m": {}}
                for e in getattr(op_arg(call, 1, "fields"), "elts", []):
                    if isinstance(e, ast.Tuple) and len(e.elts) == 2 and auto_m2m(e.elts[1]):
                        obj["m2m"][const_str(e.elts[0])] = auto_m2m(e.elts[1]) + [obj["file"]]
                if state:
                    models[key] = obj
                else:
                    orphans.update((t, p) for t, p in names(key, obj) if p)
            elif not state:
                continue
            elif name == "DeleteModel":
                obj = models.pop(key, None)
                if obj and not db:  # the table stays in the database
                    orphans.update((t, p) for t, p in names(key, obj) if p)
            elif key not in models:
                continue
            elif name == "RenameModel":
                models[(mid[0], (const_str(op_arg(call, 1, "new_name")) or "").lower())] = \
                    models.pop(key)
            elif name == "AlterModelTable":
                models[key]["table"] = const_str(op_arg(call, 1, "table"))
            elif name == "AddField" and auto_m2m(op_arg(call, 2, "field")):
                models[key]["m2m"][second] = \
                    auto_m2m(op_arg(call, 2, "field")) + [path if db else None]
            elif name == "RemoveField":
                models[key]["m2m"].pop(second, None)
            elif name == "RenameField" and second in models[key]["m2m"]:
                models[key]["m2m"][const_str(op_arg(call, 2, "new_name"))] = \
                    models[key]["m2m"].pop(second)

    out = dict(orphans)
    for key, obj in models.items():
        out.update((t, p) for t, p in names(key, obj) if p)
    return out


def apply_chain(rows, sources, owner, named):
    """Ownership chain of rulebook Amendments 8 and 9 on rows that carry the
    result of step 1. Step 2 has no form in this ecosystem. `sources` are the
    step 3 sources in order, each a table -> file dict; a named database schema
    is the last source. A source with no file, or a file outside every named
    module, is passed over. Returns the conflict list."""
    def norm(s):
        return re.sub(r"[^a-z0-9]", "", s.lower())

    conflicts = []
    for r in rows:
        r["owner_basis"] = "entity-class" if r["status"] == "named" else None
        files = [src[r["table"]] for src in sources if r["table"] in src]
        found = next((o for o in map(owner, files) if o["status"] == "named"), None)
        decl = next((f for f in files if owner(f)["status"] == "named"), files[0] if files else None)
        if decl:
            r["declared_in"], r["declared_in_module"] = decl, owner(decl)["module"]
        if not found and "." in r["table"]:  # named database schema, no declaring file
            same = [n for n in named if norm(n) == norm(r["table"].split(".")[0])]
            if len(same) == 1:
                found = {"module": same[0], "status": "named"}
        if r["status"] == "named":
            if found and found["module"] != r["module"]:
                conflicts.append({"table": r["table"], "module": r["module"],
                                  "other_module": found["module"],
                                  "other_basis": "schema-declaration"})
        elif found:
            r.update(found, owner_basis="schema-declaration")
        elif r["status"] == "no-model" and files:  # earliest source that found a file
            r.update(owner(files[0]))
    return conflicts


def run(repo):
    cfg = ADAPTERS[repo]
    repo_dir = os.path.join("workdir", repo)
    mm = json.load(open(os.path.join("data", "module-maps", repo + ".json")))
    row = next(r for r in csv.DictReader(open("data/repos.csv"))
               if r["name"] == mm["repo"])
    sha = row["sha"]
    head_verified = (git(repo_dir, "rev-parse", "HEAD").strip() == sha
                     and not git(repo_dir, "status", "--porcelain", "--untracked-files=no").strip())
    files = git(repo_dir, "ls-tree", "-r", "--name-only", sha).splitlines()
    fileset = set(files)

    def read(path):
        if head_verified:
            with open(os.path.join(repo_dir, path), encoding="utf-8", errors="replace") as f:
                return f.read()
        return git(repo_dir, "show", f"{sha}:{path}")

    # Module assignment: the matcher the frozen map was measured with
    # (smells_gate.frozen_matcher). `modules` and `excludes` below feed only the
    # path-aware comparison reported in the caveats.
    modules = dict(mm["modules"])
    residual = mm.get("residual")
    if residual and residual not in modules:
        modules[residual] = mm.get("residual_globs", [])
    excludes = tuple(mm.get("exclude", []))

    module_of = frozen_matcher(repo, mm)

    alt_modules = [(n, [glob_re(g) for g in gs]) for n, gs in modules.items()]
    alt_excludes = [glob_re(g) for g in excludes]

    def module_of_alt(path):
        return match_module_path_aware(path, alt_modules, alt_excludes)

    caveats = list(cfg["caveats"])
    test_globs = TEST_GLOBS + cfg["extra_test_globs"]
    parsed, test_parsed, syntax_errors, syntax_error_models = [], [], [], []
    migs, creators = [], {}  # Amendment 8 step 3: migrations, then table -> creating file
    assoc = {}               # Amendment 9 reading 2: table with no class -> declaring file
    for path in files:
        if not path.endswith(".py"):
            continue
        is_test = any_glob(path, test_globs)
        if any_glob(path, SKIP_GLOBS):
            if not is_test:
                try:
                    migs.append((path, ast.parse(read(path))))
                except SyntaxError:
                    syntax_errors.append(path)
            continue
        text = read(path)
        if not is_test:
            for t in ALEMBIC_RE.findall(text):
                creators.setdefault(t, path)
        # cheap prefilter for test files: only class-bearing files matter
        if is_test and "Model" not in text and "__tablename__" not in text:
            continue
        try:
            mod = Module(path, ast.parse(text))
        except SyntaxError:
            syntax_errors.append(path)
            if "__tablename__" in text or "models.Model" in text:
                syntax_error_models.append(path)
            continue
        (test_parsed if is_test else parsed).append(mod)

    idx = Index(parsed + test_parsed, EXTERNAL_MODEL_BASES | cfg["extra_model_bases"])
    configs = app_configs(parsed)

    tables = {}            # table name -> row
    duplicates = []
    skipped = {"abstract": 0, "proxy": 0, "unmanaged": 0}
    unmanaged_names, dynamic_names, label_fallback = [], [], []
    test_models = 0
    history_tables = []
    orms = set()

    def add(name, model_file, status_module):
        if name in tables:
            duplicates.append(name)
            return
        tables[name] = {"table": name, "model_file": model_file, **status_module}

    def owner(path):
        mod = module_of(path)
        if mod is None:
            return {"module": None, "status": "unmapped"}
        return {"module": mod, "status": "residual" if mod == residual else "named"}

    for m in parsed + test_parsed:
        in_test = m in test_parsed
        for cls in m.classes.values():
            # SQLAlchemy declarative
            tn = None
            sa_abstract = False
            for node in cls.body:
                if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
                    if node.targets[0].id == "__tablename__":
                        tn = const_str(node.value, m.consts) or ast.unparse(node.value)
                    if node.targets[0].id == "__abstract__":
                        sa_abstract = True
            if tn and not sa_abstract:
                if in_test:
                    test_models += 1
                else:
                    orms.add("SQLAlchemy declarative models")
                    add(tn, m.path, owner(m.path))
                continue
            # Django
            if not idx.is_model(m, cls):
                continue
            if is_abstract(cls):
                skipped["abstract"] += 1
                continue
            v, _ = meta_value(idx, m, cls, "proxy")
            if isinstance(v, ast.Constant) and v.value is True:
                skipped["proxy"] += 1
                continue
            if in_test:
                test_models += 1
                continue
            label_node, _ = meta_value(idx, m, cls, "app_label")
            label = const_str(label_node)
            if label is None:
                label, how = default_app_label(m.name, configs)
                if how == "parent-package":
                    label_fallback.append(f"{m.path}:{cls.name}")
            tnode, tmod = meta_value(idx, m, cls, "db_table")
            if tnode is None:
                table = f"{label}_{cls.name.lower()}"
            else:
                table = const_str(tnode, tmod.consts)
                if table is None:
                    table = ast.unparse(tnode)
                    dynamic_names.append(f"{m.path}:{cls.name}")
            v, _ = meta_value(idx, m, cls, "managed")
            if isinstance(v, ast.Constant) and v.value is False:
                skipped["unmanaged"] += 1
                unmanaged_names.append(table)
                continue
            orms.add("Django models")
            add(table, m.path, owner(m.path))
            for field, db_table, declared in m2m_fields(idx, m, cls):
                if field is HISTORY:
                    name = db_table or f"{label}_historical{cls.name.lower()}"
                    history_tables.append(name)
                else:
                    name = db_table or f"{table}_{field}"
                if declared and name not in tables:
                    assoc[name] = declared
                add(name, None, {"module": None, "status": "no-model"})

    rows = sorted(tables.values(), key=lambda r: r["table"])
    count = {s: sum(1 for r in rows if r["status"] == s)
             for s in ("named", "residual", "no-model", "unmapped")}
    total = len(rows)
    assert total == sum(count.values())
    owning = sorted({r["module"] for r in rows if r["status"] == "named"})
    evidence = sorted({r["model_file"] for r in rows if r["model_file"]})
    # `count` and `owning` above are the narrow reading (steps 1 and 2).

    # Step 3 creating file: Django migration, else Alembic, else a .sql file.
    creators = {**creators, **migration_creators(migs, configs)}
    for path in files:
        if path.endswith(".sql") and not any_glob(path, test_globs):
            for t in sql_tables(read(path)):
                creators.setdefault(t, path)
    conflicts = apply_chain(rows, [assoc, creators], owner,
                            [n for n in mm["modules"] if n != residual])
    full = {s: sum(1 for r in rows if r["status"] == s)
            for s in ("named", "residual", "no-model", "unmapped")}
    assert total == sum(full.values())
    by_owner = {}
    for r in rows:
        if r["status"] == "named":
            by_owner[r["module"]] = by_owner.get(r["module"], 0) + 1
    dominant = next((n for n in sorted(by_owner) if by_owner[n] * 2 > full["named"]), None)
    declared = [r for r in rows if r.get("declared_in")]
    if total:
        by_assoc = sum(1 for r in rows if r["owner_basis"] == "schema-declaration"
                       and r.get("declared_in") == assoc.get(r["table"]))
        hist = sum(1 for r in rows if r["owner_basis"] == "schema-declaration"
                   and r["table"] in history_tables)
        made = [creators[r["table"]] for r in rows if r["table"] in creators]
        where = {k: sum(1 for f in made if owner(f)["status"] == k)
                 for k in ("named", "residual", "unmapped")}
        caveats.append(
            "Ownership chain (rulebook Amendments 8 and 9). Step 2 has no form here: the model "
            "class is the mapping declaration. Step 3 tries its sources in order and passes "
            "over a source with no file or a file outside every named module. First source "
            "(Amendment 9 reading 2): a table with no class of its own takes the file of the "
            "field declaration it exists because of, which is the file of the many-to-many "
            "field (the abstract parent's file when the field is inherited; no file when the "
            f"parent is external). This source names the owner of {by_assoc} tables. Rule "
            "ambiguity: a history table derived from a HistoricalRecords() attribute is read "
            f"the same way, as a derived table; {hist} of those tables are history tables. "
            "Second source: the file that creates the table, the Django migration, else an "
            "Alembic op.create_table call, else a .sql file with CREATE TABLE. A creating file "
            f"was found for {len(made)} of {total} tables: {where['named']} in a named module, "
            f"{where['residual']} in the residual, {where['unmapped']} outside every module "
            "under the frozen matcher. A file the frozen map excludes (for example a migrations "
            "directory) is outside every module (reading 5), so this source names no module "
            "for it. Django migrations are replayed statically in dependency order, through "
            "renames; a migration with `replaces` stands in for the files it replaces; "
            "operations built at run time are not seen. Last source: a named database schema, "
            "for a table name with a schema prefix. declared_in is the file of the source that "
            "named the owner, else of the first source that found a file.")

    # The values above use the frozen map's matcher. The path-aware first-match
    # reading is reported for comparison only.
    alt = {"named": 0, "residual": 0, "unmapped": 0}
    alt_owning = set()
    for r in rows:
        if r["model_file"]:
            mod = module_of_alt(r["model_file"])
            key = "unmapped" if mod is None else "residual" if mod == residual else "named"
            alt[key] += 1
            if key == "named":
                alt_owning.add(mod)
    if total:
        same = (alt["named"], alt["residual"], alt["unmapped"], len(alt_owning)) == \
               (count["named"], count["residual"], count["unmapped"], len(owning))
        caveats.append(
            "Glob dialect: module assignment uses the matcher the frozen map was measured with "
            "(rulebook Amendment 1). Under a path-aware first-match reading "
            "of the same globs in the same order (`*` stays in one segment, `**/` spans zero or "
            f"more directories) the narrow-reading values would be owned_named={alt['named']}, "
            f"residual={alt['residual']}, unmapped={alt['unmapped']}, "
            f"owned_share={round(alt['named'] / total, 4)}, owning_modules={len(alt_owning)}"
            + (" (identical)." if same else
               " (different)."))

    # Bookkeeping: third-party apps named in INSTALLED_APPS. Their tables are
    # never in the list because only first-party source is parsed.
    bookkeeping = []
    for sf in cfg["settings_files"]:
        for app in installed_app_literals(ast.parse(read(sf))):
            top = app.split(".")[0]
            if not any(f.startswith(top + "/") for f in fileset):
                bookkeeping.append(f"third-party app: {app}")
    if "Django models" in orms:
        bookkeeping.insert(0, "django_migrations (Django migration history)")

    if total:
        caveats.append(
            f"Model discovery is static (ast): top-level classes only; {skipped['abstract']} "
            f"abstract, {skipped['proxy']} proxy, and {skipped['unmanaged']} unmanaged model "
            f"classes declare no table; {test_models} model classes under test or scaffold "
            "paths are not listed. Models built at run time are not seen. Table names follow "
            "the ORM default convention and are not truncated to the database identifier limit.")
    if unmanaged_names:
        caveats.append("Unmanaged models (no table created by the ORM, not listed): "
                       + ", ".join(sorted(unmanaged_names)) + ".")
    if history_tables:
        caveats.append(f"{len(history_tables)} history tables are generated at run time by a "
                       "third-party history library from a HistoricalRecords() attribute; no "
                       "model class exists in the repository, so they are no-model: "
                       + ", ".join(sorted(history_tables)) + ".")
    if dynamic_names:
        caveats.append("Table name is a non-literal expression, kept as source text: "
                       + ", ".join(dynamic_names) + ".")
    if label_fallback:
        caveats.append(f"{len(label_fallback)} models sit outside any AppConfig or models "
                       "package; their default table prefix is the parent package name: "
                       + ", ".join(label_fallback[:10]) + ".")
    if duplicates:
        caveats.append("Table name declared more than once, first declaration kept: "
                       + ", ".join(sorted(set(duplicates))) + ".")
    if syntax_errors:
        caveats.append(
            f"{len(syntax_errors)} files use syntax newer than the interpreter that runs this "
            "script and were not parsed. Of these, files whose text contains a table "
            "declaration marker (__tablename__ or models.Model): "
            + (", ".join(syntax_error_models) if syntax_error_models else "none") + ".")
    if bookkeeping:
        caveats.append("excluded_bookkeeping lists third-party apps from INSTALLED_APPS, not "
                       "their table names: those tables are declared in packages outside the "
                       "repository.")
    if residual and residual not in mm["modules"]:
        caveats.append("The module map keeps the residual module outside `modules`; its "
                       "residual_globs are matched after every named module.")

    # G-4 application shell
    shell_paths, not_shell, missing, shell_dialect_diff = [], [], [], []
    for pattern, role, _evidence in cfg["shell"]:
        hits = sorted(f for f in files if fnmatch.fnmatch(f, pattern)
                      and (("*" not in pattern) or f.count("/") == pattern.count("/"))
                      and not any_glob(f, test_globs))
        if not hits:
            missing.append(pattern)
        for f in hits:
            mod = module_of(f)
            if (module_of_alt(f) in (None, residual)) != (mod in (None, residual)):
                shell_dialect_diff.append(f)
            if mod is not None and mod != residual:
                not_shell.append((f, role, mod))  # counted; reported with its module
            if f not in shell_paths:
                shell_paths.append(f)
    loc = sum(loc_of(read(f)) for f in shell_paths)
    notes = []
    if not_shell:
        by = {}
        for f, role, mod in not_shell:
            by.setdefault((role, mod), []).append(f)
        notes.append("Shell files inside a named module (counted, rulebook Amendment 2): " + "; ".join(
            f"{role} ({len(fs)} files, {sum(loc_of(read(f)) for f in fs)} loc, e.g. {fs[0]}) "
            f"in module {mod}" for (role, mod), fs in sorted(by.items())) + ".")
    if missing:
        notes.append("Configured shell location absent at the pinned SHA: " + ", ".join(missing) + ".")
    for f in shell_paths:
        closure = [c for c in star_closure(idx, f) if c in fileset]
        if closure:
            notes.append(f"{f} star-imports (not counted): " + ", ".join(
                f"{c} ({loc_of(read(c))} loc)" for c in closure) + ".")
    if shell_dialect_diff:
        notes.append("Shell membership differs under a path-aware glob reading for: "
                     + ", ".join(shell_dialect_diff) + ".")
    if not shell_paths:
        notes.append("No shell code file at the designated locations: no-composition-root.")
    caveats.append("Shell loc counts non-blank lines that do not start with a comment marker; "
                   "docstrings count as code.")

    gate = {
        "repo": mm["repo"], "sha": sha, "head_verified": head_verified,
        "table_ownership": {
            "relational_schema": total > 0,
            "schema_source": ("mapping declarations: " + " + ".join(sorted(orms))) if total else "none",
            "evidence": evidence,
            "tables_total": total, "owned_named": full["named"], "residual": full["residual"],
            "no_model": full["no-model"], "unmapped": full["unmapped"],
            "owned_share": round(full["named"] / total, 4) if total else 0.0,
            "owning_modules": len(by_owner),
            "owned_named_narrow": count["named"],
            "owned_share_narrow": round(count["named"] / total, 4) if total else 0.0,
            "owning_modules_narrow": len(owning),
            "owner_conflicts": len(conflicts), "owner_conflict_tables": conflicts,
            "dominant_owner": dominant,
            "excluded_bookkeeping": bookkeeping,
            "tables": rows,
        },
        "app_shell": {"exists": bool(shell_paths), "paths": shell_paths,
                      "code_files": len(shell_paths), "loc": loc, "note": " ".join(notes)},
        "script": SCRIPT, "caveats": caveats,
    }
    out = os.path.join("data", "raw", repo, "smells", "gate.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w") as f:
        json.dump(gate, f, indent=1)
        f.write("\n")
    t = gate["table_ownership"]
    print(f"{repo}: tables={total} named={t['owned_named']} residual={t['residual']} "
          f"no_model={t['no_model']} unmapped={t['unmapped']} share={t['owned_share']} "
          f"owning_modules={t['owning_modules']} narrow={t['owned_named_narrow']}/"
          f"{t['owning_modules_narrow']} conflicts={t['owner_conflicts']} "
          f"dominant={t['dominant_owner']} shell_files={len(shell_paths)} loc={loc}")


def selftest():
    src = {
        "app/models.py": (
            "from django.db import models\n"
            "from .base import Base\n"
            "T = 'custom'\n"
            "class A(models.Model):\n"
            "    tags = models.ManyToManyField('x')\n"
            "    via = models.ManyToManyField('x', through='B')\n"
            "class B(Base):\n"
            "    class Meta:\n"
            "        db_table = T\n"
            "class P(A):\n"
            "    class Meta:\n"
            "        proxy = True\n"
            "class U(models.Model):\n"
            "    class Meta:\n"
            "        managed = False\n"
            "class Child(A):\n"
            "    pass\n"
            "class NotAModel:\n"
            "    pass\n"),
        "app/base.py": (
            "from django.db import models\n"
            "class Base(models.Model):\n"
            "    m = models.ManyToManyField('x')\n"
            "    class Meta:\n"
            "        abstract = True\n"),
    }
    mods = [Module(p, ast.parse(s)) for p, s in src.items()]
    idx = Index(mods, EXTERNAL_MODEL_BASES)
    m = idx.mods["app.models"]
    c = m.classes
    assert [n for n in c if idx.is_model(m, c[n])] == ["A", "B", "P", "U", "Child"]
    assert is_abstract(idx.mods["app.base"].classes["Base"]) and not is_abstract(c["B"])
    assert m2m_fields(idx, m, c["A"]) == [("tags", None, "app/models.py")]
    assert m2m_fields(idx, m, c["B"]) == [("m", None, "app/base.py")]  # declared by the parent
    h = Module("h/models.py", ast.parse("class H(models.Model):\n    history = HistoricalRecords()\n"))
    assert m2m_fields(Index([h], EXTERNAL_MODEL_BASES), h, h.classes["H"]) == [(HISTORY, None, "h/models.py")]
    assert glob_re("a/**/*.py").match("a/x.py") and not fnmatch.fnmatch("a/x.py", "a/**/*.py")
    assert not glob_re("a/*.py").match("a/b/x.py") and fnmatch.fnmatch("a/b/x.py", "a/*.py")
    node, mod = meta_value(idx, m, c["B"], "db_table")
    assert const_str(node, mod.consts) == "custom"
    assert meta_value(idx, m, c["P"], "proxy")[0].value is True
    assert meta_value(idx, m, c["U"], "managed")[0].value is False
    assert default_app_label("app.models", {}) == ("app", "models-package")
    assert default_app_label("a.b.models.x", {"a.b": "lbl"}) == ("lbl", "appconfig")
    assert loc_of("# c\n\nx = 1\n  # d\ny = 2\n") == 2
    # Amendment 8 step 3: creating migration, rename, state-only adoption, chain
    mig = {
        "shop/migrations/0002_rename.py": (
            "class Migration(migrations.Migration):\n"
            "    dependencies = [('shop', '0001_initial')]\n"
            "    operations = [migrations.RenameModel(old_name='Order', new_name='Purchase'),\n"
            "        migrations.AlterField('purchase', 'x', models.IntegerField())]\n"),
        "shop/migrations/0001_initial.py": (
            "class Migration(migrations.Migration):\n"
            "    dependencies = []\n"
            "    operations = [migrations.CreateModel(name='Order', fields=[\n"
            "        ('tags', models.ManyToManyField(to='x')),\n"
            "        ('via', models.ManyToManyField(to='x', through='shop.B'))]),\n"
            "        migrations.RunSQL('CREATE TABLE IF NOT EXISTS \"raw_t\" (id int)')]\n"),
        "shop/migrations/0003_adopt.py": (
            "class Migration(migrations.Migration):\n"
            "    dependencies = [('shop', '0002_rename'), ('legacy', '0002_drop')]\n"
            "    operations = [migrations.SeparateDatabaseAndState(state_operations=[\n"
            "        migrations.CreateModel(name='Item', fields=[],\n"
            "                               options={'db_table': 'legacy_item'})])]\n"),
        "legacy/migrations/0001_initial.py": (
            "class Migration(migrations.Migration):\n"
            "    operations = [migrations.CreateModel('Item', []),\n"
            "                  migrations.CreateModel('Gone', [])]\n"),
        "legacy/migrations/0002_drop.py": (
            "class Migration(migrations.Migration):\n"
            "    dependencies = [('legacy', '0001_initial')]\n"
            "    operations = [migrations.DeleteModel('Gone'),\n"
            "        migrations.SeparateDatabaseAndState(\n"
            "            state_operations=[migrations.DeleteModel('Item')])]\n"),
    }
    made = migration_creators([(p, ast.parse(t)) for p, t in mig.items()], {})
    assert made == {
        "shop_purchase": "shop/migrations/0001_initial.py",
        "shop_purchase_tags": "shop/migrations/0001_initial.py",
        "raw_t": "shop/migrations/0001_initial.py",
        "legacy_item": "legacy/migrations/0001_initial.py"}, made

    def own(path):
        mod = {"shop": "shop", "legacy": "legacy", "core": "rest"}.get(path.split("/")[0])
        return {"module": mod, "status": "unmapped" if mod is None
                else "residual" if mod == "rest" else "named"}
    rows = [
        {"table": "shop_purchase", **own("core/models.py")},        # residual, step 3 names shop
        {"table": "shop_purchase_tags", "module": None, "status": "no-model"},
        {"table": "legacy_item", **own("shop/models.py")},          # conflict, step 1 stands
        {"table": "raw_t", "module": None, "status": "no-model"},
        {"table": "x_y", "module": None, "status": "no-model"},     # creating file unmapped
        {"table": "nothing", "module": None, "status": "no-model"},
        {"table": "le-gacy.z", "module": None, "status": "no-model"},  # named database schema
    ]
    made["x_y"] = "vendor/migrations/0001_initial.py"
    rows += [
        {"table": "a_tags", "module": None, "status": "no-model"},   # reading 2: field file first
        {"table": "b_tags", "module": None, "status": "no-model"},   # reading 1: passed over
        {"table": "ve.c", "module": None, "status": "no-model"},     # file outside, no schema match
    ]
    made.update({"a_tags": "shop/migrations/0009.py", "b_tags": "shop/migrations/0009.py",
                 "ve.c": "vendor/x.sql"})
    assoc = {"a_tags": "legacy/models.py", "b_tags": "core/models.py"}
    conflicts = apply_chain(rows, [assoc, made], own, ["shop", "legacy"])
    assert [(r["module"], r["status"], r["owner_basis"]) for r in rows] == [
        ("shop", "named", "schema-declaration"), ("shop", "named", "schema-declaration"),
        ("shop", "named", "entity-class"), ("shop", "named", "schema-declaration"),
        (None, "unmapped", None), (None, "no-model", None),
        ("legacy", "named", "schema-declaration"),
        ("legacy", "named", "schema-declaration"), ("shop", "named", "schema-declaration"),
        (None, "unmapped", None)], rows
    assert rows[7]["declared_in"] == "legacy/models.py"
    assert rows[8]["declared_in"] == "shop/migrations/0009.py"
    assert conflicts == [{"table": "legacy_item", "module": "shop", "other_module": "legacy",
                          "other_basis": "schema-declaration"}]
    assert rows[2]["declared_in_module"] == "legacy" and "declared_in" not in rows[5]
    assert sql_tables('create table if not exists public."a_b" (') == ["a_b"]
    print("selftest ok")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    if sys.argv[1] == "--selftest":
        selftest()
    elif sys.argv[1] in ADAPTERS:
        run(sys.argv[1])
    else:
        sys.exit(f"unknown repo {sys.argv[1]}; known: {', '.join(sorted(ADAPTERS))}")
