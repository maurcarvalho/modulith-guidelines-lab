#!/usr/bin/env python3.13
"""Symbol graph (instrument I2) for the PHP repositories: BE1 (symbol reading)
and EV3 (dead public surface), as defined in analysis/SMELL-RULEBOOKS.md,
Part 3, "I2 Symbol graph, BE1 (symbol reading), and EV3".

One syntax-tree pass per file (tree-sitter). A symbol is a named top-level
declaration, identified by module, file, and name. A reference is a name
written in code of a file of another module, resolved by PHP name resolution
through the namespace and the use table of that file, or written fully
qualified. No type inference, no data flow, no strings, no comments. Module
assignment is the frozen matcher (scripts/smells_gate.py). The public-surface
convention of each repository is the one its frozen api_boundary_ratio used
(CONFIG below); nothing here reads a smell value to decide anything.

Usage (from the lab root):
  python3.13 scripts/smells_symbols_php.py <repo>      # -> data/raw/<repo>/smells/{symbols,values_symbols}.json
  python3.13 scripts/smells_symbols_php.py <repo> --root <copied-tree>
                                                       # -> <copied-tree>.symbols.json, checked against
                                                       #    the mutation manifest when the tree has one
  python3.13 scripts/smells_symbols_php.py <repo> --list-bypassing   # also print each bypassing reference
  python3.13 scripts/smells_symbols_php.py --mutate <src-dir> <dst-dir>   # repo = basename of <src-dir>
  python3.13 scripts/smells_symbols_php.py --selftest
"""
import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
import time
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tree_sitter import Query, QueryCursor  # noqa: E402

from ast_crosscheck_php import LANG, PARSER, resolve_name, text_of, use_clauses  # noqa: E402
from smells_gate import CLONE_DIR, frozen_matcher  # noqa: E402

MANIFEST = ".smells_symbols_mutations.json"
CLASSLIKE = ("class", "interface", "trait", "enum")

# Surface conventions, each the one the frozen api_boundary_ratio was measured
# with. `surface` takes one declaration {file, name, kind, doc}.
CONFIG = {
    "modular-monolith-laravel": {
        "convention": "Every top-level declaration of a file under a Contracts/ directory of a module "
                      "(the Contracts layer of the repository's deptrac.yaml) is a surface symbol.",
        "surface": lambda d: "/Contracts/" in d["file"],
        "plugin": (False, "A single application with no package manifest per module and no extension point "
                          "for outside code."),
        "mutation": ("Laracon\\Inventory", "src/Inventory", "Contracts", "Domain",
                     "Laracon\\Order", "src/Order/Application"),
    },
    "magento2": {
        "convention": "Every top-level declaration of a PHP file under the Api/ service-contract directory of "
                      "a module (app/code/Magento/<Dir>/Api/**) is a surface symbol.",
        "surface": lambda d: d["file"].split("/")[4:5] == ["Api"],
        "plugin": (True, "Each module ships a composer.json of type magento2-module and the Api/ service "
                         "contracts are the documented interface for third-party extensions."),
        "mutation": ("Magento\\Catalog", "app/code/Magento/Catalog", "Api", "Model",
                     "Magento\\Sales", "app/code/Magento/Sales/Model"),
    },
    "shopware": {
        "convention": "Every class, interface, trait, or enum whose own docblock does not carry @internal is "
                      "a surface symbol (the convention the repository enforces with its InternalClassRule).",
        "surface": lambda d: d["kind"] in CLASSLIKE and "@internal" not in d["doc"],
        "plugin": (True, "The repository ships a plugin system (src/Core/Framework/Plugin) and marks with "
                         "@internal what plugins must not rely on."),
        "mutation": ("Shopware\\Core\\Content", "src/Core/Content", "SmellsMut", "SmellsMut",
                     "Shopware\\Storefront", "src/Storefront/SmellsMut"),
    },
    "sylius": {
        "convention": "Every interface declared in a non-test file of a package is a surface symbol (the "
                      "interface convention of the Sylius resource pattern).",
        "surface": lambda d: d["kind"] == "interface",
        # test directories inside a package, as scripts/sylius_graph.py reads them
        "test": re.compile(r"/(Tests|tests|spec|test)/"),
        "plugin": (True, "Each of the 41 packages has its own composer.json and is published as a separate "
                         "sylius/* package that plugins and applications build on."),
        "mutation": ("Sylius\\Component\\Order", "src/Sylius/Component/Order", "Model", "Model",
                     "Sylius\\Component\\Core", "src/Sylius/Component/Core/Model"),
    },
}

