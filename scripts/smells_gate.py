#!/usr/bin/env python3
"""Smell study eligibility gate (analysis/SMELL-RULEBOOKS.md, Part 1).

Two stages, both deterministic and structure-only (no smell value is read):

  history <stem>   G-6 preconditions of the prospective test for one repository,
                   from the clone under workdir/ and the frozen map and graph.
                   Writes data/raw/<stem>/smells/a3_preconditions.json.
  aggregate        Joins the frozen values (G-1, G-2), the per-repository
                   gate.json files (G-3, G-4), and the G-6 files into
                   data/derived/smells_gate_values.csv and
                   data/derived/smells_eligibility.csv.

G-5 (call resolution) is computed after the entry-point instrument passes
calibration; SC3 and DC2 are written as `pending` until then.

Stdlib-only.
"""
from __future__ import annotations

import csv
import datetime as dt
import fnmatch
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aggregate import DATA, DERIVED, ROOT, load_corpus  # noqa: E402
from git_cci import match_module  # noqa: E402

COVERAGE_FLOOR = 0.17
OWNED_SHARE_FLOOR = 0.5
MIN_OWNING_MODULES = 2
COVERAGE_DRIFT_MAX = 0.10
MIN_LINKED_PAIRS = 20

# Clone directory under workdir/ when it differs from the data/raw stem.
CLONE_DIR = {"ofbiz-framework": "ofbiz"}

SMELLS = ["BE1", "BE2", "BE3", "BE4", "SC1", "SC2", "SC3", "SC4", "SC5",
          "DC1", "DC2", "DC3", "DC4", "DC5", "EV1", "EV2", "EV3"]
PUBLIC_SURFACE = {"BE1", "SC2", "EV2", "EV3"}
TABLE_OWNERSHIP = {"DC1", "DC3", "DC4", "DC5", "EV1"}
CALL_RESOLUTION = {"SC3", "DC2"}
APP_SHELL = {"BE4"}


def git(clone: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(clone), *args], check=True,
                          capture_output=True, text=True).stdout


def glob_re(g):
    """Path-aware glob: `**/` spans zero or more directories, `**` spans
    anything, `*` and `?` stay inside one path segment."""
    out, i = "", 0
    while i < len(g):
        if g.startswith("**/", i):
            out, i = out + "(?:.*/)?", i + 3
        elif g.startswith("**", i):
            out, i = out + ".*", i + 2
        elif g[i] == "*":
            out, i = out + "[^/]*", i + 1
        elif g[i] == "?":
            out, i = out + "[^/]", i + 1
        else:
            out, i = out + re.escape(g[i]), i + 1
    return re.compile(out + r"\Z")


def frozen_matcher(stem: str, mmap: dict):
    """path -> module, with the matcher the frozen map of `stem` was measured with.

    Default: exclude globs first, then the first fnmatch glob in listed order
    (scripts/git_cci.py). Three maps were frozen with another matcher, recorded
    in their module-map log (analysis/SMELL-RULEBOOKS.md, Amendment 1). A
    residual kept under `residual_globs` is matched after every named module.
    """
    residual = mmap.get("residual")
    modules = dict(mmap["modules"])
    if residual and residual not in modules and mmap.get("residual_globs"):
        modules[residual] = mmap["residual_globs"]
    excludes = tuple(mmap.get("exclude", ()))
    cache: dict = {}

    if stem == "gitlabhq":  # Zeitwerk first-segment rule, as scripts/gitlabhq_graph.py
        from gitlabhq_cci import build_classifier
        return build_classifier(DATA / "module-maps" / "gitlabhq.json")

    if stem == "wagtail":  # longest matching glob wins, as scripts/wagtail_graph.py
        def longest(path):
            if path not in cache:
                best, size = None, -1
                if not any(fnmatch.fnmatch(path, g) for g in excludes):
                    for name, globs in modules.items():
                        for g in globs:
                            if len(g) > size and fnmatch.fnmatch(path, g):
                                best, size = name, len(g)
                cache[path] = best
            return cache[path]
        return longest

    if stem == "datatracker":  # `*` stays in one path segment, as scripts/datatracker_graph.py
        ex = [glob_re(g) for g in excludes]
        mods = [(n, [glob_re(g) for g in gs]) for n, gs in modules.items()]

        def path_aware(path):
            if path not in cache:
                cache[path] = None if any(r.match(path) for r in ex) else next(
                    (n for n, rs in mods if any(r.match(path) for r in rs)), None)
            return cache[path]
        return path_aware

    return lambda path: match_module(path, modules, excludes, cache)


