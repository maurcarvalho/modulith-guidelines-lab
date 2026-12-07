#!/usr/bin/env python3
"""Smell study eligibility gates G-3 (table ownership) and G-4 (application
shell) for the Rails repositories of the frozen corpus.

Implements analysis/SMELL-RULEBOOKS.md Part 1 ("Common rules", G-3, G-4).
Structure only: which tables exist, which file declares each table's model
class, which module that file maps to, and which application-shell files exist.
No association, foreign key, query, or write site is read.

Usage:
  python3.13 scripts/smells_gate_rails.py <repo>     # e.g. mastodon
  python3.13 scripts/smells_gate_rails.py railswhey-app <stage>   # e.g. 7D
  python3.13 scripts/smells_gate_rails.py --selftest

Reads workdir/<repo> at the SHA pinned in data/repos.csv (working tree when HEAD
equals the pin, `git show` otherwise) and data/module-maps/<repo>.json. Writes
data/raw/<repo>/smells/gate.json. The staged calibration reference (one pinned
commit per stage in data/raw/railswhey-app/stages.txt, one frozen map per
stage) is always read with `git show` and writes
data/raw/railswhey-app/<stage>/smells/gate.json. Requires tree-sitter-language-pack (ruby
grammar), pinned in scripts/ENVIRONMENT.md.

Table list (G-3 step 2): the schema dump when the repository keeps one, else
the migrations replayed by file name. An ActiveRecord class carries no table
declaration (columns are read from the database at run time), so the "mapping
declarations" source of the rulebook does not exist on Rails; the choice is
recorded in the caveats of every migration-replay repository.

Owner (G-3 step 3): the file that declares the base ActiveRecord class of the
table. Table names follow the Rails conventions: explicit `self.table_name`,
`table_name_prefix` of the enclosing namespace (including the prefix that
`isolate_namespace` installs), nesting inside a model class, pluralization with
the repository's own inflection rules, and single-table inheritance (a subclass
shares the table of its base class and creates no table).

Ownership chain (Amendment 8): step 1 is the class file above. Step 2 (a
separate mapping declaration) does not exist on Rails, where the ActiveRecord
class is itself the binding. Step 3 is the migration that creates the table,
found by replaying the migrations by file name; a schema dump is not read as a
declarative schema file. A join table without a class takes the file of the
`has_and_belongs_to_many` declaration first (Amendment 9).
"""
import csv
import fnmatch
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from smells_gate import frozen_matcher, glob_re  # noqa: E402  (module assignment, Amendment 1)

SCRIPT = "scripts/smells_gate_rails.py"

# --------------------------------------------------------------------------
# Per-repository adapters. Everything repository-specific is stated here.
# --------------------------------------------------------------------------
# schema: ("schema.rb", path) | ("structure.sql", path) | ("migrations", None)
# bookkeeping: tables excluded under G-3 step 2 (migration history, sessions
#   kept by the framework, job-queue internals of a third-party library).
# external_bases: ActiveRecord base classes that live in a third-party gem and
#   that a first-party class subclasses; value = the gem's table. The
#   first-party subclass file is then the declaring file of that table.
# super_aliases: superclass expressions that are method calls with a fixed
#   default, mapped to the constant they return by default.
# table_overrides: first-party class -> table, where a third-party mixin sets
#   the table name outside the class body.
# baseline: SQL script that creates the tables the kept migrations start from
#   (Amendment 8 step 3, "the migration or script that creates the table").
# model_skip: path fragments whose classes are throwaway copies of a model
#   (migration-local classes), never the declaration of record.
GENERIC_BOOKKEEPING = {"schema_migrations", "ar_internal_metadata"}
ADAPTERS = {
    "canvas-lms": {
        "schema": ("migrations", None),
        # inst-jobs (delayed_job fork) queue tables
        "bookkeeping": ["delayed_jobs", "failed_jobs"],
        # switchman (database sharding gem): abstract base and the shard model
        "super_aliases": {"Switchman::UnshardedRecord": "ActiveRecord::Base",
                          "::Switchman::UnshardedRecord": "ActiveRecord::Base"},
        "external_bases": {"Switchman::Shard": "switchman_shards"},
        "model_skip": ["lib/data_fixup/"],
    },
    "discourse": {
        "schema": ("structure.sql", "db/structure.sql"),
        # second migration-history table of the project; job statistics of
        # the mini_scheduler job library
        "bookkeeping": ["schema_migration_details", "scheduler_stats"],
        "model_skip": [],
    },
    "forem": {
        "schema": ("schema.rb", "db/schema.rb"),
        "bookkeeping": [],
        # gem base classes subclassed by first-party models
        "external_bases": {"ActsAsTaggableOn::Tag": "tags"},
        "model_skip": [],
    },
    "gitlabhq": {
        # db/ci_structure.sql and db/sec_structure.sql are symlinks to
        # db/structure.sql; db/init_structure.sql is the historical baseline
        # that the migrations start from, not the schema at the pin.
        "schema": ("structure.sql", "db/structure.sql"),
        "baseline": "db/init_structure.sql",
        "bookkeeping": [],
        # doorkeeper (OAuth provider gem): the gem mixin sets these table names
        # on first-party classes; Doorkeeper::Application stays in the gem
        "table_overrides": {
            "Doorkeeper::AccessGrant": "oauth_access_grants",
            "Doorkeeper::AccessToken": "oauth_access_tokens",
            "Doorkeeper::DeviceAuthorizationGrant::DeviceGrant": "oauth_device_grants"},
        "external_bases": {"Doorkeeper::Application": "oauth_applications"},
        "model_skip": ["lib/gitlab/background_migration/"],
        "notes": ["The clone is the FOSS mirror without the ee/ directory, while "
                  "db/structure.sql carries the tables of the full product; a table whose "
                  "model class is not in this tree is no-model."],
    },
    "mastodon": {
        "schema": ("schema.rb", "db/schema.rb"),
        "bookkeeping": [],
        "model_skip": [],
    },
    "openproject": {
        "schema": ("migrations", None),
        # good_job queue tables; `sessions` is the ActiveRecord session store
        "bookkeeping": ["good_jobs", "good_job_batches", "good_job_executions",
                        "good_job_processes", "good_job_settings", "sessions"],
        # squashed migrations create tables through `Tables::<Name>` classes
        # kept in db/migrate/tables/; table name = underscored class name
        "tables_dsl": True,
        "model_skip": [],
    },
    # Group D staged reference: 28 stages of one application, run as
    # `railswhey-app <stage>`. Pins: data/raw/railswhey-app/stages.txt.
    "railswhey-app": {
        "staged": "railswhey/app",
        # every schema dump under db/ (one per database from stage 7C on)
        "schema": ("schema.rb files", None),
        "bookkeeping": [],
        "model_skip": [],
    },
    "solidus": {
        "schema": ("migrations", None),
        "bookkeeping": [],
        "model_skip": [],
    },
    "spree": {
        "schema": ("migrations", None),
        "bookkeeping": [],
        # models are declared `class X < Spree.base_class`; the method returns
        # Spree::Base unless the adopter overrides it (spree/core/lib/spree/core.rb)
        "super_aliases": {"Spree.base_class": "Spree::Base"},
        "model_skip": [],
    },
}

