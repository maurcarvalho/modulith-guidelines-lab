#!/usr/bin/env python3.13
"""Syntax-tree cross-check of the regex-scan JVM module graphs (extension E2).

Repos: elasticsearch, keycloak, ofbiz-framework.

Method. The frozen per-repo graph script runs UNMODIFIED, in process, twice:
  1. as is, to confirm that it still reproduces the frozen graph.json;
  2. with its reference discovery swapped for a syntax tree. The frozen
     script's IMPORT_RE object is replaced by TreeRefs, which honors the same
     findall() contract but reads references from a tree-sitter parse. File
     scope, module map, FQCN/package resolution, declared graph, and every
     graph metric therefore stay the frozen code, by construction.

Tree-parse discovery:
  Java    import declarations, plus fully qualified names in code (type
          positions, expressions, annotations) that start with the repo's base
          package. module-info.java directives are not read as code names.
  keycloak only: the frozen same-package sibling scan is kept, but the text it
          searches is replaced by the simple names the tree shows in type
          position (strip_comments is swapped), so comments, strings, member
          names, and the inner segment of Outer.Inner no longer match.
  Groovy  the grammar in the language pack has no import or type nodes
          (statements parse as generic command/unit runs), so the tree is used
          to blank comment and string nodes; imports are then read with the
          frozen IMPORT_RE and dotted names with one pattern on the code that
          is left.
Comments, string literals, and text blocks never count.

Usage (from anywhere): python3.13 scripts/ast_crosscheck_jvm.py <repo>
Writes the per-repo record into data/derived/ast_crosscheck_jvm_elixir.json
and prints the tree-parse module edge set.
"""
import contextlib
import csv
import importlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

from tree_sitter import Query, QueryCursor
from tree_sitter_language_pack import get_language, get_parser

ROOT = Path(__file__).resolve().parent.parent
OUT = "data/derived/ast_crosscheck_jvm_elixir.json"
PARSER = "tree-sitter 0.26.1, tree-sitter-language-pack 1.25.2"
MAX_EXAMPLES = 20

REPOS = {
    "elasticsearch": dict(
        csv_name="elastic/elasticsearch", clone="workdir/elasticsearch",
        script="elasticsearch_graph", base="org.elasticsearch",
        args=["--declared", "data/raw/elasticsearch/declared.json"], out_flag=False),
    "keycloak": dict(
        csv_name="keycloak/keycloak", clone="workdir/keycloak",
        script="keycloak_graph", base="org.keycloak", args=[], out_flag=True),
    "ofbiz-framework": dict(
        csv_name="apache/ofbiz-framework", clone="workdir/ofbiz",
        script="ofbiz_graph", base="org.apache.ofbiz", args=[], out_flag=True),
}

# ---------------------------------------------------------------- discovery
JAVA = get_language("java")
JAVA_PARSER = get_parser("java")
GROOVY_PARSER = get_parser("groovy")
Q_REFS = Query(JAVA, """
(import_declaration) @import
[(scoped_type_identifier) (field_access) (scoped_identifier)] @chain
""")
Q_NAMES = Query(JAVA, """
(type_identifier) @n
(method_invocation object: (identifier) @n)
(field_access object: (identifier) @n)
(method_reference . (identifier) @n)
(marker_annotation name: (_) @n)
(annotation name: (_) @n)
""")
CHAIN_FAMILY = ("scoped_type_identifier", "field_access", "scoped_identifier")
CHAIN = re.compile(rb"[\w$]+(?:\.[\w$]+)+")
WS = re.compile(rb"\s+")


def _chain(node):
    text = WS.sub(b"", node.text)
    return text if CHAIN.fullmatch(text) else None


def java_refs(src, base, inline=True):
    """[(is_static, dotted_name, kind, line)] and a had-parse-error flag."""
    root = JAVA_PARSER.parse(src).root_node
    caps = QueryCursor(Q_REFS).captures(root)
    refs = []
    for n in caps.get("import", []):
        name = next((c for c in n.children if c.type in ("scoped_identifier", "identifier")), None)
        if name is None:
            continue
        dotted = WS.sub(b"", name.text).decode()
        if any(c.type == "asterisk" for c in n.children):
            dotted += ".*"
        static = "static " if any(c.type == "static" for c in n.children) else ""
        refs.append((static, dotted, "import", n.start_point[0] + 1))
    prefix = base.encode() + b"."
    chains = sorted(caps.get("chain", []), key=lambda n: n.start_byte) if inline else []
    for n in chains:
        if not src.startswith(prefix, n.start_byte):
            continue
        text = _chain(n)
        p = n.parent
        if text is None or p.type in ("import_declaration", "package_declaration"):
            continue
        if p.type in CHAIN_FAMILY and _chain(p):   # not the maximal dotted name
            continue
        refs.append(("", text.decode(), "inline-fqn", n.start_point[0] + 1))
    return refs, root.has_error


