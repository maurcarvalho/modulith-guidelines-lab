#!/usr/bin/env python3.13
"""Symbol graph (instrument I2) for the JVM repositories: BE1 (symbol reading)
and EV3 (dead public surface). Definitions: analysis/SMELL-RULEBOOKS.md Part 3,
"I2 Symbol graph, BE1 (symbol reading), and EV3".

  python3.13 scripts/smells_symbols_jvm.py <repo>
  python3.13 scripts/smells_symbols_jvm.py <repo> --tree <dir> <out-dir>
  python3.13 scripts/smells_symbols_jvm.py --mutate <src-dir> <dst-dir>
  python3.13 scripts/smells_symbols_jvm.py --selftest

The first form reads the pinned SHA of workdir/<clone> through git and writes
data/raw/<repo>/smells/symbols.json and values_symbols.json. --mutate exports
the pinned tree of the calibration reference to <dst-dir> and injects known
symbols and references into new files; --tree runs the instrument on such a
copy, writes to <out-dir>, and checks the injected items.

Reading rules (each one is also written to the caveats of the output):
- Symbol: the public top-level type a .java file is named after, identified by
  its path. Surface symbol: such a type at a location the frozen convention of
  the repository exposes (ADAPTERS).
- Reference: one (consumer file, symbol) pair, bound by a single-type import,
  a static or nested import (the enclosing top-level type), a wildcard import
  or the consumer's own package (members used by name in the body), or a
  fully qualified name in the body. No type inference, no data flow.
- Consumers: files of any module of the map, the residual included, that are
  not tests (the gate's test globs) and not under a generated source root.

Stdlib only, deterministic, no network.
"""
import json
import os
import re
import subprocess
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import smells_gate_jvm as GJ  # noqa: E402
from smells_gate import CLONE_DIR, frozen_matcher  # noqa: E402

SCRIPT = "scripts/smells_symbols_jvm.py"
MANIFEST = "zz_symbols_mutation_manifest.json"
SRC_ROOTS = ("/src/main/java/", "/src/main/generated/", "/src/main/generated-src/")
GENERATED = re.compile(r"(^|/)generated[^/]*/")

ADAPTERS = {
    "spring-modulith-with-ddd": {
        "surface": "modulith",
        "convention": "Spring Modulith API packages: public types in the base package of a "
                      "module and in packages whose package-info.java carries @NamedInterface.",
        "plugin": (False, "A single application with no extension point: no META-INF/services "
                          "file and no plugin contract in the tree."),
    },
    "keycloak": {
        "surface": "tier",
        "tier": ["common", "core", "saml-core-api", "server-spi", "server-spi-private"],
        "convention": "Module tier: every public type of the contract-tier modules common, core, "
                      "saml-core-api, server-spi, and server-spi-private is surface; the other "
                      "modules expose nothing.",
        "plugin": (True, "docs/documentation/server_development/topics/providers.adoc documents "
                         "the Service Provider Interfaces that external provider archives "
                         "implement and register through META-INF/services."),
    },
    "elasticsearch": {
        "surface": "jpms",
        "convention": "JPMS exports: public types in packages a module-info.java exports, with a "
                      "qualified export exposed only to the modules it names; modules without "
                      "exports have no declared surface and are left out.",
        "plugin": (True, "libs/plugin-api and libs/plugin-analysis-api export the plugin "
                         "contract and plugins/examples holds sample external plugins."),
    },
}

STRIP = re.compile(r'"""[\s\S]*?"""|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])+\'|//[^\n]*|/\*[\s\S]*?\*/')
IMPORT = re.compile(r"^[ \t]*import\s+(static\s+)?([\w.]+?)(\.\*)?\s*;", re.M)
HEADER = re.compile(r"^[ \t]*(?:import|package)\s[^;]*;", re.M)
IDENT = re.compile(r"\b[A-Z_$][\w$]*")
FQN = re.compile(r"(?<![\w.$])[a-z_]\w*(?:\.[a-z_]\w*)*\.[A-Z]\w*")
KINDS = ("import", "wildcard-member", "same-package", "qualified-name")


