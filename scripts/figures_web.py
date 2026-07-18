#!/usr/bin/env python3.13
"""Generate LARGE, self-explanatory web/README variants of the seven figures
into analysis/figures/png/ (overwrites the PNGs there).

Dual-target policy (docs/FIGURE-SPEC.md "Web variants"): the print PDFs in
analysis/figures/*.pdf follow the IEEE spec and are produced by
scripts/figures.py + scripts/sensitivity.py; THIS script only writes PNGs and
never touches the PDFs. Web variants add color, titles, plain-language axis
labels, and named annotations, but keep marker-shape redundancy so the figures
still read in grayscale.

Pure function of data/repos.csv + data/derived/ tables; fixed jitter seed
(20260718) and SOURCE_DATE_EPOCH so regenerated output is deterministic.
"""
from __future__ import annotations

import csv
import json
import os
from pathlib import Path

# Fixed so regenerated output is byte-comparable (docs/FIGURE-SPEC.md).
os.environ.setdefault("SOURCE_DATE_EPOCH", "0")

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
DERIVED = ROOT / "data" / "derived"
PNGDIR = ROOT / "analysis" / "figures" / "png"
SEED = 20260718
DPI = 150  # x 12 in wide = 1800 px

# Colorblind-safe two-color palette (Wong/seaborn "colorblind").
BLUE = "#0173B2"    # enforced in CI
ORANGE = "#DE8F05"  # unenforced
BAND = "#0173B2"    # passing-region band (drawn at low alpha)

plt.rcParams.update({
    "font.size": 12.5,
    "font.family": "sans-serif",
    "axes.titlesize": 14,
    "axes.labelsize": 12.5,
    "xtick.labelsize": 11.5,
    "ytick.labelsize": 11.5,
    "legend.fontsize": 12,
    "figure.titlesize": 17,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "savefig.dpi": DPI,
    "figure.facecolor": "white",
    "savefig.facecolor": "white",
})

SHORT = {  # repo display names for annotations
    "spree/spree": "spree", "koel/koel": "koel",
    "instructure/canvas-lms": "canvas-lms", "opf/openproject": "openproject",
    "home-assistant/core": "home-assistant", "elastic/elasticsearch": "elasticsearch",
    "magento/magento2": "magento2", "backstage/backstage": "backstage",
    "elastic/kibana": "kibana", "Sylius/Sylius": "sylius",
    "zulip/zulip": "zulip", "plausible/analytics": "plausible",
}


# ------------------------------------------------------------- data loading --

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


# ----------------------------------------------------------------- helpers --

def strip(ax, rows, rng, y0=0.0, spread=0.26, size=9):
    """One horizontal strip of jittered repo dots, arm-coded by color AND
    marker shape/fill: enforced = filled blue circle, unenforced = open orange
    triangle. Returns {repo name: (x, y)} for annotation anchoring."""
    pos = {}
    for r in rows:
        if not r["computable"]:
            continue
        y = y0 + rng.uniform(-spread, spread)
        if r["enforced"]:
            ax.plot(r["value"], y, marker="o", markersize=size, linestyle="none",
                    markerfacecolor=BLUE, markeredgecolor=BLUE, alpha=0.85)
        else:
            ax.plot(r["value"], y, marker="^", markersize=size, linestyle="none",
                    markerfacecolor="white", markeredgecolor=ORANGE,
                    markeredgewidth=1.8, alpha=0.95)
        pos[r["name"]] = (r["value"], y)
    return pos


def arm_handles(n_enf, n_unenf):
    return [
        plt.Line2D([], [], marker="o", linestyle="none", markersize=9,
                   markerfacecolor=BLUE, markeredgecolor=BLUE,
                   label=f"Enforced in CI (n={n_enf}): filled blue circles"),
        plt.Line2D([], [], marker="^", linestyle="none", markersize=9,
                   markerfacecolor="white", markeredgecolor=ORANGE,
                   markeredgewidth=1.8,
                   label=f"Unenforced (n={n_unenf}): open orange triangles"),
    ]


def arm_counts(rows):
    n_enf = sum(1 for r in rows if r["computable"] and r["enforced"])
    n_unenf = sum(1 for r in rows if r["computable"] and not r["enforced"])
    return n_enf, n_unenf


