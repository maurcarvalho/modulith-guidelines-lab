#!/usr/bin/env python3
"""Symbol graph (instrument I2) for TypeScript and JavaScript repositories:
BE1 (symbol reading) and EV3 (dead public surface), as defined in
analysis/SMELL-RULEBOOKS.md, Part 3, "I2 Symbol graph, BE1 (symbol reading),
and EV3".

  python3.13 scripts/smells_symbols_tsjs_b.py <repo> [--root <dir> --out <dir>]
  python3.13 scripts/smells_symbols_tsjs_b.py --mutate <src-dir> <dst-dir>
  python3.13 scripts/smells_symbols_tsjs_b.py --selftest

<repo> is modular-monolith-nodejs (calibration reference), n8n, strapi or
vendure. The tree under workdir/<repo> is read as it is on disk (the clone is
checked to sit at the pinned SHA), or --root for a mutated copy, whose result
goes to --out. Writes symbols.json and values_symbols.json.

How the definitions are read:
- Surface: the files a package manifest exposes (exports map, else main), as
  the frozen api_boundary_ratio of the repository read them. A wildcard
  subpath exposes every matching source file. Build targets are mapped to
  their source twin (dist/x.js -> src/x.ts).
- Symbol: an exported top-level declaration reached from an exposed file
  through its export statements. Re-export chains are followed to the
  declaration; the number of symbols that need more than one re-export step
  is reported. A namespace re-export (`export * as ns`) is a re-export: its
  members are the symbols.
- Reference: one (referencing file, symbol) pair, bound by an import, a
  re-export, or a require statement of that file. Namespace bindings count
  for the members accessed by name (`ns.member`, also chained).

--mutate copies a tree and adds three new files (a dead surface symbol, a
used surface symbol, a bypassing reference) plus one re-export line in the
copied entry file of the provider module; a run with --root on the copy
checks that each injected item is read.
"""
import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from n8n_graph import EXCL_RE as N8N_SCOPE  # noqa: E402
from smells_gate import CLONE_DIR, frozen_matcher  # noqa: E402
from vendure_graph import ADMIN_UI_SECONDARY  # noqa: E402

SCRIPT = "scripts/smells_symbols_tsjs_b.py"
EXPECTED = ".smells_symbols_mutation.json"
EXTS = (".ts", ".tsx", ".mts", ".cts", ".js", ".jsx", ".mjs", ".cjs", ".vue")
STEM_RE = re.compile(r"(\.d)?\.[cm]?[jt]sx?$|\.vue$")
BUILD_RE = re.compile(r"^(dist|build)(/(esm|cjs|types))?(?=/|$)")
REQ_RE = re.compile(rb"\b(?:require|import)\s*\(\s*(['\"])([^'\"\n]+)\1\s*\)")
CJS_RE = re.compile(r"module\.exports(?:\.([\w$]+))?|exports\.([\w$]+)")
NAME = r"[A-Za-z_$][\w$]*"
# shortcut: comments and one-line string literals are blanked by a regular expression, so a
# regular-expression literal with a quote can be misread; upgrade to a tree-sitter pass if
# member chains ever need more than this.
BLANK_RE = re.compile(r"//[^\n]*|/\*.*?\*/|'(?:\\.|[^'\\\n])*'|\"(?:\\.|[^\"\\\n])*\"", re.S)

# Scope of the frozen reference graph of each repository, on top of the
# exclude globs of the frozen map (tests, fixtures, generated files, scaffold).
MMN_SCOPE = r"\.test\.ts$|/tests/"  # data/raw/modular-monolith-nodejs/commands.sh, module graph step
STRAPI_SCOPE = (  # data/raw/strapi/depcruise.config.cjs + SCAFFOLD_PREFIXES of scripts/strapi_graph.py
    r"\.yarn|(^|/)dist/|(^|/)build/|(^|/)coverage/|__tests__|__mocks__|(^|/)tests?/|(^|/)e2e/"
    r"|\.test\.|\.spec\.|(^|/)fixtures/|\.d\.ts$"
    r"|^packages/cli/create-strapi-app/templates/|^packages/utils/upgrade/resources/")
VENDURE_SCOPE = (  # EXCL of data/raw/vendure/commands.sh, step 4
    r"(\.spec\.tsx?$|\.test\.tsx?$|/e2e/|/__tests__/|/tests/|/fixtures/|/mock-data/|/test-plugins/"
    r"|/i18n/|/locales/|\.d\.ts$|generated|spec-d\.ts$|karma\.conf)")
# The vendure surface is the entry point list of scripts/vendure_exports.cjs,
# written here as one export table per module (subpath -> source file).
_PLUGIN = {".": ["index.ts"]}
VENDURE_EXPORTS = {
    "core": {".": ["src/index.ts"]},
    "common": {"./lib/*": ["src/*.ts"]},
    "admin-ui": {".": ["src/lib/public_api.ts"],
                 **{"./" + s: [f"src/lib/{s}/src/public_api.ts"] for s in sorted(ADMIN_UI_SECONDARY)}},
    "dashboard": {".": ["src/lib/index.ts"], "./plugin": ["plugin/index.ts"], "./vite": ["vite/index.ts"]},
    "admin-ui-plugin": _PLUGIN, "asset-server-plugin": _PLUGIN, "email-plugin": _PLUGIN,
    "harden-plugin": _PLUGIN,
    "graphiql-plugin": {".": ["src/index.ts"]},
    "job-queue-plugin": {".": ["src/index.ts"], "./package/bullmq": ["src/bullmq/index.ts"]},
    "telemetry-plugin": {".": ["src/index.ts"], "./preload": ["src/instrumentation.ts"]},
}

