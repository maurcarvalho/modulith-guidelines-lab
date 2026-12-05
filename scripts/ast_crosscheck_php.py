#!/usr/bin/env python3.13
"""Syntax-tree cross-check of the PHP regex-scan module graphs (extension E2).

For one repository (koel, magento2, shopware, sylius) this re-extracts the
module-level edge set from a real PHP syntax tree (tree-sitter) and compares it
with the frozen scan graph in data/raw/<repo>/. Only reference discovery is
replaced. File scope, exclusions, the module map, and the PSR-4
namespace-to-module resolution are the frozen ones: imported from the frozen
script where it is importable (koel_graph, shopware_graph), and restated
verbatim here where the frozen script executes at import time (magento2_graph,
sylius_graph).

Reference discovery (per file, resolved through the file's namespace and use
table):
  use   namespace use declarations (plain, grouped, aliased, function, const)
  code  qualified names anywhere in code, and unqualified names in class
        position: type hints, new, static call / constant / property scope
        (incl. ::class), extends, implements, trait use, instanceof, attributes
  doc   names inside comment nodes (docblocks and line comments). Reported
        separately and NEVER part of the tree-parse edge set.
String literals are not syntax-tree names and cannot count.

Tree-parse edge set = module pairs with at least one `use` or `code` site.
Frozen files are read, never written. Output: one entry per repository in
data/derived/ast_crosscheck_php.json.

Usage (from the lab root): python3.13 scripts/ast_crosscheck_php.py <repo> [...]
"""
import csv
import json
import os
import re
import subprocess
import sys
from collections import defaultdict

from tree_sitter import Query, QueryCursor
from tree_sitter_language_pack import get_language, get_parser

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

OUT = "data/derived/ast_crosscheck_php.json"
REPO_SLUG = {"koel": "koel/koel", "magento2": "magento/magento2",
             "shopware": "shopware/shopware", "sylius": "Sylius/Sylius"}

LANG = get_language("php")          # `php` (not php_only): .phtml templates mix HTML
PARSER = get_parser("php")
QUERY = Query(LANG, """
(namespace_definition name: (namespace_name) @ns)
(namespace_use_declaration) @use
(comment) @doc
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
""")
DOC_TOKEN_RE = re.compile(r"\\?[A-Za-z_]\w*(?:\\[A-Za-z_]\w*)*")
NOT_A_CLASS = {"self", "static", "parent"}


def text_of(node):
    return re.sub(r"\s+", "", node.text.decode("utf-8", "replace"))


def use_clauses(decl):
    """Yield (fqcn, alias, is_class) for one namespace_use_declaration node."""
    kind_all = any(c.type in ("function", "const") for c in decl.children)
    prefix = next((text_of(c) for c in decl.children if c.type == "namespace_name"), "")
    clauses = [c for c in decl.children if c.type == "namespace_use_clause"]
    for grp in (c for c in decl.children if c.type == "namespace_use_group"):
        clauses += [c for c in grp.children if c.type == "namespace_use_clause"]
    for cl in clauses:
        named = [c for c in cl.children if c.type in ("qualified_name", "name")]
        if not named:
            continue
        path = text_of(named[0])
        fqcn = ((prefix + "\\") if prefix else "") + path
        alias = text_of(named[1]) if len(named) > 1 else path.rsplit("\\", 1)[-1]
        is_class = not (kind_all or any(c.type in ("function", "const") for c in cl.children))
        yield fqcn.lstrip("\\"), alias, is_class


def resolve_name(name, ns, aliases):
    """PHP name resolution for class-like and qualified names."""
    if name.startswith("\\"):
        return name[1:]
    if name.lower().startswith("namespace\\"):
        name = name[len("namespace\\"):]
    else:
        head, _, rest = name.partition("\\")
        target = aliases.get(head.lower())
        if target:
            return target + ("\\" + rest if rest else "")
    return (ns + "\\" + name) if ns else name


