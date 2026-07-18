#!/usr/bin/env python3.13
"""Generate the publication-ready figures (docs/FIGURE-SPEC.md) into analysis/figures/.

Pure function of data/repos.csv + data/derived/ tables; fixed jitter seed so
`make figures` regenerates byte-comparable output. Grayscale-safe: enforced =
filled markers, unenforced = open markers; groups differ by marker shape;
proposed defaults are vertical dashed lines labeled "default <x>".

  selection-flow.pdf     (F1) screened -> gate exclusions -> passed -> selected
  cci-windows.pdf        (F2) CCI strip per window, default 0.2 marked
  metric-strips.pdf      (F3) remaining Study B metrics, defaults marked
  enforced-split.pdf     (F4) CCI 12mo + violation rate + ISI by enforcement arm
  granularity.pdf        (F5) CCI 12mo and dependency attraction vs module count
  metric-correlation.pdf (F7) Spearman matrix among threshold metrics

(F6 sensitivity.pdf is produced by scripts/sensitivity.py.)
"""
from __future__ import annotations

import csv
import json
import os
from pathlib import Path

# Fixed so regenerated PDFs are byte-comparable (docs/FIGURE-SPEC.md): matplotlib
# stamps CreationDate from SOURCE_DATE_EPOCH. Must be set before the first savefig.
os.environ.setdefault("SOURCE_DATE_EPOCH", "0")

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
DERIVED = ROOT / "data" / "derived"
FIGDIR = ROOT / "analysis" / "figures"
SEED = 20260718

GROUP_MARKERS = {"A": "^", "B": "o", "C": "s"}


def load_long():
    rows = []
    with (DERIVED / "study_b_long.csv").open(newline="") as fh:
        for r in csv.DictReader(fh):
            r["enforced"] = r["enforced"] == "true"
            r["computable"] = r["computable"] == "true"
            r["value"] = float(r["value"]) if r["value"] != "" else None
            rows.append(r)
    return rows


def load_repos():
    with (ROOT / "data" / "repos.csv").open(newline="") as fh:
        return list(csv.DictReader(fh))


def pick(rows, metric, window=""):
    return [r for r in rows if r["metric"] == metric and r["window"] == window]


def strip(ax, rows, rng, y0=0.0, spread=0.22):
    """One horizontal strip of repo dots; enforced filled, unenforced open."""
    for r in rows:
        if not r["computable"]:
            continue
        y = y0 + rng.uniform(-spread, spread)
        if r["enforced"]:
            ax.plot(r["value"], y, marker="o", color="0.0", markersize=3.2,
                    markerfacecolor="0.0", linestyle="none")
        else:
            ax.plot(r["value"], y, marker="o", color="0.0", markersize=3.2,
                    markerfacecolor="white", markeredgewidth=0.7, linestyle="none")


def mark_default(ax, x, label_y=1.04, label=True):
    ax.axvline(x, color="0.0", linestyle=(0, (2, 2)), linewidth=0.6)
    if label:
        ax.text(x, label_y, f"default {x:g}", fontsize=7, ha="center",
                transform=ax.get_xaxis_transform())


def n_text(rows):
    n = sum(1 for r in rows if r["computable"])
    nc = len(rows) - n
    return f"n={n}" + (f", n/c={nc}" if nc else "")


def n_label(ax, rows):
    ax.text(0.99, 0.92, n_text(rows), fontsize=7, ha="right", va="top",
            transform=ax.transAxes, color="0.25")


# ------------------------------------------------------------------- F1 ------