COMMON_CAVEATS = [
    "A reference is one pair of a referencing file and a referenced symbol: several uses of one symbol in "
    "one file are one reference. The count of single uses is in counts.reference_occurrences_to_named_module.",
    "A use statement binds a name and is not itself a reference; a symbol that a file imports and never "
    "names in code is not referenced by that file. The values with such imports counted are in "
    "counts.with_import_only.",
    "Names inside comments, docblocks, and string literals are not references.",
    "A reference is unresolved when its name has no declaration in a scanned file (for example a class "
    "generated at build time) and its namespace is one in which exactly one module declares symbols, that "
    "module being named and not the module of the referencing file. It is in no numerator or denominator. "
    "A name in a namespace with no scanned declaration (vendor code, excluded directories) is not counted "
    "at all.",
    "PHP has no re-export statement; class_alias(Original::class, 'Alias') at any depth of a file is read "
    "as the re-export and followed one level.",
    "Not read: constants created with define(), functions and constants used by an unqualified name "
    "without a use function or use const statement, declarations nested in a conditional block, dynamic "
    "class names, and references made in XML, YAML, or template configuration.",
    "Class names are matched without regard to case; where one qualified name is declared in two scanned "
    "files the first file in path order is the declaration (counts.duplicate_declarations).",
]

QUERY = Query(LANG, """
(namespace_definition name: (namespace_name) @ns)
(namespace_use_declaration) @use
(class_declaration name: (name) @class)
(interface_declaration name: (name) @interface)
(trait_declaration name: (name) @trait)
(enum_declaration name: (name) @enum)
(function_definition name: (name) @function)
(const_declaration (const_element . (name) @const))
(qualified_name) @ref
(relative_name) @ref
(named_type (name) @ref)
(object_creation_expression (name) @ref)
(scoped_call_expression scope: (name) @ref)
(class_constant_access_expression . (name) @ref)
(scoped_property_access_expression scope: (name) @ref)
(base_clause (name) @ref)
(class_interface_clause (name) @ref)
(use_declaration (name) @ref)
(binary_expression operator: "instanceof" right: (name) @ref)
(attribute (name) @ref)
(function_call_expression function: (name) @fref)
""")
TOP = {"program", "namespace_definition", "compound_statement"}
ALIAS_RE = re.compile(r"""class_alias\(\s*(\\?[\w\\]+)::class\s*,\s*(?:['"]\\*([\w\\]+)['"]|(\\?[\w\\]+)::class)""")
GENERATED_SUFFIX = ("factory", "\\proxy", "\\interceptor", "extensioninterface", "extension")