def coverage(clone: Path, sha: str, stem: str, mmap: dict, scope_ext: set | None = None):
    """Files in named modules over files in any module, on the tree at sha.

    Module assignment is `frozen_matcher`. Where a map names a residual without
    globs, the residual is every other non-excluded file whose extension occurs
    in a named module at the pinned SHA (`scope_ext`, computed at the pin and
    reused at T0). Returns (coverage, basis, extensions of named-module files).
    """
    residual = mmap.get("residual")
    by_ext = bool(residual) and residual not in mmap["modules"] and not mmap.get("residual_globs")
    excludes = mmap.get("exclude", ())
    module_of = frozen_matcher(stem, mmap)
    named, rest, named_ext = 0, [], set()
    for path in git(clone, "ls-tree", "-r", "--name-only", sha).splitlines():
        mod = module_of(path)
        if mod is not None and mod != residual:
            named += 1
            named_ext.add(Path(path).suffix)
        elif mod == residual and mod is not None:
            rest.append(path)
        elif by_ext and not any(fnmatch.fnmatch(path, g) for g in excludes):
            rest.append(path)
    if by_ext:
        ext = scope_ext if scope_ext is not None else named_ext
        rest = [p for p in rest if Path(p).suffix in ext]
    total = named + len(rest)
    basis = "extension-scope" if by_ext else "map-globs"
    return (round(named / total, 4) if total else None), basis, named_ext


def graph_edges(graph: dict) -> set[tuple[str, str]] | None:
    """Directed module edges from the per-repository graph.json (shapes vary)."""
    for key in ("module_edges_weighted", "pair_site_weights", "edge_sites",
                "actual_edges_weighted", "edge_site_counts", "module_edges",
                "named_edges", "edge_list", "edges_actual_list", "adjacency",
                "edges_actual", "edges", "actual_edges"):
        v = graph.get(key)
        if isinstance(v, dict) and v:
            return {tuple(p.strip() for p in k.split("->", 1)) for k in v if "->" in k}
        if isinstance(v, list) and v:
            out = set()
            for e in v:
                if isinstance(e, dict):
                    a = e.get("from", e.get("src", e.get("source")))
                    b = e.get("to", e.get("dst", e.get("tgt", e.get("target"))))
                elif isinstance(e, (list, tuple)) and len(e) >= 2:
                    a, b = e[0], e[1]
                elif isinstance(e, str) and "->" in e:
                    a, b = (p.strip() for p in e.split("->", 1))
                else:
                    return None
                out.add((a, b))
            return out
    return None


def history(stem: str) -> None:
    corpus = {c["stem"]: c for c in load_corpus()}
    row = corpus[stem]["row"]
    clone = ROOT / "workdir" / CLONE_DIR.get(stem, stem)
    mmap = json.loads((DATA / "module-maps" / f"{stem}.json").read_text())
    sha = row["sha"]
    out: dict = {"repo": row["name"], "sha": sha, "script": "scripts/smells_gate.py"}

    pin_date = dt.datetime.fromisoformat(git(clone, "log", "-1", "--format=%cI", sha).strip())
    out["pin_date"] = pin_date.isoformat()

    def before(days: int) -> str:
        cut = (pin_date - dt.timedelta(days=days)).isoformat()
        return git(clone, "rev-list", "-1", "--first-parent", f"--before={cut}", sha).strip()

    # A shallow clone cannot answer the history questions: the values are unknown, not false.
    shallow = git(clone, "rev-parse", "--is-shallow-repository").strip() == "true"
    out["clone_shallow"] = shallow
    t0 = "" if shallow else before(365)
    out["t0_sha"] = t0 or None
    out["history_24mo"] = None if shallow else bool(before(730))
    out["coverage_pin"], out["coverage_basis"], ext = coverage(clone, sha, stem, mmap)
    out["coverage_t0"] = coverage(clone, t0, stem, mmap, ext)[0] if t0 else None
    ok = out["coverage_pin"] is not None and out["coverage_t0"] is not None
    out["coverage_stable"] = None if shallow else (
        ok and abs(out["coverage_pin"] - out["coverage_t0"]) <= COVERAGE_DRIFT_MAX)

    gpath = DATA / "raw" / stem / "graph.json"
    edges = graph_edges(json.loads(gpath.read_text())) if gpath.exists() else None
    spath = DATA / "raw" / stem / "sites.json"  # per-pair site file, where the graph file keeps counts only
    if edges is None and spath.exists():
        edges = graph_edges({"edge_sites": {k: 1 for k in json.loads(spath.read_text()) if "->" in k}})
    if edges is None:
        out["linked_named_pairs"] = None
        out["edges_source"] = "graph.json absent or in a shape this script does not read"
    else:
        residual = mmap.get("residual")
        pairs = {frozenset(e) for e in edges if residual not in e and e[0] != e[1]}
        out["linked_named_pairs"] = len(pairs)
        out["directed_edges_read"] = len(edges)
    out["a3_structural"] = None if shallow else bool(
        out["history_24mo"] and out["coverage_stable"]
        and (out["linked_named_pairs"] or 0) >= MIN_LINKED_PAIRS)

    dest = DATA / "raw" / stem / "smells"
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "a3_preconditions.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out))