REPOS = {
    "modular-monolith-nodejs": {
        "scope": MMN_SCOPE, "exports": None,
        "convention": "Symbols exported from the package entry file (source twin of package.json "
                      "main), through its re-export chains.",
        "plugin": (False, "A reference application: its packages are loaded by its own module "
                          "loader and no extension interface is documented."),
    },
    "n8n": {
        "scope": N8N_SCOPE, "exports": None,
        "convention": "Symbols exported from the files named by the package.json exports map "
                      "(a wildcard subpath exposes every matching source file), else from the "
                      "entry file of the bare package name.",
        "plugin": (True, "Community nodes are built against the published packages n8n-workflow "
                         "and n8n-core, and @n8n/extension-sdk and @n8n/node-cli are shipped for "
                         "extension authors."),
    },
    "strapi": {
        "scope": STRAPI_SCOPE, "exports": None,
        "convention": "Symbols exported from the source files named by the package.json exports "
                      "map (fallback source or main); the wildcard subpath of the types package "
                      "exposes every source file of that package.",
        "plugin": (True, "Plugins and providers are loaded from packages that export "
                         "./strapi-admin and ./strapi-server descriptors, and the core packages "
                         "are published for plugin authors."),
    },
    "vendure": {
        "scope": VENDURE_SCOPE, "exports": VENDURE_EXPORTS,
        "convention": "Symbols exported from the package entry barrels and the sanctioned "
                      "subpaths listed in scripts/vendure_exports.cjs (every non-generated file "
                      "of the common package, the admin-ui entry points, the dashboard, "
                      "telemetry and job-queue subpaths).",
        "plugin": (True, "The packages are published and third-party plugins are written "
                         "against the exports of @vendure/core (VendurePlugin and the plugin "
                         "common interfaces)."),
    },
}

CAVEATS = [
    "Re-exports: the definition follows a re-exporting file one level. The frozen conventions "
    "read barrel closures, so chains are followed to the declaration; counts."
    "surface_symbols_beyond_one_reexport_step gives the symbols a strict one-level reading "
    "would drop.",
    "Wildcard subpaths expose files, so every exported top-level declaration of a matching "
    "source file is a symbol; counts.surface_symbols_wildcard_only and "
    "counts.dead_symbols_wildcard_only isolate them.",
    "A reference is one (referencing file, symbol) pair; repeated uses in a file count once. "
    "An import, re-export or require statement that binds the name is itself the use.",
    "A reference is classified by the declaration it resolves to, not by the import path: a "
    "deep import of a symbol that the entry file also exports is not bypassing, and a symbol "
    "reached through the entry file of a third module counts for the declaring module.",
    "A namespace re-export is not a symbol; the declarations behind it are, and `ns.member` "
    "chains are resolved by name. A default import of a file without a default export is "
    "read as a namespace binding (module interop). A namespace binding without a member access gives no "
    "reference, and `export * from` another module gives none by itself.",
    "The default export of a file is a symbol named default. `module.exports = <value>` is a "
    "default symbol; a name required from such a file resolves to it.",
    "Out of scope as consumers and as subjects: files excluded by the frozen map and files "
    "outside the scope of the frozen reference graph (tests, fixtures, generated code, "
    "type declaration files, scaffold templates). A reference that resolves into such a file "
    "is counted in counts.references_resolved_outside_named_scope and enters no value.",
    "Not read: require or import calls that are not bound by a declaration or followed by a "
    "member, TypeScript import types (`import('x').T`), template-only uses in .vue files, "
    "string references and registrations. tsconfig paths are read from the nearest "
    "tsconfig.json that declares them; `extends` is not followed. Shadowing is not modeled.",
]

_parsers = {}


def parser(lang):
    if lang not in _parsers:
        from tree_sitter_language_pack import get_parser
        _parsers[lang] = get_parser(lang)
    return _parsers[lang]


def text_of(n):
    return n.text.decode("utf-8", "replace")


def binders(n):
    """Names bound by a declarator: an identifier or a destructuring pattern."""
    if n.type in ("identifier", "shorthand_property_identifier_pattern"):
        return [text_of(n)]
    if n.type == "pair_pattern":
        return binders(n.child_by_field_name("value"))
    if n.type in ("assignment_pattern", "object_assignment_pattern"):
        return binders(n.child_by_field_name("left"))
    return [x for c in n.named_children for x in binders(c)]