def parse(src):
    """One PHP source (bytes) -> (declarations, referenced names, imported names, class aliases)."""
    caps = QueryCursor(QUERY).captures(PARSER.parse(src).root_node)
    namespaces = sorted((n.start_byte, text_of(n)) for n in caps.get("ns", []))

    def ns_at(byte):
        cur = ""
        for start, name in namespaces:
            if start <= byte:
                cur = name
        return cur

    # shortcut: one use table per file (PHP scopes it per namespace block);
    # upgrade if a repository ships multi-namespace files that reuse an alias.
    aliases, fn_aliases, imports = {}, {}, []
    for decl in caps.get("use", []):
        for fqcn, alias, is_class in use_clauses(decl):
            (aliases if is_class else fn_aliases)[alias.lower()] = fqcn
            imports.append(fqcn)

    decls = []
    for kind in CLASSLIKE + ("function", "const"):
        for n in caps.get(kind, []):
            d = n.parent.parent if kind == "const" else n.parent
            p = d.parent
            while p is not None and p.type in TOP:
                p = p.parent
            if p is not None:  # nested in a class, a function, or a conditional block
                continue
            doc, s = "", d.prev_sibling
            while s is not None and s.type == "comment":
                doc, s = s.text.decode("utf-8", "replace") + doc, s.prev_sibling
            ns, name = ns_at(d.start_byte), text_of(n)
            decls.append({"fqn": (ns + "\\" + name) if ns else name, "name": name, "kind": kind, "doc": doc})

    names, seen = [], set()
    for n in caps.get("ref", []):
        if n.id in seen or n.parent.type == "namespace_use_clause":
            continue
        seen.add(n.id)
        name = text_of(n)
        if name.lower() not in ("self", "static", "parent"):
            names.append(resolve_name(name, ns_at(n.start_byte), aliases))
    for n in caps.get("fref", []):
        if text_of(n).lower() in fn_aliases:
            names.append(fn_aliases[text_of(n).lower()])

    alias_defs = []
    if b"class_alias" in src:
        ns = namespaces[0][1] if namespaces else ""
        for m in ALIAS_RE.finditer(src.decode("utf-8", "replace")):
            new = m.group(2).replace("\\\\", "\\") if m.group(2) else resolve_name(m.group(3), ns, aliases)
            alias_defs.append((new, resolve_name(m.group(1), ns, aliases)))
    return decls, names, imports, alias_defs


def scope(repo, mmap, cfg):
    """path -> module (the residual included), or None for a file that is not counted."""
    match, residual = frozen_matcher(repo, mmap), mmap.get("residual")
    # a residual named without globs is every other file that no exclude glob matches
    rest = bool(residual) and residual not in mmap["modules"] and not mmap.get("residual_globs")
    excludes, test = mmap.get("exclude", ()), cfg.get("test")

    def module_of(path):
        if test and test.search("/" + path):
            return None
        mod = match(path)
        if mod is None and rest and not any(fnmatch.fnmatch(path, g) for g in excludes):
            return residual
        return mod
    return module_of


