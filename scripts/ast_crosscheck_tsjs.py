#!/usr/bin/env python3.13
"""Syntax-tree cross-check of the regex-scan module graphs (TypeScript/JavaScript).

Extension plan E2. For one repository (backstage, ghost, kibana, outline) this
script re-extracts the module-level edge set with reference discovery done on a
real syntax tree (tree-sitter), so text inside comments, strings, and template
literals cannot count as a reference. Everything else is the frozen scan's own
logic: file scope and exclusions, the frozen module map, and specifier
resolution (aliases, workspace package names, relative paths). Helpers and
regexes are imported from the frozen scripts where they are importable; the
resolution closures that live inside a frozen main() are copied verbatim.

Two discoveries run over the same files through the same resolution:
  scan  the frozen script's regexes (imported, unchanged)
  tree  import / export-from / require() / import() specifiers from the tree
The scan side must reproduce the frozen graph exactly (edges and site counts);
the script aborts otherwise, so every reported difference is a discovery
difference. Headline graph metrics are recomputed on both edge sets, and the
frozen-side values must equal data/raw/<repo>/metrics.json.

Nothing frozen is written. stdout: the tree-parse edge set (JSON). With
--summary PATH the comparison is merged into PATH under the repository key.

Usage (from the lab root):
  python3.13 scripts/ast_crosscheck_tsjs.py outline \
      --summary data/derived/ast_crosscheck_tsjs.json > /dev/null
"""
import argparse
import csv
import fnmatch
import json
import os
import subprocess
import sys
from collections import Counter, defaultdict
from multiprocessing import Pool

import networkx as nx
from tree_sitter import Query, QueryCursor
from tree_sitter_language_pack import get_language, get_parser

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import backstage_graph as bs  # noqa: E402  frozen; constants and helpers only
import ghost_graph as gh      # noqa: E402
import kibana_graph as kb     # noqa: E402
import outline_graph as ol    # noqa: E402

PARSER = "tree-sitter 0.26.1 + tree-sitter-language-pack 1.25.2"
GRAMMAR = {".ts": "typescript", ".mts": "typescript", ".cts": "typescript",
           ".tsx": "tsx", ".js": "javascript", ".jsx": "javascript",
           ".mjs": "javascript", ".cjs": "javascript"}
# pattern index -> kind; 4 (require.resolve) is used only where the frozen scan
# counted it (ghost)
KINDS = ["import", "export", "dynamic", "require", "require_resolve", "import"]
QUERY = """
(import_statement source: (string) @s)
(export_statement source: (string) @s)
(call_expression function: (import) arguments: (arguments) @a)
(call_expression function: (identifier) @f arguments: (arguments) @a
  (#eq? @f "require"))
(call_expression
  function: (member_expression object: (identifier) @f
                               property: (property_identifier) @p)
  arguments: (arguments) @a (#eq? @f "require") (#eq? @p "resolve"))
"""
QUERY_TS = "(import_statement (import_require_clause source: (string) @s))"

_ts = {}       # per-process: grammar -> (parser, query)
_cfg = None    # per-process: (repo name, repo dir)


# ------------------------------------------------------------- discovery ----
def literal(node):
    """Specifier text of a string, or of a template literal with no ${}."""
    if node.type == "template_string" and any(
            c.type == "template_substitution" for c in node.children):
        return None
    if node.type not in ("string", "template_string"):
        return None
    return node.text[1:-1].decode("utf-8", "replace")


def tree_specs(data, ext):
    name = GRAMMAR[ext]
    if name not in _ts:
        lang = get_language(name)
        q = QUERY + (QUERY_TS if name != "javascript" else "")
        _ts[name] = (get_parser(name), Query(lang, q))
    parser, query = _ts[name]
    root = parser.parse(data).root_node
    out = []
    for pi, caps in QueryCursor(query).matches(root):
        if "s" in caps:
            node = caps["s"][0]
        else:  # first argument, comments skipped: import(/* chunk */ 'x')
            args = [c for c in caps["a"][0].named_children
                    if c.type != "comment"]
            node = args[0] if args else None
        spec = literal(node) if node is not None else None
        if spec:
            out.append((spec, node.start_point[0] + 1, KINDS[pi]))
    return out, root.has_error


