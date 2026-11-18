#!/usr/bin/env python3.13
"""Syntax-tree cross-check of the scan-derived Ruby module graphs (EXTENSION-PLAN E2).

For each repository the FROZEN extraction script (scripts/<repo>_graph.py) is run
unmodified, in-process, so its module map, constant index, and longest-prefix
resolution are reused exactly. Only reference discovery is replaced: every source
file the frozen script reads is served as a byte-aligned MASK built from a
tree-sitter parse, in which only constant-reference nodes survive and every other
byte (comments, string and heredoc bodies, symbols, hash keys, identifiers, ERB
template text) is a space. Line structure is preserved. The frozen regex then
tokenizes a text that contains nothing but syntax-tree constant references.

What counts as a reference: a `constant` or a static `scope_resolution` chain
(A::B::C, ::A::B). Not counted: class/module definition names, constant
assignment targets, method names (`Integer(x)`, `def Foo`), and the constant after
a dynamic scope (`obj.klass::X`). Constants inside `#{}` interpolation count.

Per-repo adaptations (the frozen script dictates them):
  keep_defs  discourse, canvas-lms: these scans read definitions from file content
             and skip definition names themselves, so the mask keeps the
             `class`/`module`/`end` keywords and definition names in place.
  raw_first  discourse, canvas-lms: the frozen script reads each .rb twice (index
             pass, then reference pass). The first read is served raw so the
             constant index is byte-identical to the frozen run; the second read
             is masked; any later read (canvas-lms declared-graph pass) is raw.
  scope      gitlabhq: only app/ and lib/ are masked (the script also reads
             inflection initializers under config/ as data).

ERB: template text is blanked, each non-comment directive's code is parsed as Ruby
(directive terminators become newlines for the parse), and directive delimiters are
kept in the mask so the frozen ERB segment regexes still find the code.

Control: each repo is first run with masking off; the result must reproduce the
frozen data/raw/<repo>/graph.json edge set, otherwise the comparison is void.

Usage: python3.13 scripts/ast_crosscheck_ruby.py <repo> [<repo> ...] [--out DIR]
       (JSON keyed by repo on stdout; DIR receives each run's side outputs)
"""
import builtins
import collections
import contextlib
import csv
import io
import json
import os
import runpy
import subprocess
import sys
import tempfile
from importlib.metadata import version

import networkx as nx
from tree_sitter_language_pack import get_parser

LAB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUBY, ERB = get_parser("ruby"), get_parser("embeddedtemplate")
BLANK = bytes(b if b in (10, 13) else 32 for b in range(256))
SUFFIXES = (".rb", ".rake", ".erb")

# argv after the script name; {root} {map} {out} are substituted.
REPOS = {
    "canvas-lms": dict(script="canvas_graph.py", argv=["{root}", "{map}"],
                       keep_defs=True, raw_first=True),
    "discourse": dict(script="discourse_graph.py", argv=["{root}", "{map}", "{out}"],
                      keep_defs=True, raw_first=True),
    "forem": dict(script="forem_graph.py",
                  argv=["--repo", "{root}", "--map", "{map}", "--out", "{out}/graph.json",
                        "--sites-out", "{out}/sites.tsv"]),
    "gitlabhq": dict(script="gitlabhq_graph.py", argv=["{root}", "{map}", "{out}/sites.jsonl"],
                     scope=lambda rel: rel.startswith(("app/", "lib/"))),
    "mastodon": dict(script="mastodon_graph.py", argv=["{root}", "{map}"]),
    "openproject": dict(script="openproject_graph.py", argv=["{root}", "{map}", "{out}/graph.json"]),
    "solidus": dict(script="solidus_graph.py", argv=["{root}", "{out}/sites.jsonl"]),
    "spree": dict(script="spree_graph.py", argv=["{root}", "{out}/sites.jsonl"]),
}

# Declared graphs behind the frozen `violations` values (canvas-lms: read from the
# frozen graph.json). Sources: data/module-maps/solidus.md, data/raw/spree/metrics.json
# edges_declared_note, scripts/openproject_metrics.py.
DECLARED = {
    "solidus": "api>core backend>api backend>core admin>backend admin>core promotions>core "
               "legacy_promotions>api legacy_promotions>core sample>core",
    "spree": "api>core admin>core admin>api emails>core emails>api dashboard>core dashboard>api",
    "openproject": "github_integration>webhooks gitlab_integration>webhooks "
                   "openid_connect>auth_plugins my_page>grids reporting>costs overviews>grids",
}


def static_chain(node):
    while node is not None and node.type == "scope_resolution":
        node = node.child_by_field_name("scope")
    return node is None or node.type == "constant"