def strip(src):
    """Comments out, string literals emptied.
    shortcut: a quote character inside a regex-free char literal is handled, a
    text block holding three quotes escaped is not; upgrade to a syntax tree if
    a symbol count ever depends on one."""
    return STRIP.sub(lambda m: '""' if m.group()[0] == '"' else " ", src)


def dotted(path):
    """(package, type name) from the path below a source root, or None."""
    p = "/" + path
    for r in SRC_ROOTS:
        i = p.find(r)
        if i >= 0:
            pkg, _, name = p[i + len(r):-len(".java")].replace("/", ".").rpartition(".")
            return pkg, name
    return None


# ------------------------------------------------------------- conventions
# surface(module, path, package, consumer_module) -> True (exposed to the
# consumer; to anyone when consumer is None), False, or None (the module has no
# declared surface under the convention).

def modulith_surface(mmap, files):
    base = {m: {g[:-3] for g in gs if g.endswith("/**")} for m, gs in mmap["modules"].items()}
    named = {str(Path(p).parent) for p, t in files.items()
             if p.endswith("/package-info.java") and "@NamedInterface" in strip(t)}
    return lambda mod, path, pkg, consumer: (
        str(Path(path).parent) in base.get(mod, ()) or str(Path(path).parent) in named)


def tier_surface(tier):
    return lambda mod, path, pkg, consumer: mod in tier


def jpms_surface(exports, name_to_module):
    """exports: module -> [[package, "to a, b" or None]], as the frozen
    data/raw/elasticsearch/declared.json holds them."""
    names = defaultdict(set)
    for jn, m in name_to_module.items():
        names[m].add(jn)
    open_, friends = defaultdict(set), defaultdict(dict)
    for m, rows in exports.items():
        for pkg, to in rows:
            if to:
                friends[m].setdefault(pkg, set()).update(
                    t.strip() for t in to.strip()[2:].split(",") if t.strip())
            else:
                open_[m].add(pkg)

    def surface(mod, path, pkg, consumer):
        if not exports.get(mod):
            return None
        if pkg in open_[mod]:
            return True
        if pkg in friends[mod]:
            return consumer is None or bool(names[consumer] & friends[mod][pkg])
        return False
    return surface


# ------------------------------------------------------------------- graph

