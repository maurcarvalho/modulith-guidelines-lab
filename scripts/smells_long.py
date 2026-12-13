#!/usr/bin/env python3
"""Collect per-repository smell values into data/derived/smells_long.csv.

Reads every data/raw/<stem>/smells/values_*.json of the corpus (written by
scripts/smells_frozen.py and scripts/smells_data.py) and keeps the rows of
smells the repository is eligible for. Calibration references are not part of
the table. Stdlib-only.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aggregate import DERIVED, load_corpus  # noqa: E402

FIELDS = ["name", "group", "ecosystem", "smell", "measure", "reading", "value",
          "numerator", "denominator", "instrument", "note"]


def main() -> None:
    eligible = set()
    with (DERIVED / "smells_eligibility.csv").open(newline="") as fh:
        for r in csv.DictReader(fh):
            if r["status"] == "eligible":
                eligible.add((r["name"], r["smell"]))
    rows = []
    for c in load_corpus():
        row = c["row"]
        for path in sorted((c["raw"] / "smells").glob("values_*.json")):
            if path.name == "values_symbols.json":  # per-ecosystem readings; values_i2.json is the uniform one
                continue
            for v in json.loads(path.read_text())["rows"]:
                if (row["name"], v["smell"]) not in eligible:
                    continue
                rows.append({"name": row["name"], "group": row["group"], "ecosystem": row["ecosystem"],
                             **{k: ("" if v.get(k) is None else v[k]) for k in FIELDS[3:]}})
    rows.sort(key=lambda r: (r["name"].lower(), r["smell"], r["measure"], r["reading"]))
    with (DERIVED / "smells_long.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"wrote data/derived/smells_long.csv: {len(rows)} rows")


if __name__ == "__main__":
    main()