def reference_ranges(buf, keep_defs):
    """Byte ranges of constant references in Ruby source `buf`; second value: parse had errors."""
    tree = RUBY.parse(buf)
    out, cur = [], tree.walk()
    while True:
        n, field = cur.node, cur.field_name
        ptype = n.parent.type if n.parent else ""
        descend = True
        if n.is_named and n.type == "scope_resolution":
            if static_chain(n):
                descend = False
                if keep_defs or not (field == "name" and ptype in ("class", "module")):
                    out.append((n.start_byte, n.end_byte))
        elif n.is_named and n.type == "constant":
            not_a_reference = (
                (field == "name" and ptype in ("scope_resolution", "method", "singleton_method"))
                or (field == "name" and ptype in ("class", "module") and not keep_defs)
                or (field == "left" and ptype in ("assignment", "operator_assignment"))
                or (field == "method" and ptype == "call"))
            if not not_a_reference:
                out.append((n.start_byte, n.end_byte))
        elif keep_defs and not n.is_named and (
                n.type == "end" or (n.type in ("class", "module") and ptype == n.type)):
            out.append((n.start_byte, n.end_byte))
        if descend and cur.goto_first_child():
            continue
        while not cur.goto_next_sibling():
            if not cur.goto_parent():
                return out, tree.root_node.has_error


def mask(path, keep_defs):
    """(masked text, parse-had-errors) for one source file."""
    buf = open(path, "rb").read()
    keep = []
    if path.endswith(".erb"):
        ruby = bytearray(buf.translate(BLANK))
        for d in ERB.parse(buf).root_node.children:
            if d.type not in ("directive", "output_directive"):
                continue
            code = next((c for c in d.children if c.type == "code"), None)
            if code is None:
                keep.append((d.start_byte, d.end_byte))
                continue
            ruby[code.start_byte:code.end_byte] = buf[code.start_byte:code.end_byte]
            if code.end_byte < len(ruby):
                ruby[code.end_byte] = 10   # directive end terminates the statement
            keep += [(d.start_byte, code.start_byte), (code.end_byte, d.end_byte)]
        refs, err = reference_ranges(bytes(ruby), keep_defs)
    else:
        refs, err = reference_ranges(buf, keep_defs)
    out = bytearray(buf.translate(BLANK))
    for a, b in keep + refs:
        out[a:b] = buf[a:b]
    return out.decode("utf-8", errors="replace"), err


def run_frozen(repo, cfg, out, masked):
    """Run the frozen script in-process; returns (graph dict, stats)."""
    root = os.path.join("workdir", repo)
    root_abs = os.path.abspath(root) + os.sep
    scope = cfg.get("scope", lambda rel: True)
    reads = collections.Counter()
    stats = collections.Counter()
    real_open = builtins.open

    def patched(file, mode="r", *a, **k):
        path = os.path.abspath(file) if isinstance(file, (str, os.PathLike)) else ""
        if (mode in ("r", "rt") and path.startswith(root_abs) and path.endswith(SUFFIXES)
                and scope(path[len(root_abs):])):
            reads[path] += 1
            # raw_first: only the reference pass (second read of .rb/.rake, first of
            # .erb) is masked; index and declared-graph reads stay raw
            ref_pass = 1 if path.endswith(".erb") or not cfg.get("raw_first") else 2
            assert cfg.get("raw_first") or reads[path] == 1, f"unexpected re-read: {path}"
            if reads[path] == ref_pass:
                text, err = mask(path, cfg.get("keep_defs", False))
                stats["files_masked"] += 1
                stats["files_with_syntax_errors"] += err
                return io.StringIO(text)
        return real_open(file, mode, *a, **k)

    os.makedirs(out, exist_ok=True)
    argv = [a.format(root=root, map=f"data/module-maps/{repo}.json", out=out) for a in cfg["argv"]]
    stdout, old_argv = io.StringIO(), sys.argv
    sys.argv = [cfg["script"]] + argv
    if masked:
        builtins.open = patched
    try:
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(io.StringIO()):
            runpy.run_path(os.path.join("scripts", cfg["script"]), run_name="__main__")
    finally:
        builtins.open, sys.argv = real_open, old_argv
    gpath = os.path.join(out, "graph.json")
    if os.path.exists(gpath):
        graph = json.load(open(gpath))
    else:
        graph = json.loads(stdout.getvalue())
        json.dump(graph, open(gpath, "w"))
    return graph, dict(stats)