def analyze(files, module_of, residual, surface):
    """files: path -> text of every non-test .java file of a mapped module
    under a source root. Returns the symbols.json body without the header."""
    decl, by_fq, pkg_types = {}, defaultdict(list), defaultdict(lambda: defaultdict(list))
    code = {}
    for p in sorted(files):
        code[p] = strip(files[p])
        pkg, name = dotted(p)
        if name in ("package-info", "module-info"):
            continue
        public = bool(re.search(
            r"\bpublic\s+(?:(?:final|abstract|sealed|non-sealed|strictfp|static)\s+)*"
            r"(?:class|interface|enum|record|@interface)\s+%s\b" % re.escape(name), code[p]))
        decl[p] = (module_of(p), pkg, name, public)
        by_fq[f"{pkg}.{name}" if pkg else name].append(p)
        pkg_types[pkg][name].append(p)

    n = Counter()

    def resolve(name):
        """Longest prefix of a dotted name that is a declared type."""
        while name:
            hit = by_fq.get(name)
            if hit:
                return hit[0] if len(hit) == 1 else "ambiguous"
            name = name.rpartition(".")[0]
        return None

    refs = {}  # (consumer file, target file) -> kind
    for c in sorted(files):
        if GENERATED.search(c):
            n["generated_files_not_read_as_consumers"] += 1
            continue
        src, (mypkg, _) = code[c], dotted(c)
        found, explicit, wild = {}, {}, []

        def add(target, kind):
            if target == "ambiguous":
                n["references_ambiguous"] += 1
            elif target and target != c:
                found.setdefault(target, kind)

        for static, name, star in IMPORT.findall(src):
            hit = resolve(name)
            if star and not hit:
                wild.append(name)
                continue
            if not star and not static:
                explicit[name.rpartition(".")[2]] = name
            if not hit and (name.rpartition(".")[0] in pkg_types or
                            static and name.rpartition(".")[0].rpartition(".")[0] in pkg_types):
                n["references_unresolved"] += 1
            add(hit, "import")
        body = HEADER.sub(" ", src)
        idents = set(IDENT.findall(body))
        for name in idents & pkg_types[mypkg].keys():  # the consumer's own package
            if explicit.get(name, f"{mypkg}.{name}") == f"{mypkg}.{name}":  # JLS 7.5.1 shadowing
                ps = pkg_types[mypkg][name]
                add(ps[0] if len(ps) == 1 else "ambiguous", "same-package")
        for w in wild:
            for name in idents & pkg_types[w].keys():
                if name not in explicit and name not in pkg_types[mypkg]:
                    ps = pkg_types[w][name]
                    add(ps[0] if len(ps) == 1 else "ambiguous", "wildcard-member")
        for q in set(FQN.findall(body)):
            add(resolve(q), "qualified-name")
        for target, kind in found.items():
            refs[(c, target)] = kind

    mods = sorted({m for m in map(module_of, files) if m and m != residual})
    per = {m: Counter() for m in mods}
    used, bypassing = set(), []
    for (c, t), kind in sorted(refs.items()):
        cm, (tm, pkg, name, public) = module_of(c), decl[t]
        n["references_resolved"] += 1
        if cm == tm:
            continue
        n["references_cross_module"] += 1
        n[f"cross_module_by_{kind}"] += 1
        if tm == residual:
            n["references_into_residual"] += 1
            continue
        n["references_resolved_to_named_module"] += 1
        used.add(t)
        exposed = surface(tm, t, pkg, cm)
        if exposed is None:
            n["references_into_modules_without_declared_surface"] += 1
            continue
        per[tm]["inbound_references"] += 1
        if not (exposed and public):
            per[tm]["bypassing_references"] += 1
            n["bypassing_exposed_location_not_public" if exposed else
              "bypassing_location_not_exposed"] += 1
            bypassing.append({"from_module": cm, "file": c, "to_module": tm,
                              "target_file": t, "name": name, "kind": kind})
    dead = []
    for t, (tm, pkg, name, public) in sorted(decl.items()):
        if tm == residual or not surface(tm, t, pkg, None):
            continue
        if not public:
            n["primary_types_not_public_at_exposed_locations"] += 1
            continue
        per[tm]["surface_symbols"] += 1
        n["surface_symbols_in_generated_files"] += bool(GENERATED.search(t))
        if t not in used:
            per[tm]["dead_symbols"] += 1
            n["dead_symbols_in_generated_files"] += bool(GENERATED.search(t))
            dead.append({"module": tm, "file": t, "name": name})
    keys = ("surface_symbols", "dead_symbols", "inbound_references", "bypassing_references")
    n["files_scanned"] = len(files)
    n["declarations"] = len(decl)
    n["ambiguous_type_names"] = sum(len(v) > 1 for v in by_fq.values())
    n["references_total"] = n["references_resolved"] + n["references_unresolved"] \
        + n["references_ambiguous"]
    for k in ("references_unresolved", "references_ambiguous", "references_into_residual",
              "references_into_modules_without_declared_surface", *(f"cross_module_by_{k}" for k in KINDS)):
        n[k] += 0
    return {"modules": {m: {k: per[m][k] for k in keys} for m in mods},
            "dead": dead, "bypassing": bypassing, "counts": dict(sorted(n.items()))}


# ------------------------------------------------------------------ driver

def read_git(clone, sha, paths):
    """Blobs of the pinned tree, through one git cat-file process."""
    env = dict(os.environ, GIT_NO_LAZY_FETCH="1")
    out = subprocess.run(["git", "-C", str(clone), "cat-file", "--batch"], env=env, check=True,
                         input="".join(f"{sha}:{p}\n" for p in paths).encode(),
                         capture_output=True).stdout
    files, i = {}, 0
    for p in paths:
        j = out.index(b"\n", i)
        kind, size = out[i:j].split()[1:3]
        assert kind == b"blob", (p, out[i:j])
        files[p] = out[j + 1:j + 1 + int(size)].decode(errors="replace")
        i = j + 2 + int(size)
    return files