def scan_specs(repo, text):
    """The frozen regex discovery of each script, unchanged."""
    def line(pos):
        return text.count("\n", 0, pos) + 1
    if repo == "outline":
        return [(m.group("spec1") or m.group("spec2"), line(m.start()))
                for m in ol.IMPORT_RE.finditer(text)]
    if repo == "kibana":
        out = []
        for m in kb.IMPORT_RE.finditer(text):
            g = m.groups()
            spec = g[1] or g[3] or g[4] or g[5] or g[6]
            if spec:
                out.append((spec, line(m.start())))
        return out
    if repo == "ghost":
        out, seen = [], set()
        for rx in (gh.RE_FROM, gh.RE_DYNIMPORT, gh.RE_SIDEEFFECT,
                   gh.RE_REQUIRE):
            for m in rx.finditer(text):
                if m.span() not in seen:
                    seen.add(m.span())
                    out.append((m.group(1), line(m.start())))
        return out
    # backstage: regex comment strip first (line numbers refer to the stripped
    # text, so they are reported as 0)
    text = bs.RE_LINE_COMMENT.sub("", bs.RE_BLOCK_COMMENT.sub("", text))
    return ([(m.group(3), 0) for m in bs.RE_FROM.finditer(text)] +
            [(m.group(1), 0) for m in bs.RE_BARE_IMPORT.finditer(text)] +
            [(m.group(1), 0) for m in bs.RE_DYNAMIC.finditer(text)] +
            [(m.group(1), 0) for m in bs.RE_REQUIRE.finditer(text)])


def init_worker(repo, repo_dir):
    global _cfg
    _cfg = (repo, repo_dir)


def discover(rel):
    repo, repo_dir = _cfg
    try:
        data = open(os.path.join(repo_dir, rel), "rb").read()
    except OSError:
        return rel, [], [], False
    text = data.decode("utf-8", "ignore" if repo == "kibana" else "replace")
    tree, err = tree_specs(data, os.path.splitext(rel)[1])
    if repo != "ghost":
        tree = [t for t in tree if t[2] != "require_resolve"]
    return rel, scan_specs(repo, text), tree, err


# ------------------------------------------------- per-repository adapters ----
# Each returns: files [(rel, module)], link(rel, module, spec) -> target module
# or None, node list, violations(edge set) -> dict, frozen edges {(a,b): sites}.

def load_outline(repo_dir):
    modules, excludes = ol.load_map("data/module-maps/outline.json")
    files = ol.collect_files(repo_dir, modules, excludes)
    known = {rel for rel, _ in files}
    file_mod = dict(files)

    def link(rel, mod, spec):
        kind, target = ol.resolve(spec, rel, repo_dir, known)
        return file_mod[target] if kind == "scoped" else None

    g = json.load(open("data/raw/outline/graph.json"))
    frozen = {(e["from"], e["to"]): e["sites"] for e in g["module_edges"]}
    return files, link, list(modules), lambda E: {"violations": None}, frozen


def load_ghost(repo_dir):
    modules, excludes, _ = gh.load_map("data/module-maps/ghost.json")
    ls = subprocess.run(["git", "ls-files"], cwd=repo_dir, capture_output=True,
                        text=True, check=True).stdout.splitlines()
    files = []
    for f in ls:
        if f.endswith(gh.SRC_EXT) and not gh.excluded(f, excludes):
            m = gh.module_of(f, modules)
            if m:
                files.append((f, m))
    name2mod = {}
    for reldir, man in gh.pkg_dirs(repo_dir).items():
        m = gh.module_of(reldir + "/package.json", modules)
        if m and man.get("name"):
            name2mod[man["name"]] = m

    def link(rel, mod, spec):
        if spec.startswith("."):
            tgt = os.path.normpath(os.path.join(os.path.dirname(rel), spec))
            return gh.module_of(tgt, modules) or \
                gh.module_of(tgt + "/x", modules)
        seg = spec.split("/")
        return name2mod.get("/".join(seg[:2]) if spec.startswith("@")
                            else seg[0])

    g = json.load(open("data/raw/ghost/graph.json"))
    declared = {(e["from"], e["to"]) for e in g["declared_edges"]}
    frozen = {(e["from"], e["to"]): e["sites"] for e in g["actual_edges"]}
    return (files, link, list(modules),
            lambda E: {"violations": len(E - declared)}, frozen)