def fig_selection_flow(repos):
    n_screened = len(repos)
    gate_codes = ["fails-monolith-criterion", "fails-activity-gate", "fails-history-gate",
                  "fails-size-gate", "no-defensible-module-map", "license-restriction",
                  "clone-failed"]
    gate_excl = {c: sum(1 for r in repos if r["exclusion_reason"] == c) for c in gate_codes}
    gate_excl = {c: n for c, n in gate_excl.items() if n}
    n_gate = sum(gate_excl.values())
    n_strat = sum(1 for r in repos if r["exclusion_reason"] == "not-selected-stratification")
    n_included = sum(1 for r in repos if r["included"] == "true")
    n_passed = n_included + n_strat
    assert n_screened == n_gate + n_passed

    fig, ax = plt.subplots(figsize=(3.5, 2.4))
    ax.set_axis_off()
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)

    def box(x, y, w, h, text, bold=False):
        ax.add_patch(plt.Rectangle((x, y), w, h, fill=True, facecolor="1.0",
                                   edgecolor="0.0", linewidth=0.7))
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center",
                fontsize=7, fontweight="bold" if bold else "normal")

    def arrow(x0, y0, x1, y1):
        ax.annotate("", xy=(x1, y1), xytext=(x0, y0),
                    arrowprops=dict(arrowstyle="-|>", color="0.0", linewidth=0.7))

    main_x, main_w = 0.02, 0.42
    box(main_x, 0.82, main_w, 0.15, f"Screened candidates\nn = {n_screened}")
    box(main_x, 0.44, main_w, 0.15, f"Passed all gates\nn = {n_passed}")
    box(main_x, 0.06, main_w, 0.15, f"Selected corpus\nn = {n_included}", bold=True)
    arrow(main_x + main_w / 2, 0.82, main_x + main_w / 2, 0.60)
    arrow(main_x + main_w / 2, 0.44, main_x + main_w / 2, 0.22)

    # Compact display labels for the closed screening-exclusion vocabulary;
    # the counts stay mechanical (data/repos.csv only).
    short = {"fails-monolith-criterion": "monolith criterion",
             "fails-activity-gate": "activity gate",
             "fails-history-gate": "history gate",
             "fails-size-gate": "size gate",
             "no-defensible-module-map": "module map",
             "license-restriction": "license",
             "clone-failed": "clone failed"}
    side_x, side_w = 0.50, 0.48
    gate_lines = "\n".join(f"{short[c]}: {n}" for c, n in
                           sorted(gate_excl.items(), key=lambda kv: -kv[1]))
    box(side_x, 0.60, side_w, 0.34, f"Excluded at gates: {n_gate}\n{gate_lines}")
    arrow(main_x + main_w, 0.72, side_x, 0.72)
    box(side_x, 0.14, side_w, 0.20,
        f"Passed, not drawn in\nstratification to {n_included}: {n_strat}")
    arrow(main_x + main_w, 0.30, side_x, 0.28)

    fig.savefig(FIGDIR / "selection-flow.pdf")
    plt.close(fig)


# ------------------------------------------------------------------- F2 ------

def fig_cci_windows(rows):
    windows = [("n50", "last 50 commits"), ("n200", "last 200 commits"),
               ("months12", "last 12 months"), ("per_pr", "per-PR aggregated")]
    rng = np.random.default_rng(SEED)
    fig, axes = plt.subplots(len(windows), 1, figsize=(3.5, 3.0), sharex=True)
    for ax, (w, label) in zip(axes, windows):
        sub = pick(rows, "cci", w)
        strip(ax, sub, rng)
        mark_default(ax, 0.2, label_y=1.10, label=(w == "n50"))
        n_label(ax, sub)
        ax.set_yticks([])
        ax.set_ylim(-0.5, 0.5)
        ax.set_ylabel(label, fontsize=7, rotation=0, ha="right", va="center")
        ax.grid(axis="y", visible=False)
    axes[-1].set_xlabel("CCI (share of multi-module commits)")
    axes[-1].set_xlim(-0.02, 1.02)
    fig.align_ylabels(axes)
    fig.tight_layout(h_pad=0.9)
    fig.savefig(FIGDIR / "cci-windows.pdf")
    plt.close(fig)


# ------------------------------------------------------------------- F3 ------

