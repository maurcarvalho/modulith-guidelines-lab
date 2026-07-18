# Figure Specification

Every figure in `analysis/` is generated publication-ready; there is no separate
"redo for the paper" step. `scripts/figures.py` must load
`scripts/ieee-access.mplstyle` and follow this spec.

## Dimensions and format

- Single-column: 3.5 in wide (the default; height chosen per figure, typically 2.0-2.6 in)
- Double-column (exceptional, needs a reason): up to 7.16 in
- Vector PDF only (`savefig` to `.pdf`); fonts embedded; no PNG in the deliverable
- No figure titles: the caption carries the description; axis labels carry units

## Grayscale-safe encoding

Figures must survive grayscale printing without information loss:

- Series are distinguished by linestyle and marker, never by color alone
- Group fills use hatching or lightness steps (0.25 / 0.55 / 0.8 gray)
- The proposed-default marker is a vertical dashed line with a short text label
  ("default 0.2"), identical convention across every distribution figure
- Enforced vs unenforced split: enforced = solid line and filled markers,
  unenforced = dashed line and open markers, in every figure that shows the split

## Typography

- Base font 8 pt, minimum 7 pt anywhere in the figure; sans-serif to match the
  paper's figure system
- Tick labels do not overlap at print size: verify at 100% zoom of the produced PDF

## Per-figure conventions

- Distributions: horizontal strip/box per metric with individual repo dots
  (n is small; show the data, not only summaries); default marked; n/c count in
  the caption, never silently missing
- CCI: one panel per window (n50, n200, 12mo), shared x-axis
- Sensitivity sweeps: pass-rate (y) vs threshold (x), default marked, both groups drawn
- Granularity views: metric (y) vs module count (x, log scale), group coded by marker
- Selection flow: counts from data/repos.csv only; no hand-entered numbers

## Reproducibility

Figures are pure functions of `data/derived/` tables: `make figures` regenerates
byte-comparable output (fixed random seeds for jitter). Any figure whose numbers
cannot be traced to a derived table row does not ship.

## Web variants (`analysis/figures/png/`)

The figure set ships in two targets with different specs:

- **Print PDFs** (`analysis/figures/*.pdf`): the spec above. Produced by
  `scripts/figures.py` and `scripts/sensitivity.py`, IEEE single-column sizes,
  grayscale-only, no titles. These are the paper deliverable and are never
  written by the web script.
- **Web PNGs** (`analysis/figures/png/*.png`): produced by
  `scripts/figures_web.py`, one PNG per print figure, sized for README embedding
  (1800 px wide: 12 in at 150 dpi, height per content; base font 12-13 pt).
  Color and annotation are allowed here: figure titles, plain-language axis
  labels that state each metric's definition, named repo annotations on
  outliers, per-panel n and n/c counts, and explicit legend boxes with arm
  counts spelled out.

Web-variant conventions:

- Palette is the colorblind-safe pair #0173B2 (blue, enforced in CI) and
  #DE8F05 (orange, unenforced), PLUS marker-shape redundancy (enforced =
  filled circle, unenforced = open triangle) so the figures still read in
  grayscale.
- Proposed defaults are a labeled dashed line ("default 0.2") plus a light
  shaded band over the passing region with a "passes" annotation.
- Same reproducibility contract as the print set: pure function of
  `data/repos.csv` + `data/derived/` tables, jitter seed 20260718,
  SOURCE_DATE_EPOCH pinned, so reruns are byte-comparable.
- Annotated values (extremes, deltas, pass shares) are read from the derived
  tables at render time, never hand-entered.