def n_text(rows):
    n = sum(1 for r in rows if r["computable"])
    nc = len(rows) - n
    reasons = sorted({r["nc_reason"] for r in rows if not r["computable"] and r["nc_reason"]})
    if nc:
        return f"n={n} computable, {nc} n/c ({', '.join(reasons)})"
    return f"n={n} computable"


def default_band(ax, default, direction, label_y=0.97):
    """Dashed default line + light band over the PASSING region + 'passes' note.
    direction 'le': values <= default pass; 'ge': values >= default pass."""
    lo, hi = ax.get_xlim()
    ax.axvline(default, color="0.15", linestyle=(0, (4, 3)), linewidth=1.4, zorder=1)
    if direction == "le":
        ax.axvspan(lo, default, color=BAND, alpha=0.07, zorder=0)
        ptext, pha, px = "← passes", "right", default
    else:
        ax.axvspan(default, hi, color=BAND, alpha=0.07, zorder=0)
        ptext, pha, px = "passes →", "left", default
    ax.set_xlim(lo, hi)  # axvspan must not widen the view
    ax.text(default, label_y, f" default {default:g} ", fontsize=11.5,
            ha="center", va="top", transform=ax.get_xaxis_transform(),
            fontweight="bold", color="0.15",
            bbox=dict(boxstyle="round,pad=0.15", facecolor="white",
                      edgecolor="0.6", linewidth=0.8))
    ax.text(px, 0.06, f" {ptext} ", fontsize=11, ha=pha, va="bottom",
            transform=ax.get_xaxis_transform(), color="0.35", style="italic")


def annotate(ax, pos, name, text, dx=0.0, dy=0.42, ha="center"):
    """Arrowed annotation anchored on the repo's actual jittered dot."""
    if name not in pos:
        return
    x, y = pos[name]
    ax.annotate(text, xy=(x, y), xytext=(x + dx, y + dy), fontsize=11.5,
                ha=ha, va="center", color="0.1",
                arrowprops=dict(arrowstyle="-", color="0.4", linewidth=1.0,
                                shrinkB=4),
                bbox=dict(boxstyle="round,pad=0.2", facecolor="#FFF8E7",
                          edgecolor="0.7", linewidth=0.7))


def save(fig, name):
    fig.savefig(PNGDIR / name, dpi=DPI)
    plt.close(fig)


# ------------------------------------------------------------------- F2 ------

def fig_cci_windows(rows):
    windows = [("n50", "Last 50 commits"), ("n200", "Last 200 commits"),
               ("months12", "Last 12 months")]
    rng = np.random.default_rng(SEED)
    fig, axes = plt.subplots(len(windows), 1, figsize=(12, 8.6), sharex=True)
    positions = {}
    for ax, (w, wlabel) in zip(axes, windows):
        sub = pick(rows, "cci", w)
        pos = strip(ax, sub, rng)
        positions[w] = pos
        ax.set_xlim(-0.03, 1.02)
        default_band(ax, 0.2, "le")
        ax.set_yticks([])
        ax.set_ylim(-0.75, 0.9)
        ax.set_title(f"{wlabel}  ({n_text(sub)})", loc="left", fontsize=13.5)
        ax.grid(axis="x", color="0.9", linewidth=0.8)
        ax.set_axisbelow(True)
    # Named extremes (values from data/derived/study_b_long.csv).
    p50 = positions["n50"]
    annotate(axes[0], p50, "spree/spree", "spree 0.54", dy=0.52)
    annotate(axes[0], p50, "koel/koel", "koel 0.54", dx=0.09, dy=-0.3, ha="left")
    annotate(axes[0], p50, "instructure/canvas-lms",
             "canvas-lms 0.00 (coverage artifact:\nwindow missed mapped module paths)",
             dx=0.24, dy=-0.5, ha="left")
    p12 = positions["months12"]
    annotate(axes[2], p12, "plausible/analytics", "plausible 0.43 (highest)", dy=0.5)
    annotate(axes[2], p12, "zulip/zulip", "zulip 0.05 (lowest)", dx=0.17, dy=-0.5,
             ha="left")
    axes[-1].set_xlabel("Change Coupling Index = share of commits touching 2+ modules"
                        "  (lower = changes stay local to one module)")
    n_enf, n_unenf = arm_counts(pick(rows, "cci", "n50"))
    axes[0].legend(handles=arm_handles(n_enf, n_unenf), loc="upper right",
                   frameon=True, edgecolor="0.7", framealpha=0.95)
    fig.suptitle("Change coupling across three windows: most repos sit above the"
                 " 0.2 default", x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.965), h_pad=1.6)
    save(fig, "cci-windows.png")