def fig_metric_strips(rows):
    panels = [
        ("violation_rate", "Violation rate", None, False),
        ("dependency_attraction", "Dependency attraction", 0.8, False),
        ("complexity_concentration", "Complexity concentration", 3.0, True),
        ("api_boundary_ratio", "API boundary ratio", 0.95, False),
        ("contract_stability", "Contract stability", 0.9, False),
        ("isi", "ISI", 0.8, False),
    ]
    rng = np.random.default_rng(SEED)
    fig, axes = plt.subplots(len(panels), 1, figsize=(3.5, 5.2))
    for ax, (metric, label, default, logx) in zip(axes, panels):
        sub = pick(rows, metric)
        if logx:
            ax.set_xscale("log")
            ax.set_xticks([2, 3, 5, 10, 20, 50])
            ax.xaxis.set_major_formatter(matplotlib.ticker.ScalarFormatter())
            ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
        strip(ax, sub, rng)
        if default is not None:
            # Defaults near the right edge get a left-anchored label to avoid
            # clipping/collisions; others stay centered on the line.
            near_right = not logx and default >= 0.9
            mark_default(ax, default, label=False)
            ax.text(default, 1.06, f"default {default:g}", fontsize=7,
                    ha="right" if near_right else "center",
                    transform=ax.get_xaxis_transform())
        ax.set_yticks([])
        ax.set_ylim(-0.5, 0.5)
        ax.set_xlabel(f"{label} ({n_text(sub)})" + ("; log scale" if logx else ""),
                      fontsize=7, labelpad=1.5)
        ax.grid(axis="y", visible=False)
        if metric in ("dependency_attraction", "api_boundary_ratio",
                      "contract_stability", "isi", "violation_rate"):
            ax.set_xlim(-0.02, 1.02)
    fig.tight_layout(h_pad=1.6)
    fig.savefig(FIGDIR / "metric-strips.pdf")
    plt.close(fig)


# ------------------------------------------------------------------- F4 ------