def run(name, tree=None, out_dir=None):
    t0 = time.time()
    cfg = ADAPTERS[name]
    mmap = json.loads((ROOT / "data" / "module-maps" / f"{name}.json").read_text())
    metrics = json.loads((ROOT / "data" / "raw" / name / "metrics.json").read_text())
    residual, module_of = mmap.get("residual"), frozen_matcher(name, mmap)
    if tree:
        sha = metrics["sha"] + "+mutation"
        listing = sorted(p.relative_to(tree).as_posix() for p in Path(tree).rglob("*.java"))
    else:
        clone, sha = ROOT / "workdir" / CLONE_DIR.get(name, name), metrics["sha"]
        listing = [p for p in GJ.git(clone.name, "ls-tree", "-r", "--name-only", sha).splitlines()
                   if p.endswith(".java")]
    skipped, paths = Counter(), []
    for p in listing:
        if module_of(p) is None:
            continue
        if GJ.is_test(p):
            skipped["java_files_skipped_as_tests"] += 1
        elif dotted(p) is None:
            skipped["java_files_outside_source_roots"] += 1
        else:
            paths.append(p)
    files = ({p: (Path(tree) / p).read_text(errors="replace") for p in paths} if tree
             else read_git(clone, sha, paths))

    if cfg["surface"] == "modulith":
        surface = modulith_surface(mmap, files)
    elif cfg["surface"] == "tier":
        surface = tier_surface(set(cfg["tier"]))
    else:
        d = json.loads((ROOT / "data" / "raw" / name / "declared.json").read_text())["jpms"]
        surface = jpms_surface(d["exports"], d["name_to_module"])
    res = analyze(files, module_of, residual, surface)
    res["counts"].update(skipped)
    c = res["counts"] = dict(sorted(res["counts"].items()))
    for m in mmap["modules"]:  # a named module with no file in scope still has a row
        if m != residual:
            res["modules"].setdefault(m, dict.fromkeys(
                ("surface_symbols", "dead_symbols", "inbound_references", "bypassing_references"), 0))
    res["modules"] = dict(sorted(res["modules"].items()))
    surf = sum(m["surface_symbols"] for m in res["modules"].values())
    inbound = sum(m["inbound_references"] for m in res["modules"].values())
    caveats = [
        "Symbol: the public top-level type a .java file is named after. Under the three JVM "
        "conventions an exposed package or module exposes its public types only, so a "
        "package-private type at an exposed location is not a surface symbol, and a reference to "
        "one counts as bypassing (counts.bypassing_exposed_location_not_public). Secondary "
        "top-level types of a file and nested types are not symbols; a reference to a nested type "
        "or a static member counts for the enclosing top-level type.",
        "Reference: one pair of consumer file and symbol, however often the name is used in the "
        "file. An import statement is a reference even when the body does not use the name.",
        "A member of the consumer's own package used by name is read as a reference (Java binds "
        "it without an import; packages split across modules make such references cross-module). "
        "A single-type import of the same simple name shadows it (JLS 7.5.1).",
        "A wildcard import counts for each public or non-public type of that package whose name "
        "occurs as an identifier in the body, unless a single-type import or a type of the "
        "consumer's own package has the same name.",
        "A fully qualified name is read where the body spells package segments in lower case "
        "followed by a capitalized type name that is a declared type of the repository.",
        "Java has no re-exporting file, so the one-level re-export rule has no case here.",
        "Tests are the gate's test globs (scripts/smells_gate_jvm.py TEST_GLOBS); generated files "
        "are those under a path segment that starts with `generated`. Neither is read as a "
        "consumer. Test files hold no symbols; generated files do (the definition excludes only "
        "references from them), counted in counts.surface_symbols_in_generated_files. No vendored "
        "Java source is identified by a path rule, so none is excluded.",
        "A type name declared in two files is ambiguous: references to it are not resolved "
        "(counts.references_ambiguous). references_unresolved counts imports into a package of "
        "the repository that match no declared type.",
        "EV3 is an upper bound: consumers outside the repository, reflection, service-loader "
        "registration, and dependency injection by type are invisible.",
    ]
    if cfg["surface"] == "jpms":
        caveats.append(
            "The exports are read from the frozen data/raw/elasticsearch/declared.json. As in the "
            "frozen api_boundary_ratio, references into modules without JPMS exports are outside "
            "the BE1 denominator (counts.references_into_modules_without_declared_surface) and "
            "those modules hold no surface symbols. A package under a qualified export is surface "
            "for EV3; a reference to it from a module the export does not name is bypassing. "
            "Exports are pooled per module of the map: where a module folds several Gradle "
            "subprojects and only some carry a descriptor, the packages of the others are off "
            "the surface (xpack:esql: only its compute subprojects have a module-info.java).")
    if cfg["surface"] == "modulith":
        caveats.append("Type-level @NamedInterface and open application modules are not read; "
                       "the reference repository uses neither.")
    if metrics.get("sampled"):
        caveats.append(
            "The frozen study sampled only the qualitative per-module analysis; its graph and its "
            "api_boundary_ratio cover the complete module map, and so does this run.")
    plugin, evidence = cfg["plugin"]
    out = {"repo": metrics["repo"], "sha": sha, "instrument": SCRIPT, "convention": cfg["convention"],
           "residual": residual, "modules": res["modules"], "dead": res["dead"],
           "bypassing": res["bypassing"], "counts": c, "publishes_plugin_api": plugin,
           "publishes_plugin_api_evidence": evidence, "sampled": bool(metrics.get("sampled")),
           "caveats": caveats}
    byp = len(res["bypassing"])
    share = lambda a, b: round(a / b, 4) if b else None  # noqa: E731
    outside = c["references_into_modules_without_declared_surface"]
    values = {"repo": metrics["repo"], "rows": [
        {"smell": "BE1", "measure": "bypass_reference_share", "reading": "symbol",
         "value": share(byp, inbound), "numerator": byp, "denominator": inbound,
         "instrument": "I2",
         "note": f"{outside} references into modules without a declared surface are outside "
                 "the denominator" if outside else ""},
        {"smell": "EV3", "measure": "dead_surface_share", "reading": "no-wiring-exclusion",
         "value": share(len(res["dead"]), surf), "numerator": len(res["dead"]),
         "denominator": surf, "instrument": "I2",
         "note": "publishes a plugin or extension API" if plugin else ""}]}
    out_dir = Path(out_dir) if out_dir else ROOT / "data" / "raw" / name / "smells"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "symbols.json").write_text(json.dumps(out, indent=1) + "\n")
    (out_dir / "values_symbols.json").write_text(json.dumps(values, indent=1) + "\n")
    print(f"{name}: files {c['files_scanned']}, surface {surf}, dead {len(res['dead'])}, "
          f"cross-module references to named modules {c['references_resolved_to_named_module']}, "
          f"BE1 {byp}/{inbound}, unresolved {c['references_unresolved']}, "
          f"ambiguous {c['references_ambiguous']}, {time.time() - t0:.1f}s")
    if tree and (Path(tree) / MANIFEST).exists():
        check_mutation(json.loads((Path(tree) / MANIFEST).read_text()), out)
    return out


