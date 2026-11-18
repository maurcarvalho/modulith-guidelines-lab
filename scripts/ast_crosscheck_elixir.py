#!/usr/bin/env python3.13
"""Syntax-tree cross-check of the regex-scan Elixir module graph (extension E2).

Repo: plausible.

Method. The frozen scripts/plausible_graph.py is executed UNMODIFIED in
process, with only its output directory pointed at a temporary directory (it
writes its outputs at import time). That one run (a) confirms the frozen
graph.json is still reproduced and (b) leaves the frozen resolution objects in
memory: the mapped file census, the module-map owner of every file, the
defmodule symbol table, and the longest-defined-prefix resolve(). Those are
reused as they are. Only reference discovery is replaced:

  .ex/.exs   tree-sitter Elixir parse. `alias`, `import`, `use`, `require`
             directives (with `{...}` groups and `as:`) and every other module
             name node (qualified or single segment) are references. Names are
             expanded through the file's alias table, built in source order
             from `alias` (and `require ..., as:`) directives.
  .heex/.eex tree-sitter HEEx/EEx parse; each embedded Elixir expression is
             parsed as Elixir, and remote component tags (<Mod.fun>) count as
             a reference to Mod.
Comments, strings, heredocs, docs, and sigil bodies are separate node types
and never count; code inside string interpolation does.

Known limits (shortcuts kept on purpose):
  - the alias table is per file, not per lexical scope;
  - __MODULE__.Child and aliases injected by `use` macros are not expanded.

Usage (from anywhere): python3.13 scripts/ast_crosscheck_elixir.py plausible
Writes the per-repo record into data/derived/ast_crosscheck_jvm_elixir.json
and prints the tree-parse module edge set.
"""
import contextlib
import io
import json
import os
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

import networkx as nx
from tree_sitter_language_pack import get_parser

from ast_crosscheck_jvm import PARSER, ROOT, crosscheck, save, verify_pin

REPO, CLONE, CSV_NAME = "plausible", "workdir/plausible", "plausible/analytics"
FROZEN = "scripts/plausible_graph.py"
ELIXIR, HEEX, EEX = get_parser("elixir"), get_parser("heex"), get_parser("eex")
DIRECTIVES = ("alias", "import", "use", "require")
EMBEDDED = ("expression_value", "partial_expression_value", "ending_expression_value",
            "partial_expression")   # HEEx value nodes; EEx (partial_)expression leaves


def _name(node):
    return "".join(node.text.decode(errors="replace").split())


def elixir_refs(root, table, line0=0):
    """[(line, expanded module name, kind)] in source order; updates table."""
    refs = []

    def expand(tok):
        first, dot, rest = tok.partition(".")
        return table[first] + dot + rest if first in table else tok

    def visit(n):
        if n.type == "call":
            target = n.child_by_field_name("target")
            args = next((c for c in n.children if c.type == "arguments"), None)
            if (target is not None and target.type == "identifier"
                    and target.text.decode() in DIRECTIVES and args and args.named_children):
                kind, first = target.text.decode(), args.named_children[0]
                names = []
                if first.type == "alias":
                    names = [expand(_name(first))]
                elif first.type == "dot":       # alias Base.{A, B.C}
                    left, right = first.child_by_field_name("left"), first.child_by_field_name("right")
                    if left is not None and left.type == "alias" and right is not None \
                            and right.type == "tuple":
                        base = expand(_name(left))
                        names = [base + "." + _name(c) for c in right.named_children
                                 if c.type == "alias"]
                if names:
                    as_name = None
                    for arg in args.named_children[1:]:
                        for pair in arg.named_children if arg.type == "keywords" else [arg]:
                            kv = pair.named_children
                            if (pair.type == "pair" and len(kv) == 2 and kv[1].type == "alias"
                                    and kv[0].text.decode().strip().rstrip(":") == "as"):
                                as_name = _name(kv[1])
                            else:
                                visit(pair)
                    for full in names:
                        refs.append((line0 + n.start_point[0] + 1, full, kind))
                        if kind == "alias" or as_name:
                            table[as_name or full.rsplit(".", 1)[-1]] = full
                    for c in n.children:        # e.g. a do-block after `use`
                        if c.id != args.id and c.id != target.id:
                            visit(c)
                    return
        if n.type == "alias":
            p = n.parent
            right = p.child_by_field_name("right") if p is not None and p.type == "dot" else None
            if right is None or right.id != n.id:   # skip __MODULE__.X / expr.X
                refs.append((line0 + n.start_point[0] + 1, expand(_name(n)), "ref"))
            return
        for c in n.children:
            visit(c)

    visit(root)
    return refs