def java_simple_names(src):
    """{simple name: first line} for names the tree shows in type position."""
    names = {}
    for n in QueryCursor(Q_NAMES).captures(JAVA_PARSER.parse(src).root_node).get("n", []):
        if (n.type == "type_identifier" and n.parent.type == "scoped_type_identifier"
                and n.prev_sibling is not None):
            continue                                # Inner of Outer.Inner
        first = n.text.split(b".")[0].strip().decode(errors="replace")
        names.setdefault(first, n.start_point[0] + 1)
    return names


def groovy_refs(src, base, import_re):
    # shortcut: tree used as a lexer only (see module docstring); names inside
    # GString interpolation are blanked with the string. Upgrade when a Groovy
    # grammar with import and type nodes is available.
    root = GROOVY_PARSER.parse(src).root_node
    code = bytearray(src)
    stack = [root]
    while stack:
        n = stack.pop()
        if n.type in ("line_comment", "block_comment", "string"):
            for i in range(n.start_byte, n.end_byte):
                if code[i] != 10:
                    code[i] = 32
        else:
            stack.extend(n.children)
    text = code.decode(errors="replace")
    refs, taken = [], []
    for m in import_re.finditer(text):
        static = "static " if re.match(r"\s*import\s+static\s", m.group(0)) else ""
        refs.append((static, m.group(m.lastindex), "import",
                     text.count("\n", 0, m.start(m.lastindex)) + 1))
        taken.append(m.span())
    # the quote in the lookbehind guards one file where the grammar loses track
    # of string nodes after an escaped quote inside a triple-quoted string
    for m in re.finditer(r"(?<![\w.$'\"])%s(?:\.\w+)+" % re.escape(base), text):
        line_start = text.rfind("\n", 0, m.start()) + 1
        if any(a <= m.start() < b for a, b in taken) or \
                re.match(r"\s*package\s", text[line_start:m.start()]):
            continue
        refs.append(("", m.group(0), "inline-fqn", text.count("\n", 0, m.start()) + 1))
    return refs, False   # ERROR nodes are routine with this grammar; not a signal


def selftest():
    java = b'''package org.acme.a;
import org.acme.b.Imp;
import static org.acme.b.Util.*;
// import org.acme.c.InLineComment;
/*
import org.acme.c.InBlockComment;
*/
@org.acme.d.Ann class A extends Map.Entry {
  String s = "org.acme.c.InString";
  String t = """
import org.acme.c.InTextBlock;
""";
  org.acme.e.Type f = org.acme.f.Call.make(Sib.X, Other::go);
}'''
    refs, err = java_refs(java, "org.acme")
    assert not err
    assert [(r[1], r[2]) for r in refs] == [
        ("org.acme.b.Imp", "import"), ("org.acme.b.Util.*", "import"),
        ("org.acme.d.Ann", "inline-fqn"), ("org.acme.e.Type", "inline-fqn"),
        ("org.acme.f.Call", "inline-fqn")], refs
    names = java_simple_names(java)
    assert {"Map", "Sib", "Other", "String"} <= set(names) and "Entry" not in names \
        and "InString" not in names, names
    groovy = b'''import org.acme.b.Imp
import org.acme.b.*
// import org.acme.c.InComment
/* import org.acme.c.InBlock
import org.acme.c.InBlock2
*/
def s = "org.acme.c.InString"
def v = org.acme.f.Call.make()
'''
    refs, _ = groovy_refs(groovy, "org.acme", re.compile(
        r"^\s*import\s+(?:static\s+)?([\w.]+(?:\.\*)?)(?:\s+as\s+\w+)?\s*;?\s*$", re.M))
    assert [(r[1], r[2]) for r in refs] == [
        ("org.acme.b.Imp", "import"), ("org.acme.b.*", "import"),
        ("org.acme.f.Call.make", "inline-fqn")], refs


# --------------------------------------------- swap-in for the frozen scripts
class SrcText(str):
    """File text that remembers its path, so the discovery shim can pick a
    grammar and log sites per file."""
    path = ""


class SrcPath(type(Path())):
    def read_text(self, *a, **k):
        t = SrcText(super().read_text(*a, **k))
        t.path = self.as_posix()
        return t