def file_refs(source):
    """Return [(kind, fqcn_candidates, line)] for one PHP source (bytes)."""
    caps = QueryCursor(QUERY).captures(PARSER.parse(source).root_node)
    namespaces = sorted((n.start_byte, text_of(n)) for n in caps.get("ns", []))
    # shortcut: one use table per file (PHP scopes it per namespace block);
    # upgrade if a repo ships multi-namespace files that reuse an alias.
    aliases, out = {}, []
    for decl in caps.get("use", []):
        for fqcn, alias, is_class in use_clauses(decl):
            if is_class:
                aliases[alias.lower()] = fqcn
            out.append(("use", [fqcn], decl.start_point[0] + 1))

    def ns_at(byte):
        cur = ""
        for start, name in namespaces:
            if start <= byte:
                cur = name
        return cur

    seen = set()
    for node in caps.get("ref", []):
        if node.id in seen or node.parent.type == "namespace_use_clause":
            continue
        seen.add(node.id)
        name = text_of(node)
        if name.lower() in NOT_A_CLASS:
            continue
        out.append(("code", [resolve_name(name, ns_at(node.start_byte), aliases)],
                    node.start_point[0] + 1))
    for node in caps.get("doc", []):
        ns = ns_at(node.start_byte)
        text = node.text.decode("utf-8", "replace")
        for m in DOC_TOKEN_RE.finditer(text):
            tok = m.group(0)
            line = node.start_point[0] + 1 + text.count("\n", 0, m.start())
            if "\\" in tok:
                # docblocks often write a fully-qualified name without the leading
                # backslash; try PHP resolution first, then the token as written
                out.append(("doc", [resolve_name(tok, ns, aliases), tok.lstrip("\\")], line))
            elif tok.lower() in aliases:
                out.append(("doc", [aliases[tok.lower()]], line))
    return out


# ---------------------------------------------------------------- adapters ---
# Each adapter returns: files {relpath: src_module}, resolve(fqcn) -> module|None,
# frozen edges {(src, dst): sites}, node count N (attraction denominator, as in
# the frozen script), violations(edge_set) -> int|None, frozen file count.

def adapt_koel(repo):
    import koel_graph as kg                       # frozen: match_module, fqcn_to_path
    mapj = json.load(open("data/module-maps/koel.json"))
    files = {}
    for root, _, names in os.walk(os.path.join(repo, "app")):
        for n in names:
            if n.endswith(".php"):
                rel = os.path.relpath(os.path.join(root, n), repo)
                files[rel] = kg.match_module(rel, mapj["module_precedence"], mapj["modules"])

    def resolve(fqcn):
        if not fqcn.startswith("App\\"):
            return None
        return files.get(kg.fqcn_to_path(fqcn))   # PSR-4 file must exist, as frozen

    g = json.load(open("data/raw/koel/graph.json"))
    frozen = {tuple(k.split("->")): v for k, v in g["module_edge_sites"].items()}
    return files, resolve, frozen, len(mapj["module_precedence"]), lambda e: None, g["files_scanned"]


def adapt_magento2(repo):
    base = os.path.join(repo, "app/code/Magento")
    dirs = sorted(d for d in os.listdir(base) if os.path.isdir(os.path.join(base, d)))
    modules = {f"Magento_{d}" for d in dirs}
    pkg2mod, declared = {}, defaultdict(set)      # hard declared graph, as frozen
    for d in dirs:
        pkg2mod[json.load(open(os.path.join(base, d, "composer.json")))["name"]] = f"Magento_{d}"
    files = {}
    for d in dirs:
        for pkg in json.load(open(os.path.join(base, d, "composer.json"))).get("require", {}):
            if pkg in pkg2mod and pkg2mod[pkg] != f"Magento_{d}":
                declared[f"Magento_{d}"].add(pkg2mod[pkg])
        for root, subdirs, names in os.walk(os.path.join(base, d)):
            subdirs[:] = [s for s in subdirs if s not in ("Test", "i18n")]
            for n in names:
                if n.endswith((".php", ".phtml")):
                    files[os.path.relpath(os.path.join(root, n), repo)] = f"Magento_{d}"

    def resolve(fqcn):                             # Magento\<Dir>\<Rest> -> Magento_<Dir>
        parts = fqcn.split("\\")
        if len(parts) >= 3 and parts[0] == "Magento" and f"Magento_{parts[1]}" in modules:
            return f"Magento_{parts[1]}"
        return None

    sites = json.load(open("data/raw/magento2/sites.json"))
    frozen = {tuple(k.split("->")): len(v) for k, v in sites.items() if k != "_meta"}
    g = json.load(open("data/raw/magento2/graph.json"))
    viol = lambda edges: sum(1 for s, t in edges if t not in declared[s])
    return files, resolve, frozen, len(modules), viol, g["php_files_scanned"]