def edges_of(graph):
    """{(src, dst): sites} from any of the frozen graph.json shapes."""
    if "module_edges_weighted" in graph:
        return {tuple(k.split("->")): v for k, v in graph["module_edges_weighted"].items()}
    out = {}
    for e in graph.get("edges_actual") or graph["edges"]:
        out[(e.get("from") or e["src"], e.get("to") or e["dst"])] = e["sites"]
    return out


def headline(edges, n_modules, declared):
    g = nx.DiGraph(list(edges))
    cyc = [c for c in nx.strongly_connected_components(g) if len(c) > 1]
    return {
        "violations": None if declared is None else len(set(edges) - declared),
        "cycles": len(cyc),
        "largest_cycle_size": max(map(len, cyc), default=0),
        "dependency_attraction": round(max(dict(g.in_degree()).values(), default=0) / n_modules, 4),
    }


def crosscheck(repo, out_base):
    cfg = REPOS[repo]
    row = next(r for r in csv.DictReader(open("data/repos.csv")) if r["name"].endswith("/" + repo))
    head = subprocess.check_output(["git", "-C", f"workdir/{repo}", "rev-parse", "HEAD"], text=True).strip()
    assert head == row["sha"], f"{repo}: HEAD {head} != pinned {row['sha']}"

    frozen_graph = json.load(open(f"data/raw/{repo}/graph.json"))
    frozen = edges_of(frozen_graph)
    control, _ = run_frozen(repo, cfg, os.path.join(out_base, repo, "control"), masked=False)
    tree_graph, stats = run_frozen(repo, cfg, os.path.join(out_base, repo, "tree"), masked=True)
    tree = edges_of(tree_graph)

    mods = frozen_graph["modules"]
    n_modules = mods if isinstance(mods, int) else len(mods)
    if repo in DECLARED:
        declared = {tuple(e.split(">")) for e in DECLARED[repo].split()}
    elif "declared_edges" in frozen_graph:
        declared = {tuple(e.split("->")) for e in frozen_graph["declared_edges"]}
    else:
        declared = None
    m = json.load(open(f"data/raw/{repo}/metrics.json"))
    keys = ("violations", "cycles", "largest_cycle_size", "dependency_attraction")
    published = {k: (None if isinstance(m.get(k), dict) else m.get(k)) for k in keys}
    m_frozen, m_tree = headline(frozen, n_modules, declared), headline(tree, n_modules, declared)

    both = set(frozen) & set(tree)
    fmt = lambda es, sites: [{"from": a, "to": b, "sites": sites[(a, b)]} for a, b in sorted(es)]
    return {
        "repo": row["name"], "sha": head,
        "parser": f"tree-sitter {version('tree-sitter')} + tree-sitter-language-pack "
                  f"{version('tree-sitter-language-pack')}",
        "frozen_script": "scripts/" + cfg["script"],
        "control_reproduces_frozen_edges": edges_of(control) == frozen,
        "recomputed_frozen_metrics_match_published": m_frozen == published,
        **stats,
        "cross_module_sites": {"scan": sum(frozen.values()), "tree": sum(tree.values())},
        "edges": {"scan": len(frozen), "tree": len(tree), "both": len(both),
                  "only_scan": len(set(frozen) - both), "only_tree": len(set(tree) - both),
                  "jaccard": round(len(both) / len(set(frozen) | set(tree)), 4)},
        "only_scan": fmt(set(frozen) - both, frozen),
        "only_tree": fmt(set(tree) - both, tree),
        "metrics": {"frozen_published": published, "frozen_recomputed": m_frozen, "tree": m_tree},
        "metrics_changed": [k for k in keys if m_frozen[k] != m_tree[k]],
    }


def self_check():
    src = (b'class A::B < C\n  X = 1 # D::E\n  def f = Integer("F::G #{H::I}") + s.k::J + ::K::L.m(n: {M: 1})\n'
           b'  y = <<~T\n    N::O\n  T\nend\n')
    refs, err = reference_ranges(src, False)
    assert [src[a:b].decode() for a, b in refs] == ["C", "H::I", "::K::L"] and not err, refs
    kept = [src[a:b].decode() for a, b in reference_ranges(src, True)[0]]
    assert kept == ["class", "A::B", "C", "H::I", "::K::L", "end"], kept


if __name__ == "__main__":
    os.chdir(LAB)
    self_check()
    args = sys.argv[1:]
    out_base = tempfile.mkdtemp()
    if "--out" in args:
        i = args.index("--out")
        out_base = args[i + 1]
        del args[i:i + 2]
    assert args and all(a in REPOS for a in args), f"usage: repo names from {sorted(REPOS)}"
    json.dump({r: crosscheck(r, out_base) for r in args}, sys.stdout, indent=1)
    print()
