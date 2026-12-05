#!/usr/bin/env python3.13
"""Syntax-tree cross-check of the railswhey/app stage graphs.

Same method as scripts/ast_crosscheck_ruby.py (extension E2), applied to the
supplementary staged reference, which is outside the pre-registered E2 scope:
the frozen extractor scripts/railswhey_graph.py runs unmodified and in-process
for every stage, and only reference discovery changes. Each .rb file it reads
under app/, engines/ or lib/ is served as the byte-aligned tree-sitter mask
built by ast_crosscheck_ruby.mask (keep_defs=True, because the frozen script
tracks lexical nesting from class/module/end lines). config/ and db/ files are
read raw (inflections, schema counts).

Control: with masking off the run must reproduce the stored graph.json edge set.

Usage (from the lab root): python3.13 scripts/railswhey_ast_crosscheck.py
Writes data/raw/railswhey-app/ast-crosscheck.json. Stored values are not replaced.
"""
import builtins
import io
import json
import os
import sys
from importlib.metadata import version

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ast_crosscheck_ruby as acr   # noqa: E402
import railswhey_graph as rg        # noqa: E402

RAW = "data/raw/railswhey-app"
KEYS = ("violations", "cycles", "largest_cycle_size", "dependency_attraction",
        "instability_mean", "newman_q", "domain_cross_edge_count", "domain_cross_sites",
        "reference_sites_total", "cross_module_sites")
root_abs = os.path.abspath(rg.STAGES_DIR) + os.sep
real_open = builtins.open
stats = {"files_masked": 0, "files_with_syntax_errors": 0}


def patched(file, mode="r", *a, **k):
    path = os.path.abspath(file) if isinstance(file, (str, os.PathLike)) else ""
    if mode in ("r", "rt") and path.startswith(root_abs) and path.endswith(".rb"):
        rel = path[len(root_abs):].split(os.sep, 1)[1]
        if rel.startswith(("app/", "engines/", "lib/")) and "/config/" not in "/" + rel:
            text, err = acr.mask(path, True)
            stats["files_masked"] += 1
            stats["files_with_syntax_errors"] += err
            return io.StringIO(text)
    return real_open(file, mode, *a, **k)


def edges(g):
    return {tuple(e): g["edge_site_counts"][f"{e[0]}->{e[1]}"] for e in g["edges_actual"]}


out = {"_header": "railswhey/app (https://github.com/railswhey/app, main = "
                  "8729e33504c722ffb4dd73cb40bcbb66faf87356, clone date 2026-12-05): syntax-tree "
                  "cross-check of the stage graphs; stored graph.json values are not replaced.",
       "tools": {"tree-sitter": version("tree-sitter"),
                 "tree-sitter-language-pack": version("tree-sitter-language-pack")},
       "stages": {}}
for branch in sorted(os.listdir(rg.STAGES_DIR)):
    code = branch.split("-")[0]
    stored = json.load(real_open(f"{RAW}/{code}/graph.json"))
    if not stored["qualifies"]:
        continue
    control = rg.analyze(branch)
    builtins.open = patched
    try:
        ast = rg.analyze(branch)
    finally:
        builtins.open = real_open
    se, ce, ae = edges(stored), edges(control), edges(ast)
    out["stages"][code] = {
        "control_reproduces_stored_edges": se == ce,
        "edge_set_identical": set(se) == set(ae),
        "edges_scan": len(se), "edges_ast": len(ae),
        "edges_only_scan": sorted("->".join(e) for e in set(se) - set(ae)),
        "edges_only_ast": sorted("->".join(e) for e in set(ae) - set(se)),
        "site_count_differences": {"->".join(e): [se.get(e, 0), ae.get(e, 0)]
                                   for e in sorted(set(se) | set(ae)) if se.get(e, 0) != ae.get(e, 0)},
        "scan": {k: stored[k] for k in KEYS}, "ast": {k: ast[k] for k in KEYS},
        "metrics_identical": all(stored[k] == ast[k] for k in KEYS),
    }
out["files_masked"] = stats["files_masked"]
out["files_with_syntax_errors"] = stats["files_with_syntax_errors"]
st = out["stages"].values()
out["summary"] = {"stages_checked": len(out["stages"]),
                  "controls_passed": sum(s["control_reproduces_stored_edges"] for s in st),
                  "edge_sets_identical": sum(s["edge_set_identical"] for s in st),
                  "all_metrics_identical": sum(s["metrics_identical"] for s in st)}
json.dump(out, real_open(f"{RAW}/ast-crosscheck.json", "w"), indent=1)
real_open(f"{RAW}/ast-crosscheck.json", "a").write("\n")
print(json.dumps(out["summary"]), out["files_masked"], out["files_with_syntax_errors"])
for c, s in out["stages"].items():
    if not s["metrics_identical"] or not s["edge_set_identical"]:
        print(c, s["edges_only_scan"], s["edges_only_ast"], s["site_count_differences"],
              {k: (s["scan"][k], s["ast"][k]) for k in KEYS if s["scan"][k] != s["ast"][k]})
