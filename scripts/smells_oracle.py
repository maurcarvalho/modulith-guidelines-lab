#!/usr/bin/env python3
"""Draw the oracle worksheet for the data-family detectors (DC1, DC4, DC5).

Cells and sizes: analysis/SMELL-STUDY-PLAN.md, "Labels and the oracle". Items
are drawn with the study seed, round-robin over the eligible repositories in
alphabetical order so that no repository fills a cell. Ownership is the full
reading. The unflagged DC1 draw holds same-owner resolved sites only: the
extractors keep counts of unresolved sites, not their locations.

  python3.13 scripts/smells_oracle.py            writes analysis/oracle/data_family_worksheet.csv
  python3.13 scripts/smells_oracle.py --selftest

Stdlib-only.
"""
from __future__ import annotations

import csv
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aggregate import DERIVED, ROOT, load_corpus  # noqa: E402
from smells_data import owners, scope_duplicates  # noqa: E402

SEED = 20261205
CELLS = {"DC1": (30, 15), "DC4": (15, 5), "DC5": (30, 15)}
FIELDS = ["item", "cell", "stratum", "repo", "sha", "file", "line", "table", "site_module",
          "owner_module", "detail", "author_label", "author_note"]


def round_robin(pools: dict[str, list], n: int, rng: random.Random) -> list:
    """Shuffle each pool, then take one item per pool in key order until n are taken."""
    pools = {k: rng.sample(v, len(v)) for k, v in sorted(pools.items()) if v}
    out = []
    while len(out) < n and any(pools.values()):
        for k in sorted(pools):
            if pools[k] and len(out) < n:
                out.append(pools[k].pop())
    return out


def items(repo: str, sha: str, gate: dict, data: dict) -> dict[tuple[str, str], list[dict]]:
    scope_duplicates(gate, data)
    own = owners(gate, "full")
    out: dict[tuple[str, str], list[dict]] = {(c, s): [] for c in CELLS for s in ("flagged", "unflagged")}
    base = {"repo": repo, "sha": sha}
    for s in data["query_sites"]:
        if s.get("module") and s["table"] in own:
            out[("DC1", "flagged" if own[s["table"]] != s["module"] else "unflagged")].append(
                {**base, "file": s["file"], "line": s["line"], "table": s["table"], "site_module": s["module"],
                 "owner_module": own[s["table"]], "detail": f"query site, {s['kind']}"})
    seen = set()
    for ln in data["links"]:
        a, b = ln["from_table"], ln.get("to_table")
        if ln.get("polymorphic") or a == b or a not in own or b not in own or frozenset((a, b)) in seen:
            continue
        seen.add(frozenset((a, b)))
        out[("DC4", "flagged" if own[a] != own[b] else "unflagged")].append(
            {**base, "file": ln.get("file", ""), "line": ln.get("line", ""), "table": f"{a} -> {b}",
             "site_module": own[a], "owner_module": own[b], "detail": f"link, {ln['level']}"})
    writers: dict[str, dict[str, dict]] = {}
    for s in data["write_sites"]:
        if s.get("module") and s["table"] in own:
            writers.setdefault(s["table"], {}).setdefault(s["module"], s)
    for table, mods in writers.items():
        first = mods[sorted(mods)[0]]
        out[("DC5", "flagged" if len(mods) >= 2 else "unflagged")].append(
            {**base, "file": first["file"], "line": first["line"], "table": table,
             "site_module": "; ".join(sorted(mods)), "owner_module": own[table],
             "detail": "write sites: " + "; ".join(f"{m} {mods[m]['file']}:{mods[m]['line']}" for m in sorted(mods))})
    return out


def main() -> None:
    eligible = set()
    with (DERIVED / "smells_eligibility.csv").open(newline="") as fh:
        for r in csv.DictReader(fh):
            if r["smell"] == "DC1" and r["status"] == "eligible":
                eligible.add(r["name"])
    pools: dict[tuple[str, str], dict[str, list]] = {}
    for c in load_corpus():
        name = c["row"]["name"]
        if name not in eligible:
            continue
        d = c["raw"] / "smells"
        got = items(name, c["row"]["sha"], json.loads((d / "gate.json").read_text()),
                    json.loads((d / "data.json").read_text()))
        for key, lst in got.items():
            pools.setdefault(key, {})[name] = lst
    rng = random.Random(SEED)
    rows = []
    for cell, (n_flag, n_unflag) in CELLS.items():
        for stratum, n in (("flagged", n_flag), ("unflagged", n_unflag)):
            for it in round_robin(pools[(cell, stratum)], n, rng):
                rows.append({"cell": cell, "stratum": stratum, **it, "author_label": "", "author_note": ""})
    for i, r in enumerate(rows, 1):
        r["item"] = i
    out = ROOT / "analysis" / "oracle" / "data_family_worksheet.csv"
    out.parent.mkdir(exist_ok=True)
    with out.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {out.relative_to(ROOT)}: {len(rows)} items")


def selftest() -> None:
    got = round_robin({"a": [1, 2, 3], "b": [4], "c": []}, 3, random.Random(1))
    assert len(got) == 3 and 4 in got and len(set(got)) == 3
    assert len(round_robin({"a": [1]}, 5, random.Random(1))) == 1
    print("selftest ok")


if __name__ == "__main__":
    selftest() if sys.argv[1:] == ["--selftest"] else main()
