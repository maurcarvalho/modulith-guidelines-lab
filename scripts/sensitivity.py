#!/usr/bin/env python3.13
"""Threshold sensitivity sweep (Analysis Plan step 5, RQ4).

Pure function of data/derived/study_b_long.csv. For each threshold-bearing
metric, sweeps the pass threshold across a 41-point grid spanning the observed
5th-95th percentile range (the proposed default is inserted into the grid so
its exact pass rate is a table row), and writes:

  data/derived/sensitivity.csv   metric,threshold,pass_rate_all,pass_rate_enforced,
                                 pass_rate_unenforced,cliffs_delta
  analysis/figures/sensitivity.pdf   (F6) pass-rate vs threshold, both arms drawn

Cliff's delta is computed once per metric between the enforced and unenforced
VALUE distributions (positive = enforced values stochastically larger) and
repeated on every row of that metric. Pass rates are over computable repos.
"""
from __future__ import annotations

import csv
import os
from pathlib import Path

# Fixed so regenerated PDFs are byte-comparable (docs/FIGURE-SPEC.md).
os.environ.setdefault("SOURCE_DATE_EPOCH", "0")

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker

ROOT = Path(__file__).resolve().parent.parent
DERIVED = ROOT / "data" / "derived"
FIGDIR = ROOT / "analysis" / "figures"

# metric key -> (default, direction): 'le' passes when value <= t, 'ge' when >= t.
THRESHOLDS = {
    "cci/months12": (0.2, "le"),
    "dependency_attraction": (0.8, "le"),
    "isi": (0.8, "ge"),
    "api_boundary_ratio": (0.95, "ge"),
    "contract_stability": (0.9, "ge"),
    "complexity_concentration": (3.0, "le"),
}
ORDER = ["cci/months12", "dependency_attraction", "complexity_concentration",
         "api_boundary_ratio", "contract_stability", "isi"]
LABELS = {
    "cci/months12": "CCI (12 mo)",
    "dependency_attraction": "Dependency attraction",
    "complexity_concentration": "Complexity concentration",
    "api_boundary_ratio": "API boundary ratio",
    "contract_stability": "Contract stability",
    "isi": "ISI",
}
GRID_POINTS = 41


def percentile(sorted_vals: list[float], p: float) -> float:
    """Linear interpolation between order statistics (matches summary_stats.py)."""
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    k = (len(sorted_vals) - 1) * p / 100.0
    f = int(k)
    c = min(f + 1, len(sorted_vals) - 1)
    return sorted_vals[f] + (sorted_vals[c] - sorted_vals[f]) * (k - f)


def cliffs_delta(xs: list[float], ys: list[float]) -> float | None:
    if not xs or not ys:
        return None
    gt = sum(1 for x in xs for y in ys if x > y)
    lt = sum(1 for x in xs for y in ys if x < y)
    return (gt - lt) / (len(xs) * len(ys))


def pass_rate(vals: list[float], t: float, direction: str) -> float | None:
    if not vals:
        return None
    ok = sum(1 for v in vals if (v <= t if direction == "le" else v >= t))
    return ok / len(vals)


def load_values() -> dict[str, dict[str, list[float]]]:
    out: dict[str, dict[str, list[float]]] = {k: {"all": [], "enf": [], "unenf": []}
                                              for k in THRESHOLDS}
    with (DERIVED / "study_b_long.csv").open(newline="") as fh:
        for r in csv.DictReader(fh):
            key = f"{r['metric']}/{r['window']}" if r["window"] else r["metric"]
            if key not in THRESHOLDS or r["computable"] != "true":
                continue
            v = float(r["value"])
            out[key]["all"].append(v)
            out[key]["enf" if r["enforced"] == "true" else "unenf"].append(v)
    return out


def main() -> None:
    data = load_values()
    rows = []
    curves = {}
    for key in ORDER:
        default, direction = THRESHOLDS[key]
        vals = sorted(data[key]["all"])
        enf, unenf = data[key]["enf"], data[key]["unenf"]
        delta = cliffs_delta(enf, unenf)
        p5, p95 = percentile(vals, 5), percentile(vals, 95)
        grid = sorted({round(p5 + (p95 - p5) * i / (GRID_POINTS - 1), 6)
                       for i in range(GRID_POINTS)} | {default})
        for t in grid:
            rows.append({
                "metric": key,
                "threshold": t,
                "pass_rate_all": round(pass_rate(vals, t, direction), 4),
                "pass_rate_enforced": round(pass_rate(enf, t, direction), 4),
                "pass_rate_unenforced": round(pass_rate(unenf, t, direction), 4),
                "cliffs_delta": round(delta, 4) if delta is not None else "",
            })
        curves[key] = (grid, vals, enf, unenf, default, direction)

    with (DERIVED / "sensitivity.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["metric", "threshold", "pass_rate_all",
                                           "pass_rate_enforced", "pass_rate_unenforced",
                                           "cliffs_delta"])
        w.writeheader()
        w.writerows(rows)

    # F6: 3x2 grid of pass-rate curves; grayscale-safe per docs/FIGURE-SPEC.md.
    plt.style.use(str(ROOT / "scripts" / "ieee-access.mplstyle"))
    FIGDIR.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(3, 2, figsize=(3.5, 4.8), sharey=True)
    for ax, key in zip(axes.flat, ORDER):
        grid, vals, enf, unenf, default, direction = curves[key]
        ax.plot(grid, [pass_rate(vals, t, direction) for t in grid],
                color="0.0", linestyle="-", linewidth=1.0, label="all")
        ax.plot(grid, [pass_rate(enf, t, direction) for t in grid],
                color="0.0", linestyle="-", linewidth=0.7, marker="o",
                markersize=2, markevery=8, markerfacecolor="0.0", label="enforced")
        ax.plot(grid, [pass_rate(unenf, t, direction) for t in grid],
                color="0.35", linestyle="--", linewidth=0.7, marker="o",
                markersize=2, markevery=8, markerfacecolor="white", label="unenforced")
        ax.axvline(default, color="0.0", linestyle=(0, (2, 2)), linewidth=0.6)
        # Default label inside the panel, anchored away from the nearer edge.
        span = grid[-1] - grid[0] if grid[-1] > grid[0] else 1.0
        near_right = (default - grid[0]) / span > 0.6
        ax.text(default, 0.05, f" default {default:g} ", fontsize=7,
                ha="right" if near_right else "left", va="bottom",
                transform=ax.get_xaxis_transform(), color="0.2")
        ax.set_ylim(-0.04, 1.04)
        ax.set_title(LABELS[key], fontsize=7, pad=3)
        ax.tick_params(labelsize=7)
        if key == "complexity_concentration":
            ax.set_xscale("log")
            ax.set_xticks([3, 5, 10, 20, 40])
            ax.xaxis.set_major_formatter(matplotlib.ticker.ScalarFormatter())
            ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    for ax in axes[:, 0]:
        ax.set_ylabel("pass rate", fontsize=7)
    handles, labels = axes.flat[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=3, fontsize=7,
               bbox_to_anchor=(0.5, -0.015))
    fig.tight_layout(rect=(0, 0.03, 1, 1), h_pad=1.2)
    fig.savefig(FIGDIR / "sensitivity.pdf")
    plt.close(fig)
    print(f"sensitivity: {len(rows)} rows -> data/derived/sensitivity.csv; "
          f"figure -> analysis/figures/sensitivity.pdf")


if __name__ == "__main__":
    main()