# ------------------------------------------------------------------- F3 ------

def fig_metric_strips(rows):
    panels = [
        ("violation_rate",
         "Violation rate = share of actual module dependencies missing from the declared architecture"
         "  (lower = declared rules match reality)", None, "le", False, None),
        ("dependency_attraction",
         "Dependency attraction = inbound edges of the most-depended-on module / module count"
         "  (lower = no single hub module)", 0.8, "le", False, None),
        ("complexity_concentration",
         "Complexity concentration = largest module's public surface / average module's"
         "  (log scale; lower = size spread evenly)", 3.0, "le", True, None),
        ("api_boundary_ratio",
         "API boundary ratio = share of cross-module references entering through the public surface"
         "  (higher = boundaries respected)", 0.95, "ge", False, None),
        ("contract_stability",
         "Contract stability = share of public exports retained between the two latest minor releases"
         "  (zoomed to 0.9-1.0)", 0.9, "ge", False, (0.895, 1.004)),
        ("isi",
         "ISI = share of sampled cross-module dependencies at the loosest (contract) coupling level"
         "  (higher = weaker integration)", 0.8, "ge", False, None),
    ]
    rng = np.random.default_rng(SEED)
    fig, axes = plt.subplots(len(panels), 1, figsize=(12, 15.5))
    for ax, (metric, label, default, direction, logx, xlim) in zip(axes, panels):
        sub = pick(rows, metric)
        if logx:
            ax.set_xscale("log")
            ax.set_xticks([2, 3, 5, 10, 20, 50])
            ax.xaxis.set_major_formatter(matplotlib.ticker.ScalarFormatter())
            ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
            ax.set_xlim(2.2, 70)
        elif xlim is not None:
            ax.set_xlim(*xlim)
        else:
            ax.set_xlim(-0.03, 1.02)
        pos = strip(ax, sub, rng)
        if default is not None:
            default_band(ax, default, direction)
        ax.set_yticks([])
        ax.set_ylim(-0.75, 0.9)
        ax.set_title(f"{label}\n{n_text(sub)}", loc="left", fontsize=12.5)
        ax.grid(axis="x", color="0.9", linewidth=0.8)
        ax.set_axisbelow(True)
        # Flagship outliers, named (values from data/derived/study_b_long.csv).
        if metric == "violation_rate":
            annotate(ax, pos, "opf/openproject", "openproject 0.93:\n93% of real edges undeclared",
                     dx=-0.02, dy=0.5, ha="right")
            annotate(ax, pos, "home-assistant/core", "home-assistant 0.90",
                     dx=0.02, dy=-0.45, ha="right")
        elif metric == "complexity_concentration":
            annotate(ax, pos, "elastic/elasticsearch",
                     "elasticsearch 53.8: dependency graph is fully acyclic,\n"
                     "yet one module dwarfs the rest", dx=-30, dy=0.5, ha="right")
            annotate(ax, pos, "magento/magento2", "magento2 35.1", dy=-0.45, ha="right")
        elif metric == "api_boundary_ratio":
            annotate(ax, pos, "magento/magento2",
                     "magento2 0.22: most cross-module calls\nbypass the declared API surface",
                     dx=0.05, dy=0.5, ha="left")
        elif metric == "dependency_attraction":
            annotate(ax, pos, "backstage/backstage", "backstage 0.98", dy=0.5, ha="right")
    n_enf, n_unenf = arm_counts(pick(rows, "isi"))
    fig.legend(handles=arm_handles(n_enf, n_unenf), loc="upper right",
               bbox_to_anchor=(0.995, 0.998), frameon=True, edgecolor="0.7",
               framealpha=0.95)
    fig.suptitle("Six structural metrics across the 30-repo corpus",
                 x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.972), h_pad=2.2)
    save(fig, "metric-strips.png")


# ------------------------------------------------------------------- F4 ------