def b(v) -> str:
    return "" if v is None else ("true" if v else "false")


def aggregate() -> None:
    abr = {}
    with (DERIVED / "study_b_long.csv").open(newline="") as fh:
        for r in csv.DictReader(fh):
            if r["metric"] == "api_boundary_ratio":
                abr[r["name"]] = r["computable"] == "true"

    values, elig = [], []
    for c in load_corpus():
        row, stem = c["row"], c["stem"]
        metrics = json.loads((c["raw"] / "metrics.json").read_text())
        cov = metrics["module_map_coverage"]
        # one map keeps its graph values under "graph"
        god = metrics.get("god_modules", metrics.get("graph", {}).get("god_modules"))
        assert god is not None, stem
        gate = json.loads((c["raw"] / "smells" / "gate.json").read_text())
        a3 = json.loads((c["raw"] / "smells" / "a3_preconditions.json").read_text())
        t, shell = gate["table_ownership"], gate["app_shell"]
        assert t["tables_total"] == t["owned_named"] + t["residual"] + t["no_model"] + t["unmapped"], stem

        fail = {}  # gate -> reason code
        if not cov > COVERAGE_FLOOR:
            fail["coverage"] = "metric-degenerate"
        if not abr[row["name"]]:
            fail["surface"] = "no-public-surface-convention"
        if not t["relational_schema"] or t["owned_share"] < OWNED_SHARE_FLOOR:
            fail["tables"] = "no-table-ownership-map"
        # a single-owner schema cannot show a cross-owner link; EV1 needs none
        if "tables" not in fail and t["owning_modules"] < MIN_OWNING_MODULES:
            fail["owners"] = "metric-degenerate"
        # SC4 applies the frozen god_modules rule, which is n/c on small or flat graphs
        if isinstance(god, dict):
            fail["god"] = god["nc"]
        if not shell["exists"]:
            fail["shell"] = "no-composition-root"

        head = {"name": row["name"], "group": row["group"], "ecosystem": row["ecosystem"]}
        values.append({**head,
                       "map_coverage": cov,
                       "public_surface": b(abr[row["name"]]),
                       "relational_schema": b(t["relational_schema"]),
                       "tables_total": t["tables_total"],
                       "owned_share": t["owned_share"] if t["relational_schema"] else "",
                       "owning_modules": t["owning_modules"],
                       "owned_share_narrow": t["owned_share_narrow"] if t["relational_schema"] else "",
                       "owning_modules_narrow": t["owning_modules_narrow"],
                       "owner_conflicts": t["owner_conflicts"],
                       "dominant_owner": t["dominant_owner"] or "",
                       "shell_exists": b(shell["exists"]),
                       "shell_code_files": shell["code_files"],
                       "t0_sha": a3["t0_sha"] or "",
                       "history_24mo": b(a3["history_24mo"]),
                       "coverage_pin": "" if a3["coverage_pin"] is None else a3["coverage_pin"],
                       "coverage_t0": "" if a3["coverage_t0"] is None else a3["coverage_t0"],
                       "coverage_stable": b(a3["coverage_stable"]),
                       "linked_named_pairs": "" if a3["linked_named_pairs"] is None else a3["linked_named_pairs"],
                       # the prospective test also needs gate G-1
                       "a3_structural": b(None if a3["a3_structural"] is None
                                          else a3["a3_structural"] and "coverage" not in fail)})
        for s in SMELLS:
            gates = ["coverage"]
            gates += ["surface"] if s in PUBLIC_SURFACE else []
            gates += ["tables"] if s in TABLE_OWNERSHIP else []
            gates += ["owners"] if s in TABLE_OWNERSHIP - {"EV1"} else []
            gates += ["god"] if s == "SC4" else []
            gates += ["shell"] if s in APP_SHELL else []
            reason = next((fail[g] for g in gates if g in fail), "")
            status = "not-eligible" if reason else ("pending" if s in CALL_RESOLUTION else "eligible")
            elig.append({**head, "smell": s, "status": status, "nc_reason": reason})

    for name, rows in (("smells_gate_values.csv", values), ("smells_eligibility.csv", elig)):
        with (DERIVED / name).open("w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
        print(f"wrote data/derived/{name}: {len(rows)} rows")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "history":
        history(sys.argv[2])
    elif sys.argv[1:] == ["aggregate"]:
        aggregate()
    else:
        sys.exit(__doc__)