def declared(d):
    """Names declared by the declaration of an export statement."""
    if d.type == "ambient_declaration":
        return [x for c in d.named_children for x in declared(c)]
    if d.type in ("lexical_declaration", "variable_declaration"):
        return [x for c in d.named_children if c.type == "variable_declarator"
                for x in binders(c.child_by_field_name("name"))]
    name = d.child_by_field_name("name")
    return [text_of(name)] if name is not None and name.type != "string" else []


def specifiers(clause):
    """(exported or local alias, original name) of an import or export clause."""
    out = []
    for s in clause.named_children:
        name = s.child_by_field_name("name")
        if name is not None:
            out.append((text_of(s.child_by_field_name("alias") or name), text_of(name)))
    return out


def scan(root, src, fi):
    """Read the top-level import, export and CommonJS statements of one parse
    tree into fi, plus the require and import calls anywhere in it."""
    local_exports = []
    for n in root.children:
        source = n.child_by_field_name("source")
        spec = text_of(source)[1:-1] if source is not None else None
        if n.type == "import_statement":
            for c in n.named_children:
                if c.type == "import_clause":
                    for d in c.named_children:
                        if d.type == "identifier":
                            fi["imp"][text_of(d)] = (spec, "default")
                        elif d.type == "namespace_import":
                            fi["imp"][text_of(d.named_children[0])] = (spec, "*")
                        elif d.type == "named_imports":
                            for alias, name in specifiers(d):
                                fi["imp"][alias] = (spec, name)
                elif c.type == "import_require_clause":
                    fi["imp"][text_of(c.named_children[0])] = (
                        text_of(c.child_by_field_name("source"))[1:-1], "*")
        elif n.type == "export_statement":
            kinds = {c.type for c in n.children}
            decl, value = n.child_by_field_name("declaration"), n.child_by_field_name("value")
            if spec is not None:
                for c in n.named_children:
                    if c.type == "export_clause":
                        for alias, name in specifiers(c):
                            fi["reexp"][alias] = (spec, name)
                    elif c.type == "namespace_export":
                        fi["reexp"][text_of(c.named_children[0])] = (spec, "*")
                if not kinds & {"export_clause", "namespace_export"}:
                    fi["stars"].append(spec)  # `export *`, also `export type *` (an ERROR node)
            elif decl is not None:
                fi["decl"].update(["default"] if "default" in kinds else declared(decl))
            elif value is not None and value.type == "identifier":
                local_exports.append(("default", text_of(value)))
            elif value is not None or "=" in kinds:
                fi["decl"].add("default")
                fi["cjs"] |= "=" in kinds
            else:
                for c in n.named_children:
                    if c.type == "export_clause":
                        local_exports += specifiers(c)
        elif n.type == "expression_statement" and n.named_children \
                and n.named_children[0].type == "assignment_expression":
            m = CJS_RE.fullmatch(text_of(n.named_children[0].child_by_field_name("left")))
            if m:
                fi["decl"].add(m.group(1) or m.group(2) or "default")
                fi["cjs"] |= not (m.group(1) or m.group(2))
    for m in REQ_RE.finditer(src):
        node = root.descendant_for_byte_range(m.start(), m.start())
        cur = node.parent if node is not None else None
        if cur is None or cur.type != "call_expression":
            continue  # a comment, a string, or `import x = require()`
        spec = m.group(2).decode("utf-8", "replace")
        while cur.parent.type in ("await_expression", "parenthesized_expression"):
            cur = cur.parent
        par = cur.parent
        if par.type == "variable_declarator" and par.child_by_field_name("value") == cur:
            name = par.child_by_field_name("name")
            if name.type == "identifier":
                fi["imp"][text_of(name)] = (spec, "*")
            for c in name.named_children if name.type == "object_pattern" else ():
                if c.type == "shorthand_property_identifier_pattern":
                    fi["imp"][text_of(c)] = (spec, text_of(c))
                elif c.type == "pair_pattern" and c.child_by_field_name("value").type == "identifier":
                    fi["imp"][text_of(c.child_by_field_name("value"))] = (
                        spec, text_of(c.child_by_field_name("key")))
        elif par.type == "member_expression" and par.child_by_field_name("object") == cur:
            fi["direct"].append((spec, text_of(par.child_by_field_name("property"))))
        else:
            fi["unbound"] += 1
    for exported, local in local_exports:
        if local in fi["imp"]:
            fi["reexp"][exported] = fi["imp"][local]
        else:
            fi["decl"].add(exported)


def parse(rel, raw):
    """Exports, imports and requires of one file."""
    fi = {"decl": set(), "reexp": {}, "stars": [], "imp": {}, "direct": [], "cjs": False,
          "unbound": 0}
    if rel.endswith(".vue"):  # a single-file component is one default export
        for attrs, body in re.findall(rb"<script\b([^>]*)>(.*?)</script>", raw, re.S):
            lang = "tsx" if b"tsx" in attrs or b"jsx" in attrs else "typescript"
            scan(parser(lang).parse(body).root_node, body, fi)
        fi["decl"].add("default")
    else:
        lang = "tsx" if rel.endswith(".tsx") else \
            "typescript" if rel.endswith((".ts", ".mts", ".cts")) else "javascript"
        scan(parser(lang).parse(raw).root_node, raw, fi)
    return fi


