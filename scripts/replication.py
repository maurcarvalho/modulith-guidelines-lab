#!/usr/bin/env python3
"""Held-out replication tables (analysis/EXTENSION-PLAN.md, section E1).

Pure function of data/repos.csv + data/screening/*.json + data/raw/** +
data/derived/study_b_long.csv. Reuses the corpus aggregation and statistics
code unchanged; only the repository filter differs (rows of data/repos.csv
whose exclusion reason is not-selected-stratification).

  data/derived/replication_study_b_long.csv   same schema as study_b_long.csv
  data/derived/replication_summary.json       per-metric deltas and pass shares
                                              for the held-out set, the corpus,
                                              and the pooled 51, next to the
                                              pre-registered sign predictions

Held-out repositories without a metrics.json are listed as pending and skipped,
so the script can run while the set is still being measured. Stdlib-only.
"""
from __future__ import annotations

import csv
import json
import sys

import aggregate as agg
import summary_stats as ss

HEADER = ["name", "group", "ecosystem", "enforced", "metric", "window",
          "value", "computable", "nc_reason"]
# Pre-registered sign of Cliff's delta (enforced vs unenforced); None = no prediction.
PREDICTED_SIGN = {"isi": 1, "newman_q": 1, "violation_rate": -1,
                  "api_boundary_ratio": 1, "cci/months12": None}
ARMS_REGISTERED = (11, 10)


def load_heldout():
    screening = {}
    for p in sorted((agg.DATA / "screening").glob("*.json")):
        rec = json.loads(p.read_text())
        screening[rec["name"]] = (p.stem, rec)
    heldout, pending = [], []
    with (agg.DATA / "repos.csv").open(newline="") as fh:
        for row in csv.DictReader(fh):
            if row["exclusion_reason"] != "not-selected-stratification":
                continue
            stem, rec = screening[row["name"]]
            raw = agg.DATA / "raw" / stem
            if (raw / "metrics.json").exists():
                heldout.append({"row": row, "stem": stem, "screening": rec, "raw": raw})
            else:
                pending.append(row["name"])
    return heldout, pending


def typed(rows):
    """CSV-typed copy of freshly built rows, matching summary_stats.load_long()."""
    return [{**r, "window": r["window"] or "", "nc_reason": r["nc_reason"] or ""}
            for r in rows]


def summarize(rows, key):
    sub = [r for r in rows if ss.metric_key(r) == key and r["computable"]]
    enf = [r["value"] for r in sub if r["enforced"]]
    unenf = [r["value"] for r in sub if not r["enforced"]]
    default, direction = ss.THRESHOLDS.get(key, (None, None))
    d = ss.cliffs_delta(enf, unenf)
    out = {"n_enforced": len(enf), "n_unenforced": len(unenf),
           "cliffs_delta": round(d, 4) if d is not None else None,
           "median_enforced": ss.describe(enf, None, None)["median"],
           "median_unenforced": ss.describe(unenf, None, None)["median"]}
    if default is not None:
        out["default"] = default
        out["share_passing_default"] = ss.describe(
            enf + unenf, default, direction).get("share_passing_default")
    return out


def main() -> int:
    heldout, pending = load_heldout()
    rows = typed(agg.build_study_b(heldout))
    agg.write_csv(agg.DERIVED / "replication_study_b_long.csv", HEADER, rows)

    arms = (sum(1 for c in heldout if agg.enforced_flag(c["stem"], c["screening"])),
            sum(1 for c in heldout if not agg.enforced_flag(c["stem"], c["screening"])))
    if not pending:
        assert arms == ARMS_REGISTERED, f"arms {arms} differ from the registered {ARMS_REGISTERED}"

    corpus = ss.load_long()
    keys = []
    for r in corpus:
        if ss.metric_key(r) not in keys:
            keys.append(ss.metric_key(r))
    metrics = {}
    for k in keys:
        h, c, p = summarize(rows, k), summarize(corpus, k), summarize(corpus + rows, k)
        entry = {"heldout": h, "corpus": c, "pooled": p}
        if k in PREDICTED_SIGN:
            sign = PREDICTED_SIGN[k]
            entry["predicted_sign"] = sign
            d = h["cliffs_delta"]
            entry["replicates"] = None if sign is None or d is None else (d * sign > 0)
        metrics[k] = entry

    out = {
        "_generated_by": "scripts/replication.py (see analysis/EXTENSION-PLAN.md E1)",
        "cliffs_delta_convention": "positive = enforced values stochastically larger",
        "heldout_measured": [c["row"]["name"] for c in heldout],
        "heldout_pending": pending,
        "heldout_arms": {"enforced": arms[0], "unenforced": arms[1]},
        "isi_note": "held-out ISI is an unverified LLM first pass (verified_share 0.0)",
        "normalizations": agg.notes,
        "metrics": metrics,
    }
    (agg.DERIVED / "replication_summary.json").write_text(json.dumps(out, indent=1) + "\n")
    print(f"replication: {len(heldout)} measured, {len(pending)} pending, "
          f"{len(rows)} rows, arms enforced/unenforced = {arms[0]}/{arms[1]}")
    for k, sign in PREDICTED_SIGN.items():
        e = metrics.get(k)
        if e:
            print(f"  {k:22s} heldout delta={e['heldout']['cliffs_delta']} "
                  f"(n={e['heldout']['n_enforced']}/{e['heldout']['n_unenforced']}) "
                  f"corpus delta={e['corpus']['cliffs_delta']} replicates={e['replicates']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