class TreeRefs:
    """Stands in for a frozen script's IMPORT_RE (same findall() contract)."""

    def __init__(self, frozen_re, cfg):
        self.frozen_re, self.cfg = frozen_re, cfg
        self.log = {}            # rel -> [(static, name, kind, line)]
        self.error_files = []

    def rel(self, text):
        return text.path[len(self.cfg["clone"]) + 1:]

    def findall(self, text):
        rel, src, base = self.rel(text), text.encode(), self.cfg["base"]
        if rel.endswith(".groovy"):
            refs, err = groovy_refs(src, base, self.frozen_re)
        else:
            refs, err = java_refs(src, base, inline=not rel.endswith("module-info.java"))
        if err:
            self.error_files.append(rel)
        self.log[rel] = refs
        if self.frozen_re.groups == 2:
            return [(s, n) for s, n, _, _ in refs]
        return [n for _, n, _, _ in refs]


def run_frozen(repo, cfg, tree):
    """Run the frozen graph script; returns (graph dict, TreeRefs or None)."""
    mod = importlib.reload(importlib.import_module(cfg["script"]))
    shim, names_log = None, {}
    if tree:
        shim = TreeRefs(mod.IMPORT_RE, cfg)
        mod.Path, mod.IMPORT_RE = SrcPath, shim
        if repo == "keycloak":
            def names_as_text(text):   # replaces strip_comments for the sibling scan
                names = java_simple_names(text.encode())
                names_log[shim.rel(text)] = names
                return " ".join(names)
            mod.strip_comments = names_as_text
        shim.names_log = names_log
    argv = [cfg["script"], "--repo", cfg["clone"], "--map", f"data/module-maps/{repo}.json"] + cfg["args"]
    buf = io.StringIO()
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "graph.json")
        if cfg["out_flag"]:
            argv += ["--out", out]
        old = sys.argv
        sys.argv = argv
        try:
            with contextlib.redirect_stdout(buf):
                mod.main()
        finally:
            sys.argv = old
        g = json.loads(Path(out).read_text() if cfg["out_flag"] else buf.getvalue())
    return g, shim


def normalize(repo, g):
    """Frozen graph.json layout -> edges {(s, d): sites}, sites {(s, d): [(file, ref)]}, metrics."""
    sites = defaultdict(list)
    if repo == "elasticsearch":
        mm = json.loads(Path("data/module-maps/elasticsearch.json").read_text())
        dirs = sorted(((globs[0][:-2], name) for name, globs in mm["modules"].items()),
                      key=lambda x: -len(x[0]))
        edges = {(e["from"], e["to"]): e["sites"] for e in g["module_edges"]}
        for s in g["cross_module_sites"]:
            src = next(name for d, name in dirs if s["file"].startswith(d))
            sites[(src, s["target"])].append((s["file"], s["import"].removeprefix("static ")))
        metrics = dict(violations=g["violation_count"], cycles=g["cycles"],
                       largest_cycle=g["largest_cycle_size"],
                       dependency_attraction=g["dependency_attraction"])
    elif repo == "keycloak":
        edges = {(e["from"], e["to"]): e["sites"] for e in g["actual_edges"]}
        for s in g["cross_module_sites"]:
            ref = ("same-package:" if s["kind"] == "same-package" else "") + s["ref"]
            sites[(s["src_mod"], s["dst_mod"])].append((s["src_file"], ref))
        metrics = dict(violations=len(g["violations"]), cycles=len(g["cycles"]),
                       largest_cycle=max((len(c) for c in g["cycles"]), default=0),
                       dependency_attraction=round(g["fan_in_max"] / len(g["modules"]), 4))
    else:  # ofbiz-framework
        edges = {(e["src"], e["dst"]): e["sites"] for e in g["edges"]}
        for key, lst in g["isi_pair_sites"].items():
            s, d = key.split("->")
            sites[(s, d)] = [tuple(x) for x in lst]
        metrics = dict(violations=None, cycles=g["cycles"],
                       largest_cycle=g["largest_cycle_size"],
                       dependency_attraction=g["dependency_attraction"])
    return dict(edges=edges, sites=sites, metrics=metrics)


# -------------------------------------- shared with ast_crosscheck_elixir.py
def verify_pin(csv_name, clone):
    row = next(r for r in csv.DictReader(open("data/repos.csv")) if r["name"] == csv_name)
    git = lambda *a: subprocess.run(["git", "-C", clone, *a], check=True,
                                    capture_output=True, text=True).stdout.strip()
    head = git("rev-parse", "HEAD")
    if head != row["sha"]:
        sys.exit(f"{clone}: HEAD {head} != pinned {row['sha']}")
    if git("status", "--porcelain", "--untracked-files=no"):
        sys.exit(f"{clone}: tracked files differ from the pinned commit")
    return head