# Paths never read as first-party, non-test code (model scan, migration
# replay, shell search).
TEST_SEGMENTS = {"spec", "test", "tests", "features", "qa", "testing_support",
                 "spec_canvas", "__tests__", "fixtures"}
THIRD_PARTY_SEGMENTS = {"vendor", "node_modules"}

AR_ROOT = "ActiveRecord::Base"
# table_name_prefix that the Rails framework engines install on their own
# namespaces (a first-party class may be declared inside them)
FRAMEWORK_PREFIXES = {"ActionText": "action_text_", "ActiveStorage": "active_storage_",
                      "ActionMailbox": "action_mailbox_"}


def is_test_or_vendor(path):
    segs = set(path.split("/")[:-1])
    return bool(segs & TEST_SEGMENTS) or bool(segs & THIRD_PARTY_SEGMENTS) \
        or path.endswith("_spec.rb")


# --------------------------------------------------------------------------
# ActiveSupport inflector (default English rules + repository rules)
# --------------------------------------------------------------------------
PLURALS = [  # defined order; applied last-defined first
    (r"$", "s"), (r"s$", "s"), (r"^(ax|test)is$", r"\1es"),
    (r"(octop|vir)us$", r"\1i"), (r"(octop|vir)i$", r"\1i"),
    (r"(alias|status)$", r"\1es"), (r"(bu)s$", r"\1ses"),
    (r"(buffal|tomat)o$", r"\1oes"), (r"([ti])um$", r"\1a"),
    (r"([ti])a$", r"\1a"), (r"sis$", "ses"),
    (r"(?:([^f])fe|([lr])f)$", r"\1\2ves"), (r"(hive)$", r"\1s"),
    (r"([^aeiouy]|qu)y$", r"\1ies"), (r"(x|ch|ss|sh)$", r"\1es"),
    (r"(matr|vert|ind)(?:ix|ex)$", r"\1ices"), (r"^(m|l)ouse$", r"\1ice"),
    (r"^(m|l)ice$", r"\1ice"), (r"^(ox)$", r"\1en"), (r"^(oxen)$", r"\1"),
    (r"(quiz)$", r"\1zes"),
]
SINGULARS = [
    (r"s$", ""), (r"(ss)$", r"\1"), (r"(n)ews$", r"\1ews"),
    (r"([ti])a$", r"\1um"),
    (r"((a)naly|(b)a|(d)iagno|(p)arenthe|(p)rogno|(s)ynop|(t)he)(sis|ses)$", r"\1sis"),
    (r"(^analy)(sis|ses)$", r"\1sis"), (r"([^f])ves$", r"\1fe"),
    (r"(hive)s$", r"\1"), (r"(tive)s$", r"\1"), (r"([lr])ves$", r"\1f"),
    (r"([^aeiouy]|qu)ies$", r"\1y"), (r"(s)eries$", r"\1eries"),
    (r"(m)ovies$", r"\1ovie"), (r"(x|ch|ss|sh)es$", r"\1"),
    (r"^(m|l)ice$", r"\1ouse"), (r"(bus)(es)?$", r"\1"), (r"(o)es$", r"\1"),
    (r"(shoe)s$", r"\1"), (r"(cris|test)(is|es)$", r"\1is"),
    (r"^(a)x[ie]s$", r"\1xis"), (r"(octop|vir)(us|i)$", r"\1us"),
    (r"(alias|status)(es)?$", r"\1"), (r"^(ox)en", r"\1"),
    (r"(vert|ind)ices$", r"\1ex"), (r"(matr)ices$", r"\1ix"),
    (r"(quiz)zes$", r"\1"), (r"(database)s$", r"\1"),
]
IRREGULARS = [("person", "people"), ("man", "men"), ("child", "children"),
              ("sex", "sexes"), ("move", "moves"), ("zombie", "zombies")]
UNCOUNTABLES = ["equipment", "information", "rice", "money", "species",
                "series", "fish", "sheep", "jeans", "police"]


class Inflector:
    def __init__(self):
        self.plurals = list(PLURALS)
        self.singulars = list(SINGULARS)
        self.uncountables = list(UNCOUNTABLES)
        self.acronyms = []
        for s, p in IRREGULARS:
            self.irregular(s, p)

    def irregular(self, s, p):
        self.uncountables = [u for u in self.uncountables if u not in (s, p)]
        s0, srest, p0, prest = s[0], s[1:], p[0], p[1:]
        if s0.upper() == p0.upper():
            self.plurals.append((rf"({s0}){re.escape(srest)}$", r"\1" + prest))
            self.plurals.append((rf"({p0}){re.escape(prest)}$", r"\1" + prest))
            self.singulars.append((rf"({s0}){re.escape(srest)}$", r"\1" + srest))
            self.singulars.append((rf"({p0}){re.escape(prest)}$", r"\1" + srest))
        else:
            self.plurals.append((rf"{re.escape(s)}$", p))
            self.plurals.append((rf"{re.escape(p)}$", p))
            self.singulars.append((rf"{re.escape(s)}$", s))
            self.singulars.append((rf"{re.escape(p)}$", s))

    def load_ruby(self, text):
        """Read literal rules from a Ruby inflections file."""
        text = re.sub(r"^\s*#.*$", "", text, flags=re.M)
        for m in re.finditer(r"\.acronym\s*\(?\s*['\"]([^'\"]+)['\"]", text):
            self.acronyms.append(m.group(1))
        for m in re.finditer(
                r"\.irregular\s*\(?\s*['\"]([^'\"]+)['\"]\s*,\s*['\"]([^'\"]+)['\"]", text):
            self.irregular(m.group(1), m.group(2))
        for m in re.finditer(r"\.uncountable\s*\(?\s*%w[\[(]([^\])]*)[\])]", text, flags=re.S):
            self.uncountables += [w.lower() for w in m.group(1).split()]
        for m in re.finditer(r"\.uncountable\s*\(?\s*((?:['\"][^'\"]+['\"]\s*,?\s*)+)", text):
            self.uncountables += [w.lower() for w in re.findall(r"['\"]([^'\"]+)['\"]", m.group(1))]
        for kind, store in (("plural", self.plurals), ("singular", self.singulars)):
            for m in re.finditer(
                    rf"\.{kind}\s*\(?\s*/([^/]+)/i?\s*,\s*['\"]([^'\"]*)['\"]", text):
                store.append((m.group(1), m.group(2)))
            for m in re.finditer(
                    rf"\.{kind}\s*\(?\s*['\"]([^'\"]+)['\"]\s*,\s*['\"]([^'\"]*)['\"]", text):
                store.append((re.escape(m.group(1)) + "$", m.group(2)))

    def _apply(self, word, rules):
        if not word:
            return word
        for u in self.uncountables:
            if re.search(rf"\b{re.escape(u)}\Z", word, flags=re.I):
                return word
        for pat, rep in reversed(rules):
            if re.search(pat, word, flags=re.I):
                return re.sub(pat, rep, word, count=1, flags=re.I)
        return word

    def pluralize(self, word):
        return self._apply(word, self.plurals)

    def singularize(self, word):
        return self._apply(word, self.singulars)

    def underscore(self, name):
        word = name.replace("::", "/")
        if self.acronyms:
            alt = "|".join(re.escape(a) for a in self.acronyms)
            word = re.sub(rf"(?:(?<=([A-Za-z\d]))|\b)({alt})(?=\b|[^a-z])",
                          lambda m: ("_" if m.group(1) else "") + m.group(2).lower(), word)
        word = re.sub(r"(?<=[A-Z])(?=[A-Z][a-z])|(?<=[a-z\d])(?=[A-Z])", "_", word)
        return word.replace("-", "_").lower()


