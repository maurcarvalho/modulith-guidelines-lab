#!/usr/bin/env python3
"""odoo/odoo actual import graph through the frozen module map (grimp).

Repo: https://github.com/odoo/odoo.git
Pinned SHA: 76573511fd58dac5bc0bcb0944c8ae809e82ea3c (clone date 2026-07-17)

Run from the lab root with python3.13 (grimp 3.15):
  python3.13 scripts/odoo_graph.py

Method:
  1. `git ls-files` in workdir/odoo, filtered by the frozen map's `exclude`
     globs (fnmatch, the same matcher scripts/git_cci.py uses), each file
     assigned to its named addon by the map's globs or to the residual
     (`odoo/**` outside `odoo/addons/**`, plus root files).
  2. Odoo exposes both `addons/<name>` and `odoo/addons/<name>` as the one
     Python namespace `odoo.addons.<name>` (odoo/modules/module.py extends
     `odoo.addons.__path__` at runtime). A static resolver cannot see that
     runtime path merge, so the mapped .py files are copied into ONE package
     tree `workdir/odoo_grimp/odoo/...` with `addons/<name>` relocated to
     `odoo/addons/<name>`. `odoo/` and `odoo/addons/` are PEP 420 namespace
     packages upstream (no __init__.py); the copy adds two empty __init__.py
     files there so grimp treats the tree as one regular package. Nothing else
     is altered; excluded paths (tests, demo, test addons, iot addons) are
     simply not copied.
  3. grimp builds the import graph twice (TYPE_CHECKING imports kept, and
     dropped) and it is collapsed to module level through the map.
  4. Named-addon .py files outside any Python package (migrations/, upgrades/
     scripts loaded by path) are invisible to grimp; their absolute
     `odoo.addons.<name>` imports are added by an ast pass, flagged
     "ast-supplement" per site. Newman Q stays on the grimp file graph.

Outputs:
  data/raw/odoo/graph.json   named->named edges with per-site import details,
                             residual fans, file-level Newman Q
"""
import fnmatch
import json
import os
import shutil
import subprocess
import sys
from collections import defaultdict

REPO = "workdir/odoo"
FARM = "workdir/odoo_grimp"
OUT = "data/raw/odoo/graph.json"

mm = json.load(open("data/module-maps/odoo.json"))
modules, excludes, residual = mm["modules"], mm["exclude"], mm["residual"]
named = set(modules)
# every glob in the frozen map is `<dir>/**`: index by directory for O(1) lookup
dir_to_mod = {}
for name, globs in modules.items():
    assert len(globs) == 1 and globs[0].endswith("/**"), (name, globs)
    dir_to_mod[globs[0][:-3]] = name


def module_of(path):
    """Frozen-map assignment of a repo-relative path (None = excluded/unmapped)."""
    if any(fnmatch.fnmatch(path, g) for g in excludes):
        return None
    parts = path.split("/")
    if parts[0] == "addons" and len(parts) > 2:
        return dir_to_mod.get("/".join(parts[:2]))
    if parts[0] == "odoo" and len(parts) > 3 and parts[1] == "addons":
        return dir_to_mod.get("/".join(parts[:3]))
    # residual = everything else under odoo/ plus root files; this reproduces
    # the screening count (210 residual files) exactly
    if parts[0] == "odoo" or len(parts) == 1:
        return residual
    return None