def analyze(paths, read, module_of, residual, surface):
    files = {p: m for p in sorted(paths) if p.endswith((".php", ".phtml")) and (m := module_of(p))}
    parsed = {p: parse(read(p)) for p in files}

    index, ns_mods, dup = {}, defaultdict(set), 0
    for p, (decls, _, _, _) in parsed.items():
        for d in decls:
            key = d["fqn"].lower()
            ns_mods[key.rpartition("\\")[0]].add(files[p])
            if key in index:
                dup += 1
                continue
            d = dict(d, file=p, module=files[p])
            d["surface"] = d["module"] != residual and bool(surface(d))
            index[key] = d
    alias_of = {}
    for p, (_, _, _, alias_defs) in parsed.items():
        for new, orig in alias_defs:
            if orig.lower() in index and new.lower() not in index:
                alias_of[new.lower()] = orig.lower()

    def target(fqn):
        key = fqn.lower()
        key = key if key in index else alias_of.get(key)
        return key

    refs, imported, unresolved = Counter(), set(), set()
    for p, (_, names, imports, _) in parsed.items():
        src = files[p]
        for fqn in names:
            key = target(fqn)
            if key:
                if index[key]["module"] != src:
                    refs[(p, key)] += 1
                continue
            mods = ns_mods.get(fqn.lower().rpartition("\\")[0], ())
            if len(mods) == 1 and not mods & {src, residual}:
                unresolved.add((p, fqn.lower()))
        for fqn in imports:
            key = target(fqn)
            if key and index[key]["module"] not in (src, residual):
                imported.add((p, key))

    named = sorted({m for m in files.values() if m != residual} | {d["module"] for d in index.values()
                                                                   if d["module"] != residual})
    mods = {m: {"surface_symbols": 0, "dead_symbols": 0, "inbound_references": 0, "bypassing_references": 0}
            for m in named}
    to_named = {k: n for k, n in refs.items() if index[k[1]]["module"] != residual}
    used = {key for _, key in to_named}
    used_or_imported = used | {key for _, key in imported}
    dead, bypassing = [], []
    for key, d in index.items():
        if d["surface"]:
            mods[d["module"]]["surface_symbols"] += 1
            if key not in used:
                mods[d["module"]]["dead_symbols"] += 1
                dead.append({"module": d["module"], "file": d["file"], "name": d["name"]})
    for (p, key) in to_named:
        d = index[key]
        mods[d["module"]]["inbound_references"] += 1
        if not d["surface"]:
            mods[d["module"]]["bypassing_references"] += 1
            bypassing.append({"from_file": p, "from_module": files[p], "module": d["module"],
                              "file": d["file"], "name": d["name"]})
    both = set(to_named) | imported
    surface_n = sum(m["surface_symbols"] for m in mods.values())
    counts = {
        "files_scanned": len(files),
        "files_in_named_modules": sum(1 for m in files.values() if m != residual),
        "files_in_residual": sum(1 for m in files.values() if m == residual),
        "declarations": len(index),
        "declarations_in_named_modules": sum(1 for d in index.values() if d["module"] != residual),
        "duplicate_declarations": dup,
        "class_aliases_followed": len(alias_of),
        "surface_symbols": surface_n,
        "dead_symbols": len(dead),
        "references_total": len(refs) + len(unresolved),
        "references_resolved_to_named_module": len(to_named),
        "references_resolved_to_residual": len(refs) - len(to_named),
        "references_unresolved": len(unresolved),
        "references_unresolved_generated_suffix": sum(1 for _, f in unresolved if f.endswith(GENERATED_SUFFIX)),
        "references_from_residual_to_named_module": sum(1 for p, _ in to_named if files[p] == residual),
        "bypassing_references": len(bypassing),
        "reference_occurrences_to_named_module": sum(to_named.values()),
        "bypassing_occurrences": sum(n for k, n in to_named.items() if not index[k[1]]["surface"]),
        "with_import_only": {
            "references": len(both),
            "bypassing_references": sum(1 for _, key in both if not index[key]["surface"]),
            "dead_symbols": sum(1 for key, d in index.items() if d["surface"] and key not in used_or_imported),
        },
    }
    key3 = lambda r: tuple(r.values())  # noqa: E731
    return {"modules": mods, "dead": sorted(dead, key=key3), "bypassing": sorted(bypassing, key=key3),
            "counts": counts}


def share(n, d):
    return round(n / d, 4) if d else None


def rows(counts):
    return [
        {"smell": "BE1", "measure": "bypass_reference_share", "reading": "symbol",
         "value": share(counts["bypassing_references"], counts["references_resolved_to_named_module"]),
         "numerator": counts["bypassing_references"],
         "denominator": counts["references_resolved_to_named_module"], "instrument": "I2", "note": ""},
        {"smell": "EV3", "measure": "dead_surface_share", "reading": "no-wiring-exclusion",
         "value": share(counts["dead_symbols"], counts["surface_symbols"]),
         "numerator": counts["dead_symbols"], "denominator": counts["surface_symbols"],
         "instrument": "I2", "note": ""},
    ]


def dump(obj, path):
    with open(path, "w") as fh:
        json.dump(obj, fh, indent=1, ensure_ascii=False)
        fh.write("\n")