# ---------------------------------------------------------------- mutation

J = "src/main/java/example/"
MUTATION = {  # new files inside existing named modules of the calibration reference
    J + "catalog/ZzMutDeadSurface.java":
        "package example.catalog;\n\npublic class ZzMutDeadSurface {\n}\n",
    J + "catalog/ZzMutUsedSurface.java":
        "package example.catalog;\n\npublic record ZzMutUsedSurface(String id) {\n}\n",
    J + "catalog/domain/ZzMutInternal.java":
        "package example.catalog.domain;\n\npublic class ZzMutInternal {\n}\n",
    J + "borrow/application/ZzMutConsumer.java":
        "package example.borrow.application;\n\nimport example.catalog.ZzMutUsedSurface;\n"
        "import example.catalog.domain.ZzMutInternal;\n\nclass ZzMutConsumer {\n"
        "    ZzMutUsedSurface used;\n    ZzMutInternal internal;\n}\n",
    # a test-file reference to the dead symbol must not revive it
    "src/test/java/example/borrow/ZzMutDeadSurfaceTest.java":
        "package example.borrow;\n\nimport example.catalog.ZzMutDeadSurface;\n\n"
        "class ZzMutDeadSurfaceTest {\n    ZzMutDeadSurface dead;\n}\n",
}
WANT = {"dead": J + "catalog/ZzMutDeadSurface.java", "used": J + "catalog/ZzMutUsedSurface.java",
        "bypassing": [J + "borrow/application/ZzMutConsumer.java",
                      J + "catalog/domain/ZzMutInternal.java"]}