# --------------------------------------------------------------------------
# Repository access at the pinned SHA
# --------------------------------------------------------------------------
class Repo:
    def __init__(self, name, pin=None):
        self.dir = os.path.join("workdir", name)
        if pin:  # staged reference: (full name, SHA); never read from the checkout
            self.full_name, self.sha = pin
        else:
            row = next(r for r in csv.DictReader(open("data/repos.csv"))
                       if r["url"].rstrip("/").removesuffix(".git").split("/")[-1].lower()
                       in (name, {"spree": "spree"}.get(name, name)))
            self.full_name, self.sha = row["name"], row["sha"]
        head = self._git("rev-parse", "HEAD").strip()
        self.head_verified = head == self.sha and not pin
        self.files = self._git("ls-tree", "-r", "--name-only", self.sha).splitlines()
        self.fileset = set(self.files)

    def _git(self, *args):
        return subprocess.run(["git", "-C", self.dir, *args], check=True,
                              capture_output=True).stdout.decode("utf-8", "replace")

    def read(self, path):
        if self.head_verified:
            with open(os.path.join(self.dir, path), "rb") as f:
                return f.read().decode("utf-8", "replace")
        return self._git("show", f"{self.sha}:{path}")


# --------------------------------------------------------------------------
# Ruby syntax-tree helpers
# --------------------------------------------------------------------------
_PARSER = None


def parse(text):
    global _PARSER
    if _PARSER is None:
        from tree_sitter_language_pack import get_parser
        _PARSER = get_parser("ruby")
    return _PARSER.parse(text.encode("utf-8"))


def txt(node):
    return node.text.decode("utf-8", "replace")


def literal(node):
    """String or symbol literal without interpolation -> str, else None."""
    if node is None:
        return None
    if node.type == "simple_symbol":
        return txt(node)[1:]
    if node.type in ("string", "delimited_symbol"):
        parts = [c for c in node.children if c.is_named]
        if all(c.type == "string_content" for c in parts):
            return "".join(txt(c) for c in parts)
    return None


def qualify(name, scopes):
    name = name.replace(" ", "")
    if name.startswith("::"):
        return name[2:]
    return f"{scopes[-1]}::{name}" if scopes else name


