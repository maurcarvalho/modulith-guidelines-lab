#!/usr/bin/env python3
"""Smell detections built on frozen Study B values (SC1, SC4, BE1, SC2).

Definitions: analysis/SMELL-RULEBOOKS.md, Part 3, "Detections built on frozen
values". Reads frozen files only; no repository is parsed.

  python3.13 scripts/smells_frozen.py            write values_frozen.json per repository
  python3.13 scripts/smells_frozen.py --selftest

Writes data/raw/<stem>/smells/values_frozen.json for every corpus repository,
with rows only for the smells the repository is eligible for. Stdlib-only.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aggregate import DATA, DERIVED, load_corpus  # noqa: E402
from smells_gate import graph_edges  # noqa: E402


def sccs(edges: set[tuple[str, str]]) -> list[list[str]]:
    """Strongly connected components of two or more nodes (iterative Tarjan)."""
    adj: dict[str, list[str]] = {}
    for a, b in sorted(edges):
        adj.setdefault(a, []).append(b)
        adj.setdefault(b, [])
    index, low, on, stack, out, n = {}, {}, set(), [], [], 0
    for root in sorted(adj):
        if root in index:
            continue
        work = [(root, iter(adj[root]))]
        index[root] = low[root] = n; n += 1; stack.append(root); on.add(root)
        while work:
            v, it = work[-1]
            for w in it:
                if w not in index:
                    index[w] = low[w] = n; n += 1; stack.append(w); on.add(w)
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
                        out.append(sorted(comp))
    return out


def row(smell, measure, value, num, den, note=""):
    return {"smell": smell, "measure": measure, "reading": "frozen",
            "value": None if value is None else round(value, 4),
            "numerator": num, "denominator": den,
            "instrument": "I1" if smell in ("SC1", "SC4") else "frozen Study B", "note": note}


def main() -> None:
    eligible = set()
    with (DERIVED / "smells_eligibility.csv").open(newline="") as fh:
        for r in csv.DictReader(fh):
            if r["status"] == "eligible":
                eligible.add((r["name"], r["smell"]))
    frozen = {}
    with (DERIVED / "study_b_long.csv").open(newline="") as fh:
        for r in csv.DictReader(fh):
            if r["computable"] == "true" and (r["metric"], r["window"]) in (
                    ("api_boundary_ratio", ""), ("cci", "months12")):
                frozen[(r["name"], r["metric"])] = float(r["value"])

    for c in load_corpus():
        stem, name = c["stem"], c["row"]["name"]
        metrics = json.loads((c["raw"] / "metrics.json").read_text())
        g = metrics if "god_modules" in metrics else metrics.get("graph", {})
        mmap = json.loads((DATA / "module-maps" / f"{stem}.json").read_text())
        residual = mmap.get("residual")
        named = set(mmap["modules"]) - {residual}
        rows = []

        if (name, "SC1") in eligible:
            gpath, spath = c["raw"] / "graph.json", c["raw"] / "sites.json"
            edges = graph_edges(json.loads(gpath.read_text())) if gpath.exists() else None
            if edges is None and spath.exists():
                edges = graph_edges({"edge_sites": {k: 1 for k in json.loads(spath.read_text()) if "->" in k}})
            assert edges is not None, stem
            edges = {e for e in edges if residual not in e and e[0] != e[1]}
            comps = sccs(edges)
            inside = sum(len(k) for k in comps)
            fz = (g.get("cycles"), g.get("largest_cycle_size"))
            mine = (len(comps), max((len(k) for k in comps), default=0))
            note = f"frozen cycles/largest {fz[0]}/{fz[1]}; named-only {mine[0]}/{mine[1]}"
            if residual is None and fz != mine:
                note += "; discrepancy with no residual"
            rows.append(row("SC1", "scc_module_share", inside / len(named), inside, len(named), note))

        if (name, "SC4") in eligible:
            god = set(g["god_modules"]) - {residual}
            rows.append(row("SC4", "god_module_share", len(god) / len(named), len(god), len(named)))

        abr, cci = frozen.get((name, "api_boundary_ratio")), frozen.get((name, "cci"))
        if (name, "BE1") in eligible:
            rows.append(row("BE1", "bypass_share", 1 - abr, None, None))
        if (name, "SC2") in eligible:
            rows.append(row("SC2", "bypass_share", 1 - abr, None, None))
            rows.append(row("SC2", "cci_12mo", cci, None, None,
                            "" if cci is not None else "frozen 12-month CCI not computable"))

        out = c["raw"] / "smells" / "values_frozen.json"
        out.write_text(json.dumps({"repo": name, "rows": rows}, indent=1) + "\n")
        print(f"{stem}: {len(rows)} rows")


def selftest() -> None:
    assert sccs({("a", "b"), ("b", "a"), ("b", "c")}) == [["a", "b"]]
    assert sccs({("a", "b"), ("b", "c"), ("c", "a"), ("c", "d"), ("d", "e"), ("e", "d")}) == [["d", "e"], ["a", "b", "c"]] \
        or sorted(sccs({("a", "b"), ("b", "c"), ("c", "a"), ("c", "d"), ("d", "e"), ("e", "d")})) == [["a", "b", "c"], ["d", "e"]]
    assert sccs({("a", "b"), ("b", "c")}) == []
    print("selftest ok")


if __name__ == "__main__":
    selftest() if sys.argv[1:] == ["--selftest"] else main()