def load_kibana(repo_dir):
    mm = json.load(open("data/module-maps/kibana.json"))
    mod_dirs = {}
    for name, globs in mm["modules"].items():
        for g in globs:
            mod_dirs[g[:-3] if g.endswith("/**") else g] = name
    dirs_sorted = sorted(mod_dirs, key=len, reverse=True)

    def owner(path):
        for d in dirs_sorted:
            if path.startswith(d + "/"):
                return mod_dirs[d]
        return None

    ls = subprocess.run(["git", "ls-files", "--", "src", "x-pack", "packages"],
                        cwd=repo_dir, capture_output=True, text=True,
                        check=True).stdout
    allf = [f for f in ls.splitlines()
            if f.endswith(kb.EXT) and not kb.TEST_SEG.search(f)
            and not kb.TEST_SUF.search(f)]
    fileset = set(allf)
    file_owner = {f: m for f in allf if (m := owner(f))}

    def resolve_rel(basedir, spec):
        p = os.path.normpath(os.path.join(basedir, spec))
        for c in ([p] + [p + e for e in kb.EXT] +
                  [os.path.join(p, "index" + e) for e in kb.EXT]):
            if c in fileset:
                return c
        return None

    def link(rel, mod, spec):
        if spec.startswith("@kbn/"):
            target = "/".join(spec.split("/")[:2])
            return target if target in mm["modules"] else None
        if spec.startswith("."):
            tgt = resolve_rel(os.path.dirname(rel), spec)
            return tgt and (file_owner.get(tgt) or owner(tgt))
        return None

    g = json.load(open("data/raw/kibana/graph.json"))
    declared = {tuple(k.split(" -> ")) for k in g["declared_edges"]}
    s = json.load(open("data/raw/kibana/sampled.json"))
    sampled = set(s["central_10"]) | set(s["random_10_stratified"])

    def violations(E):
        full = E - declared
        return {"violations": sum(1 for a, _ in full if a in sampled),
                "violations_full_graph": len(full)}

    frozen = {tuple(k.split(" -> ")): v for k, v in g["edge_sites"].items()}
    return list(file_owner.items()), link, list(mm["modules"]), violations, \
        frozen