class ModelIndex:
    """Class declarations, namespace prefixes and table names of one repo."""

    def __init__(self, inflector, external_bases, super_aliases=()):
        self.inf = inflector
        self.classes = {}       # fqn -> decl dict (first declaration with a superclass)
        self.prefix = {}        # scope fqn -> literal table_name_prefix
        self.isolated = set()   # namespaces passed to isolate_namespace
        self.external = dict(external_bases)
        self.aliases = dict(super_aliases)
        self.known = set()      # every class or module name declared anywhere
        self.overrides = {}     # fqn -> table set by a third-party mixin (adapter)
        self.unresolved_exprs = []
        self.habtm = []         # (file, innermost scope, association, join_table:, class_name:)
        self._table = {}

    # ---- collection -----------------------------------------------------
    def add_file(self, path, text):
        self._walk(parse(text).root_node, [], path)

    def _walk(self, node, scopes, path):
        t = node.type
        if t in ("class", "module") and node.is_named:
            fqn = qualify(txt(node.child_by_field_name("name")), scopes)
            body = node.child_by_field_name("body")
            self.known.add(fqn)
            if t == "class":
                sup = node.child_by_field_name("superclass")
                if sup is not None:
                    sup_txt = txt(sup).lstrip("<").strip()
                    decl = {"file": path, "super": sup_txt, "scopes": list(scopes),
                            "table_expr": None, "abstract": False}
                    self._scan_body(body, decl, fqn)
                    old = self.classes.get(fqn)
                    if old is None or self._rank(path) < self._rank(old["file"]):
                        self.classes[fqn] = decl
            if body is not None:
                for c in body.children:
                    self._walk(c, scopes + [fqn], path)
            return
        if t in ("method", "singleton_method") and scopes:
            if txt(node.child_by_field_name("name")) == "table_name_prefix":
                strings = self._strings(node)
                if len(strings) == 1 and strings[0] is not None:
                    self.prefix.setdefault(scopes[-1], strings[0])
            return
        if t == "call" and node.child_by_field_name("receiver") is None:
            meth = node.child_by_field_name("method")
            args = node.child_by_field_name("arguments")
            if meth is not None and txt(meth) == "isolate_namespace" and args is not None:
                named = [c for c in args.children if c.is_named]
                if named:
                    self.isolated.add(txt(named[0]).lstrip(":"))
            if meth is not None and txt(meth) == "has_and_belongs_to_many" and args is not None:
                named = [c for c in args.children if c.is_named]
                opt = lambda k: (re.search(  # noqa: E731
                    rf":?{k}\s*(?::|=>)\s*:?['\"]?([\w.:]+)", txt(args)) or [None, None])[1]
                self.habtm.append((path, scopes[-1] if scopes else None,
                                   literal(named[0]) if named else None,
                                   opt("join_table"), opt("class_name")))
        for c in node.children:
            self._walk(c, scopes, path)

    @staticmethod
    def _rank(path):
        return (0 if "app/models/" in path else 1, len(path), path)

    def _strings(self, node):
        out = []
        stack = [node]
        while stack:
            n = stack.pop()
            if n.type == "string":
                out.append(literal(n))
            else:
                stack.extend(n.children)
        return out

    def _scan_body(self, body, decl, fqn):
        if body is None:
            return
        for st in body.children:
            if st.type == "identifier" and txt(st) == "primary_abstract_class":
                decl["abstract"] = True
            if st.type != "assignment":
                continue
            left, right = st.child_by_field_name("left"), st.child_by_field_name("right")
            if left is None or left.type != "call" or right is None:
                continue
            recv = left.child_by_field_name("receiver")
            if recv is None or recv.type != "self":
                continue
            attr = txt(left.child_by_field_name("method"))
            if attr == "table_name":
                decl["table_expr"] = right
                decl["table_src"] = txt(right)
            elif attr == "abstract_class" and txt(right) == "true":
                decl["abstract"] = True
            elif attr == "table_name_prefix" and literal(right) is not None:
                self.prefix.setdefault(fqn, literal(right))

    # ---- resolution -----------------------------------------------------
    def resolve_super(self, fqn):
        d = self.classes[fqn]
        s = d["super"].replace(" ", "")
        s = self.aliases.get(s, s)
        if s.startswith("::"):
            cands = [s[2:]]
        else:
            cands = [f"{sc}::{s}" for sc in reversed(d["scopes"])] + [s]
        for c in cands:
            if c == AR_ROOT or c in self.external or (c in self.classes and c != fqn):
                return c
            if c in self.known and c != fqn:
                return None  # constant lookup stops at a class without superclass
        # An engine may leave ApplicationRecord (the framework-generated
        # abstract base) to the host application.
        if cands[-1] == "ApplicationRecord":
            return AR_ROOT
        return None

    def is_ar(self, fqn, seen=()):
        if fqn == AR_ROOT or fqn in self.external:
            return True
        if fqn not in self.classes or fqn in seen:
            return False
        sup = self.resolve_super(fqn)
        return sup is not None and self.is_ar(sup, seen + (fqn,))

    def class_prefix(self, fqn, seen=()):
        """table_name_prefix a class sees through its superclass chain."""
        if fqn in self.prefix:
            return self.prefix[fqn]
        if fqn not in self.classes or fqn in seen:
            return ""
        sup = self.resolve_super(fqn)
        return self.class_prefix(sup, seen + (fqn,)) if sup else ""

    def namespace_prefix(self, ns):
        if ns in self.prefix:
            return self.prefix[ns]
        if ns in FRAMEWORK_PREFIXES:
            return FRAMEWORK_PREFIXES[ns]
        if ns in self.isolated:
            return self.inf.underscore(ns).replace("/", "_") + "_"
        return None

    def full_prefix(self, fqn):
        """ActiveRecord full_table_name_prefix plus the nested-model part."""
        parts = fqn.split("::")
        for i in range(len(parts) - 1, 0, -1):
            parent = "::".join(parts[:i])
            if parent in self.classes and self.is_ar(parent):
                contained = ""
                if i == len(parts) - 1 and not self.classes[parent]["abstract"]:
                    pt = self.table_of(parent)
                    if pt:
                        contained = self.inf.singularize(pt) + "_"
                return self.class_prefix(parent) + contained
            p = self.namespace_prefix(parent)
            if p is not None:
                return p
        return self.class_prefix(fqn)

    def _explicit(self, fqn, node):
        lit = literal(node)
        if lit is not None:
            return lit
        if node.type in ("string", "delimited_symbol"):
            out = ""
            for c in node.children:
                if c.type == "string_content":
                    out += txt(c)
                elif c.type == "interpolation":
                    e = txt(c)[2:-1].strip()
                    if e == "table_name_prefix":
                        out += self.full_prefix(fqn)
                    elif e == "table_name_suffix":
                        out += ""
                    elif e.endswith(".table_name_prefix"):
                        p = self.namespace_prefix(e[:-len(".table_name_prefix")].lstrip(":"))
                        if p is None:
                            return None
                        out += p
                    else:
                        return None
            return out
        return None

    def table_of(self, fqn):
        """(table or None). None = abstract, non-ActiveRecord, or unresolved."""
        if fqn in self._table:
            return self._table[fqn]
        self._table[fqn] = None  # cycle guard
        res = None
        if fqn in self.external:
            res = self.external[fqn]
        elif fqn in self.overrides:
            res = self.overrides[fqn]
        elif fqn in self.classes and self.is_ar(fqn):
            d = self.classes[fqn]
            if d["table_expr"] is not None:
                res = self._explicit(fqn, d["table_expr"])
                if res is None:
                    self.unresolved_exprs.append(f"{d['file']}: {d['table_src']}")
            elif not d["abstract"]:
                sup = self.resolve_super(fqn)
                if self.is_base(fqn):
                    base = self.inf.pluralize(self.inf.underscore(fqn.split("::")[-1]))
                    res = self.full_prefix(fqn) + base
                else:
                    res = self.table_of(sup)
        self._table[fqn] = res
        return res

    def is_base(self, fqn):
        """True when the class declares its own table (not an STI subclass)."""
        d = self.classes[fqn]
        if d["table_expr"] is not None or fqn in self.overrides:
            return True
        sup = self.resolve_super(fqn)
        if sup == AR_ROOT:
            return True
        if sup in self.external:
            return False
        return self.classes[sup]["abstract"]

    def join_tables(self):
        """join table -> sorted files of the has_and_belongs_to_many declarations.
        Name: `join_table:` when given, else the ActiveRecord derivation from the
        tables of the two classes; a declaration that cannot be resolved is skipped."""
        lower = {c.lower(): c for c in self.classes}
        out = {}
        for path, scope, name, jt, cn in self.habtm:
            if jt is None and name and scope in self.classes:
                target = (cn or "".join(w.capitalize() for w in
                                        self.inf.singularize(name).split("_")))
                parts = [] if target.startswith("::") else scope.split("::")
                other = next((lower[c] for c in ("::".join(parts[:i] + [target.lstrip(":")]).lower()
                                                 for i in range(len(parts), -1, -1))
                              if c in lower), None)
                a, b = self.table_of(scope), other and self.table_of(other)
                if a and b:  # ActiveRecord derive_join_table
                    jt = re.sub(r"^(.*[._])(.+)\0\1(.+)", r"\1\2_\3",
                                "\0".join(sorted([a, b]))).replace("\0", "_")
            if jt:
                out.setdefault(jt, set()).add(path)
        return {t: sorted(v) for t, v in out.items()}

    def owners(self):
        """table -> sorted candidate list [(rank, fqn, file)]."""
        out = {}
        for fqn, d in self.classes.items():
            if not self.is_ar(fqn) or d["abstract"] and d["table_expr"] is None:
                continue
            t = self.table_of(fqn)
            if not t:
                continue
            sup = self.resolve_super(fqn)
            if not (self.is_base(fqn) or sup in self.external):
                continue
            rank = (0 if "app/models/" in d["file"] else 1,
                    0 if d["table_expr"] is None else 1, len(d["file"]), d["file"])
            out.setdefault(t, []).append((rank, fqn, d["file"]))
        return {t: sorted(v) for t, v in out.items()}


# --------------------------------------------------------------------------
# Table list
# --------------------------------------------------------------------------
def tables_schema_rb(text):
    return sorted(set(re.findall(r'^\s*create_table\s+"([^"]+)"', text, flags=re.M)))


def tables_structure_sql(text):
    out = set()
    for m in re.finditer(
            r'^CREATE (?:UNLOGGED )?TABLE (?:IF NOT EXISTS )?([\w."]+)', text, flags=re.M):
        name = m.group(1).replace('"', "")
        out.add(name[len("public."):] if name.startswith("public.") else name)
    return sorted(out)