def adapt_shopware(repo):
    import shopware_graph as sg                   # frozen: match_module, module_of_fqcn
    mm = json.load(open("data/module-maps/shopware.json"))
    files = {}
    for root, _, names in os.walk(os.path.join(repo, "src")):
        for n in names:
            if n.endswith(".php"):
                rel = os.path.relpath(os.path.join(root, n), repo).replace(os.sep, "/")
                mod = sg.match_module(rel, mm["modules"], mm["exclude"])
                if mod is not None:
                    files[rel] = mod

    sat = {"Administration", "Storefront", "Elasticsearch"}
    core = lambda m: m.startswith("Core.") or m == "core-shared"
    # frozen classify(): the only non-violation class is satellite -> Core side
    viol = lambda edges: sum(1 for s, d in edges if not (s in sat and core(d)))
    g = json.load(open("data/raw/shopware/graph.json"))
    frozen = {(e["from"], e["to"]): e["sites"] for e in g["edges"]}
    return files, sg.module_of_fqcn, frozen, len(set(files.values())), viol, g["php_files_scanned"]


def adapt_sylius(repo):
    modules = json.load(open("data/module-maps/sylius.json"))["modules"]
    test_dir = re.compile(r"/(Tests|tests|spec|test)/")
    mod_of_pkg, psr4, manifests = {}, {}, {}
    for mod, globs in modules.items():
        d = globs[0].replace("/**", "")
        cj = manifests[mod] = json.load(open(os.path.join(repo, d, "composer.json")))
        mod_of_pkg[cj["name"]] = mod
        for prefix in cj.get("autoload", {}).get("psr-4", {}):
            psr4[prefix] = mod
    declared = {mod: {mod_of_pkg[r] for r in cj.get("require", {})
                      if r in mod_of_pkg and mod_of_pkg[r] != mod}
                for mod, cj in manifests.items()}
    prefixes = sorted(psr4.items(), key=lambda kv: -len(kv[0]))   # longest match first
    bases = [(globs[0].replace("/**", "") + "/", mod) for mod, globs in modules.items()]

    def resolve(fqcn):
        return next((mod for prefix, mod in prefixes if fqcn.startswith(prefix)), None)

    files = {}
    for root, _, names in os.walk(os.path.join(repo, "src/Sylius")):
        for n in names:
            rel = os.path.join(os.path.relpath(root, repo), n)
            if not n.endswith(".php") or test_dir.search("/" + rel + "/"):
                continue
            mod = next((m for b, m in bases if rel.startswith(b)), None)
            if mod:
                files[rel] = mod

    g = json.load(open("data/raw/sylius/graph.json"))
    frozen = {tuple(k.split(" -> ")): v for k, v in g["actual_edges_weighted"].items()}
    viol = lambda edges: sum(1 for s, t in edges if t not in declared[s])
    return files, resolve, frozen, len(modules), viol, g["files_scanned"]


ADAPTERS = {"koel": adapt_koel, "magento2": adapt_magento2,
            "shopware": adapt_shopware, "sylius": adapt_sylius}


# ----------------------------------------------------------------- metrics ---
def graph_metrics(edges, n_nodes, violations):
    """violations, cycles (SCCs > 1 module), largest cycle, dependency attraction."""
    adj, fan_in = defaultdict(list), defaultdict(int)
    for s, t in edges:
        adj[s].append(t)
        fan_in[t] += 1
    # iterative Tarjan
    index, low, on, stack, sccs, counter = {}, {}, set(), [], [], 0
    for start in sorted({v for e in edges for v in e}):
        if start in index:
            continue
        work = [(start, iter(adj[start]))]
        index[start] = low[start] = counter; counter += 1
        stack.append(start); on.add(start)
        while work:
            v, it = work[-1]
            for w in it:
                if w not in index:
                    index[w] = low[w] = counter; counter += 1
                    stack.append(w); on.add(w)
                    work.append((w, iter(adj[w])))
                    break
                if w in on:
                    low[v] = min(low[v], index[w])
            else:
                work.pop()
                if work:
                    low[work[-1][0]] = min(low[work[-1][0]], low[v])
                if low[v] == index[v]:
                    comp = []
                    while True:
                        w = stack.pop(); on.discard(w); comp.append(w)
                        if w == v:
                            break
                    if len(comp) > 1:
                        sccs.append(comp)
    return {"edges": len(edges), "violations": violations(edges), "cycles": len(sccs),
            "largest_cycle_size": max((len(c) for c in sccs), default=0),
            "dependency_attraction": round(max(fan_in.values(), default=0) / n_nodes, 4)}