def load_backstage(repo_dir):
    mm = json.load(open("data/module-maps/backstage.json"))
    exclude = mm["exclude"]
    mod_dir = {name: globs[0][:-3] for name, globs in mm["modules"].items()}
    dir_mod = {d: n for n, d in mod_dir.items()}
    names_sorted = sorted(mod_dir, key=len, reverse=True)

    def excluded(rel):
        return any(fnmatch.fnmatch(rel, g) for g in exclude)

    def owner(rel):
        parts = rel.split("/")
        return dir_mod.get(parts[0] + "/" + parts[1]) if len(parts) >= 2 \
            else None

    def resolve_relative(basedir_abs, spec):
        p = os.path.normpath(os.path.join(basedir_abs, spec))
        for cand in ([p] + [p + e for e in
                            (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs")] +
                     [os.path.join(p, "index" + e) for e in
                      (".ts", ".tsx", ".js", ".jsx")]):
            if os.path.isfile(cand):
                return os.path.relpath(cand, repo_dir)
        return os.path.relpath(p, repo_dir)

    files = []
    for name, d in mod_dir.items():
        for root, dirs, fnames in os.walk(os.path.join(repo_dir, d)):
            dirs[:] = [x for x in dirs if x != "node_modules"]
            for f in fnames:
                rel = os.path.relpath(os.path.join(root, f), repo_dir)
                if os.path.splitext(f)[1] in bs.SRC_EXT and not excluded(rel):
                    files.append((rel, name))

    def link(rel, mod, spec):
        # scripts/backstage_metrics.py scope: scaffolding templates dropped,
        # cross-package relative imports merged into the edge set
        if "/templates/" in rel:
            return None
        if spec.startswith("."):
            return owner(resolve_relative(
                os.path.join(repo_dir, os.path.dirname(rel)), spec))
        for n in names_sorted:
            if spec == n or spec.startswith(n + "/"):
                return n
        return None

    # headline violations as in scripts/backstage_metrics.py (strict_viol)
    inline, declared = set(), set()
    for n, d in mod_dir.items():
        pj = json.load(open(os.path.join(repo_dir, d, "package.json")))
        if (pj.get("backstage") or {}).get("inline"):
            inline.add(n)
        for k in ("dependencies", "peerDependencies", "devDependencies"):
            declared |= {(n, t) for t in pj.get(k, {}) if t in mod_dir}

    def violations(E):
        return {"violations": sum(1 for e in E if e not in declared
                                  and e[1] not in inline)}

    g = json.load(open("data/raw/backstage/graph.json"))
    # the two code-generation string sites the frozen metrics script drops by
    # hand (FALSE_SITES there); applied to the scan side only
    false_sites = {
        ("packages/repo-tools/src/commands/package/schema/openapi/generate/"
         "server.ts", "@backstage/backend-openapi-utils"),
        ("packages/cli-module-migrate/src/commands/packageLintConfigs.ts",
         "@backstage/cli")}
    frozen = Counter()
    for s in g["site_records"]:
        if "/templates/" not in s["file"] and \
                (s["file"], s["to"]) not in false_sites:
            frozen[(s["from"], s["to"])] += 1
    for s in g["cross_relative_imports"]:
        frm = owner(s["file"])
        if "/templates/" not in s["file"] and frm and frm != s["to"]:
            frozen[(frm, s["to"])] += 1
    load_backstage.false_sites = false_sites
    return files, link, sorted(mod_dir), violations, dict(frozen)


LOADERS = {"outline": load_outline, "ghost": load_ghost,
           "kibana": load_kibana, "backstage": load_backstage}


# ---------------------------------------------------------------- metrics ----
def graph_metrics(E, nodes, violations):
    g = nx.DiGraph()
    g.add_nodes_from(nodes)
    g.add_edges_from(E)
    sccs = [c for c in nx.strongly_connected_components(g) if len(c) > 1]
    return {**violations(set(E)),
            "cycles": len(sccs),
            "largest_cycle_size": max(map(len, sccs), default=0),
            "dependency_attraction":
                round(max(d for _, d in g.in_degree()) / len(nodes), 4)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("repo", choices=sorted(LOADERS))
    ap.add_argument("--summary", help="merge the comparison into this JSON")
    ap.add_argument("--jobs", type=int, default=os.cpu_count())
    args = ap.parse_args()
    repo, repo_dir = args.repo, os.path.join("workdir", args.repo)

    sha = next(r["sha"] for r in csv.DictReader(open("data/repos.csv"))
               if r["name"].split("/")[-1].lower() == repo)
    head = subprocess.run(["git", "-C", repo_dir, "rev-parse", "HEAD"],
                          capture_output=True, text=True, check=True
                          ).stdout.strip()
    if head != sha:
        sys.exit(f"{repo}: HEAD {head} is not the pinned SHA {sha}")

    files, link, nodes, violations, frozen = LOADERS[repo](repo_dir)
    file_mod = dict(files)
    sites = {"scan": defaultdict(list), "tree": defaultdict(list)}
    kinds = Counter()
    parse_errors = 0
    with Pool(args.jobs, init_worker, (repo, repo_dir)) as pool:
        for rel, scan, tree, err in pool.imap_unordered(
                discover, sorted(file_mod), chunksize=64):
            parse_errors += err
            mod = file_mod[rel]
            for side, specs in (("scan", scan), ("tree", tree)):
                for spec, line, *kind in specs:
                    dst = link(rel, mod, spec)
                    if dst and dst != mod:
                        if side == "scan" and repo == "backstage" and \
                                (rel, dst) in load_backstage.false_sites:
                            continue
                        sites[side][(mod, dst)].append((rel, line, spec))
                        if kind:
                            kinds[kind[0]] += 1

    scan = {e: len(v) for e, v in sites["scan"].items()}
    tree = {e: len(v) for e, v in sites["tree"].items()}
    # Guard 1: same files + same resolution + frozen regexes = frozen graph.
    if scan != frozen:
        diff = {str(e): (scan.get(e), frozen.get(e))
                for e in set(scan) | set(frozen)
                if scan.get(e) != frozen.get(e)}
        sys.exit(f"{repo}: scan side does not reproduce the frozen graph "
                 f"({len(diff)} edges differ): {dict(list(diff.items())[:10])}")
    # Guard 2: metric definitions reproduce the frozen metrics.json values.
    fm = json.load(open(f"data/raw/{repo}/metrics.json"))
    m_frozen = graph_metrics(frozen, nodes, violations)
    for k, v in m_frozen.items():
        want = fm[k] if not isinstance(fm[k], dict) else None
        if v != want:
            sys.exit(f"{repo}: {k} recomputed {v} != frozen {want}")
    m_tree = graph_metrics(tree, nodes, violations)

    def one_sided(a, b, side):
        return [{"from": e[0], "to": e[1], "sites": a[e],
                 "examples": [list(s) for s in sorted(sites[side][e])[:3]]}
                for e in sorted(set(a) - set(b), key=lambda e: (-a[e], e))]

    def site_bag(side):
        return Counter((f, spec) for v in sites[side].values()
                       for f, _, spec in v)
    bs_, bt = site_bag("scan"), site_bag("tree")
    both = set(scan) & set(tree)
    summary = {
        "sha": sha, "parser": PARSER,
        "files_parsed": len(files),
        "files_with_syntax_errors": parse_errors,
        "tree_sites_by_kind": dict(sorted(kinds.items())),
        "cross_module_sites": {
            "scan": sum(scan.values()), "tree": sum(tree.values()),
            "only_scan": sum((bs_ - bt).values()),
            "only_tree": sum((bt - bs_).values())},
        "edges": {"scan": len(scan), "tree": len(tree), "both": len(both),
                  "only_scan": len(set(scan) - both),
                  "only_tree": len(set(tree) - both),
                  "jaccard": round(len(both) / len(set(scan) | set(tree)), 4)},
        "only_scan": one_sided(scan, tree, "scan"),
        "only_tree": one_sided(tree, scan, "tree"),
        "site_only_scan": [[f, s, n] for (f, s), n in
                           sorted((bs_ - bt).items())][:200],
        "site_only_tree": [[f, s, n] for (f, s), n in
                           sorted((bt - bs_).items())][:200],
        "metrics": {"frozen": m_frozen, "tree": m_tree},
        "metrics_changed": sorted(k for k in m_tree
                                  if m_tree[k] != m_frozen[k]),
    }
    json.dump({"repo": repo, "sha": sha, "parser": PARSER,
               "edges": [[a, b, n] for (a, b), n in sorted(tree.items())]},
              sys.stdout)
    if args.summary:
        allr = json.load(open(args.summary)) \
            if os.path.exists(args.summary) else {}
        allr[repo] = summary
        with open(args.summary, "w") as f:
            json.dump(dict(sorted(allr.items())), f, indent=1)
            f.write("\n")
    print(json.dumps({k: summary[k] for k in
                      ("files_parsed", "files_with_syntax_errors",
                       "cross_module_sites", "edges", "metrics",
                       "metrics_changed")}, indent=1), file=sys.stderr)


if __name__ == "__main__":
    main()