MIG_CALLS = {"create_table", "create_join_table", "rename_table", "drop_table",
             "drop_join_table"}


def migration_ops(root, inflector, tables_dsl):
    """Ordered (op, args) of one migration file; `down` bodies are skipped."""
    ops, dynamic = [], 0

    def walk(node):
        nonlocal dynamic
        t = node.type
        if t in ("method", "singleton_method") and \
                txt(node.child_by_field_name("name")) == "down":
            return
        if t == "call":
            recv = node.child_by_field_name("receiver")
            meth = node.child_by_field_name("method")
            name = txt(meth) if meth is not None else ""
            if recv is not None and name == "down" and node.child_by_field_name("block"):
                return  # reversible { |dir| dir.down { ... } }
            if recv is None and name in MIG_CALLS:
                args = node.child_by_field_name("arguments")
                named = [c for c in args.children if c.is_named] if args else []
                lits = [literal(c) for c in named[:2]]
                if name in ("create_table", "drop_table"):
                    if lits and lits[0]:
                        ops.append((name, lits[0]))
                    else:
                        dynamic += 1
                elif name == "rename_table":
                    if len(lits) == 2 and all(lits):
                        ops.append((name, tuple(lits)))
                    else:
                        dynamic += 1
                else:  # join tables: explicit table_name: or sorted pair
                    explicit = re.search(r"table_name:\s*[:'\"](\w+)", txt(args) if args else "")
                    if explicit:
                        jt = explicit.group(1)
                    elif len(lits) == 2 and all(lits):
                        jt = "_".join(sorted(lits))
                    else:
                        jt = None
                    if jt:
                        ops.append(("create_table" if name.startswith("create") else "drop_table", jt))
                    else:
                        dynamic += 1
        if tables_dsl and t == "scope_resolution":
            m = re.fullmatch(r"(?:::)?Tables::(\w+)", txt(node))
            if m and m.group(1) != "Base":
                ops.append(("create_table", inflector.underscore(m.group(1))))
            return
        for c in node.children:
            walk(c)

    walk(root)
    return ops, dynamic


def tables_migrations(repo, inflector, tables_dsl, dirs="migrate", baseline=None):
    """Replay; `created` = table -> file of its first create since its last drop
    (a rename keeps the creating file). Tables of `baseline` exist before the replay."""
    files = [f for f in repo.files
             if re.search(rf"(^|/)db/{dirs}/\d[^/]*\.rb$", f) and not is_test_or_vendor(f)]
    files.sort(key=lambda f: (os.path.basename(f), f))  # replay by name
    tables, dynamic = set(), 0
    created = {t: baseline for t in tables_structure_sql(repo.read(baseline))} if baseline else {}
    tables |= set(created)
    for f in files:
        ops, dyn = migration_ops(parse(repo.read(f)).root_node, inflector, tables_dsl)
        dynamic += dyn
        for op, arg in ops:
            if op == "create_table":
                tables.add(arg)
                created.setdefault(arg, f)
            elif op == "drop_table":
                tables.discard(arg)
                created.pop(arg, None)
            elif op == "rename_table" and arg[0] in tables:
                tables.discard(arg[0])
                tables.add(arg[1])
                created[arg[1]] = created.pop(arg[0])
    dirs = sorted({os.path.dirname(f) for f in files})
    return sorted(tables), dirs, len(files), dynamic, created


def chain(steps, residual):
    """Ownership chain of Amendment 8. steps = [(basis, file, module)] of the steps
    that found a file, in chain order -> (module, status, owner_basis, conflicts)."""
    status = lambda m: "unmapped" if m is None else "residual" if m == residual else "named"  # noqa: E731
    named = [s for s in steps if status(s[2]) == "named"]
    if named:
        basis, _, mod = named[0]
        return mod, "named", basis, [(m, b) for b, _, m in named[1:] if m != mod]
    if steps:  # no step names a module: status of the earliest step that found a file
        return steps[0][2], status(steps[0][2]), None, []
    return None, "no-model", None, []


# --------------------------------------------------------------------------
# G-4 application shell
# --------------------------------------------------------------------------
def ruby_loc(text):
    n, block = 0, False
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("=begin"):
            block = True
        elif s.startswith("=end"):
            block = False
        elif s and not block and not s.startswith("#"):
            n += 1
    return n


def app_shell(repo, module_of, residual):
    hosts = sorted(f[:-len("config/application.rb")] for f in repo.files
                   if f.endswith("config/application.rb")
                   and (f == "config/application.rb" or f.endswith("/config/application.rb"))
                   and not is_test_or_vendor(f))
    paths, in_named = [], 0
    for h in hosts:
        c = h + "config/"
        for f in repo.files:
            if not f.endswith(".rb") or not f.startswith(c):
                continue
            rel = f[len(c):]
            if rel in ("application.rb", "routes.rb") or \
                    rel.startswith(("routes/", "initializers/", "environments/")):
                # the location decides (Amendment 2); module membership is reported only
                in_named += module_of(f) not in (None, residual)
                paths.append(f)
    paths.sort()
    loc = sum(ruby_loc(repo.read(p)) for p in paths)
    return hosts, paths, loc, in_named


# --------------------------------------------------------------------------
# Staged reference: readings the rulebook leaves open, reported as caveats
# --------------------------------------------------------------------------
def summary(rows, module_of):
    owners = [module_of(r["model_file"]) for r in rows if r["model_file"]]
    named = [m for m in owners if m is not None]
    return (f"tables_total {len(rows)}, owned_named {len(named)}, owned_share "
            f"{round(len(named) / len(rows), 4) if rows else 0.0}, owning_modules {len(set(named))}")