def leaves(v):
    """Target strings of one exports-map value, the `source` condition first."""
    if isinstance(v, str):
        return [v]
    if isinstance(v, dict):
        return [x for k in sorted(v, key=lambda k: k != "source") for x in leaves(v[k])]
    if isinstance(v, list):
        return [x for i in v for x in leaves(i)]
    return []


def export_table(pj):
    """{subpath key: [targets]} of a package manifest; "." is the bare name."""
    exp = pj.get("exports")
    if isinstance(exp, dict) and any(k.startswith(".") for k in exp):
        table = {k: leaves(v) for k, v in exp.items() if k != "./package.json"}
    else:
        table = {".": leaves(exp)} if exp else {}
    table.setdefault(".", [pj[k] for k in ("source", "module", "main", "types") if pj.get(k)])
    return table


class Graph:
    def __init__(self, root, mmap, module_of, scope=None, exports=None):
        self.root, self.residual = root, mmap.get("residual")
        self.dirs = {}
        for m, globs in mmap["modules"].items():
            assert len(globs) == 1 and globs[0].endswith("/**"), (m, globs)
            self.dirs[m] = globs[0][:-3]
        self.by_len = sorted(self.dirs.items(), key=lambda kv: -len(kv[1]))
        self.named = sorted(m for m in self.dirs if m != self.residual)
        self.present, self.files, self.alias = set(), {}, {}
        self.unreadable_tsconfig = []
        scope_re = re.compile(scope) if scope else None
        for dp, dns, fns in os.walk(root):
            dns[:] = sorted(d for d in dns if d not in ("node_modules", ".git"))
            for fn in sorted(fns):
                rel = os.path.relpath(os.path.join(dp, fn), root)
                if fn == "tsconfig.json":
                    self._tsconfig(rel)
                if not fn.endswith(EXTS):
                    continue
                self.present.add(rel)
                mod = module_of(rel)
                if mod is not None and not (scope_re and scope_re.search(rel)):
                    self.files[rel] = mod
        self.pkg, self.table = {}, {}
        for m, d in self.dirs.items():
            try:
                pj = json.load(open(os.path.join(root, d, "package.json"), encoding="utf-8"))
            except OSError:
                pj = {}
            if pj.get("name"):
                self.pkg[pj["name"]] = m
            self.table[m] = (exports or {}).get(m) or export_table(pj)
        self.names = sorted(self.pkg, key=len, reverse=True)
        self._info, self._resolved, self._exported = {}, {}, {}

    def _tsconfig(self, rel):
        try:
            raw = open(os.path.join(self.root, rel), encoding="utf-8").read()
            raw = re.sub(r'("(?:\\.|[^"\\])*")|//[^\n]*|/\*.*?\*/', lambda m: m.group(1) or "",
                         raw, flags=re.S)
            opts = json.loads(re.sub(r",(\s*[}\]])", r"\1", raw)).get("compilerOptions") or {}
        except (OSError, ValueError, AttributeError):
            self.unreadable_tsconfig.append(rel)
            return
        if opts.get("paths"):
            base = os.path.normpath(os.path.join(os.path.dirname(rel), opts.get("baseUrl", ".")))
            self.alias[os.path.dirname(rel)] = (base, opts["paths"])

    def dirmod(self, path):
        """Module whose directory holds the path, whatever the scope says."""
        return next((m for m, d in self.by_len if path == d or path.startswith(d + "/")), None)

    def lexical(self, base):
        base = os.path.normpath(base)
        m = re.search(r"\.[cm]?jsx?$", base)  # './x.js' names x.ts in TypeScript ESM
        for s in [base] + ([base[:m.start()]] if m else []):
            for cand in [s] + [s + e for e in EXTS] + [s + "/index" + e for e in EXTS]:
                if cand in self.present:
                    return cand
        return None

    def twin(self, d, target):
        """Source file a manifest target or a deep path is built from, or None."""
        t = os.path.normpath(target)
        stem = STEM_RE.sub("", t)
        for cand in (t, stem, BUILD_RE.sub("src", stem), BUILD_RE.sub(".", stem)):
            f = self.lexical(os.path.join(d, cand))
            if f:
                return f
        return None

    def subpath(self, m, sub):
        """Source file behind a package subpath ("" is the bare name), or None."""
        table, key = self.table[m], "./" + sub if sub else "."
        targets = list(table.get(key, ()))
        for k, ts in table.items() if key not in table else ():
            hit = re.fullmatch(re.escape(k).replace(r"\*", "(.+)"), key) if "*" in k else None
            if hit:
                targets += [t.replace("*", hit.group(1)) for t in ts]
        for t in targets + ([sub, "src/" + sub] if sub else ["src/index", "index"]):
            f = self.twin(self.dirs[m], t)
            if f:
                return f
        return None

    def target(self, src, spec):
        """(file or None, module that owns the target directory or None)."""
        if spec.startswith("."):
            base = os.path.normpath(os.path.join(os.path.dirname(src), spec))
            m = self.dirmod(base)  # a reach into a build directory names its source twin
            return self.lexical(base) or (m and self.twin(
                self.dirs[m], os.path.relpath(base, self.dirs[m]))), m
        for name in self.names:
            if spec == name or spec.startswith(name + "/"):
                m = self.pkg[name]
                return self.subpath(m, spec[len(name) + 1:]), m
        d = os.path.dirname(src)
        while d and d not in self.alias:
            d = os.path.dirname(d)
        base, paths = self.alias.get(d, (None, {}))
        for pat, tgts in paths.items():
            pre, star, suf = pat.partition("*")
            if (spec == pat) if not star else (
                    spec.startswith(pre) and spec.endswith(suf) and len(spec) >= len(pre + suf)):
                mid = spec[len(pre):len(spec) - len(suf)] if star else ""
                bases = [os.path.normpath(os.path.join(base, t.replace("*", mid))) for t in tgts]
                f = next((f for f in map(self.lexical, bases) if f), None)
                return f, self.dirmod(f or bases[0]) if bases else None
        return None, None

    def info(self, f):
        if f not in self._info:
            try:
                self._info[f] = parse(f, open(os.path.join(self.root, f), "rb").read())
            except OSError:
                self._info[f] = parse("x.js", b"")
        return self._info[f]

    def resolve(self, f, name, seen=()):
        """(declaring file, name, re-export steps) of an exported name; the
        name "*" stands for the namespace of the returned file."""
        key = (f, name)
        if key in self._resolved:
            return self._resolved[key]
        if key in seen:
            return None
        fi, r, seen = self.info(f), None, seen + (key,)
        if name in fi["decl"]:
            r = (f, name, 0)
        elif name in fi["reexp"]:
            spec, orig = fi["reexp"][name]
            t = self.target(f, spec)[0]
            if t and orig == "*":
                r = (t, "*", 1)
            elif t:
                r = self.resolve(t, orig, seen)
                r = r and (r[0], r[1], r[2] + 1)
        else:
            for spec in fi["stars"] if name != "default" else ():
                t = self.target(f, spec)[0]
                r = self.resolve(t, name, seen) if t else None
                if r:
                    r = (r[0], r[1], r[2] + 1)
                    break
            if r is None and fi["cjs"]:
                r = (f, "default", 0)
        if r or len(seen) == 1:  # a miss inside a cycle is not final
            self._resolved[key] = r
        return r

    def exported(self, f, seen=None):
        """Names a file exports, with its `export *` chains."""
        if seen is None and f in self._exported:
            return self._exported[f]
        top, seen = seen is None, seen if seen is not None else set()
        if f in seen:
            return set()
        seen.add(f)
        fi = self.info(f)
        names = set(fi["decl"]) | set(fi["reexp"])
        for spec in fi["stars"]:
            t = self.target(f, spec)[0]
            if t:
                names |= self.exported(t, seen) - {"default"}
        if top:
            self._exported[f] = names
        return names

    def reachable(self, f, seen):
        """Declarations reached from the exports of f, namespaces opened."""
        for name in sorted(self.exported(f)):
            r = self.resolve(f, name)
            if r and r[1] == "*":
                if r[0] not in seen:
                    seen.add(r[0])
                    for d, n, h in self.reachable(r[0], seen):
                        yield d, n, h + r[2]
            elif r:
                yield r

    def entries(self, m):
        """{file: "entry" or "wildcard"} of the in-scope files module m exposes."""
        out, stems, d = {}, set(), self.dirs[m]
        for k, ts in self.table[m].items():
            if "*" in k:
                for t in ts:
                    s = STEM_RE.sub("", os.path.normpath(t))
                    stems |= {s, BUILD_RE.sub("src", s)}
            else:
                f = self.subpath(m, k[2:])
                if f in self.files:
                    out[f] = "entry"
        for f, fm in self.files.items():
            if fm == m and f not in out and any(
                    fnmatch.fnmatch(STEM_RE.sub("", f[len(d) + 1:]), s) for s in stems):
                out[f] = "wildcard"
        return out

    def surface(self):
        """{(file, name): (module, via, re-export steps)} for named modules."""
        surf = {}
        for m in self.named:
            for f, via in sorted(self.entries(m).items()):
                for d, n, hops in self.reachable(f, {f}):
                    if self.files.get(d) == m:
                        new = (m, via, hops)
                        surf[(d, n)] = min(new, surf.get((d, n), new))
        return surf

    def references(self):
        """Cross-module references: resolved to a named module, resolved
        outside the named scope, unresolved; plus counters."""
        refs, outside, unresolved, stats, text = set(), set(), set(), Counter(), {}

        def record(c, mc, r):
            d, n = r[0], r[1]
            md = self.files.get(d)
            if md == mc or (md is None and self.dirmod(d) == mc):
                return
            (outside if md is None or md == self.residual else refs).add((c, d, n))

        def members(c, mc, local, start, cross, spec):
            if c not in text:
                text.clear()
                text[c] = BLANK_RE.sub(" ", open(os.path.join(self.root, c), encoding="utf-8",
                                                 errors="replace").read())
            used = False
            for hit in re.finditer(r"(?<![\w$.])" + re.escape(local) + r"((?:\s*\??\.\s*" + NAME + ")+)",
                                   text[c]):
                cur, used = start, True
                for i, mem in enumerate(re.findall(NAME, hit.group(1))):
                    r = self.resolve(cur, mem)
                    if not r:
                        if i == 0 and cross:
                            unresolved.add((c, spec, mem))
                        break
                    if r[1] != "*":
                        record(c, mc, r)
                        break
                    cur = r[0]
            stats["namespace_bindings_without_member_access"] += cross and not used

        for c, mc in sorted(self.files.items()):
            fi = self.info(c)
            stats["require_or_import_calls_not_bound"] += fi["unbound"]
            uses = {(s, n, l) for l, (s, n) in fi["imp"].items()}
            uses |= {(s, n, None) for s, n in fi["reexp"].values()}
            uses |= {(s, n, None) for s, n in fi["direct"]}
            for spec, name, local in sorted(uses, key=lambda u: (u[0] or "", u[1], u[2] or "")):
                if spec is None:
                    continue
                t, tm = self.target(c, spec)
                cross = tm is not None and tm != mc
                r = self.resolve(t, name) if t and name != "*" else (t, "*") if t else None
                if t and not r and name == "default" and local:
                    r = (t, "*")  # default import of a file without a default export (interop)
                if not r:
                    if cross:
                        unresolved.add((c, spec, name))
                elif r[1] != "*":
                    record(c, mc, r)
                elif local:
                    if self.info(r[0])["cjs"]:
                        record(c, mc, (r[0], "default"))
                    members(c, mc, local, r[0], cross, spec)
            for spec in fi["stars"]:
                tm = self.target(c, spec)[1]
                stats["cross_module_star_reexports"] += tm is not None and tm != mc
        return refs, outside, unresolved, stats