def crosscheck(repo_name):
    repo = os.path.join("workdir", repo_name)
    pinned = next(r["sha"] for r in csv.DictReader(open("data/repos.csv"))
                  if r["name"] == REPO_SLUG[repo_name])
    head = subprocess.run(["git", "-C", repo, "rev-parse", "HEAD"], capture_output=True,
                          text=True, check=True).stdout.strip()
    assert head == pinned, f"{repo_name}: HEAD {head} != pinned {pinned}"

    files, resolve, frozen, n_nodes, violations, frozen_files = ADAPTERS[repo_name](repo)
    assert len(files) == frozen_files, (len(files), frozen_files)   # same file scope

    # self-check: the metric code reproduces the frozen values on the frozen edges
    fm = json.load(open(f"data/raw/{repo_name}/metrics.json"))
    frozen_metrics = graph_metrics(set(frozen), n_nodes, violations)
    for key, val in frozen_metrics.items():
        want = fm.get("edges_actual" if key == "edges" else key)
        assert val == want or (val is None and isinstance(want, dict)), (key, val, want)

    sites = defaultdict(lambda: defaultdict(int))        # edge -> kind -> sites
    samples = defaultdict(lambda: defaultdict(list))     # edge -> kind -> [site]
    parse_errors = 0
    for rel in sorted(files):
        src_mod = files[rel]
        source = open(os.path.join(repo, rel), "rb").read()
        try:
            refs = file_refs(source)
        except Exception:                                # recorded, never silent
            parse_errors += 1
            continue
        for kind, candidates, line in refs:
            for fqcn in candidates:
                dst = resolve(fqcn)
                if dst is not None:
                    break
            else:
                continue
            if dst == src_mod:
                continue
            edge = (src_mod, dst)
            sites[edge][kind] += 1
            if len(samples[edge][kind]) < 3:
                samples[edge][kind].append(f"{rel}:{line} {fqcn}")

    tree = {e for e, k in sites.items() if k["use"] or k["code"]}
    code_backed = {e for e in tree if sites[e]["code"]}
    use_decl = {e for e in tree if sites[e]["use"]}
    scan = set(frozen)
    name = lambda e: f"{e[0]} -> {e[1]}"
    detail = lambda e: {"sites": dict(sites[e]), "samples": dict(samples[e])}
    return {
        "repo": REPO_SLUG[repo_name], "sha": head, "files_parsed": len(files),
        "parse_errors": parse_errors,
        "edges_scan": len(scan), "edges_tree": len(tree), "edges_both": len(scan & tree),
        "jaccard": round(len(scan & tree) / len(scan | tree), 4),
        "only_scan": {name(e): {"scan_sites": frozen[e], "doc_sites": sites[e]["doc"]}
                      for e in sorted(scan - tree)},
        "only_tree": {name(e): detail(e) for e in sorted(tree - scan)},
        # tree edges resting on imports alone (no code reference resolves there)
        "tree_edges_import_only": {name(e): detail(e) for e in sorted(tree - code_backed)},
        # doc-comment references that reach a module no use/code site reaches
        "docblock_only_edges": {name(e): detail(e) for e in sorted(set(sites) - tree)},
        "site_totals": {k: sum(v[k] for v in sites.values()) for k in ("use", "code", "doc")},
        "metrics_frozen": frozen_metrics,
        "metrics_tree": graph_metrics(tree, n_nodes, violations),
        "metrics_tree_code_backed": graph_metrics(code_backed, n_nodes, violations),
        # like-for-like for scans that count import declarations only (magento2)
        "use_declaration_variant": {
            "edges_tree": len(use_decl), "edges_both": len(scan & use_decl),
            "jaccard": round(len(scan & use_decl) / len(scan | use_decl), 4),
            "only_scan": [name(e) for e in sorted(scan - use_decl)],
            "only_tree": [name(e) for e in sorted(use_decl - scan)],
            "metrics": graph_metrics(use_decl, n_nodes, violations),
        },
    }


if __name__ == "__main__":
    names = sys.argv[1:]
    if not names or any(n not in ADAPTERS for n in names):
        sys.exit(f"usage: ast_crosscheck_php.py <{'|'.join(ADAPTERS)}> [...]")
    results = json.load(open(OUT)) if os.path.exists(OUT) else {}
    for n in names:
        r = results[n] = crosscheck(n)
        print(json.dumps({k: r[k] for k in r if not isinstance(r[k], dict)
                          or k.startswith("metrics") or k == "site_totals"}))
    with open(OUT, "w") as fh:
        json.dump(results, fh, indent=1, sort_keys=True)
        fh.write("\n")
