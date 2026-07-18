#!/usr/bin/env python3
"""Compute data/derived/summary_stats.json from data/derived/study_b_long.csv.

Stdlib-only, deterministic. Per metric (each CCI window separately):
n_computable, n/c count by reason, median, quartiles/IQR, P5/P95, the paper's
proposed default (where one exists), share of computable repos passing it, the
same split by enforcement arm, and Cliff's delta between the enforced and
unenforced value distributions. Plus the Spearman correlation matrix among the
threshold-bearing metrics (CCI = months12 window), pairwise-complete.

Percentiles use linear interpolation between order statistics (numpy's default
'linear' method), stated here so every number is reproducible by hand.
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DERIVED = ROOT / "data" / "derived"

# metric key -> (default threshold, direction); direction 'le' passes when
# value <= default, 'ge' when value >= default. Windowed keys are metric/window.
THRESHOLDS = {
    "cci/months12": (0.2, "le"),
    "dependency_attraction": (0.8, "le"),
    "isi": (0.8, "ge"),
    "api_boundary_ratio": (0.95, "ge"),
    "contract_stability": (0.9, "ge"),
    "complexity_concentration": (3.0, "le"),
}
THRESHOLD_ORDER = ["cci/months12", "dependency_attraction", "complexity_concentration",
                   "api_boundary_ratio", "contract_stability", "isi"]


def percentile(sorted_vals: list[float], p: float) -> float:
    """Linear interpolation between closest ranks (numpy 'linear')."""
    if not sorted_vals:
        raise ValueError("empty")
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    k = (len(sorted_vals) - 1) * p / 100.0
    f = math.floor(k)
    c = min(f + 1, len(sorted_vals) - 1)
    return sorted_vals[f] + (sorted_vals[c] - sorted_vals[f]) * (k - f)


def cliffs_delta(xs: list[float], ys: list[float]) -> float | None:
    """delta = (#(x>y) - #(x<y)) / (|xs|*|ys|); positive = xs stochastically larger."""
    if not xs or not ys:
        return None
    gt = sum(1 for x in xs for y in ys if x > y)
    lt = sum(1 for x in xs for y in ys if x < y)
    return (gt - lt) / (len(xs) * len(ys))


def spearman(pairs: list[tuple[float, float]]) -> float | None:
    """Spearman rho: Pearson correlation of average ranks (tie-aware)."""
    if len(pairs) < 3:
        return None

    def ranks(vals: list[float]) -> list[float]:
        order = sorted(range(len(vals)), key=lambda i: vals[i])
        rk = [0.0] * len(vals)
        i = 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and vals[order[j + 1]] == vals[order[i]]:
                j += 1
            avg = (i + j) / 2.0 + 1.0
            for k in range(i, j + 1):
                rk[order[k]] = avg
            i = j + 1
        return rk

    rx = ranks([p[0] for p in pairs])
    ry = ranks([p[1] for p in pairs])
    n = len(pairs)
    mx, my = sum(rx) / n, sum(ry) / n
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    dx = math.sqrt(sum((a - mx) ** 2 for a in rx))
    dy = math.sqrt(sum((b - my) ** 2 for b in ry))
    if dx == 0 or dy == 0:
        return None
    return num / (dx * dy)


def load_long():
    rows = []
    with (DERIVED / "study_b_long.csv").open(newline="") as fh:
        for r in csv.DictReader(fh):
            r["enforced"] = r["enforced"] == "true"
            r["computable"] = r["computable"] == "true"
            r["value"] = float(r["value"]) if r["value"] != "" else None
            rows.append(r)
    return rows


def metric_key(r: dict) -> str:
    return f"{r['metric']}/{r['window']}" if r["window"] else r["metric"]


def describe(vals: list[float], default, direction) -> dict:
    out: dict = {"n_computable": len(vals)}
    if not vals:
        out.update({"median": None, "q1": None, "q3": None, "iqr": None,
                    "p5": None, "p95": None})
    else:
        s = sorted(vals)
        q1, q3 = percentile(s, 25), percentile(s, 75)
        out.update({
            "median": round(percentile(s, 50), 4),
            "q1": round(q1, 4), "q3": round(q3, 4), "iqr": round(q3 - q1, 4),
            "p5": round(percentile(s, 5), 4), "p95": round(percentile(s, 95), 4),
        })
    if default is not None:
        out["default"] = default
        if vals:
            passing = [v for v in vals
                       if (v <= default if direction == "le" else v >= default)]
            out["n_passing_default"] = len(passing)
            out["share_passing_default"] = round(len(passing) / len(vals), 4)
        else:
            out["n_passing_default"] = None
            out["share_passing_default"] = None
    return out


def main() -> None:
    rows = load_long()
    keys = []
    for r in rows:
        k = metric_key(r)
        if k not in keys:
            keys.append(k)

    stats = {}
    for k in keys:
        sub = [r for r in rows if metric_key(r) == k]
        default, direction = THRESHOLDS.get(k, (None, None))
        vals = [r["value"] for r in sub if r["computable"]]
        enf = [r["value"] for r in sub if r["computable"] and r["enforced"]]
        unenf = [r["value"] for r in sub if r["computable"] and not r["enforced"]]
        nc: dict = {}
        for r in sub:
            if not r["computable"]:
                nc[r["nc_reason"]] = nc.get(r["nc_reason"], 0) + 1
        entry = describe(vals, default, direction)
        entry["n_repos"] = len(sub)
        entry["nc_by_reason"] = nc
        entry["enforced"] = describe(enf, default, direction)
        entry["unenforced"] = describe(unenf, default, direction)
        d = cliffs_delta(enf, unenf)
        entry["cliffs_delta_enforced_vs_unenforced"] = round(d, 4) if d is not None else None
        stats[k] = entry

    # Spearman matrix among threshold metrics, pairwise-complete over repos.
    by_repo: dict = {}
    for r in rows:
        if r["computable"] and metric_key(r) in THRESHOLDS:
            by_repo.setdefault(r["name"], {})[metric_key(r)] = r["value"]
    matrix, n_matrix = {}, {}
    for a in THRESHOLD_ORDER:
        matrix[a], n_matrix[a] = {}, {}
        for b in THRESHOLD_ORDER:
            pairs = [(v[a], v[b]) for v in by_repo.values() if a in v and b in v]
            rho = spearman(pairs)
            matrix[a][b] = round(rho, 4) if rho is not None else None
            n_matrix[a][b] = len(pairs)

    out = {
        "_generated_by": "scripts/summary_stats.py (pure function of data/derived/study_b_long.csv)",
        "percentile_method": "linear interpolation between order statistics",
        "cliffs_delta_convention": "positive = enforced values stochastically larger",
        "metrics": stats,
        "spearman_threshold_metrics": {
            "order": THRESHOLD_ORDER,
            "rho": matrix,
            "n_pairwise": n_matrix,
        },
    }
    path = DERIVED / "summary_stats.json"
    path.write_text(json.dumps(out, indent=1) + "\n")
    print(f"summary_stats: {len(stats)} metric entries -> data/derived/summary_stats.json")


if __name__ == "__main__":
    main()