def measure(g):
    """symbols.json body (without the repository header) for a graph."""
    surf = g.surface()
    refs, outside, unresolved, stats = g.references()
    used = {(d, n) for _, d, n in refs}
    dead = sorted(k for k in surf if k not in used)
    bypass = sorted(r for r in refs if (r[1], r[2]) not in surf)
    modules = {m: {"surface_symbols": 0, "dead_symbols": 0, "inbound_references": 0,
                   "bypassing_references": 0} for m in g.named}
    for k, (m, _, _) in surf.items():
        modules[m]["surface_symbols"] += 1
    for k in dead:
        modules[surf[k][0]]["dead_symbols"] += 1
    for _, d, _ in refs:
        modules[g.files[d]]["inbound_references"] += 1
    for _, d, _ in bypass:
        modules[g.files[d]]["bypassing_references"] += 1
    entry_files = {m: g.entries(m) for m in g.named}
    counts = {
        "files_scanned": len(g.files),
        "entry_files": sum(v == "entry" for e in entry_files.values() for v in e.values()),
        "wildcard_exposed_files": sum(v == "wildcard" for e in entry_files.values() for v in e.values()),
        "modules_without_exposed_file": sum(not e for e in entry_files.values()),
        "modules_without_exposed_file_list": sorted(m for m, e in entry_files.items() if not e),
        "surface_symbols": len(surf),
        "surface_symbols_wildcard_only": sum(v[1] == "wildcard" for v in surf.values()),
        "surface_symbols_beyond_one_reexport_step": sum(v[2] > 1 for v in surf.values()),
        "dead_symbols": len(dead),
        "dead_symbols_wildcard_only": sum(surf[k][1] == "wildcard" for k in dead),
        "references_total": len(refs) + len(outside) + len(unresolved),
        "references_resolved_to_named_module": len(refs),
        "references_resolved_outside_named_scope": len(outside),
        "references_unresolved": len(unresolved),
        "references_bypassing": len(bypass),
        "tsconfig_unreadable": len(g.unreadable_tsconfig),
        **{k: int(v) for k, v in sorted(stats.items())},
    }
    return {
        "modules": modules,
        "dead": [{"module": surf[(d, n)][0], "file": d, "name": n, "via": surf[(d, n)][1]}
                 for d, n in dead],
        "bypassing": [{"from_module": g.files[c], "from_file": c, "module": g.files[d],
                       "file": d, "name": n} for c, d, n in bypass],
        "unresolved": [{"file": c, "specifier": s, "name": n} for c, s, n in sorted(unresolved)],
        "counts": counts,
    }