def staged_caveats(repo, mm, module_of, rows, per_file, shell):
    out = []
    residual = mm["residual"]
    # matcher the frozen stage map was measured with (scripts/railswhey_graph.py):
    # path-aware globs, first match, every other in-scope Ruby file is residual
    mods = [(n, [glob_re(g) for g in gs]) for n, gs in mm["modules"].items()]
    scope = [glob_re(g) for g in mm["scope"]]
    excl = [glob_re(g) for g in mm.get("exclude", [])]

    def frozen(path):
        if any(r.match(path) for r in excl) or not any(r.match(path) for r in scope):
            return None
        return next((n for n, rs in mods if any(r.match(path) for r in rs)), residual)

    def named(path):  # named module under the frozen matcher, else None
        return None if frozen(path) == residual else frozen(path)

    rb = [f for f in repo.files if f.endswith(".rb")]
    diff = [f for f in rb if module_of(f) != frozen(f)]
    diff_named = [f for f in diff if module_of(f) != named(f)]
    res_tables = sum(1 for r in rows if r["model_file"] and frozen(r["model_file"]) == residual)
    out.append(
        "Module assignment is the generic matcher of the common rules (exclude globs, then "
        "the first fnmatch glob), because Amendment 1 names three repositories and this "
        "reference is not one of them. The frozen stage map was measured with path-aware "
        f"globs and a residual made of every other Ruby file in scope. Of {len(rb)} Ruby "
        f"files, {len(diff)} get another assignment under that matcher, {len(diff_named)} of "
        f"them a difference in named module; the others are residual there and in no module "
        f"here. {res_tables} tables reported `unmapped` are `residual` under the frozen "
        f"matcher. Table ownership under the frozen matcher: {summary(rows, named)}.")
    if len(per_file) > 1:
        primary = [r for r in rows if r["table"] in per_file.get("db/schema.rb", [])]
        out.append(
            f"{len(per_file)} schema dumps are kept, one per database. G-3 step 2 says \"a "
            "schema dump\" and \"the set of tables at the pinned SHA\"; the table list is the "
            "union of all dumps. Read from db/schema.rb alone (primary database): "
            f"{summary(primary, module_of)}.")
        out.append(
            "A database per bounded context is not read as a named database schema (Amendment "
            "8 step 3 says \"named schemas\"), so the name of the database a table lives in "
            "assigns no owner.")
    engine = sorted(
        f for f in rb if f not in shell and not is_test_or_vendor(f)
        and re.search(r"/config/(routes\.rb$|routes/|initializers/|environments/)", f))
    if engine:
        out.append(
            f"{len(engine)} files sit at the same relative locations inside mountable engines "
            f"({', '.join(engine)}; {sum(ruby_loc(repo.read(f)) for f in engine)} lines of "
            "code). An engine is neither a host nor a dummy application (it has no "
            "config/application.rb), so under the Rails row of G-4 they are not shell.")
    out.append("The frozen map excludes config/** as outside the dependency graph, not as an "
               "example or development-only host, so the shell files under config/ are counted "
               "(Amendment 2).")
    return out


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------
def run(name, stage=None):
    ad = ADAPTERS[name]
    branch = None
    if ad.get("staged"):
        branch, sha = next(ln.split()[:2] for ln in open(f"data/raw/{name}/stages.txt")
                           if ln.split("-")[0] == stage)
        repo = Repo(name, (ad["staged"], sha))
        mm = json.load(open(f"data/module-maps/{name}-{stage}.json"))
        assert mm["stage"] == branch, (mm["stage"], branch)
    else:
        repo = Repo(name)
        mm = json.load(open(f"data/module-maps/{name}.json"))
    modules, excludes, residual = mm["modules"], tuple(mm.get("exclude", [])), mm.get("residual")
    if mm.get("sha") and mm["sha"] != repo.sha:
        raise SystemExit("module map SHA differs from data/repos.csv")
    residual_globs = mm.get("residual_globs", []) if residual not in modules else []
    caveats = []
    if branch:
        caveats.append(f"Staged calibration reference, stage {branch}: every file was read "
                       "with git show at the SHA pinned for the stage.")
    elif not repo.head_verified:
        caveats.append("HEAD of the clone differs from the pinned SHA; every file was read "
                       "with git show at the pinned SHA.")

    # inflection rules of the repository
    inf = Inflector()
    infl_files = sorted(f for f in repo.files if f.endswith(".rb") and "/config/" in "/" + f
                        and "inflections" in os.path.basename(f) and not is_test_or_vendor(f))
    for f in infl_files:
        inf.load_ruby(repo.read(f))

    # model index over first-party, non-test, non-migration Ruby files
    idx = ModelIndex(inf, ad.get("external_bases", {}), ad.get("super_aliases", {}))
    pre = re.compile(r"^\s*(class|module)\s|isolate_namespace", re.M)
    idx.overrides = dict(ad.get("table_overrides", {}))
    for f in repo.files:
        if not f.endswith(".rb") or is_test_or_vendor(f) or re.search(r"(^|/)db/", f) \
                or any(s in f for s in ad["model_skip"]):
            continue
        text = repo.read(f)
        if pre.search(text):
            idx.add_file(f, text)
    owners = idx.owners()
    habtm = idx.join_tables()

    # table list
    kind, src = ad["schema"]
    if kind == "schema.rb":
        tables, evidence, schema_source = tables_schema_rb(repo.read(src)), [src], src
    elif kind == "schema.rb files":
        evidence = sorted(f for f in repo.files if re.fullmatch(r"db/(\w+_)?schema\.rb", f))
        per_file = {f: tables_schema_rb(repo.read(f)) for f in evidence}
        tables, schema_source = sorted(set().union(*per_file.values())), ", ".join(evidence)
        assert len(tables) == sum(map(len, per_file.values())), "table in two schema dumps"
    elif kind == "structure.sql":
        tables, evidence, schema_source = tables_structure_sql(repo.read(src)), [src], src
    else:
        tables, evidence, nfiles, dynamic, created = tables_migrations(
            repo, inf, ad.get("tables_dsl", False))
        schema_source = "migrations replayed by name"
        caveats.append(
            f"No schema dump is kept in the repository. Table list = {nfiles} migration files "
            "replayed in file-name order (create_table, create_join_table, rename_table, "
            "drop_table; `down` bodies skipped). G-3 step 2 lists mapping declarations before "
            "migrations; an ActiveRecord class declares no table (columns are read from the "
            "database at run time), so that source was treated as absent on Rails. Under the "
            "other reading (table list = tables of the model classes) no_model would be 0 by "
            f"construction and tables_total would be {len([t for t in owners])} before "
            "bookkeeping exclusions.")
        if dynamic:
            caveats.append(f"{dynamic} migration calls name the table with a non-literal "
                           "expression and were not replayed.")
        if ad.get("tables_dsl"):
            caveats.append("Squashed migrations create tables through Tables::<Name> classes; "
                           "each reference in a migration file is replayed as a create of the "
                           "underscored class name.")
    relational = bool(tables) or bool(owners)
    if kind == "schema.rb files":
        # creating migrations (step 3), one replay per database: the dump
        # db/<name>_schema.rb goes with db/<name>_migrate (Rails multi-database layout)
        created = {}
        for f, ts in per_file.items():
            made = tables_migrations(repo, inf, False, f[3:-len("schema.rb")] + "migrate")[4]
            created.update({t: made[t] for t in ts if t in made})
    elif kind != "migrations":  # one database: every db/*migrate directory
        created = tables_migrations(repo, inf, False, r"(?:\w+_)?migrate", ad.get("baseline"))[4]

    book = sorted(t for t in tables if t in GENERIC_BOOKKEEPING or t in ad["bookkeeping"])
    tables = [t for t in tables if t not in book]

    module_of = frozen_matcher(name, mm)
    norm = lambda x: re.sub(r"[^a-z0-9]", "", x.lower())  # noqa: E731
    rows, ties, conflicts, narrow = [], 0, [], []
    for t in tables:
        cands = owners.get(t)
        steps, extra = [], {}
        if cands:
            if len({c[2] for c in cands}) > 1:
                ties += 1
            f = cands[0][2]
            # folds in `residual_globs` where the map keeps them apart
            steps.append(("entity-class", f, module_of(f)))
        # step 3 sources in order (Amendment 9): the association declaration of a join
        # table without a class, the creating migration or script, the database schema
        sources = [] if cands else [(f, module_of(f)) for f in habtm.get(t, [])]
        if t in created:
            sources.append((created[t], module_of(created[t])))
        same = [m for m in modules if m != residual and norm(m) == norm(t.split(".")[0])]
        if "." in t and len(same) == 1:
            sources.append(("database schema " + t.split(".")[0], same[0]))
        # a source outside every named module is passed over; it still gives the status
        pick = next((x for x in sources if x[1] not in (None, residual)), sources[:1] and sources[0])
        if pick:
            extra = {"declared_in": pick[0], "declared_in_module": pick[1]}
            steps.append(("schema-declaration", *pick))
        mod, status, basis, other = chain(steps, residual)
        if basis == "schema-declaration" and not cands:  # both sides declare the association
            other += [(m, "schema-declaration") for m in sorted(
                {module_of(f) for f in habtm.get(t, [])} - {None, residual, mod})]
        rows.append({"table": t, "model_file": cands[0][2] if cands else None, "module": mod,
                     "status": status, "owner_basis": basis, **extra})
        conflicts += [{"table": t, "module": mod, "other_module": m, "other_basis": b}
                      for m, b in other]
        if basis == "entity-class":  # narrow reading: steps 1 and 2
            narrow.append(mod)

    count = lambda s: sum(1 for r in rows if r["status"] == s)  # noqa: E731
    total = len(rows)
    named = count("named")
    by_owner = {}
    for r in rows:
        if r["status"] == "named":
            by_owner[r["module"]] = by_owner.get(r["module"], 0) + 1
    owning = len(by_owner)
    dominant = next((m for m in sorted(by_owner) if by_owner[m] * 2 > named), None)
    undeclared = sum(1 for r in rows if "declared_in" not in r)
    caveats.append(
        "Ownership chain (Amendment 8) on Rails. Step 2 does not exist: the ActiveRecord class "
        "is itself the binding of table and class, so the narrow reading is step 1. Step 3 "
        "reads, in order and passing over a file outside every named module (Amendment 9): "
        "for a table without a class, the file of the has_and_belongs_to_many declaration "
        "that names it through `join_table:` or through the ActiveRecord derivation from the "
        "tables of the two classes (the first file in path order; another named module that "
        "declares the same association is listed as a conflict); then "
        "the migration that creates the table: the migrations of every db/*migrate "
        "directory replayed in file-name order (one replay per database where one schema dump "
        "is kept per database), the first create since the last drop, kept through a rename. "
        "A schema dump (db/schema.rb, db/structure.sql) is not read as a "
        "declarative schema file, because Amendment 8 lists a declarative schema file and a "
        "creating migration or script, and the rulebook names a schema dump as another kind "
        "of source. Under the other reading the dump, which sits outside every named module, "
        "would be the declaring file of every table and no migration would be read. "
        f"{sum(1 for r in rows if r.get('declared_in') in habtm.get(r['table'], ()))} tables "
        f"take an association declaration as their file. {undeclared} of {total} tables have "
        "no association declaration and no creating migration found (created by SQL "
        "text or under a non-literal name, or older than the kept migrations) and no database "
        "schema named like exactly one module. A later source of step 3 that names another "
        "module than an earlier source of step 3 is not counted as a conflict. A table that no step assigns takes the status "
        "of the earliest step that found a file, so a table without a class whose creating "
        "migration sits outside every named module is `residual` or `unmapped`, not `no-model`.")

    orphan = sorted(t for t in owners if t not in set(tables) and t not in book)
    caveats.append(
        "Model classes found by a syntax-tree scan of first-party non-test Ruby files outside "
        "db/; table names by Rails conventions. Classes built by metaprogramming "
        "(Class.new, const_set) and table names set outside the class body are invisible.")
    if ties:
        caveats.append(f"{ties} tables have base-class declarations in more than one file; the "
                       "owner is chosen by a fixed order: under app/models/, then conventional "
                       "over explicit table name, then shortest path.")
    if idx.unresolved_exprs:
        caveats.append(f"{len(idx.unresolved_exprs)} classes set table_name with a non-literal "
                       "expression that was not resolved: "
                       + "; ".join(sorted(idx.unresolved_exprs)[:8])
                       + (" ..." if len(idx.unresolved_exprs) > 8 else ""))
    if orphan:
        caveats.append(f"{len(orphan)} model-derived table names are absent from the table list "
                       "(tableless or view-backed classes, classes over tables of another "
                       "database, or naming the conventions do not capture): "
                       + ", ".join(orphan[:12]) + (" ..." if len(orphan) > 12 else ""))
    if kind == "structure.sql":
        part = [r for r in rows if "." in r["table"]]
        if part:
            pn = sum(1 for r in part if r["status"] == "named")
            base_total = total - len(part)
            caveats.append(
                f"{len(part)} tables live outside the default schema (partition children such "
                "as gitlab_partitions_static.*). Each CREATE TABLE of the dump counts as a "
                "table (literal reading of G-3 step 2). Without them: tables_total "
                f"{base_total}, owned_named {named - pn}, owned_share "
                f"{round((named - pn) / base_total, 4) if base_total else 0.0}.")
    caveats.append("Tables of third-party libraries that hold application state (for example "
                   "attachments, tags, OAuth grants) stay in the table list; only migration "
                   "history, framework sessions and job-queue internals are excluded.")
    if residual_globs:
        caveats.append(f"The module map keeps the globs of the residual '{residual}' under "
                       "`residual_globs`, outside `modules`; they were applied after the named "
                       "modules so that its tables are `residual`, not `unmapped`.")
    elif residual and residual not in modules:
        caveats.append(f"The module map names the residual '{residual}' but lists no glob for "
                       "it, so a model file outside the named modules matches no glob and its "
                       "table is `unmapped`, not `residual` (literal reading of G-3 step 3).")
    caveats += ad.get("notes", [])

    hosts, spaths, sloc, in_named = app_shell(repo, module_of, residual)
    if branch:
        caveats += staged_caveats(repo, mm, module_of, rows, per_file, set(spaths))
    note = ("Shell locations of G-4 searched under every directory that holds "
            "config/application.rb outside test and vendor directories: "
            + (", ".join(h or "." for h in hosts) if hosts else "none found") + ".")
    if in_named:
        note += f" {in_named} of the shell files sit inside a named module (counted, Amendment 2)."
    if not spaths:
        note += " No host application ships in the repository (no-composition-root)."

    gate = {
        "repo": repo.full_name, **({"stage": branch} if branch else {}),
        "sha": repo.sha, "head_verified": repo.head_verified,
        "table_ownership": {
            "relational_schema": relational, "schema_source": schema_source,
            "evidence": evidence,
            "tables_total": total, "owned_named": named, "residual": count("residual"),
            "no_model": count("no-model"), "unmapped": count("unmapped"),
            "owned_share": round(named / total, 4) if total else 0.0,
            "owning_modules": owning,
            "owned_named_narrow": len(narrow),
            "owned_share_narrow": round(len(narrow) / total, 4) if total else 0.0,
            "owning_modules_narrow": len(set(narrow)),
            "owner_conflicts": len(conflicts), "owner_conflict_tables": conflicts,
            "dominant_owner": dominant,
            "excluded_bookkeeping": book, "tables": rows},
        "app_shell": {"exists": bool(spaths), "paths": spaths, "code_files": len(spaths),
                      "loc": sloc, "note": note},
        "script": SCRIPT, "caveats": caveats,
    }
    assert total == named + count("residual") + count("no-model") + count("unmapped")
    out = f"data/raw/{name}/{stage}/smells/gate.json" if branch else f"data/raw/{name}/smells/gate.json"
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w") as fh:
        json.dump(gate, fh, indent=1)
        fh.write("\n")
    t = gate["table_ownership"]
    print(json.dumps({k: t[k] for k in ("schema_source", "tables_total", "owned_named",
                                        "residual", "no_model", "unmapped", "owned_share",
                                        "owning_modules", "owned_named_narrow",
                                        "owned_share_narrow", "owning_modules_narrow",
                                        "owner_conflicts", "dominant_owner",
                                        "excluded_bookkeeping")}
                     | {"shell_exists": bool(spaths), "shell_files": len(spaths),
                        "shell_loc": sloc, "inflection_files": infl_files}))