def fig_enforced_split(rows):
    panels = [
        ("cci", "months12", "CCI (12 mo)", 0.2),
        ("violation_rate", "", "Violation rate", None),
        ("isi", "", "ISI", 0.8),
    ]
    rng = np.random.default_rng(SEED)
    fig, axes = plt.subplots(len(panels), 1, figsize=(3.5, 3.4))
    for ax, (metric, window, label, default) in zip(axes, panels):
        sub = pick(rows, metric, window)
        enf = [r for r in sub if r["enforced"]]
        unenf = [r for r in sub if not r["enforced"]]
        strip(ax, enf, rng, y0=1.0, spread=0.18)
        strip(ax, unenf, rng, y0=0.0, spread=0.18)
        for y0, arm in ((1.0, enf), (0.0, unenf)):
            vals = sorted(r["value"] for r in arm if r["computable"])
            if vals:
                med = vals[len(vals) // 2] if len(vals) % 2 else \
                    (vals[len(vals) // 2 - 1] + vals[len(vals) // 2]) / 2
                ax.plot([med, med], [y0 - 0.3, y0 + 0.3], color="0.0", linewidth=1.1)
        if default is not None:
            mark_default(ax, default)
        n_enf = sum(1 for r in enf if r["computable"])
        n_unenf = sum(1 for r in unenf if r["computable"])
        ax.set_yticks([1.0, 0.0])
        ax.set_yticklabels([f"enforced (n={n_enf})", f"unenforced (n={n_unenf})"],
                           fontsize=7)
        ax.set_ylim(-0.55, 1.55)
        ax.set_xlabel(label, fontsize=7, labelpad=1.5)
        ax.set_xlim(-0.02, 1.02)
        ax.grid(axis="y", visible=False)
    fig.tight_layout(h_pad=1.6)
    fig.savefig(FIGDIR / "enforced-split.pdf")
    plt.close(fig)


# ------------------------------------------------------------------- F5 ------

def fig_granularity(rows, repos):
    modules = {r["name"]: int(r["modules"]) for r in repos
               if r["included"] == "true" and r["modules"]}
    panels = [("cci", "months12", "CCI (12 mo)", 0.2),
              ("dependency_attraction", "", "Dependency attraction", 0.8)]
    fig, axes = plt.subplots(2, 1, figsize=(3.5, 4.0), sharex=True)
    for ax, (metric, window, label, default) in zip(axes, panels):
        sub = pick(rows, metric, window)
        for r in sub:
            if not r["computable"] or r["name"] not in modules:
                continue
            face = "0.0" if r["enforced"] else "white"
            ax.plot(modules[r["name"]], r["value"], marker=GROUP_MARKERS[r["group"]],
                    color="0.0", markerfacecolor=face, markeredgewidth=0.7,
                    markersize=4, linestyle="none")
        ax.axhline(default, color="0.0", linestyle=(0, (2, 2)), linewidth=0.6)
        ax.text(0.99, default, f"default {default:g}", fontsize=7, ha="right",
                va="bottom", transform=ax.get_yaxis_transform())
        ax.set_xscale("log")
        ax.set_ylabel(label, fontsize=7)
    axes[-1].set_xlabel("module count (log scale)")
    handles = [plt.Line2D([], [], marker=m, color="0.0", markerfacecolor="0.0",
                          linestyle="none", markersize=4, label=f"group {g}")
               for g, m in GROUP_MARKERS.items()]
    handles += [plt.Line2D([], [], marker="o", color="0.0", markerfacecolor="0.0",
                           linestyle="none", markersize=4, label="enforced"),
                plt.Line2D([], [], marker="o", color="0.0", markerfacecolor="white",
                           linestyle="none", markersize=4, label="unenforced")]
    axes[0].legend(handles=handles, fontsize=7, ncol=3, loc="lower left",
                   bbox_to_anchor=(-0.02, 1.02), handletextpad=0.2,
                   columnspacing=0.8, borderaxespad=0.0)
    fig.tight_layout(h_pad=1.2)
    fig.savefig(FIGDIR / "granularity.pdf")
    plt.close(fig)


# ------------------------------------------------------------------- F7 ------

def fig_metric_correlation():
    stats = json.loads((DERIVED / "summary_stats.json").read_text())
    sp = stats["spearman_threshold_metrics"]
    order = sp["order"]
    short = {"cci/months12": "CCI", "dependency_attraction": "DA",
             "complexity_concentration": "CC", "api_boundary_ratio": "ABR",
             "contract_stability": "CS", "isi": "ISI"}
    n = len(order)
    rho = np.array([[sp["rho"][a][b] if sp["rho"][a][b] is not None else np.nan
                     for b in order] for a in order])
    fig, ax = plt.subplots(figsize=(3.5, 3.1))
    # Shade encodes |rho| (association strength); the sign is in the annotation,
    # so the figure survives grayscale by construction.
    ax.imshow(np.abs(rho), cmap="Greys", vmin=0, vmax=1)
    for i in range(n):
        for j in range(n):
            v = rho[i, j]
            color = "white" if abs(v) > 0.55 else "0.0"
            ax.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=7,
                    color=color)
    ax.set_xticks(range(n), [short[k] for k in order], fontsize=7)
    ax.set_yticks(range(n), [short[k] for k in order], fontsize=7)
    ax.tick_params(length=0)
    ax.grid(visible=False)
    ax.set_xlabel("Spearman rho; shade = |rho|, pairwise-complete n = 15-30",
                  fontsize=7)
    fig.tight_layout()
    fig.savefig(FIGDIR / "metric-correlation.pdf")
    plt.close(fig)


def main() -> None:
    plt.style.use(str(ROOT / "scripts" / "ieee-access.mplstyle"))
    FIGDIR.mkdir(parents=True, exist_ok=True)
    rows = load_long()
    repos = load_repos()
    fig_selection_flow(repos)
    fig_cci_windows(rows)
    fig_metric_strips(rows)
    fig_enforced_split(rows)
    fig_granularity(rows, repos)
    fig_metric_correlation()
    made = sorted(p.name for p in FIGDIR.glob("*.pdf"))
    print("figures:", ", ".join(made))


if __name__ == "__main__":
    main()