def file_refs(rel, src):
    table = {}
    if rel.endswith((".ex", ".exs")):
        root = ELIXIR.parse(src).root_node
        return elixir_refs(root, table), root.has_error
    root = (HEEX if rel.endswith(".heex") else EEX).parse(src).root_node
    refs, stack = [], [root]
    while stack:
        n = stack.pop()
        if n.type == "module":                      # <Mod.fun ...>
            refs.append((n.start_point[0] + 1, _name(n), "component"))
        elif n.type in EMBEDDED or (n.type == "expression" and n.named_child_count == 0):
            refs += elixir_refs(ELIXIR.parse(n.text).root_node, table, n.start_point[0])
        else:
            stack.extend(reversed(n.children))
    return refs, root.has_error


def selftest():
    src = b'''defmodule A.B do
  @moduledoc """
  See In.Doc
  """
  use A.Repo
  alias A.{Site, Auth.User}
  alias A.Stats, as: S
  # In.Comment
  def f(%Site{} = s) do
    x = "In.String #{In.Interp.z()}"
    S.Query.from(s) |> User.go()
    ~H"""
    <In.Sigil.x />
    """
    __MODULE__.Child.go()
  end
end
'''
    refs, err = file_refs("a.ex", src)
    assert not err
    assert [(r[1], r[2]) for r in refs] == [
        ("A.B", "ref"), ("A.Repo", "use"), ("A.Site", "alias"), ("A.Auth.User", "alias"),
        ("A.Stats", "alias"), ("A.Site", "ref"), ("In.Interp", "ref"),
        ("A.Stats.Query", "ref"), ("A.Auth.User", "ref")], refs
    refs, _ = file_refs("a.heex", b'<%= if A.ee?() do %><A.C.x a={A.D.c()} /><% end %>')
    assert sorted(r[1] for r in refs) == ["A", "A.C", "A.D"], refs


def metrics(nodes, edges):
    g = nx.DiGraph()
    g.add_nodes_from(nodes)
    g.add_edges_from(edges)
    sccs = [c for c in nx.strongly_connected_components(g) if len(c) > 1]
    return dict(violations=None, cycles=len(sccs),
                largest_cycle=max((len(c) for c in sccs), default=0),
                dependency_attraction=round(max(d for _, d in g.in_degree()) / len(nodes), 4))


def main():
    if sys.argv[1:] != [REPO]:
        sys.exit("usage: ast_crosscheck_elixir.py plausible")
    os.chdir(ROOT)
    sys.setrecursionlimit(20000)
    selftest()
    sha = verify_pin(CSV_NAME, CLONE)

    # frozen script, unmodified, outputs redirected to a temp dir
    out_line = 'OUT_DIR = "data/raw/plausible"'
    source = Path(FROZEN).read_text()
    assert source.count(out_line) == 1
    ns = {"__name__": "plausible_graph_frozen"}
    with tempfile.TemporaryDirectory() as tmp:
        with contextlib.redirect_stdout(io.StringIO()):
            exec(compile(source.replace(out_line, f"OUT_DIR = {tmp!r}"), FROZEN, "exec"), ns)
        rerun = json.loads(Path(tmp, "graph.json").read_text())
    files, deftable, resolve = ns["files"], ns["deftable"], ns["resolve"]

    def graph(g, sites):
        edges = {(e["src"], e["tgt"]): e["sites"] for e in g["edges"]}
        return dict(edges=edges, sites=sites, metrics=metrics(g["nodes"], edges))

    frozen_json = json.loads(Path(f"data/raw/{REPO}/graph.json").read_text())
    frozen_sites = defaultdict(list)
    for line in open(f"data/raw/{REPO}/sites.jsonl"):
        s = json.loads(line)
        frozen_sites[(s["src_module"], s["tgt_module"])].append(
            (s["src_file"], f'{s["line"]}:{s["token"]}'))
    frozen, scan = graph(frozen_json, frozen_sites), graph(rerun, {})

    # tree-parse discovery + the frozen attribution rule (plausible_graph.py pass 2)
    edge_sites, sites, kinds, where = defaultdict(int), defaultdict(list), Counter(), {}
    error_files = []
    for rel, own in files:
        refs, err = file_refs(rel, Path(CLONE, rel).read_bytes())
        if err:
            error_files.append(rel)
        own_defs = {n for n, (_, r) in deftable.items() if r == rel}
        seen = set()
        for line, tok, kind in refs:
            target = resolve(tok)
            if not target or target in own_defs:
                continue
            towner, tfile = deftable[target]
            if tfile == rel or (line, tok) in seen:
                continue
            seen.add((line, tok))
            if towner != own:
                edge_sites[(own, towner)] += 1
                sites[(own, towner)].append((rel, f"{line}:{tok}"))
                where[(rel, f"{line}:{tok}")] = kind
                kinds[kind] += 1
    tree = dict(edges=dict(edge_sites), sites=sites,
                metrics=metrics(frozen_json["nodes"], edge_sites))

    record = {"sha": sha, "parser": PARSER, "frozen_script": FROZEN,
              "files_parsed": len(files), "files_with_parse_errors": len(error_files),
              "tree_sites_by_kind": dict(sorted(kinds.items()))}
    record.update(crosscheck(frozen, scan, tree, lambda e, site: {"kind": where[site]}))
    save(REPO, record)


if __name__ == "__main__":
    main()
