#!/usr/bin/env python3.13
"""Symbol graph (I2) for four TypeScript/JavaScript repositories: BE1 (symbol
reading) and EV3 (dead public surface).

Definitions: analysis/SMELL-RULEBOOKS.md, Part 3, "I2 Symbol graph, BE1 (symbol
reading), and EV3". Repositories: documenso, ghost, backstage, kibana.

Per repository the script parses every in-scope source file with tree-sitter,
reads its exported declarations, its re-exports, and the names it binds through
import / export-from / require statements, and resolves each cross-module name
to a declaration (re-exporting files followed one level). The public surface is
the convention the frozen api_boundary_ratio of the repository was measured
with (CONVENTION below). Module assignment is scripts/smells_gate.py
frozen_matcher. No type inference, no data flow.

Usage (from the lab root):
  python3.13 scripts/smells_symbols_tsjs_a.py <repo>
  python3.13 scripts/smells_symbols_tsjs_a.py --selftest
  python3.13 scripts/smells_symbols_tsjs_a.py --mutate <src-dir> <dst-dir>

Writes data/raw/<repo>/smells/symbols.json and values_symbols.json.
"""
import csv
import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections import Counter, defaultdict
from multiprocessing import Pool

from tree_sitter import Query, QueryCursor
from tree_sitter_language_pack import get_language, get_parser

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from smells_gate import frozen_matcher  # noqa: E402

PARSER = "tree-sitter 0.26.1 + tree-sitter-language-pack 1.25.2"
GRAMMAR = {".ts": "typescript", ".mts": "typescript", ".cts": "typescript",
           ".tsx": "tsx", ".js": "javascript", ".jsx": "javascript",
           ".mjs": "javascript", ".cjs": "javascript"}