def selftest():
    inf = Inflector()
    for s, p in [("user", "users"), ("category", "categories"), ("status", "statuses"),
                 ("person", "people"), ("address", "addresses"), ("media", "media"),
                 ("series", "series"), ("index", "indices"), ("user_information", "user_informations"),
                 ("tax", "taxes"), ("wolf", "wolves"), ("quiz", "quizzes")]:
        assert inf.pluralize(s) == p, (s, inf.pluralize(s))
    assert inf.singularize("statuses") == "status" and inf.singularize("people") == "person"
    assert inf.underscore("Ci::BuildTraceChunk") == "ci/build_trace_chunk"
    inf.acronyms.append("OAuth")
    assert inf.underscore("OAuthApplication") == "oauth_application"
    idx = ModelIndex(Inflector(), {})
    idx.add_file("lib/shop/engine.rb", "module Shop\n class Engine < Rails::Engine\n  isolate_namespace Shop\n end\nend")
    idx.add_file("app/models/application_record.rb",
                 "class ApplicationRecord < ActiveRecord::Base\n self.abstract_class = true\nend")
    idx.add_file("app/models/ci.rb", "module Ci\n def self.table_name_prefix\n  'ci_'\n end\nend")
    idx.add_file("app/models/ci/build.rb", "module Ci\n class Build < ApplicationRecord\n end\n"
                 " class Bridge < Build\n end\nend\nclass Old < ApplicationRecord\n self.table_name = :legacy\nend")
    idx.add_file("app/models/shop/order.rb", "class Shop::Order < ::ApplicationRecord\n class Line < ApplicationRecord; end\nend")
    idx.add_file("app/services/x.rb", "class Svc < Struct\nend")
    idx.add_file("app/models/ci/base.rb", "module Ci\n class Base\n end\n class Plain < Base\n end\nend\n"
                 "class Base < ApplicationRecord\n self.abstract_class = true\nend")
    own = idx.owners()
    assert set(own) == {"ci_builds", "legacy", "shop_orders", "shop_order_lines"}, own
    idx.add_file("app/models/ci/tag.rb", "module Ci\n class Tag < ApplicationRecord\n"
                 "  has_and_belongs_to_many :builds\n"
                 "  has_and_belongs_to_many :olds, join_table: :x_links, class_name: 'Old'\n end\nend")
    assert idx.join_tables() == {"ci_builds_tags": ["app/models/ci/tag.rb"],
                                 "x_links": ["app/models/ci/tag.rb"]}, idx.join_tables()
    ops, dyn = migration_ops(parse(
        "class M < ActiveRecord::Migration[7.0]\n def up\n  create_table :a do |t| end\n"
        "  rename_table :a, :b\n  create_table name\n end\n def down\n  drop_table :b\n end\nend").root_node,
        Inflector(), False)
    assert ops == [("create_table", "a"), ("rename_table", ("a", "b"))] and dyn == 1, (ops, dyn)
    assert tables_structure_sql('CREATE TABLE public.users (\nCREATE TABLE p.x_01 (\n') == ["p.x_01", "users"]
    assert ruby_loc("# c\n\nx = 1\n=begin\ny\n=end\nz\n") == 2
    assert re.fullmatch(r"db/(\w+_)?schema\.rb", "db/account_schema.rb")
    assert not re.fullmatch(r"db/(\w+_)?schema\.rb", "db/migrate/schema.rb")
    rows = [{"model_file": "app/models/a/x.rb"}, {"model_file": "app/models/y.rb"}, {"model_file": None}]
    assert summary(rows, lambda f: "a" if "/a/" in f else None) == \
        "tables_total 3, owned_named 1, owned_share 0.3333, owning_modules 1"
    # Amendment 8: creating migration through a rename, and the chain
    class Fake:
        src = {"m/db/migrate/1_a.rb": "create_table :a\ncreate_table :gone",
               "db/post_migrate/2_b.rb": "rename_table :a, :b\ndrop_table :gone",
               "db/migrate/3_c.rb": "create_table :b, if_not_exists: true\ncreate_table :c"}
        files, read = list(src), src.get
    assert tables_migrations(Fake, Inflector(), False, r"(?:\w+_)?migrate")[4] == \
        {"b": "m/db/migrate/1_a.rb", "c": "db/migrate/3_c.rb"}
    assert tables_migrations(Fake, Inflector(), False)[0] == ["a", "b", "c", "gone"]
    cls, mig = ("entity-class", "x.rb", "core"), ("schema-declaration", "m/1.rb", "m")
    assert chain([cls, mig], "core") == ("m", "named", "schema-declaration", [])
    assert chain([("entity-class", "x.rb", "n"), mig], "core") == ("n", "named", "entity-class",
                                                                   [("m", "schema-declaration")])
    assert chain([("entity-class", "x.rb", None), ("schema-declaration", "d.rb", "core")],
                 "core") == (None, "unmapped", None, [])
    assert chain([("schema-declaration", "d.rb", "core")], "core") == ("core", "residual", None, [])
    assert chain([], "core") == (None, "no-model", None, [])
    print("selftest ok")


if __name__ == "__main__":
    staged = len(sys.argv) > 1 and bool(ADAPTERS.get(sys.argv[1], {}).get("staged"))
    if len(sys.argv) != 2 + staged or (sys.argv[1] != "--selftest" and sys.argv[1] not in ADAPTERS):
        raise SystemExit(f"usage: python3.13 {SCRIPT} <{'|'.join(ADAPTERS)}> [stage] | --selftest")
    sys.setrecursionlimit(20000)
    selftest() if sys.argv[1] == "--selftest" else run(*sys.argv[1:])