def mutate(src, dst):
    name = src.name
    assert ADAPTERS[name]["surface"] == "modulith", "the mutation is written for the reference"
    sha = json.loads((ROOT / "data" / "raw" / name / "metrics.json").read_text())["sha"]
    dst.mkdir(parents=True)
    subprocess.run(f"git -C '{src}' archive {sha} | tar -x -C '{dst}'", shell=True, check=True)
    for path, text in MUTATION.items():
        assert not (dst / path).exists()
        (dst / path).write_text(text)
    (dst / MANIFEST).write_text(json.dumps(WANT, indent=1) + "\n")
    print(f"{name}: mutated copy at {dst}")


def check_mutation(want, out):
    dead = {d["file"] for d in out["dead"]}
    byp = {(b["file"], b["target_file"]) for b in out["bypassing"]}
    a, b, c = want["dead"] in dead, want["used"] not in dead, tuple(want["bypassing"]) in byp
    print(f"mutation: (a) unused surface symbol reported dead: {a}; (b) used surface symbol not "
          f"dead: {b}; (c) reference to a non-surface symbol counted as bypassing: {c}")
    assert a and b and c


# ---------------------------------------------------------------- selftest

def selftest():
    R = "src/main/java/"
    f = {
        R + "app/a/Api.java": "package app.a;\npublic interface Api { int K = 1; }\n",
        R + "app/a/Unused.java": "package app.a;\n@Deprecated\npublic final class Unused {}\n",
        R + "app/a/Hidden.java": "package app.a;\nclass Hidden {}\n",
        R + "app/a/OnlyTests.java": "package app.a;\npublic class OnlyTests {}\n",
        R + "app/a/OnlyGen.java": "package app.a;\npublic class OnlyGen {}\n",
        R + "app/a/ByName.java": "package app.a;\npublic class ByName {}\n",
        R + "app/a/Star.java": "package app.a;\npublic class Star {}\n",
        R + "app/a/Shadow.java": "package app.a;\npublic class Shadow {}\n",
        R + "app/a/Nest.java": "package app.a;\npublic class Nest { public static class In {} }\n",
        R + "app/a/Text.java": "package app.a;\npublic class Text {}\n",
        R + "app/a/internal/Impl.java": "package app.a.internal;\npublic class Impl {}\n",
        R + "app/a/web/package-info.java": "@NamedInterface(\"web\")\npackage app.a.web;\n",
        R + "app/a/web/Named.java": "package app.a.web;\npublic @interface Named {}\n",
        R + "app/b/Use.java":
            "package app.b;\nimport app.a.Api;\nimport app.a.internal.Impl;\n"
            "import static app.a.Nest.In;\nimport app.a.web.*;\nimport other.Shadow;\n"
            "// import app.a.Unused;\nclass Use { Api a; Impl i; @Named app.a.ByName n;\n"
            " String s = \"app.a.Text\"; Shadow x; }\n",
        R + "app/b/Wild.java": "package app.b;\nimport app.a.*;\nclass Wild { Star s; Shadow h; }\n",
        R + "app/b/Shadow.java": "package app.b;\nclass Shadow {}\n",
        "src/test/java/app/b/UseTest.java": "package app.b;\nimport app.a.OnlyTests;\nclass UseTest {}\n",
        "src/main/generated/app/b/Gen.java": "package app.b;\nimport app.a.OnlyGen;\nclass Gen {}\n",
        R + "app/Main.java": "package app;\nimport app.a.Unused2;\nimport app.a.web.Named;\nclass Main {}\n",
    }
    mmap = {"modules": {"a": ["src/main/java/app/a/**"], "b": ["src/main/java/app/b/**", "src/test/java/app/b/**",
                              "src/main/generated/app/b/**"],
                        "root": ["src/main/java/app/*.java"]}, "residual": "root"}
    mod = frozen_matcher("selftest", mmap)
    assert GJ.is_test("src/test/java/app/b/UseTest.java")
    files = {p: t for p, t in f.items() if not GJ.is_test(p)}
    r = analyze(files, mod, "root", modulith_surface(mmap, files))
    dead = {d["name"] for d in r["dead"]}
    # used from another module by import, static nested import, qualified name,
    # wildcard member, and named interface: alive. Unused, used only by a test,
    # only by a generated file, only in a comment or a string, or shadowed: dead.
    assert dead == {"Unused", "OnlyTests", "OnlyGen", "Text", "Shadow"}, dead
    assert r["modules"]["a"] == {"surface_symbols": 10, "dead_symbols": 5,
                                 "inbound_references": 7, "bypassing_references": 1}, r["modules"]
    assert [(b["file"], b["name"]) for b in r["bypassing"]] == [(R + "app/b/Use.java", "Impl")]
    assert r["modules"]["b"]["surface_symbols"] == 0  # package-private types only
    assert r["counts"]["references_unresolved"] == 1  # app.a.Unused2
    assert r["counts"]["primary_types_not_public_at_exposed_locations"] == 5

    # module tier and a package split across modules (same-package reference)
    g = {"spi/src/main/java/k/m/Model.java": "package k.m;\npublic interface Model {}\n",
         "spi/src/main/java/k/m/Pkg.java": "package k.m;\nclass Pkg {}\n",
         "impl/src/main/java/k/m/Jpa.java": "package k.m;\nclass Jpa implements Model { Pkg p; }\n",
         "svc/src/main/java/k/s/Svc.java": "package k.s;\nimport k.m.Jpa;\nclass Svc {}\n"}
    r = analyze(g, lambda p: p.split("/")[0], None, tier_surface({"spi"}))
    assert r["modules"]["spi"] == {"surface_symbols": 1, "dead_symbols": 0,
                                   "inbound_references": 2, "bypassing_references": 1}
    assert r["modules"]["impl"]["bypassing_references"] == 1 and not r["dead"]
    assert r["counts"]["bypassing_exposed_location_not_public"] == 1

    # JPMS: unqualified, qualified to a friend, not exported, no descriptor
    h = {"x/src/main/java/o/x/Open.java": "package o.x;\npublic class Open {}\n",
         "x/src/main/java/o/x/q/Friend.java": "package o.x.q;\npublic class Friend {}\n",
         "x/src/main/java/o/x/i/Inner.java": "package o.x.i;\npublic class Inner {}\n",
         "n/src/main/java/o/n/Plain.java": "package o.n;\npublic class Plain {}\n",
         "y/src/main/java/o/y/Y.java": "package o.y;\nimport o.x.Open;\nimport o.x.q.Friend;\n"
                                       "import o.x.i.Inner;\nimport o.n.Plain;\nclass Y {}\n",
         "z/src/main/java/o/z/Z.java": "package o.z;\nimport o.x.q.Friend;\nclass Z {}\n"}
    s = jpms_surface({"x": [["o.x", None], ["o.x.q", "to\n   o.why,\n   java.base"]], "n": []},
                     {"o.why": "y", "o.zed": "z"})
    r = analyze(h, lambda p: p.split("/")[0], None, s)
    assert r["modules"]["x"] == {"surface_symbols": 2, "dead_symbols": 0,
                                 "inbound_references": 4, "bypassing_references": 2}
    assert {(b["from_module"], b["name"]) for b in r["bypassing"]} == {("y", "Inner"), ("z", "Friend")}
    assert r["counts"]["references_into_modules_without_declared_surface"] == 1
    assert r["modules"]["n"]["surface_symbols"] == 0
    print("selftest ok")


def main():
    a = sys.argv[1:]
    if a == ["--selftest"]:
        return selftest()
    if len(a) == 3 and a[0] == "--mutate":
        return mutate(Path(a[1]), Path(a[2]))
    if len(a) == 4 and a[1] == "--tree" and a[0] in ADAPTERS:
        return run(a[0], a[2], a[3])
    if len(a) == 1 and a[0] in ADAPTERS:
        return run(a[0])
    sys.exit(__doc__)


if __name__ == "__main__":
    main()
