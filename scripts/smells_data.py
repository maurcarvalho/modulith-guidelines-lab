#!/usr/bin/env python3
"""Data-family smell values (DC4, DC1, DC5) from extracted sites and the gate.

Definitions: analysis/SMELL-RULEBOOKS.md, Part 3. The per-data-layer extractors
(scripts/smells_data_<ecosystem>.py) write the links and sites; this script
applies table ownership (Amendment 8, narrow and full reading) and computes the
rates, so the arithmetic is the same for every ecosystem.

  python3.13 scripts/smells_data.py <smells-dir> [<frozen-graph.json>]
  python3.13 scripts/smells_data.py --selftest

<smells-dir> holds gate.json and data.json and receives values_data.json.
The graph file gives the linked pairs for DC1; without it the pair rate is
left empty. Stdlib-only.

data.json contract (written by the extractors):
  links:        [{from_table, to_table, level: "fk" | "association-only",
                  polymorphic: bool, file, line}]
  query_sites:  [{file, line, module, table, kind: "orm" | "raw"}]
  write_sites:  [{file, line, module, table, kind: "orm" | "raw", hop: 0 | 1}]
  unresolved_query_sites, unresolved_write_sites: counts
  `module` is the named module of the site's file, or null when the file is in
  the residual or in no module (such sites are not counted).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

NARROW = ("entity-class", "mapping-declaration")


def owners(gate: dict, reading: str, drop_module: str | None = None) -> dict[str, str]:
    out = {}
    for t in gate["table_ownership"]["tables"]:
        if t.get("status") != "named" or not t.get("module"):
            continue
        if reading == "narrow" and t.get("owner_basis") not in NARROW:
            continue
        if t["module"] == drop_module:
            continue
        out[t["table"]] = t["module"]
    return out


def scope_duplicates(gate: dict, data: dict) -> int:
    """Where one table name occurs in several schemas of a repository, key it by schema.

    Gate rows and sites carry `schema_scope` there. Links carry no scope, so a
    link that names such a table is dropped; the number dropped is returned.
    """
    names = [t["table"] for t in gate["table_ownership"]["tables"]]
    dup = {n for n in names if names.count(n) > 1}
    if not dup:
        return 0
    for rec in gate["table_ownership"]["tables"] + data["query_sites"] + data["write_sites"]:
        if rec["table"] in dup:
            rec["table"] = f"{rec.get('schema_scope')}:{rec['table']}"
    before = len(data["links"])
    data["links"] = [ln for ln in data["links"] if ln["from_table"] not in dup and ln["to_table"] not in dup]
    return before - len(data["links"])


def rate(num: int, den: int):
    return None if den == 0 else round(num / den, 4)


def compute(gate: dict, data: dict, linked_pairs: set[frozenset] | None) -> list[dict]:
    rows = []
    dominant = gate["table_ownership"].get("dominant_owner")
    readings = [("narrow", None), ("full", None)]
    if dominant:
        readings.append(("full-without-dominant-owner", dominant))

    def add(smell, measure, reading, num, den, note=""):
        rows.append({"smell": smell, "measure": measure, "reading": reading, "value": rate(num, den),
                     "numerator": num, "denominator": den, "instrument": "I5", "note": note})

    for reading, drop in readings:
        own = owners(gate, "narrow" if reading == "narrow" else "full", drop)

        # DC4: one link per unordered table pair and level; a pair with a constraint is counted at fk only
        links: dict[frozenset, str] = {}
        for ln in data["links"]:
            if ln.get("polymorphic") or ln["from_table"] == ln["to_table"]:
                continue
            if ln["from_table"] in own and ln["to_table"] in own:
                key = frozenset((ln["from_table"], ln["to_table"]))
                links[key] = "fk" if "fk" in (ln["level"], links.get(key)) else "association-only"
        for level in ("fk", "association-only"):
            at = [k for k, v in links.items() if v == level]
            cross = [k for k in at if len({own[t] for t in k}) == 2]
            add("DC4", f"cross_owner_link_share_{level.replace('-', '_')}", reading, len(cross), len(at))

        # DC1: resolved query sites in named modules against tables with an owner
        q = [s for s in data["query_sites"] if s.get("module") and s["table"] in own]
        flagged = [s for s in q if own[s["table"]] != s["module"]]
        add("DC1", "cross_owner_site_share", reading, len(flagged), len(q))
        add("DC1", "raw_share_of_flagged_sites", reading, sum(s["kind"] == "raw" for s in flagged), len(flagged))
        pairs = {frozenset((s["module"], own[s["table"]])) for s in flagged}
        if linked_pairs is not None:
            add("DC1", "pair_share", reading, len(pairs & linked_pairs), len(linked_pairs),
                f"{len(pairs - linked_pairs)} flagged pairs have no edge in the frozen graph")
        if reading == "full":
            named_q = [s for s in data["query_sites"] if s.get("module")]
            total = len(named_q) + data.get("unresolved_query_sites", 0)
            add("DC1", "resolved_site_share", "all", len(named_q), total)

        # DC5: owned tables written from two or more named modules
        writers: dict[str, set] = {}
        for s in data["write_sites"]:
            if s.get("module") and s["table"] in own:
                writers.setdefault(s["table"], set()).add(s["module"])
        add("DC5", "multi_writer_table_share", reading, sum(len(m) >= 2 for m in writers.values()), len(own))
    return rows


def graph_pairs(path: Path, residual) -> set[frozenset] | None:
    from smells_gate import graph_edges
    edges = graph_edges(json.loads(path.read_text()))
    sites = path.with_name("sites.json")  # per-pair site file, where the graph file keeps counts only
    if edges is None and sites.exists():
        edges = graph_edges({"edge_sites": {k: 1 for k in json.loads(sites.read_text()) if "->" in k}})
    if edges is None:
        return None
    return {frozenset(e) for e in edges if residual not in e and e[0] != e[1]}


def main(smells_dir: Path, graph: Path | None) -> None:
    gate = json.loads((smells_dir / "gate.json").read_text())
    data = json.loads((smells_dir / "data.json").read_text())
    pairs = graph_pairs(graph, data.get("residual")) if graph else None
    dropped = scope_duplicates(gate, data)
    rows = compute(gate, data, pairs)
    if dropped:
        print(f"{smells_dir}: {dropped} links dropped, table name in several schemas")
    (smells_dir / "values_data.json").write_text(
        json.dumps({"repo": data.get("repo"), "data_layer": data.get("data_layer"), "rows": rows}, indent=1) + "\n")
    print(f"{smells_dir}: {len(rows)} rows")


def selftest() -> None:
    t = lambda name, mod, basis: {"table": name, "module": mod, "status": "named", "owner_basis": basis}
    gate = {"table_ownership": {"dominant_owner": None, "tables": [
        t("orders", "sales", "entity-class"), t("items", "sales", "entity-class"),
        t("users", "identity", "entity-class"), t("audit", "identity", "schema-declaration")]}}
    data = {"links": [
        {"from_table": "items", "to_table": "orders", "level": "fk"},
        {"from_table": "orders", "to_table": "users", "level": "association-only"},
        {"from_table": "users", "to_table": "orders", "level": "association-only"},  # same link, other side
        {"from_table": "audit", "to_table": "orders", "level": "fk"}],
        "query_sites": [
            {"module": "sales", "table": "orders", "kind": "orm"},
            {"module": "sales", "table": "users", "kind": "orm"},
            {"module": "sales", "table": "audit", "kind": "raw"},
            {"module": None, "table": "users", "kind": "orm"}],
        "write_sites": [
            {"module": "sales", "table": "orders", "kind": "orm"},
            {"module": "identity", "table": "orders", "kind": "orm"},
            {"module": "identity", "table": "users", "kind": "orm"}],
        "unresolved_query_sites": 1}
    got = {(r["smell"], r["measure"], r["reading"]): (r["numerator"], r["denominator"])
           for r in compute(gate, data, {frozenset(("sales", "identity"))})}
    assert got[("DC4", "cross_owner_link_share_fk", "narrow")] == (0, 1)
    assert got[("DC4", "cross_owner_link_share_fk", "full")] == (1, 2)
    assert got[("DC4", "cross_owner_link_share_association_only", "full")] == (1, 1)
    assert got[("DC1", "cross_owner_site_share", "narrow")] == (1, 2)
    assert got[("DC1", "cross_owner_site_share", "full")] == (2, 3)
    assert got[("DC1", "raw_share_of_flagged_sites", "full")] == (1, 2)
    assert got[("DC1", "pair_share", "full")] == (1, 1)
    assert got[("DC1", "resolved_site_share", "all")] == (3, 4)
    assert got[("DC5", "multi_writer_table_share", "full")] == (1, 4)
    assert got[("DC5", "multi_writer_table_share", "narrow")] == (1, 3)
    g2 = {"table_ownership": {"tables": [dict(t("s", "a", "entity-class"), schema_scope="x"),
                                         dict(t("s", "b", "entity-class"), schema_scope="y")]}}
    d2 = {"links": [{"from_table": "s", "to_table": "s"}], "write_sites": [],
          "query_sites": [{"module": "a", "table": "s", "kind": "orm", "schema_scope": "y"}]}
    assert scope_duplicates(g2, d2) == 1 and d2["query_sites"][0]["table"] == "y:s"
    assert {r["measure"]: r["numerator"] for r in compute(g2, d2, None)
            if r["reading"] == "full"}["cross_owner_site_share"] == 1
    print("selftest ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]:
        selftest()
    elif len(sys.argv) in (2, 3):
        main(Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv) == 3 else None)
    else:
        sys.exit(__doc__)