def fig_enforced_split(rows):
    stats = json.loads((DERIVED / "summary_stats.json").read_text())
    panels = [
        ("isi", "", "ISI = share of sampled dependencies at contract level", 0.8, "ge",
         (-0.03, 1.02)),
        ("violation_rate", "", "Violation rate = share of undeclared real dependencies", None, None,
         (-0.03, 1.02)),
        ("newman_q", "", "Newman modularity Q of the file graph (higher = more modular)", None, None,
         (-0.03, 0.85)),
        ("cci", "months12", "Change Coupling Index, last 12 months", 0.2, "le",
         (-0.03, 1.02)),
    ]
    rng = np.random.default_rng(SEED)
    fig, axes = plt.subplots(2, 2, figsize=(12, 9.2))
    for ax, (metric, window, label, default, direction, xlim) in zip(axes.flat, panels):
        key = f"{metric}/{window}" if window else metric
        delta = stats["metrics"][key]["cliffs_delta_enforced_vs_unenforced"]
        sub = pick(rows, metric, window)
        enf = [r for r in sub if r["enforced"]]
        unenf = [r for r in sub if not r["enforced"]]
        ax.set_xlim(*xlim)
        strip(ax, enf, rng, y0=1.0, spread=0.2)
        strip(ax, unenf, rng, y0=0.0, spread=0.2)
        for y0, arm, color in ((1.0, enf, BLUE), (0.0, unenf, ORANGE)):
            vals = sorted(r["value"] for r in arm if r["computable"])
            if vals:
                med = (vals[len(vals) // 2] if len(vals) % 2
                       else (vals[len(vals) // 2 - 1] + vals[len(vals) // 2]) / 2)
                ax.plot([med, med], [y0 - 0.32, y0 + 0.32], color=color,
                        linewidth=3.2, solid_capstyle="butt", zorder=4)
                ax.text(med, y0 + 0.36, f"median {med:.2f}", fontsize=10.5,
                        ha="center", va="bottom", color=color, fontweight="bold")
        if default is not None:
            default_band(ax, default, direction, label_y=0.99)
        n_enf = sum(1 for r in enf if r["computable"])
        n_unenf = sum(1 for r in unenf if r["computable"])
        ax.set_yticks([1.0, 0.0])
        ax.set_yticklabels([f"Enforced in CI\n(n={n_enf})", f"Unenforced\n(n={n_unenf})"],
                           fontsize=11.5)
        ax.set_ylim(-0.65, 1.75)
        ax.set_title(label, loc="left", fontsize=12, pad=10)
        ax.grid(axis="x", color="0.9", linewidth=0.8)
        ax.set_axisbelow(True)
        note = f"Cliff's delta = {delta:+.2f}"
        if metric == "violation_rate":
            note += "\n(only 3 unenforced repos\ndeclare a graph at all)"
        ax.text(0.985, 0.985, note, fontsize=11.5, ha="right", va="top",
                transform=ax.transAxes, fontweight="bold", color="0.1",
                bbox=dict(boxstyle="round,pad=0.3", facecolor="#F2F2F2",
                          edgecolor="0.6", linewidth=0.8))
    fig.suptitle("Does CI enforcement separate the arms? Ticks = arm medians;"
                 " delta > 0 = enforced larger", x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.96), h_pad=2.4, w_pad=1.8)
    save(fig, "enforced-split.png")


# ------------------------------------------------------------------- F6 ------

def fig_sensitivity():
    order = ["cci/months12", "dependency_attraction", "complexity_concentration",
             "api_boundary_ratio", "contract_stability", "isi"]
    defaults = {"cci/months12": (0.2, "le"), "dependency_attraction": (0.8, "le"),
                "complexity_concentration": (3.0, "le"), "api_boundary_ratio": (0.95, "ge"),
                "contract_stability": (0.9, "ge"), "isi": (0.8, "ge")}
    labels = {"cci/months12": "Change Coupling Index (12 mo)\npasses when ≤ threshold",
              "dependency_attraction": "Dependency attraction\npasses when ≤ threshold",
              "complexity_concentration": "Complexity concentration\npasses when ≤ threshold",
              "api_boundary_ratio": "API boundary ratio\npasses when ≥ threshold",
              "contract_stability": "Contract stability\npasses when ≥ threshold",
              "isi": "ISI\npasses when ≥ threshold"}
    data = {k: {"t": [], "enf": [], "unenf": [], "all": []} for k in order}
    with (DERIVED / "sensitivity.csv").open(newline="") as fh:
        for r in csv.DictReader(fh):
            d = data[r["metric"]]
            d["t"].append(float(r["threshold"]))
            d["all"].append(float(r["pass_rate_all"]))
            d["enf"].append(float(r["pass_rate_enforced"]))
            d["unenf"].append(float(r["pass_rate_unenforced"]))
    fig, axes = plt.subplots(2, 3, figsize=(12, 8.4), sharey=True)
    for ax, key in zip(axes.flat, order):
        d = data[key]
        default, _ = defaults[key]
        ax.plot(d["t"], d["enf"], color=BLUE, linewidth=2.4, linestyle="-",
                marker="o", markersize=4, markevery=5, label="Enforced in CI")
        ax.plot(d["t"], d["unenf"], color=ORANGE, linewidth=2.4, linestyle="--",
                marker="^", markersize=5, markerfacecolor="white",
                markeredgewidth=1.5, markevery=5, label="Unenforced")
        ax.axvline(default, color="0.15", linestyle=(0, (4, 3)), linewidth=1.3)
        i = min(range(len(d["t"])), key=lambda j: abs(d["t"][j] - default))
        ax.plot([default], [d["enf"][i]], marker="o", markersize=9, color=BLUE, zorder=5)
        ax.plot([default], [d["unenf"][i]], marker="^", markersize=9,
                markerfacecolor="white", markeredgecolor=ORANGE,
                markeredgewidth=2.0, zorder=5)
        share = d["all"][i]
        xr = ax.get_xlim()
        near_right = (default - xr[0]) / (xr[1] - xr[0]) > 0.6
        ax.annotate(f"default {default:g}:\n{share:.0%} of all\nrepos pass",
                    xy=(default, d["all"][i]),
                    xytext=(0.03 if near_right else 0.97,
                            0.97 if share < 0.5 else 0.05),
                    textcoords="axes fraction",
                    ha="left" if near_right else "right",
                    va="top" if share < 0.5 else "bottom",
                    fontsize=11, fontweight="bold", color="0.1",
                    arrowprops=dict(arrowstyle="-", color="0.4", linewidth=1.0),
                    bbox=dict(boxstyle="round,pad=0.25", facecolor="#FFF8E7",
                              edgecolor="0.7", linewidth=0.7))
        ax.set_title(labels[key], loc="left", fontsize=12)
        ax.set_ylim(-0.04, 1.04)
        ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(xmax=1))
        ax.grid(color="0.92", linewidth=0.8)
        ax.set_axisbelow(True)
    for ax in axes[:, 0]:
        ax.set_ylabel("Share of repos passing")
    for ax in axes[1, :]:
        ax.set_xlabel("Threshold value")
    axes[0, 0].legend(loc="lower right", frameon=True, edgecolor="0.7")
    fig.suptitle("Threshold sensitivity: pass rate as each default sweeps the"
                 " observed range", x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.955), h_pad=2.2, w_pad=1.4)
    save(fig, "sensitivity.png")


# ------------------------------------------------------------------- F7 ------

def fig_metric_correlation():
    stats = json.loads((DERIVED / "summary_stats.json").read_text())
    sp = stats["spearman_threshold_metrics"]
    order = sp["order"]
    names = {"cci/months12": "Change Coupling\nIndex (12 mo)",
             "dependency_attraction": "Dependency\nattraction",
             "complexity_concentration": "Complexity\nconcentration",
             "api_boundary_ratio": "API boundary\nratio",
             "contract_stability": "Contract\nstability",
             "isi": "ISI"}
    n = len(order)
    rho = np.array([[sp["rho"][a][b] if sp["rho"][a][b] is not None else np.nan
                     for b in order] for a in order])
    n_pair = np.array([[sp["n_pairwise"][a][b] for b in order] for a in order])
    masked = np.full_like(rho, np.nan)
    iu = np.triu_indices(n, k=1)
    masked[iu] = rho[iu]
    fig, ax = plt.subplots(figsize=(12, 9.4))
    im = ax.imshow(masked, cmap="RdBu_r", vmin=-1, vmax=1)
    for i, j in zip(*iu):
        v = rho[i, j]
        ax.text(j, i - 0.08, f"{v:+.2f}", ha="center", va="center", fontsize=17,
                fontweight="bold", color="0.05")
        ax.text(j, i + 0.26, f"n={n_pair[i, j]}", ha="center", va="center",
                fontsize=11, color="0.35")
    ax.set_xticks(range(n), [names[k] for k in order], fontsize=11.5)
    ax.set_yticks(range(n), [names[k] for k in order], fontsize=11.5)
    ax.tick_params(length=0)
    for spine in ax.spines.values():
        spine.set_visible(False)
    cbar = fig.colorbar(im, ax=ax, shrink=0.75, pad=0.02)
    cbar.set_label("Spearman rank correlation (rho)", fontsize=12)
    ax.set_title("All pairwise correlations are weak (|rho| ≤ 0.42): the six threshold"
                 " metrics capture\ndifferent aspects of modularity rather than one underlying score",
                 loc="left", fontsize=13.5, pad=14)
    fig.suptitle("Spearman rank correlation between the six threshold metrics",
                 x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    save(fig, "metric-correlation.png")


# ------------------------------------------------------------------- F5 ------

def fig_granularity(rows, repos):
    modules = {r["name"]: int(r["modules"]) for r in repos
               if r["included"] == "true" and r["modules"]}
    panels = [("cci", "months12",
               "Change Coupling Index (12 mo)\n= share of commits touching 2+ modules", 0.2, "le"),
              ("dependency_attraction",
               "", "Dependency attraction\n= top module's inbound edges / module count", 0.8, "le")]
    named = ["backstage/backstage", "elastic/kibana", "home-assistant/core", "spree/spree"]
    fig, axes = plt.subplots(2, 1, figsize=(12, 10.2), sharex=True)
    for ax, (metric, window, label, default, direction) in zip(axes, panels):
        sub = pick(rows, metric, window)
        pos = {}
        for r in sub:
            if not r["computable"] or r["name"] not in modules:
                continue
            x = modules[r["name"]]
            if r["enforced"]:
                ax.plot(x, r["value"], marker="o", markersize=10, linestyle="none",
                        markerfacecolor=BLUE, markeredgecolor=BLUE, alpha=0.85)
            else:
                ax.plot(x, r["value"], marker="^", markersize=10, linestyle="none",
                        markerfacecolor="white", markeredgecolor=ORANGE,
                        markeredgewidth=1.8)
            pos[r["name"]] = (x, r["value"])
        ax.set_xscale("log")
        ax.axhline(default, color="0.15", linestyle=(0, (4, 3)), linewidth=1.4)
        lo, hi = ax.get_ylim()
        ax.axhspan(lo, default, color=BAND, alpha=0.07, zorder=0)
        ax.set_ylim(lo, hi)
        ax.text(0.99, default, f"default {default:g} (passes below) ", fontsize=11.5,
                ha="right", va="bottom", transform=ax.get_yaxis_transform(),
                fontweight="bold", color="0.15")
        offsets = {"backstage/backstage": (12, -20, "left"),
                   "spree/spree": (10, -16, "left"),
                   "elastic/kibana": (-12, 14, "right"),
                   "home-assistant/core": (-12, 14, "right")}
        for name in named:
            if name not in pos:
                continue
            x, y = pos[name]
            odx, ody, oha = offsets[name]
            ax.annotate(f"{SHORT[name]} ({modules[name]} modules)", xy=(x, y),
                        xytext=(odx, ody), textcoords="offset points", fontsize=11.5,
                        ha=oha, color="0.1",
                        bbox=dict(boxstyle="round,pad=0.2", facecolor="#FFF8E7",
                                  edgecolor="0.7", linewidth=0.7))
        ax.set_ylabel(label, fontsize=12)
        ax.set_title(f"{n_text(sub)}", loc="right", fontsize=11.5, color="0.35")
        ax.grid(color="0.92", linewidth=0.8)
        ax.set_axisbelow(True)
    axes[-1].set_xlabel("Module count per repository (log scale, 5 to 1355 modules)")
    axes[-1].xaxis.set_major_formatter(matplotlib.ticker.ScalarFormatter())
    n_enf, n_unenf = arm_counts(pick(rows, "dependency_attraction"))
    axes[0].legend(handles=arm_handles(n_enf, n_unenf), loc="lower right",
                   frameon=True, edgecolor="0.7", framealpha=0.95)
    fig.suptitle("Metric values vs module granularity: no trend with module"
                 " count (5 to 1355)", x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.965), h_pad=1.8)
    save(fig, "granularity.png")


# ------------------------------------------------------------------- F1 ------

def fig_selection_flow(repos):
    n_screened = len(repos)
    gate_codes = ["fails-monolith-criterion", "fails-activity-gate", "fails-history-gate",
                  "fails-size-gate", "no-defensible-module-map", "license-restriction",
                  "clone-failed"]
    gate_excl = {c: sum(1 for r in repos if r["exclusion_reason"] == c) for c in gate_codes}
    gate_excl = {c: v for c, v in gate_excl.items() if v}
    n_gate = sum(gate_excl.values())
    n_strat = sum(1 for r in repos if r["exclusion_reason"] == "not-selected-stratification")
    n_included = sum(1 for r in repos if r["included"] == "true")
    n_passed = n_included + n_strat
    assert n_screened == n_gate + n_passed
    ecosystems = sorted({r["ecosystem"] for r in repos if r["included"] == "true"})

    fig, ax = plt.subplots(figsize=(12, 8))
    ax.set_axis_off()
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)

    def box(x, y, w, h, text, face="white", bold=False, fontsize=13.5):
        ax.add_patch(plt.Rectangle((x, y), w, h, fill=True, facecolor=face,
                                   edgecolor="0.15", linewidth=1.6, zorder=2))
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center",
                fontsize=fontsize, fontweight="bold" if bold else "normal",
                zorder=3, linespacing=1.5)

    def arrow(x0, y0, x1, y1):
        ax.annotate("", xy=(x1, y1), xytext=(x0, y0),
                    arrowprops=dict(arrowstyle="-|>", color="0.15", linewidth=1.8,
                                    mutation_scale=22))

    main_x, main_w = 0.05, 0.38
    box(main_x, 0.82, main_w, 0.14,
        f"Screened candidates\nn = {n_screened}", bold=True, fontsize=15)
    box(main_x, 0.45, main_w, 0.14,
        f"Passed all inclusion gates\nn = {n_passed}", fontsize=15)
    box(main_x, 0.05, main_w, 0.17,
        f"Selected corpus\nn = {n_included}\n({len(ecosystems)} ecosystems)",
        face="#E3EEF6", bold=True, fontsize=15)
    arrow(main_x + main_w / 2, 0.82, main_x + main_w / 2, 0.595)
    arrow(main_x + main_w / 2, 0.45, main_x + main_w / 2, 0.225)

    reason_text = {"fails-monolith-criterion": "not a monolith / already distributed",
                   "fails-activity-gate": "not actively developed",
                   "fails-history-gate": "insufficient commit history",
                   "fails-size-gate": "below the size gate",
                   "no-defensible-module-map": "no defensible module map",
                   "license-restriction": "license restriction",
                   "clone-failed": "clone failed"}
    side_x, side_w = 0.52, 0.44
    gate_lines = "\n".join(f"{reason_text[c]}:  {v}" for c, v in
                           sorted(gate_excl.items(), key=lambda kv: -kv[1]))
    box(side_x, 0.56, side_w, 0.33,
        f"Excluded at the gates: n = {n_gate}\n{gate_lines}", fontsize=12.5)
    arrow(main_x + main_w, 0.79, side_x, 0.75)
    eco1, eco2 = ecosystems[:4], ecosystems[4:]
    box(side_x, 0.10, side_w, 0.28,
        f"Passed the gates but not drawn: n = {n_strat}\n"
        f"selection stratified over ecosystem\nand size to reach {n_included} repos\n"
        f"(kept: {', '.join(eco1)},\n{', '.join(eco2)})", fontsize=12.5)
    arrow(main_x + main_w, 0.32, side_x, 0.28)

    ax.set_title("Repository selection flow: every count is derived from data/repos.csv",
                 loc="left", fontsize=13.5, color="0.3", pad=8)
    fig.suptitle(f"From {n_screened} screened open-source candidates to the {n_included}-repo"
                 " study corpus", x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    save(fig, "selection-flow.png")


def main() -> None:
    PNGDIR.mkdir(parents=True, exist_ok=True)
    rows = load_long()
    repos = load_repos()
    fig_selection_flow(repos)
    fig_cci_windows(rows)
    fig_metric_strips(rows)
    fig_enforced_split(rows)
    fig_sensitivity()
    fig_metric_correlation()
    fig_granularity(rows, repos)
    made = sorted(p.name for p in PNGDIR.glob("*.png"))
    print("web figures:", ", ".join(made))


if __name__ == "__main__":
    main()