def run(repo, root=None, list_bypassing=False):
    cfg = CONFIG[repo]
    mmap = json.load(open(f"data/module-maps/{repo}.json"))
    metrics = json.load(open(f"data/raw/{repo}/metrics.json"))
    if root:
        base = root
        paths = [os.path.relpath(os.path.join(d, f), root) for d, _, fs in os.walk(root) for f in fs]
    else:
        base = os.path.join("workdir", CLONE_DIR.get(repo, repo))
        git = lambda *a: subprocess.check_output(["git", "-C", base, *a], text=True)  # noqa: E731
        if git("rev-parse", "HEAD").strip() != metrics["sha"]:
            sys.exit(f"{base} is not at the pinned SHA {metrics['sha']}")
        paths = git("ls-tree", "-r", "--name-only", metrics["sha"]).splitlines()

    def read(path):
        with open(os.path.join(base, path), "rb") as fh:
            return fh.read()

    t0 = time.time()
    residual = mmap.get("residual")
    res = analyze(paths, read, scope(repo, mmap, cfg), residual, cfg["surface"])
    counts = res["counts"]
    caveats = list(COMMON_CAVEATS)
    if metrics.get("sampled"):
        caveats.append("metrics.json marks the repository as sampled, but its sample scopes only the ISI "
                       "frame: the frozen graph and api_boundary_ratio cover every module, and so does this "
                       "run. No sampling is applied.")
    out = {"repo": metrics["repo"], "sha": metrics["sha"], "convention": cfg["convention"],
           "residual": residual, "modules": res["modules"], "dead": res["dead"], "counts": counts,
           "publishes_plugin_api": cfg["plugin"][0], "publishes_plugin_api_evidence": cfg["plugin"][1],
           "sampled": False, "caveats": caveats}
    values = {"repo": metrics["repo"], "rows": rows(counts)}
    if root:
        dump(dict(out, rows=values["rows"]), root.rstrip("/") + ".symbols.json")
    else:
        os.makedirs(f"data/raw/{repo}/smells", exist_ok=True)
        dump(out, f"data/raw/{repo}/smells/symbols.json")
        dump(values, f"data/raw/{repo}/smells/values_symbols.json")
    print(json.dumps({"repo": repo, "seconds": round(time.time() - t0, 1), "counts": counts,
                      "rows": [(r["smell"], r["value"], r["numerator"], r["denominator"])
                               for r in values["rows"]]}, indent=1))
    if list_bypassing:
        for b in res["bypassing"]:
            print("bypassing", b["from_file"], "->", b["file"], b["name"])
    manifest = os.path.join(root, MANIFEST) if root else None
    if manifest and os.path.exists(manifest):
        m = json.load(open(manifest))
        dead = {(d["file"], d["name"]) for d in res["dead"]}
        byp = {(b["from_file"], b["file"], b["name"]) for b in res["bypassing"]}
        checks = {"(a) unreferenced surface symbol is dead": tuple(m["dead"]) in dead,
                  "(b) referenced surface symbol is not dead": tuple(m["live"]) not in dead,
                  "(c) reference to a non-surface symbol bypasses": tuple(m["bypass"]) in byp}
        for name, ok in checks.items():
            print("mutation check", name + ":", "PASS" if ok else "FAIL")
        if not all(checks.values()):
            sys.exit(1)


