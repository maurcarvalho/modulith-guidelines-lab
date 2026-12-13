#!/usr/bin/env python3
"""Uniform BE1 (symbol reading) and EV3 values from the symbol-graph outputs.

The symbol-graph scripts (scripts/smells_symbols_<ecosystem>.py) were built per
ecosystem and differ on two readings that rulebook Amendment 11 fixes:

  - a reference is one (referencing file, symbol) pair;
  - re-exports are followed along the whole chain to the declaration.

This script reads data/raw/<stem>/smells/symbols.json and values_symbols.json
and writes values_i2.json under those two readings, keeping the other reading
in the note where the extractor recorded it. Stdlib-only.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aggregate import load_corpus  # noqa: E402


def uniform(sym: dict, values: dict) -> list[dict]:
    rows = {r["smell"]: dict(r) for r in values["rows"]}
    be1, ev3 = rows["BE1"], rows["EV3"]
    counts, chain = sym.get("counts", {}), sym.get("variants", {}).get("full_reexport_chain")
    if "reference_pairs_to_named_module" in counts:  # extractor counted occurrences
        occ = f"{be1['numerator']} of {be1['denominator']} by occurrence"
        be1.update(numerator=counts["reference_pairs_bypassing"], denominator=counts["reference_pairs_to_named_module"])
        be1["note"] = "; ".join(x for x in (be1["note"].replace("one reference per occurrence of the name", "").strip("; "), occ) if x)
    if chain:  # extractor followed re-exports one level
        one = (f"one-level re-export reading: BE1 {be1['numerator']} of {be1['denominator']}, "
               f"EV3 {ev3['numerator']} of {ev3['denominator']}")
        be1.update(numerator=chain["bypassing_references"], denominator=chain["references_resolved_to_named_module"])
        ev3.update(numerator=chain["dead_symbols"], denominator=chain["surface_symbols"])
        for r in (be1, ev3):
            r["note"] = "; ".join(x for x in (r["note"], one) if x)
    for r in (be1, ev3):
        r["value"] = None if not r["denominator"] else round(r["numerator"] / r["denominator"], 4)
    if sym.get("publishes_plugin_api") and "plugin" not in ev3["note"]:
        ev3["note"] = "; ".join(x for x in (ev3["note"], "publishes a plugin or extension API") if x)
    return [be1, ev3]


def main() -> None:
    for c in load_corpus():
        d = c["raw"] / "smells"
        if not (d / "symbols.json").exists():
            continue
        rows = uniform(json.loads((d / "symbols.json").read_text()), json.loads((d / "values_symbols.json").read_text()))
        (d / "values_i2.json").write_text(json.dumps({"repo": c["row"]["name"], "rows": rows}, indent=1) + "\n")
        print(c["stem"], *(f"{r['smell']} {r['value']} ({r['numerator']}/{r['denominator']})" for r in rows))


def selftest() -> None:
    v = {"rows": [{"smell": "BE1", "numerator": 9, "denominator": 30, "note": "one reference per occurrence of the name"},
                  {"smell": "EV3", "numerator": 1, "denominator": 4, "note": ""}]}
    got = uniform({"counts": {"reference_pairs_bypassing": 2, "reference_pairs_to_named_module": 10}}, v)
    assert (got[0]["numerator"], got[0]["denominator"], got[0]["value"]) == (2, 10, 0.2) and "9 of 30" in got[0]["note"]
    got = uniform({"variants": {"full_reexport_chain": {"bypassing_references": 1, "references_resolved_to_named_module": 8,
                                                         "dead_symbols": 3, "surface_symbols": 6}},
                   "publishes_plugin_api": True}, v)
    assert got[0]["value"] == 0.125 and got[1]["value"] == 0.5 and "plugin" in got[1]["note"]
    print("selftest ok")


if __name__ == "__main__":
    selftest() if sys.argv[1:] == ["--selftest"] else main()