def main():
    files = subprocess.run(["git", "ls-files"], cwd=REPO, capture_output=True,
                           text=True, check=True).stdout.splitlines()
    assign = {f: module_of(f) for f in files}
    n_named = sum(1 for m in assign.values() if m in named)
    n_res = sum(1 for m in assign.values() if m == residual)
    print(f"mapped files: named={n_named} residual={n_res} "
          f"coverage={n_named / (n_named + n_res):.4f}", file=sys.stderr)

    # --- one-package copy of the mapped Python files --------------------------
    shutil.rmtree(FARM, ignore_errors=True)
    py_copied = 0
    farm_to_repo = {}
    for f, m in assign.items():
        if m is None or not f.endswith(".py"):
            continue
        dst = f if f.startswith("odoo/") else "odoo/" + f  # addons/x -> odoo/addons/x
        os.makedirs(os.path.dirname(f"{FARM}/{dst}"), exist_ok=True)
        shutil.copyfile(f"{REPO}/{f}", f"{FARM}/{dst}")
        farm_to_repo[dst] = f
        py_copied += 1
    for d in ("odoo", "odoo/addons"):
        open(f"{FARM}/{d}/__init__.py", "a").close()

    sys.path.insert(0, FARM)
    import grimp
    g = grimp.build_graph("odoo", include_external_packages=False,
                          cache_dir=f"{FARM}/.grimp_cache")
    g_ntc = grimp.build_graph("odoo", include_external_packages=False,
                              exclude_type_checking_imports=True,
                              cache_dir=f"{FARM}/.grimp_cache_ntc")

    def study_module(pymod):
        parts = pymod.split(".")
        if len(parts) >= 3 and parts[1] == "addons":
            return parts[2] if parts[2] in named else None
        if pymod == "odoo.addons":
            return None  # synthetic namespace __init__ added by the copy
        return residual

    node_mod = {m: study_module(m) for m in g.modules}

    def collapse(graph):
        medges, fedges = defaultdict(int), set()
        for importer in graph.modules:
            src = node_mod.get(importer)
            for imported in graph.find_modules_directly_imported_by(importer):
                dst = node_mod.get(imported)
                if src is None or dst is None:
                    continue
                fedges.add(frozenset((importer, imported)))
                if src != dst:
                    medges[(src, dst)] += 1
        return medges, fedges

    medges, fedges = collapse(g)
    medges_ntc, _ = collapse(g_ntc)

    def repo_path(pymod):
        base = pymod.replace(".", "/")
        for cand in (base + ".py", base + "/__init__.py"):
            if cand in farm_to_repo:
                return farm_to_repo[cand]
        return None

    site_details = defaultdict(list)
    for importer in g.modules:
        src = node_mod.get(importer)
        if src not in named:
            continue
        for imported in g.find_modules_directly_imported_by(importer):
            dst = node_mod.get(imported)
            if dst not in named or dst == src:
                continue
            for det in g.get_import_details(importer=importer, imported=imported):
                site_details[(src, dst)].append({
                    "file": repo_path(det["importer"]),
                    "imported": det["imported"],
                    "line_number": det["line_number"],
                    "line_contents": det["line_contents"],
                })

    # Supplement: .py files in directories that are not Python packages
    # (addon migrations/ and upgrades/ scripts, loaded by path at upgrade time)
    # are invisible to grimp. Their absolute `odoo.addons.<name>` imports are
    # collected with ast and added as sites flagged "ast-supplement".
    import ast
    in_graph = {repo_path(m) for m in g.modules}
    supplement_files = supplement_sites = 0
    for dst_path, f in sorted(farm_to_repo.items()):
        if f in in_graph or assign[f] not in named:
            continue
        supplement_files += 1
        src = assign[f]
        text = open(f"{REPO}/{f}", encoding="utf-8").read()
        lines = text.splitlines()
        for node in ast.walk(ast.parse(text)):
            if isinstance(node, ast.ImportFrom) and node.level == 0:
                targets = [node.module or ""]
            elif isinstance(node, ast.Import):
                targets = [a.name for a in node.names]
            else:
                continue
            for t in targets:
                p = t.split(".")
                if p[:2] == ["odoo", "addons"] and len(p) > 2 \
                        and p[2] in named and p[2] != src:
                    site_details[(src, p[2])].append({
                        "file": f, "imported": t, "line_number": node.lineno,
                        "line_contents": lines[node.lineno - 1].strip(),
                        "source": "ast-supplement"})
                    medges[(src, p[2])] += 1
                    medges_ntc[(src, p[2])] += 1
                    supplement_sites += 1

    edges, to_res, from_res = [], 0, 0
    for (src, dst), n in sorted(medges.items()):
        if src == residual:
            from_res += 1
        elif dst == residual:
            to_res += 1
        else:
            det = sorted(site_details[(src, dst)],
                         key=lambda d: (d["file"], d["line_number"], d["imported"]))
            edges.append({"src": src, "dst": dst, "py_module_imports": n,
                          "sites": len(det),
                          "typechecking_only": (src, dst) not in medges_ntc,
                          "details": det})

    # Newman Q: file-level undirected deduped graph, partition = named + residual
    comm_deg, comm_int, m_edges = defaultdict(int), defaultdict(int), 0
    for e in fedges:
        if len(e) == 1:
            continue
        a, b = tuple(e)
        ca, cb = node_mod[a], node_mod[b]
        m_edges += 1
        comm_deg[ca] += 1
        comm_deg[cb] += 1
        if ca == cb:
            comm_int[ca] += 1
    q = sum(comm_int[c] / m_edges - (comm_deg[c] / (2 * m_edges)) ** 2
            for c in comm_deg)

    out = {
        "repo": "odoo/odoo",
        "url": "https://github.com/odoo/odoo.git",
        "sha": "76573511fd58dac5bc0bcb0944c8ae809e82ea3c",
        "clone_date": "2026-07-17",
        "tool": f"grimp {grimp.__version__}",
        "mapped_files": {"named": n_named, "residual": n_res,
                         "coverage": round(n_named / (n_named + n_res), 4)},
        "py_files_copied": py_copied,
        "py_modules_in_graph": len(g.modules),
        "py_modules_mapped": sum(1 for v in node_mod.values() if v is not None),
        "non_package_py_files_ast_scanned": supplement_files,
        "ast_supplement_sites": supplement_sites,
        "file_level_edges": m_edges,
        "named_module_edges": len(edges),
        "typechecking_only_edges": sum(1 for e in edges if e["typechecking_only"]),
        "residual_fan": {"named_to_residual_edges": to_res,
                         "residual_to_named_edges": from_res},
        "newman_q_file_level": round(q, 4),
        "edges": edges,
    }
    json.dump(out, open(OUT, "w"), indent=1)
    print(json.dumps({k: v for k, v in out.items() if k != "edges"}, indent=2))


if __name__ == "__main__":
    main()