def mutate(src, dst):
    """Copy a tree and inject, in new files of existing named modules, one dead surface symbol, one
    surface symbol used from another module, and one reference to a non-surface symbol."""
    ns, pdir, sdir, idir, cns, cdir = CONFIG[os.path.basename(src.rstrip("/"))]["mutation"]
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns(".git", "vendor", "node_modules"))

    def put(rel, body):
        os.makedirs(os.path.dirname(os.path.join(dst, rel)), exist_ok=True)
        with open(os.path.join(dst, rel), "x") as fh:
            fh.write("<?php\n\n" + body)
        return rel

    dead = put(f"{pdir}/{sdir}/SmellsMutDead.php", f"namespace {ns}\\{sdir};\n\ninterface SmellsMutDead\n{{\n}}\n")
    live = put(f"{pdir}/{sdir}/SmellsMutLive.php", f"namespace {ns}\\{sdir};\n\ninterface SmellsMutLive\n{{\n}}\n")
    inner = put(f"{pdir}/{idir}/SmellsMutInternal.php",
                f"namespace {ns}\\{idir};\n\n/**\n * @internal\n */\nfinal class SmellsMutInternal\n{{\n}}\n")
    user = put(f"{cdir}/SmellsMutConsumer.php",
               f"namespace {cns}\\{cdir.rsplit('/', 1)[-1]};\n\nuse {ns}\\{sdir}\\SmellsMutLive;\n"
               f"use {ns}\\{idir}\\SmellsMutInternal;\n\n/**\n * @internal\n */\nfinal class SmellsMutConsumer\n{{\n"
               "    public function make(SmellsMutLive $live): SmellsMutInternal\n    {\n"
               "        return new SmellsMutInternal();\n    }\n}\n")
    dump({"dead": [dead, "SmellsMutDead"], "live": [live, "SmellsMutLive"],
          "bypass": [user, inner, "SmellsMutInternal"]}, os.path.join(dst, MANIFEST))
    print("mutated copy at", dst)