def values(repo, body):
    c = body["counts"]

    def row(smell, measure_, reading, num, den, why):
        return {"smell": smell, "measure": measure_, "reading": reading,
                "value": round(num / den, 4) if den else None, "numerator": num,
                "denominator": den, "instrument": "I2",
                "note": "" if den else "tooling-failed: " + why}
    return {"repo": repo, "rows": [
        row("BE1", "bypass_reference_share", "symbol", c["references_bypassing"],
            c["references_resolved_to_named_module"], "no cross-module reference was resolved"),
        row("EV3", "dead_surface_share", "no-wiring-exclusion", c["dead_symbols"],
            c["surface_symbols"], "no surface symbol was read"),
    ]}


def run(stem, root, out):
    cfg = REPOS[stem]
    mmap = json.load(open(f"data/module-maps/{stem}.json"))
    metrics = json.load(open(f"data/raw/{stem}/metrics.json"))
    assert not metrics.get("sampled"), "sampled frozen graph: the sampling frame is not implemented"
    if os.path.isdir(os.path.join(root, ".git")):
        head = subprocess.run(["git", "-C", root, "rev-parse", "HEAD"], check=True,
                              capture_output=True, text=True).stdout.strip()
        assert head == mmap["sha"], f"{root} is at {head}, not at the pinned {mmap['sha']}"
    g = Graph(root, mmap, frozen_matcher(stem, mmap), cfg["scope"], cfg["exports"])
    body = measure(g)
    symbols = {"repo": metrics["repo"], "sha": mmap["sha"], "script": SCRIPT,
               "convention": cfg["convention"], "residual": mmap.get("residual"),
               "frozen_api_boundary_ratio": metrics.get("api_boundary_ratio"),
               "publishes_plugin_api": cfg["plugin"][0],
               "publishes_plugin_api_evidence": cfg["plugin"][1],
               "sampled": False, "caveats": CAVEATS, **body}
    vals = values(metrics["repo"], body)
    os.makedirs(out, exist_ok=True)
    for name, doc in (("symbols.json", symbols), ("values_symbols.json", vals)):
        with open(os.path.join(out, name), "w", encoding="utf-8") as fh:
            json.dump(doc, fh, indent=1, sort_keys=False)
            fh.write("\n")
    print(json.dumps({"counts": body["counts"], "rows": vals["rows"]}, indent=1))
    expected = os.path.join(root, EXPECTED)
    if os.path.exists(expected):
        exp = json.load(open(expected))
        dead = {(d["file"], d["name"]) for d in body["dead"]}
        byp = {(b["from_file"], b["file"], b["name"]) for b in body["bypassing"]}
        checks = {
            "a_dead_surface_symbol_listed": tuple(exp["a"]) in dead,
            "b_used_surface_symbol_not_dead": tuple(exp["b"]) not in dead
            and any(r["file"] == exp["b"][0] for r in body["dead"]),
            "c_bypassing_reference_counted": tuple(exp["c"]) in byp,
        }
        print(json.dumps({"mutation": checks}, indent=1))
        if not all(checks.values()):
            sys.exit("mutation check FAILED")