EXTS = [".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".cts"]
# tests, generated and vendored files, on top of each frozen exclude list
NOT_COUNTED = re.compile(
    r"(^|/)(__tests__|__mocks__|__fixtures__|__generated__|generated|"
    r"node_modules|vendor)(/|$)"
    r"|\.(test|spec|stories|mock|gen|generated)\.[cm]?[jt]sx?$")
BUILD = re.compile(r"(^|/)(dist|es|build|built|types|umd)/")
FULL_CHAIN = 12   # depth of the full re-export chain variant

REPOS = {"documenso": "documenso/documenso", "ghost": "TryGhost/Ghost",
         "backstage": "backstage/backstage", "kibana": "elastic/kibana"}
CONVENTION = {
    "documenso": "Bare `@documenso/<pkg>` specifier: the package.json main "
                 "barrel (index.ts) of each workspace package; the two apps "
                 "declare no entry and have an empty surface.",
    "ghost": "Package.json entry files (exports map subpaths with wildcards, "
             "main, module), resolved to source as scripts/ghost_metrics.py "
             "does.",
    "backstage": "Package.json exports-object subpaths when present, else the "
                 "main entry plus the files[] allow-list prefixes "
                 "(scripts/backstage_metrics.py).",
    "kibana": "Module root index file, the public, server and common index "
              "files, and the manifest extraPublicDirs (no exports maps exist).",
}
PLUGIN_API = {
    "documenso": (False, "Every workspace package is private and the "
                  "repository declares no plugin or extension contract."),
    "ghost": (True, "The adapter base packages (packages/adapters/*) and the "
              "kg-* editor packages are published for adapters and "
              "integrations written outside the repository."),
    "backstage": (True, "The packages are published to npm and plugins "
                  "outside the repository build on the plugin API packages "
                  "(backend-plugin-api, frontend-plugin-api)."),
    "kibana": (True, "Plugins declare setup and start contracts in "
               "kibana.jsonc manifests and third-party plugins build on the "
               "core and plugin surfaces."),
}

# ------------------------------------------------------------------ reader ----
_ts = {}
CALLS = """
(call_expression function: (identifier) @f
  arguments: (arguments . (string) @s) (#eq? @f "require")) @c
(call_expression function: (import) arguments: (arguments . (string) @s)) @c
"""
MEMBERS = "(member_expression object: (identifier) @o property: (_) @p)"
MEMBERS_TS = "(nested_type_identifier module: (identifier) @o name: (_) @p)"


def _txt(node):
    return node.text.decode("utf-8", "replace")


def _spec(node):
    return _txt(node)[1:-1]


def _pattern_names(pat):
    """(imported key, local name) pairs of an object pattern."""
    out = []
    for c in pat.named_children:
        if c.type == "shorthand_property_identifier_pattern":
            out.append((_txt(c), _txt(c)))
        elif c.type == "pair_pattern":
            k, v = c.child_by_field_name("key"), c.child_by_field_name("value")
            if k is not None and k.type in ("property_identifier", "identifier"):
                out.append((_txt(k), _txt(v) if v.type == "identifier" else None))
    return out


def _decl_names(node):
    """Names a declaration node introduces."""
    if node.type == "ambient_declaration":
        return [n for c in node.named_children for n in _decl_names(c)]
    if node.type in ("lexical_declaration", "variable_declaration"):
        out = []
        for d in node.named_children:
            if d.type != "variable_declarator":
                continue
            n = d.child_by_field_name("name")
            if n.type == "identifier":
                out.append(_txt(n))
            elif n.type == "object_pattern":
                out += [loc for _, loc in _pattern_names(n) if loc]
        return out
    n = node.child_by_field_name("name")
    return [_txt(n)] if n is not None else []


def read_source(data, ext):
    """One file -> (decl, reexp, refs, anon, has_error).

    decl   exported names declared in the file ('default' for a default export)
    reexp  (exported name or '*', specifier, source name or '*')
    refs   (specifier, name, line, default_fallback): one per name the file
           binds from a specifier; a namespace binding gives one per member
           accessed by name, or name '*' when no member is accessed
    anon   (specifier, line): side-effect and unbound dynamic imports, and
           `export * from`
    """
    name = GRAMMAR[ext]
    if name not in _ts:
        lang = get_language(name)
        _ts[name] = (get_parser(name), Query(lang, CALLS), Query(
            lang, MEMBERS + (MEMBERS_TS if name != "javascript" else "")))
    parser, q_calls, q_members = _ts[name]
    root = parser.parse(data).root_node
    decl, reexp, refs, anon = set(), [], [], []
    bound = {}        # local name -> (specifier, imported name)
    spaces = []       # (local, specifier, line, default_fallback)
    local_exports = []

    for st in root.children:
        line = st.start_point[0] + 1
        if st.type == "import_statement":
            src = st.child_by_field_name("source")
            for c in st.named_children:
                if c.type == "import_require_clause":
                    spaces.append((_txt(c.named_children[0]), _spec(
                        c.child_by_field_name("source")), line, True))
                elif c.type == "import_clause":
                    for k in c.named_children:
                        if k.type == "identifier":
                            bound[_txt(k)] = (_spec(src), "default")
                            refs.append((_spec(src), "default", line, False))
                        elif k.type == "namespace_import":
                            spaces.append((_txt(k.named_children[0]),
                                           _spec(src), line, False))
                        elif k.type == "named_imports":
                            for s in k.named_children:
                                if s.type != "import_specifier":
                                    continue
                                n = _txt(s.child_by_field_name("name"))
                                a = s.child_by_field_name("alias")
                                bound[_txt(a) if a is not None else n] = (
                                    _spec(src), n)
                                refs.append((_spec(src), n, line, False))
            if src is not None and not any(
                    c.type == "import_clause" for c in st.named_children):
                anon.append((_spec(src), line))
        elif st.type == "export_statement":
            src = st.child_by_field_name("source")
            kinds = {c.type for c in st.children}
            d = st.child_by_field_name("declaration")
            if "default" in kinds or "=" in kinds:
                decl.add("default")
            elif d is not None:
                decl.update(_decl_names(d))
            for c in st.named_children:
                if c.type == "namespace_export":       # export * as ns from
                    decl.add(_txt(c.named_children[0]))
                    anon.append((_spec(src), line))
                elif c.type == "export_clause":
                    for s in c.named_children:
                        if s.type != "export_specifier":
                            continue
                        n = _txt(s.child_by_field_name("name"))
                        a = s.child_by_field_name("alias")
                        e = _txt(a) if a is not None else n
                        if src is not None:
                            reexp.append((e, _spec(src), n))
                            refs.append((_spec(src), n, line, False))
                        else:
                            local_exports.append((e, n))
            if src is not None and "*" in kinds and \
                    "namespace_export" not in kinds:
                reexp.append(("*", _spec(src), "*"))
                anon.append((_spec(src), line))
        elif st.type == "expression_statement" and st.named_child_count and \
                st.named_children[0].type == "assignment_expression":
            asg = st.named_children[0]
            left = _txt(asg.child_by_field_name("left"))
            right = asg.child_by_field_name("right")
            if left == "module.exports":
                decl.add("default")
                if right.type == "object":
                    for p in right.named_children:
                        if p.type == "shorthand_property_identifier":
                            decl.add(_txt(p))
                        elif p.type == "pair":
                            k = p.child_by_field_name("key")
                            if k.type == "property_identifier":
                                decl.add(_txt(k))
                elif right.type == "call_expression" and \
                        _txt(right).startswith("require("):
                    m = re.match(r"require\(\s*['\"]([^'\"]+)['\"]\s*\)$",
                                 _txt(right))
                    if m:
                        reexp.append(("*", m.group(1), "*"))
            else:
                m = re.fullmatch(r"(?:module\.)?exports\.([A-Za-z_$][\w$]*)",
                                 left)
                if m:
                    decl.add(m.group(1))

    for _, caps in QueryCursor(q_calls).matches(root):
        call, spec = caps["c"][0], _spec(caps["s"][0])
        line = call.start_point[0] + 1
        is_req = call.child_by_field_name("function").type == "identifier"
        top, p = call, call.parent
        if p is not None and p.type == "await_expression":
            top, p = p, p.parent
        if p is not None and p.type == "variable_declarator" and \
                p.child_by_field_name("value") == top:
            n = p.child_by_field_name("name")
            if n.type == "identifier":
                spaces.append((_txt(n), spec, line, True))
                continue
            if n.type == "object_pattern":
                for key, loc in _pattern_names(n):
                    refs.append((spec, key, line, False))
                    if loc:
                        bound[loc] = (spec, key)
                continue
        if p is not None and p.type == "member_expression" and \
                p.child_by_field_name("object") == top and is_req:
            refs.append((spec, _txt(p.child_by_field_name("property")), line,
                         True))
            continue
        if p is not None and p.type == "assignment_expression" and \
                _txt(p.child_by_field_name("left")) == "module.exports":
            continue                                # read above as a re-export
        anon.append((spec, line))

    for e, n in local_exports:
        if n in bound:                # import {a} from 'x'; export {a}
            reexp.append((e, bound[n][0], bound[n][1]))
        else:
            decl.add(e)

    if spaces:
        members = defaultdict(set)
        locals_ = {s[0] for s in spaces}
        for _, caps in QueryCursor(q_members).matches(root):
            o = _txt(caps["o"][0])
            if o in locals_:
                members[o].add(_txt(caps["p"][0]))
        for loc, spec, line, fallback in spaces:
            if members[loc]:
                refs += [(spec, m, line, fallback) for m in sorted(members[loc])]
            else:
                refs.append((spec, "default" if fallback else "*", line, False))
    return sorted(decl), reexp, refs, anon, root.has_error


_root = None


def _init(root):
    global _root
    _root = root


def _work(rel):
    try:
        data = open(os.path.join(_root, rel), "rb").read()
    except OSError:
        return rel, None
    return rel, read_source(data, os.path.splitext(rel)[1])


# ---------------------------------------------------------------- adapters ----
class Repo:
    """File scope, module assignment, specifier resolution and surface files
    of one repository. `root` is the clone (or a mutated copy of it)."""

    def __init__(self, stem, root, listed_order=False):
        self.stem, self.root, self.listed_order = stem, root, listed_order
        self.map = json.load(open(f"data/module-maps/{stem}.json"))
        self.residual = self.map.get("residual")
        self.named = sorted(m for m in self.map["modules"] if m != self.residual)
        self._match = frozen_matcher(stem, self.map)
        self.files = {}
        for rel in self.listing():
            if os.path.splitext(rel)[1] in GRAMMAR and \
                    not NOT_COUNTED.search(rel) and self.in_scope(rel):
                mod = self.module(rel)
                if mod:
                    self.files[rel] = mod
        self.by_noext = {}
        for rel in sorted(self.files):
            self.by_noext.setdefault(os.path.splitext(rel)[0], rel)
        self.setup()

    def listing(self):
        if os.path.exists(os.path.join(self.root, ".git")):
            return subprocess.run(["git", "-C", self.root, "ls-files"],
                                  capture_output=True, text=True,
                                  check=True).stdout.splitlines()
        out = []
        for d, dirs, names in os.walk(self.root):
            dirs[:] = sorted(x for x in dirs if x not in ("node_modules", ".git"))
            out += [os.path.relpath(os.path.join(d, n), self.root)
                    for n in sorted(names)]
        return out

    def in_scope(self, rel):
        return True

    def module(self, rel):
        return self._match(rel)

    def find(self, path):
        """Extensionless, directory or .js-for-.ts path -> scanned file."""
        if path in self.files:
            return path
        for p in (path, os.path.splitext(path)[0]
                  if path.endswith((".js", ".mjs", ".cjs", ".jsx")) else None):
            if p is None:
                continue
            if p in self.by_noext:
                return self.by_noext[p]
            if p + "/index" in self.by_noext:
                return self.by_noext[p + "/index"]
        return None

    def relative(self, spec, rel):
        path = os.path.normpath(os.path.join(os.path.dirname(rel), spec))
        f = self.find(path)
        return (self.files[f] if f else
                self.module(path) or self.module(path + "/x")), f

    def resolve(self, spec, rel):
        """specifier in file rel -> (module or None, scanned file or None)."""
        if spec.startswith("."):
            return self.relative(spec, rel)
        return self.package(spec, rel)


class Workspace(Repo):
    """npm workspace packages: documenso, ghost, backstage."""
    FILES_ALLOW = False     # files[] prefixes are surface without exports map

    def setup(self):
        # one package per module: the manifest at the root of the module glob
        self.pkgs = {}      # package name -> (dir, manifest)
        for globs in self.map["modules"].values():
            d = globs[0][:-3]
            try:
                man = json.load(open(os.path.join(self.root, d, "package.json")))
            except OSError:
                continue
            if man.get("name"):
                self.pkgs[man["name"]] = (d, man)
        self.names = sorted(self.pkgs, key=len, reverse=True)
        self.mod_pkgs = defaultdict(list)
        for name, (d, _) in sorted(self.pkgs.items()):
            self.mod_pkgs[self.module(d + "/package.json")].append(name)

    def twin(self, d, target):
        """Manifest target -> scanned source file (build output falls back to
        its source twin, as scripts/ghost_metrics.py entry_files)."""
        f = self.find(os.path.normpath(os.path.join(d, target)))
        if f is None and BUILD.search(target):
            base = re.sub(r"\.d\.ts$|\.[cm]?js$", "",
                          BUILD.sub(r"\1src/", target, count=1))
            f = self.find(os.path.normpath(os.path.join(d, base)))
        return f

    @staticmethod
    def pick(v):
        while isinstance(v, dict):
            v = next((v[k] for k in ("source", "import", "require", "default",
                                     "types") if k in v), None)
        return v

    def exports(self, man):
        """Subpath key -> target string, for an exports field of any shape."""
        e = man.get("exports")
        if isinstance(e, dict) and all(k.startswith(".") for k in e):
            return {k: self.pick(v) for k, v in e.items() if self.pick(v)}
        return {".": self.pick(e)} if self.pick(e) else {}

    def entry(self, d, man):
        cands = [self.exports(man).get("."), man.get("main"), man.get("module"),
                 man.get("types")]
        for c in cands:
            f = c and self.twin(d, c)
            if f:
                return f
        return next((f for g in ("src/index", "index", "lib/index")
                     if (f := self.find(os.path.join(d, g)))), None)

    def subpath(self, d, man, sub):
        for key, tgt in self.exports(man).items():
            if key == "./" + sub:
                return self.twin(d, tgt)
            if "*" in key:
                pre, _, post = key[2:].partition("*")
                if sub.startswith(pre) and sub.endswith(post) and \
                        len(sub) >= len(pre) + len(post):
                    return self.twin(d, tgt.replace(
                        "*", sub[len(pre):len(sub) - len(post)]))
        return self.find(os.path.join(d, sub))

    def package(self, spec, rel):
        for name in self.names:
            if spec == name or spec.startswith(name + "/"):
                d, man = self.pkgs[name]
                sub = spec[len(name) + 1:]
                f = self.subpath(d, man, sub) if sub else self.entry(d, man)
                return self.module(d + "/package.json"), f
        return None, None

    def surface_files(self, mod):
        out = set()
        for name in self.mod_pkgs.get(mod, ()):
            d, man = self.pkgs[name]
            out.add(self.entry(d, man))
            mine = [f for f in self.files if f.startswith(d + "/")]
            for key, tgt in self.exports(man).items():
                if "*" not in key:
                    out.add(self.twin(d, tgt))
                    continue
                pats = [os.path.normpath(os.path.join(d, tgt))]
                if BUILD.search(tgt):
                    pats.append(os.path.normpath(os.path.join(d, re.sub(
                        r"\.d\.ts$|\.[cm]?js$", "",
                        BUILD.sub(r"\1src/", tgt, count=1)))))
                out.update(f for f in mine if any(
                    fnmatch.fnmatch(f, p) or
                    fnmatch.fnmatch(os.path.splitext(f)[0], p) for p in pats))
            if self.FILES_ALLOW and not isinstance(man.get("exports"), dict):
                allow = [a.rstrip("/*") for a in man.get("files") or []]
                out.update(f for f in mine if any(
                    f.startswith(d + "/" + a + "/") or f == d + "/" + a
                    for a in allow))
        return sorted(f for f in out if f and self.files.get(f) == mod)

    def spec_of(self, mod):
        return self.mod_pkgs[mod][0] if self.mod_pkgs.get(mod) else None


class Documenso(Workspace):
    def package(self, spec, rel):
        # tsconfig path aliases of the two apps: `~/*` and `@/*`
        for alias, app, base in (("~/", "apps/remix/", "apps/remix/app/"),
                                 ("@/", "apps/openpage-api/", "apps/openpage-api/")):
            if spec.startswith(alias) and rel.startswith(app):
                return self.module(app + "x"), self.find(base + spec[len(alias):])
        return super().package(spec, rel)


class Ghost(Workspace):
    def surface_files(self, mod):
        # non-wildcard entry files come from the frozen census function
        import ghost_metrics as gm
        out = set(super().surface_files(mod))
        for name in self.mod_pkgs.get(mod, ()):
            out.update(f for f in gm.entry_files(self.root, self.pkgs[name][0])
                       if self.files.get(f) == mod)
        return sorted(out)


class Backstage(Workspace):
    FILES_ALLOW = True

    def in_scope(self, rel):
        # scaffolding templates are dropped, as scripts/backstage_metrics.py
        return "/templates/" not in rel


class Kibana(Repo):
    _mod = None

    def listing(self):
        if self._mod is None:      # module() runs before setup()
            self._mod = {}
            self._owner = {g[0][:-3]: m for m, g in self.map["modules"].items()}
        return super().listing()

    def setup(self):
        import kibana_graph as kb
        self.dir = {m: g[0][:-3] for m, g in self.map["modules"].items()}
        self.extra = {}
        for m, d in self.dir.items():
            try:
                man = json.loads(kb.strip_jsonc(open(os.path.join(
                    self.root, d, "kibana.jsonc"), encoding="utf-8").read()))
            except (OSError, ValueError):
                continue
            dirs = (man.get("plugin") or {}).get("extraPublicDirs") or []
            if dirs:
                self.extra[m] = dirs

    def in_scope(self, rel):
        import kibana_graph as kb
        return rel.startswith(("src/", "x-pack/", "packages/")) and \
            not kb.TEST_SEG.search(rel) and not kb.TEST_SUF.search(rel)

    def module(self, rel):
        # 256 module directories sit inside the directory of @kbn/core. The
        # frozen graph gives a file to the deepest module directory that holds
        # it (scripts/kibana_graph.py `owner`); frozen_matcher takes the first
        # glob in listed order and gives all of them to @kbn/core. The frozen
        # graph's rule is the reading of record here, the listed-order rule is
        # kept as a variant. The residual has no globs: every other
        # non-excluded file under the three source roots.
        if rel not in self._mod:
            m = None
            if not any(fnmatch.fnmatch(rel, g) for g in self.map["exclude"]):
                if self.listed_order:
                    m = self._match(rel)
                else:
                    d = os.path.dirname(rel)
                    while d and d not in self._owner:
                        d = os.path.dirname(d)
                    m = self._owner.get(d)
                if m is None and rel.startswith(("src/", "x-pack/", "packages/")):
                    m = self.residual
            self._mod[rel] = m
        return self._mod[rel]

    def package(self, spec, rel):
        if not spec.startswith("@kbn/"):
            return None, None
        mod = "/".join(spec.split("/")[:2])
        if mod not in self.dir:
            return None, None
        return mod, self.find(self.dir[mod] + spec[len(mod):])

    def surface_files(self, mod):
        d = self.dir[mod]
        subs = ["", "public", "server", "common"] + self.extra.get(mod, [])
        return sorted({f for s in subs
                       if (f := self.find(os.path.normpath(os.path.join(d, s))))
                       and self.files.get(f) == mod})

    def spec_of(self, mod):
        return mod


ADAPTER = {"documenso": Documenso, "ghost": Ghost, "backstage": Backstage,
           "kibana": Kibana}


def sample_frame(stem):
    """Modules of the frozen sampling frame, or None where the frozen graph and
    surface were measured on the whole population."""
    if stem == "kibana":
        s = json.load(open("data/raw/kibana/sampled.json"))
        return sorted(s["central_10"] + s["random_10_stratified"])
    return None


# ------------------------------------------------------------------- graph ----
class Graph:
    def __init__(self, repo, parsed):
        self.repo, self.parsed, self.memo = repo, parsed, {}

    def exported(self, f, depth):
        """name -> (file, name) of every declaration file f exposes, following
        re-exports `depth` levels."""
        key = (f, depth)
        if key in self.memo:
            return self.memo[key]
        self.memo[key] = {}                      # cycle guard
        decl, reexp = self.parsed[f][0], self.parsed[f][1]
        out = {n: (f, n) for n in decl}
        if depth > 0:
            for exp, spec, src in reexp:
                tgt = self.repo.resolve(spec, f)[1]
                if tgt is None or tgt not in self.parsed:
                    continue
                inner = self.exported(tgt, depth - 1)
                if exp == "*":
                    for n, sym in inner.items():
                        if n != "default":
                            out.setdefault(n, sym)
                elif src in inner:
                    out.setdefault(exp, inner[src])
        self.memo[key] = out
        return out

    def compute(self, depth, subjects):
        repo, files = self.repo, self.repo.files
        subjects = set(subjects)
        surface, surface_files = {}, {}
        for mod in sorted(subjects):
            surface_files[mod] = repo.surface_files(mod)
            surface[mod] = {sym for f in surface_files[mod]
                            for sym in self.exported(f, depth).values()
                            if files[sym[0]] == mod}
        c = Counter()
        inbound, bypass, used = Counter(), Counter(), set()
        bypass_refs = []
        for rel in sorted(self.parsed):
            src_mod = files[rel]
            _, _, refs, anon, _ = self.parsed[rel]
            for spec, _line in anon:
                tgt = repo.resolve(spec, rel)[0]
                if tgt in subjects and tgt != src_mod:
                    c["sites_without_symbol_name"] += 1
            for spec, name, line, fallback in refs:
                tgt, f = repo.resolve(spec, rel)
                if tgt is None or tgt == src_mod:
                    continue
                if tgt == repo.residual:
                    c["references_to_residual"] += 1
                    continue
                if tgt not in subjects:
                    continue
                c["references_total"] += 1
                if f is None:
                    c["references_unresolved_target_file"] += 1
                    continue
                exp = self.exported(f, depth)
                sym = exp.get(name) or (exp.get("default") if fallback else None)
                if sym is None:
                    c["references_unresolved_namespace_whole" if name == "*"
                      else "references_unresolved_name"] += 1
                    continue
                owner = files[sym[0]]
                if owner == src_mod:
                    c["references_resolved_to_consumer_module"] += 1
                elif owner not in subjects:
                    c["references_resolved_outside_subjects"] += 1
                else:
                    c["references_resolved_to_named_module"] += 1
                    inbound[owner] += 1
                    used.add(sym)
                    if sym not in surface[owner]:
                        bypass[owner] += 1
                        bypass_refs.append((rel, sym[0], sym[1]))
        c["references_unresolved"] = sum(
            v for k, v in c.items() if k.startswith("references_unresolved_"))
        modules, dead = {}, []
        for mod in sorted(subjects):
            d = sorted(surface[mod] - used)
            dead += [{"module": mod, "file": f, "name": n} for f, n in d]
            modules[mod] = {"surface_symbols": len(surface[mod]),
                            "dead_symbols": len(d),
                            "inbound_references": inbound[mod],
                            "bypassing_references": bypass[mod]}
        c["surface_files"] = sum(len(v) for v in surface_files.values())
        return {"modules": modules, "dead": dead, "counts": dict(sorted(c.items())),
                "be1": [sum(bypass.values()), sum(inbound.values())],
                "ev3": [len(dead), sum(len(s) for s in surface.values())],
                "_bypass": bypass_refs}


def share(pair):
    return round(pair[0] / pair[1], 4) if pair[1] else None


def summary(v):
    return {"bypassing_references": v["be1"][0],
            "references_resolved_to_named_module": v["be1"][1],
            "bypass_reference_share": share(v["be1"]),
            "dead_symbols": v["ev3"][0], "surface_symbols": v["ev3"][1],
            "dead_surface_share": share(v["ev3"]),
            "references_total": v["counts"].get("references_total", 0),
            "references_unresolved": v["counts"]["references_unresolved"]}


def analyze(stem, root, jobs=None, **kw):
    repo = ADAPTER[stem](stem, root, **kw)
    parsed, errors = {}, 0
    with Pool(jobs or os.cpu_count(), _init, (root,)) as pool:
        for rel, res in pool.imap_unordered(_work, sorted(repo.files),
                                            chunksize=64):
            if res is not None:
                parsed[rel] = res
                errors += res[4]
    repo.files = {f: m for f, m in repo.files.items() if f in parsed}
    g = Graph(repo, parsed)
    frame = sample_frame(stem)
    main = g.compute(1, frame or repo.named)
    main["counts"] = {"files_scanned": len(parsed),
                      "files_with_syntax_errors": errors, **main["counts"]}
    variants = {}
    extra = [("full_reexport_chain", FULL_CHAIN, frame or repo.named)]
    if frame:
        extra += [("full_population", 1, repo.named),
                  ("full_population_full_reexport_chain", FULL_CHAIN, repo.named)]
    if stem == "backstage":   # frame of the two sampled frozen metrics only
        s20 = json.load(open("data/raw/backstage/sample20.json"))
        extra.append(("sample20_frame", 1, s20["central"] + s20["random"]))
    for label, depth, subjects in extra:
        variants[label] = summary(g.compute(depth, subjects))
    return repo, main, variants, frame


CAVEATS = [
    "A reference is one name bound from a specifier by one import, "
    "export-from, require or destructured dynamic import statement; a "
    "namespace or whole-module binding gives one reference per distinct "
    "member accessed by name. Repeated uses of a bound name in the file body "
    "are not counted again.",
    "Type-only imports count as references.",
    "The one-level re-export rule is applied both to the surface and to the "
    "resolution of a reference: a name that the entry file reaches only "
    "through two or more re-exporting files is not a surface symbol and a "
    "reference to it through the entry file is unresolved. The variant "
    "full_reexport_chain follows re-exports to the end and is reported next "
    "to the registered reading, never in place of it.",
    "A surface symbol is identified by its declaring file and name; a "
    "reference that reaches it by a deep path is a reference to a surface "
    "symbol, not a bypass. A symbol re-exported from another module belongs "
    "to the declaring module.",
    "A default export is the symbol `default` of its file; `module.exports = "
    "{a, b}` declares a, b and default; `export * as ns from` declares ns.",
    "Side-effect imports, unbound dynamic imports and `export * from` name no "
    "symbol and are counted apart as sites_without_symbol_name.",
    "A reference whose target file is outside the frozen file scope (build "
    "output, data files, files under an excluded path) is unresolved.",
    "Shadowing of an imported name by a local declaration is not detected.",
]


def write(stem, repo, main, variants, frame, runtime):
    sha = subprocess.run(["git", "-C", repo.root, "rev-parse", "HEAD"],
                         capture_output=True, text=True, check=True).stdout.strip()
    metrics = json.load(open(f"data/raw/{stem}/metrics.json"))
    if sha != metrics["sha"]:
        sys.exit(f"{stem}: HEAD {sha} is not the pinned SHA {metrics['sha']}")
    caveats = list(CAVEATS)
    if stem == "backstage":
        caveats.append(
            "metrics.json records sampled true, but its sampling criteria "
            "restrict only contract_stability and the ISI site frame to 20 "
            "modules; the frozen graph, api_boundary_ratio and surface counts "
            "cover all 229 modules, so the symbol graph does too. The reading "
            "on the 20 sampled modules is the variant sample20_frame.")
    if stem == "kibana":
        caveats.append(
            "Module assignment deviates from frozen_matcher: a file belongs to "
            "the deepest module directory that holds it, as in the frozen "
            "graph (scripts/kibana_graph.py). Under frozen_matcher (first glob "
            "in listed order) the 256 modules whose directory is inside "
            "src/core/ have no file and their symbols count for @kbn/core, "
            "outside its surface. That reading is the variant "
            "listed_order_matcher.")
    if frame:
        caveats.append(
            "Sampled frame: subjects are the 20 modules of "
            "data/raw/kibana/sampled.json; consumers are all files of the "
            "repository. The whole-population reading is in variants.")
    out = {"repo": stem, "sha": sha, "parser": PARSER,
           "convention": CONVENTION[stem], "residual": repo.residual,
           "sampled": bool(frame), "frame": frame,
           "modules": main["modules"], "dead": main["dead"],
           "counts": main["counts"], "variants": variants,
           "publishes_plugin_api": PLUGIN_API[stem][0],
           "publishes_plugin_api_evidence": PLUGIN_API[stem][1],
           "frozen_api_boundary_ratio": metrics["api_boundary_ratio"],
           "runtime_seconds": round(runtime), "caveats": caveats}
    rows = []
    for smell, measure, reading, pair, what in (
            ("BE1", "bypass_reference_share", "symbol", main["be1"],
             "no cross-module reference resolves to a declaration"),
            ("EV3", "dead_surface_share", "no-wiring-exclusion", main["ev3"],
             "the surface convention exposes no symbol")):
        note = "" if pair[1] else f"denominator 0: {what}"
        if frame:
            note = (note + "; " if note else "") + "sampled frame of 20 modules"
        rows.append({"smell": smell, "measure": measure, "reading": reading,
                     "value": share(pair), "numerator": pair[0],
                     "denominator": pair[1], "instrument": "I2", "note": note})
    d = f"data/raw/{stem}/smells"
    os.makedirs(d, exist_ok=True)
    for name, obj in (("symbols.json", out),
                      ("values_symbols.json", {"repo": REPOS[stem], "rows": rows})):
        with open(f"{d}/{name}", "w") as fh:
            json.dump(obj, fh, indent=1)
            fh.write("\n")
    print(json.dumps({"repo": stem, "counts": main["counts"],
                      "BE1": main["be1"], "EV3": main["ev3"],
                      "variants": variants, "runtime_seconds": round(runtime)},
                     indent=1))


# ---------------------------------------------------------------- mutation ----
def mutate(src, dst):
    """Copy the tracked tree of src into dst, inject three known items into new
    files of two existing named modules, and compare only those items."""
    stem = os.path.basename(os.path.normpath(src))
    dst = os.path.abspath(dst)
    if "/scratchpad/" not in dst or "/workdir/" in dst or os.path.exists(dst):
        sys.exit("destination must be a new directory under the scratchpad")
    base_repo, base, _, _ = analyze(stem, src)
    for rel in base_repo.listing():
        s = os.path.join(src, rel)
        if os.path.isfile(s) and not os.path.islink(s):
            os.makedirs(os.path.dirname(os.path.join(dst, rel)), exist_ok=True)
            shutil.copyfile(s, os.path.join(dst, rel))
    frame = sample_frame(stem) or base_repo.named
    # A: first subject module whose bare specifier resolves to a surface file;
    # B: the next named module with a scanned file
    a = next(m for m in frame if base_repo.spec_of(m) and base_repo.resolve(
        base_repo.spec_of(m), "x")[1] in base_repo.surface_files(m))
    b = next(m for m in base_repo.named if m != a and any(
        v == m for v in base_repo.files.values()))
    entry = base_repo.resolve(base_repo.spec_of(a), "x")[1]
    a_dir = os.path.dirname(entry)
    b_dir = os.path.dirname(next(f for f in sorted(base_repo.files)
                                 if base_repo.files[f] == b))
    new = {
        f"{a_dir}/smell_mut_surface.ts":
            "export const smellMutDead = 1;\nexport const smellMutLive = 2;\n",
        f"{a_dir}/smell_mut_internal.ts": "export const smellMutInternal = 3;\n",
        f"{b_dir}/smell_mut_consumer.ts":
            f"import {{ smellMutLive }} from '{base_repo.spec_of(a)}';\n"
            "import { smellMutInternal } from '%s';\n"
            "export const smellMutUse = [smellMutLive, smellMutInternal];\n"
            % os.path.relpath(f"{a_dir}/smell_mut_internal", b_dir),
    }
    for rel, text in new.items():
        with open(os.path.join(dst, rel), "w") as fh:
            fh.write(text)
    with open(os.path.join(dst, entry), "a") as fh:   # expose the new file
        fh.write("\nexport * from './smell_mut_surface';\n")
    _, mut, _, _ = analyze(stem, dst)

    def dead(res, name):
        return any(d["name"] == name for d in res["dead"])

    def byp(res):
        return any(n == "smellMutInternal" for _, _, n in res["_bypass"])
    ma, mb = mut["modules"][a], base["modules"][a]
    checks = {
        "a_dead_surface_symbol_listed": dead(mut, "smellMutDead")
        and not dead(base, "smellMutDead"),
        "b_referenced_surface_symbol_not_dead": not dead(mut, "smellMutLive")
        and ma["surface_symbols"] - mb["surface_symbols"] == 2
        and ma["dead_symbols"] - mb["dead_symbols"] == 1,
        "c_bypassing_reference_counted": byp(mut) and not byp(base)
        and ma["bypassing_references"] - mb["bypassing_references"] == 1
        and ma["inbound_references"] - mb["inbound_references"] == 2,
    }
    print(json.dumps({"repo": stem, "subject_module": a, "consumer_module": b,
                      "entry_file": entry, "injected_files": sorted(new),
                      "checks": checks}, indent=1))
    sys.exit(0 if all(checks.values()) else 1)


# ---------------------------------------------------------------- selftest ----
def selftest():
    r = read_source(b"""
import D, {a, type b as c} from './x';
import * as ns from './y';
import z = require('./z');
export * from './a';
export * as nn from './b';
export {q as r, default as S} from './c';
export {a, k0 as kk};
export default function foo() {}
export const k1 = 1, k2 = 2;
export declare function decl(): void;
export abstract class AC {}
export type TT = ns.Foo;
const x = require('./r');
const {m, n: o} = require('./r2');
const f = async () => { const {p} = await import('./dyn'); require('./r3').prop; };
// import {ghost} from './comment';
const s = "require('./string')";
exports.dd = x.used(<ns.Comp />);
import('./lazy');
""", ".tsx")
    decl, reexp, refs, anon, err = r
    assert not err
    assert decl == ["AC", "TT", "dd", "decl", "default", "k1", "k2", "kk", "nn"], decl
    assert set(reexp) == {("*", "./a", "*"), ("r", "./c", "q"),
                          ("S", "./c", "default"), ("a", "./x", "a")}, reexp
    got = {(s, n) for s, n, _, _ in refs}
    assert got == {("./x", "default"), ("./x", "a"), ("./x", "b"),
                   ("./y", "Foo"), ("./y", "Comp"), ("./z", "default"),
                   ("./c", "q"), ("./c", "default"), ("./r", "used"),
                   ("./r2", "m"), ("./r2", "n"), ("./dyn", "p"),
                   ("./r3", "prop")}, got
    assert {s for s, _ in anon} == {"./a", "./b", "./lazy"}, anon
    cjs = read_source(b"module.exports = {aa, bb: 1};\nmodule.exports.cc = 1;\n",
                      ".js")
    assert cjs[0] == ["aa", "bb", "cc", "default"], cjs[0]

    # end to end on a synthetic workspace, through the documenso adapter
    tree = {
        "packages/api/package.json": '{"name": "@documenso/api", "main": "./index.ts"}',
        "packages/api/index.ts":
            "export * from './pub';\nexport {deep} from './barrel';\n"
            "export const used = 1;\nexport const unused = 2;\n",
        "packages/api/pub.ts": "export function viaStar() {}\nexport const idle = 0;\n",
        "packages/api/barrel.ts": "export * from './two';\n",
        "packages/api/two.ts": "export const deep = 1;\n",
        "packages/api/internal.ts": "export const secret = 1;\n",
        "packages/api/tested.ts": "export const onlyTests = 1;\n",
        "packages/auth/package.json": '{"name": "@documenso/auth", "main": "./index.ts"}',
        "packages/auth/index.ts":
            "import { used, viaStar, deep } from '@documenso/api';\n"
            "import { secret } from '@documenso/api/internal';\n"
            "import * as api from '@documenso/api';\n"
            "export const mine = [used, viaStar, deep, secret, api.used];\n",
        "packages/auth/x.test.ts": "import { unused } from '@documenso/api';\n",
        "packages/auth/__tests__/y.ts": "import { idle } from '@documenso/api';\n",
    }
    with tempfile.TemporaryDirectory() as root:
        for rel, text in tree.items():
            os.makedirs(os.path.dirname(os.path.join(root, rel)), exist_ok=True)
            with open(os.path.join(root, rel), "w") as fh:
                fh.write(text)
        repo, main, variants, _ = analyze("documenso", root, jobs=1)
    api = main["modules"]["api"]
    dead = {d["name"] for d in main["dead"] if d["module"] == "api"}
    # surface at one level: used, unused, viaStar, idle (deep is two levels down)
    assert api["surface_symbols"] == 4, api
    assert dead == {"unused", "idle"}, dead            # test references not counted
    # resolved: used, viaStar, secret, api.used; `deep` is unresolved at one level
    assert api["inbound_references"] == 4 and api["bypassing_references"] == 1, api
    assert main["counts"]["references_unresolved_name"] == 1, main["counts"]
    assert main["be1"] == [1, 4] and main["ev3"][0] == 3, main   # auth.mine is dead
    full = variants["full_reexport_chain"]
    assert full["references_resolved_to_named_module"] == 5 and \
        full["bypassing_references"] == 1, full
    assert [f for _, f, n in main["_bypass"]] == ["packages/api/internal.ts"]
    print("selftest ok")


def main():
    args = sys.argv[1:]
    if args == ["--selftest"]:
        return selftest()
    if len(args) == 3 and args[0] == "--mutate":
        return mutate(args[1], args[2])
    if len(args) != 1 or args[0] not in REPOS:
        sys.exit(__doc__)
    t0 = time.time()
    repo, main_, variants, frame = analyze(args[0], f"workdir/{args[0]}")
    if args[0] == "kibana":
        listed = analyze("kibana", "workdir/kibana", listed_order=True)
        variants["listed_order_matcher"] = summary(listed[1])
        variants["listed_order_matcher_full_population"] = \
            listed[2]["full_population"]
    write(args[0], repo, main_, variants, frame, time.time() - t0)


if __name__ == "__main__":
    main()