def selftest():
    mmap = {"modules": {"A": ["a/**"], "B": ["b/**"], "R": ["r/**"]}, "residual": "R", "exclude": ["**/Tests/**"]}
    tree = {
        "a/Api/Used.php": "<?php\nnamespace A\\Api;\ninterface Used {}\n",
        "a/Api/Unused.php": "<?php\nnamespace A\\Api;\ninterface Unused {}\nfunction helper() {}\nconst LIMIT = 3;\n",
        "a/Api/OnlyTest.php": "<?php\nnamespace A\\Api;\ninterface OnlyTest {}\n",
        "a/Api/ImportOnly.php": "<?php\nnamespace A\\Api;\ninterface ImportOnly {}\n",
        "a/Api/FromResidual.php": "<?php\nnamespace A\\Api;\ninterface FromResidual {}\n",
        "a/Api/Orig.php": "<?php\nnamespace A\\Api;\nclass Orig { const X = 1; public function m() {} }\n",
        "a/Api/Inside.php": "<?php\nnamespace A\\Api;\ninterface Inside {}\n",
        "a/Model/Hidden.php": "<?php\nnamespace A\\Model;\n/** @internal */\nfinal class Hidden implements \\A\\Api\\Inside {}\n",
        "a/aliases.php": "<?php\nclass_alias(\\A\\Api\\Orig::class, 'A\\Legacy\\Old');\n",
        "b/Consumer.php": "<?php\nnamespace B;\nuse A\\Api\\{Used as U, ImportOnly};\nuse A\\Legacy\\Old;\n"
                          "use function A\\Api\\helper;\n"
                          "// \\A\\Api\\Unused in a comment\n"
                          "class Consumer extends Old {\n"
                          "  function f(U $u, U $again) { $s = 'A\\Api\\Unused'; helper();\n"
                          "    return [\\A\\Model\\Hidden::class, new \\A\\Model\\GhostFactory(), new \\R\\Kernel()]; }\n}\n",
        "b/Tests/T.php": "<?php\nnamespace B\\Tests;\nclass T { function f(\\A\\Api\\OnlyTest $x) {} }\n",
        "r/Kernel.php": "<?php\nnamespace R;\nclass Kernel { function f(\\A\\Api\\FromResidual $x) {} }\n",
    }
    cfg = {"surface": lambda d: "/Api/" in d["file"]}
    res = analyze(tree, lambda p: tree[p].encode(), scope("selftest", mmap, cfg), "R", cfg["surface"])
    c, dead = res["counts"], {d["name"] for d in res["dead"]}
    assert c["files_scanned"] == 11, c                                  # the test file is not scanned
    assert c["surface_symbols"] == 9, c                                 # 7 class-likes, 1 function, 1 constant
    # Used, FromResidual (residual consumer), Orig (through the alias), helper (use function) are alive;
    # Inside is used only inside its own module, OnlyTest only from a test, ImportOnly only imported
    assert dead == {"Unused", "LIMIT", "OnlyTest", "ImportOnly", "Inside"}, dead
    assert c["class_aliases_followed"] == 1
    assert [(b["from_file"], b["name"]) for b in res["bypassing"]] == [("b/Consumer.php", "Hidden")]
    assert c["references_resolved_to_named_module"] == 5, c            # Used, Orig, helper, Hidden, FromResidual
    assert c["reference_occurrences_to_named_module"] == 6, c          # Used is written twice
    assert c["references_resolved_to_residual"] == 1 and c["references_unresolved"] == 1, c
    assert c["references_unresolved_generated_suffix"] == 1 and c["references_from_residual_to_named_module"] == 1
    assert c["with_import_only"] == {"references": 6, "bypassing_references": 1, "dead_symbols": 4}, c
    assert "R" not in res["modules"] and res["modules"]["B"]["surface_symbols"] == 0
    assert res["modules"]["A"] == {"surface_symbols": 9, "dead_symbols": 5, "inbound_references": 5,
                                   "bypassing_references": 1}
    r = rows(c)
    assert (r[0]["value"], r[1]["value"]) == (0.2, 0.5556), r
    assert rows(dict(c, surface_symbols=0, dead_symbols=0))[1]["value"] is None
    # the four conventions on single declarations
    d = lambda file, kind, doc="": {"file": file, "name": "X", "kind": kind, "doc": doc}  # noqa: E731
    s = {k: v["surface"] for k, v in CONFIG.items()}
    assert s["modular-monolith-laravel"](d("src/Order/Contracts/Events/X.php", "class"))
    assert not s["modular-monolith-laravel"](d("src/Order/Domain/X.php", "interface"))
    assert s["magento2"](d("app/code/Magento/Catalog/Api/Data/X.php", "interface"))
    assert not s["magento2"](d("app/code/Magento/Catalog/Model/Api/X.php", "class"))
    assert s["shopware"](d("src/Core/Content/X.php", "class", "/** @final */"))
    assert not s["shopware"](d("src/Core/Content/X.php", "class", "/**\n * @internal\n */"))
    assert not s["shopware"](d("src/Core/Content/x.php", "function"))
    assert s["sylius"](d("src/Sylius/Component/Order/X.php", "interface"))
    assert not s["sylius"](d("src/Sylius/Component/Order/X.php", "class"))
    sy = scope("sylius", {"modules": {"C": ["src/C/**"]}, "exclude": []}, CONFIG["sylius"])
    assert sy("src/C/Model/X.php") == "C" and sy("src/C/spec/XSpec.php") is None and sy("other/X.php") is None
    # a docblock is read through attributes; a declaration nested in a block is not a symbol
    decls = parse(b"<?php\nnamespace N;\n/** @internal */\n#[Package('x')]\nclass K {}\n"
                  b"if (true) { class Nested {} }\n")[0]
    assert [(x["fqn"], "@internal" in x["doc"]) for x in decls] == [("N\\K", True)], decls
    print("selftest ok")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["--selftest"]:
        selftest()
    elif len(a) == 3 and a[0] == "--mutate":
        mutate(a[1], a[2])
    elif a and a[0] in CONFIG and a[1:] in ([], ["--list-bypassing"]):
        run(a[0], list_bypassing=bool(a[1:]))
    elif len(a) == 3 and a[0] in CONFIG and a[1] == "--root":
        run(a[0], root=a[2], list_bypassing=True)
    else:
        sys.exit(__doc__)