def mutate(src, dst):
    """Copy a tree and inject one dead surface symbol, one used surface symbol
    and one bypassing reference into new files of two named modules."""
    stem = os.path.basename(os.path.normpath(src))
    stem = {v: k for k, v in CLONE_DIR.items()}.get(stem, stem)
    assert "workdir" not in os.path.abspath(dst).split(os.sep), "the copy must sit outside workdir/"
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns(".git", "node_modules"))
    cfg, mmap = REPOS[stem], json.load(open(f"data/module-maps/{stem}.json"))
    g = Graph(dst, mmap, frozen_matcher(stem, mmap), cfg["scope"], cfg["exports"])
    name_of = {m: n for n, m in g.pkg.items()}
    # provider: first named module with an entry file and no wildcard subpath
    a = next(m for m in g.named if m in name_of and g.subpath(m, "") in g.files
             and not any("*" in k for k in g.table[m]))
    b = next(m for m in g.named if m != a and g.subpath(m, "") in g.files)
    entry, ext = g.subpath(a, ""), ".ts"
    da, db = os.path.dirname(entry), os.path.dirname(g.subpath(b, ""))
    put = lambda rel, text: open(os.path.join(dst, rel), "w").write(text)  # noqa: E731
    put(f"{da}/smells_mutant_surface{ext}",
        "export const smellsMutantDead = 1;\nexport const smellsMutantUsed = 2;\n")
    put(f"{da}/smells_mutant_internal{ext}", "export const smellsMutantInternal = 3;\n")
    with open(os.path.join(dst, entry), "a") as fh:
        fh.write("\nexport * from './smells_mutant_surface';\n")
    reach = os.path.relpath(f"{da}/smells_mutant_internal", db)
    put(f"{db}/smells_mutant_consumer{ext}",
        f"import {{ smellsMutantUsed }} from '{name_of[a]}';\n"
        f"import {{ smellsMutantInternal }} from '{reach}';\n"
        "export const smellsMutantSum = smellsMutantUsed + smellsMutantInternal;\n")
    exp = {"provider": a, "consumer": b, "entry_file_appended": entry,
           "a": [f"{da}/smells_mutant_surface{ext}", "smellsMutantDead"],
           "b": [f"{da}/smells_mutant_surface{ext}", "smellsMutantUsed"],
           "c": [f"{db}/smells_mutant_consumer{ext}", f"{da}/smells_mutant_internal{ext}",
                 "smellsMutantInternal"]}
    json.dump(exp, open(os.path.join(dst, EXPECTED), "w"), indent=1)
    print(json.dumps(exp, indent=1))