def crosscheck(frozen, scan, tree, annotate=lambda edge, site: {}):
    """Compare the frozen scan graph with the tree-parse graph.

    frozen/scan/tree: dict(edges={(s, d): sites}, sites={(s, d): [(file, ref)]},
    metrics={name: value}); scan is the frozen script re-run today.
    """
    fe, te = frozen["edges"], tree["edges"]
    both, only_scan, only_tree = set(fe) & set(te), set(fe) - set(te), set(te) - set(fe)

    def one_sided(edges, graph, note=False):
        rows = []
        for e in sorted(edges):
            ex = [dict(file=f, ref=r, **(annotate(e, (f, r)) if note else {}))
                  for f, r in sorted(set(graph["sites"].get(e, [])))[:MAX_EXAMPLES]]
            rows.append({"from": e[0], "to": e[1], "sites": graph["edges"][e], "examples": ex})
        return rows

    metrics = {k: {"frozen": frozen["metrics"][k], "tree": tree["metrics"][k]}
               for k in frozen["metrics"]}
    return {
        "scan_reproduced": scan["edges"] == fe and scan["metrics"] == frozen["metrics"],
        "edges_scan": len(fe), "edges_tree": len(te), "edges_both": len(both),
        "edges_only_scan": len(only_scan), "edges_only_tree": len(only_tree),
        "jaccard": round(len(both) / len(set(fe) | set(te)), 4),
        "only_scan": one_sided(only_scan, frozen),
        "only_tree": one_sided(only_tree, tree, note=True),
        "sites_scan": sum(fe.values()), "sites_tree": sum(te.values()),
        "shared_edges_with_different_site_counts": sum(1 for e in both if fe[e] != te[e]),
        "metrics": metrics,
        "metrics_changed": sorted(k for k, v in metrics.items() if v["frozen"] != v["tree"]),
        "tree_edges": [{"from": s, "to": d, "sites": n} for (s, d), n in sorted(te.items())],
    }


def save(repo, record):
    path = Path(OUT)
    data = json.loads(path.read_text()) if path.exists() else {}
    data[repo] = record
    path.write_text(json.dumps(dict(sorted(data.items())), indent=1) + "\n")
    for e in record["tree_edges"]:
        print(f'{e["from"]}\t{e["to"]}\t{e["sites"]}')
    print(json.dumps({k: v for k, v in record.items()
                      if k not in ("tree_edges", "only_scan", "only_tree")}, indent=1),
          file=sys.stderr)


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in REPOS:
        sys.exit(f"usage: ast_crosscheck_jvm.py {{{'|'.join(REPOS)}}}")
    repo = sys.argv[1]
    cfg = REPOS[repo]
    os.chdir(ROOT)
    selftest()
    sha = verify_pin(cfg["csv_name"], cfg["clone"])
    frozen = normalize(repo, json.loads(Path(f"data/raw/{repo}/graph.json").read_text()))
    scan = normalize(repo, run_frozen(repo, cfg, tree=False)[0])
    g, shim = run_frozen(repo, cfg, tree=True)
    assert shim.log, "discovery shim was never called"
    tree = normalize(repo, g)

    by_file = {}          # rel -> name -> [(kind, line)], in source order
    for rel, refs in shim.log.items():
        for _, name, kind, line in refs:
            by_file.setdefault(rel, {}).setdefault(name, []).append((kind, line))

    def occurrences(f, ref):
        if ref.startswith("same-package:"):
            return [("same-package", shim.names_log.get(f, {}).get(ref.rsplit(".", 1)[-1]))]
        return by_file[f][ref]

    kinds = Counter(kind for lst in tree["sites"].values() for f, ref in set(lst)
                    for kind, _ in occurrences(f, ref))

    def annotate(edge, site):
        occ = occurrences(*site)
        return {"line": occ[0][1], "kind": "+".join(sorted({k for k, _ in occ}))}

    record = {"sha": sha, "parser": PARSER, "frozen_script": f"scripts/{cfg['script']}.py",
              "files_parsed": len(shim.log),
              "files_with_parse_errors": len(shim.error_files),
              "tree_sites_by_kind": dict(sorted(kinds.items()))}
    record.update(crosscheck(frozen, scan, tree, annotate))
    save(repo, record)


if __name__ == "__main__":
    main()