def selftest():
    tree = {
        "pkgs/a/package.json": '{"name": "@t/a", "main": "dist/index.js"}',
        "pkgs/a/src/index.ts": "export * from './api';\nexport { helper as renamed } from './util.js';\n"
                               "export * as tools from './tools';\nexport default class A {}\n"
                               "export type * from './types';\n",
        "pkgs/a/src/types.ts": "export type Shape = number;\n",
        "pkgs/a/src/api.ts": "export class Used {}\nexport class Unused {}\nexport interface TestOnly {}\n"
                             "const local = 1;\n",
        "pkgs/a/src/util.ts": "export function helper() {}\nexport const hidden = 1;\n",
        "pkgs/a/src/tools.ts": "export const hammer = 1;\nexport const saw = 2;\n",
        "pkgs/a/src/internal.ts": "export const secret = 1;\n",
        "pkgs/b/package.json": '{"name": "@t/b", "exports": {".": {"types": "./dist/index.d.ts", '
                               '"import": "./dist/index.js"}, "./*": "./dist/*.js"}}',
        "pkgs/b/tsconfig.json": '{ // comment\n "compilerOptions": {"paths": {"~/*": ["./src/*"],},},}',
        "pkgs/b/src/index.ts": "import type { Used, Shape } from '@t/a';\nimport { renamed, tools } from '@t/a';\n"
                               "import * as a from '@t/a';\nimport { secret } from '../../a/dist/internal';\n"
                               "import { wild } from '~/deep';\n// tools.saw is only named in a comment\n"
                               "const label = 'and in a string: tools.saw';\n"
                               "export const b1 = [renamed, tools.hammer, a.default, secret, wild];\n",
        "pkgs/b/src/deep.ts": "export const wild = 1;\n",
        "pkgs/b/src/Comp.vue": "<template><p/></template>\n<script setup lang=\"ts\">\n"
                               "const { run } = require('@t/c');\n</script>\n",
        "pkgs/b/src/b.test.ts": "import { TestOnly } from '@t/a';\n",
        "pkgs/c/package.json": '{"name": "@t/c"}',
        "pkgs/c/index.js": "module.exports = { run() {} };\n",
        "pkgs/c/gen.js": "module.exports.made = require('@t/b/deep').wild;\n",
        "pkgs/c/interop.js": "import b from '@t/b';\nexport const made2 = b.b1;\n",
    }
    mmap = {"modules": {m: [f"pkgs/{m}/**"] for m in "abc"}, "exclude": ["**/*.test.ts"],
            "residual": None}
    with tempfile.TemporaryDirectory() as root:
        for rel, text in tree.items():
            os.makedirs(os.path.dirname(os.path.join(root, rel)), exist_ok=True)
            open(os.path.join(root, rel), "w").write(text)
        g = Graph(root, mmap, frozen_matcher("selftest", mmap))
        body = measure(g)
    c, short = body["counts"], lambda rows, *k: sorted(  # noqa: E731
        tuple(os.path.basename(r[x]) if x != "name" else r[x] for x in k) for r in rows)
    assert not g.unreadable_tsconfig and c["files_scanned"] == 12, c
    # surface: a = Used, Unused, TestOnly, Shape, helper, hammer, saw, default; b = b1 and the
    # wildcard files deep.ts and Comp.vue; c = the CommonJS default of index.js
    assert c["surface_symbols"] == 12 and c["surface_symbols_wildcard_only"] == 2, c
    assert c["surface_symbols_beyond_one_reexport_step"] == 0, c
    assert short(body["dead"], "file", "name") == [
        ("Comp.vue", "default"), ("api.ts", "TestOnly"), ("api.ts", "Unused"),
        ("tools.ts", "saw")], body["dead"]
    # references: Used, Shape, helper (renamed, through util.js), hammer, default of a, secret
    # (bypassing), default of c (required name), wild (deep subpath under the wildcard),
    # b1 (member of a default import of a file without a default export)
    assert c["references_resolved_to_named_module"] == 9 and c["references_unresolved"] == 0, c
    assert short(body["bypassing"], "from_file", "file", "name") == [
        ("index.ts", "internal.ts", "secret")], body["bypassing"]
    assert body["modules"]["a"] == {"surface_symbols": 8, "dead_symbols": 3,
                                    "inbound_references": 6, "bypassing_references": 1}
    rows = values("t", body)["rows"]
    assert [(r["numerator"], r["denominator"], r["value"]) for r in rows] == [
        (1, 9, 0.1111), (4, 12, 0.3333)], rows
    print("selftest ok")


def main(argv):
    if argv[:1] == ["--selftest"]:
        return selftest()
    if argv[:1] == ["--mutate"] and len(argv) == 3:
        return mutate(argv[1], argv[2])
    if not argv or argv[0] not in REPOS:
        sys.exit(__doc__)
    stem, opts = argv[0], dict(zip(argv[1::2], argv[2::2]))
    run(stem, opts.get("--root", f"workdir/{CLONE_DIR.get(stem, stem)}"),
        opts.get("--out", f"data/raw/{stem}/smells"))


if __name__ == "__main__":
    main(sys.argv[1:])
