# How to Replicate

This guide walks the full pipeline from a clean checkout to the aggregated tables and
figures. Two modes of use:

- **Verification**: recompute our published numbers from the pinned SHAs and pinned tool versions. Expected result: identical values (metrics are deterministic given SHA + tool version).
- **Extension**: apply the same instrument to new repositories or newer SHAs. Follow the same stages; add rows to `repos.json` first and honor the blind-screening rule.

## Stage 0: Environment

```bash
make env-check
```

Confirms git, Python, and cloc/tokei are available. Per-ecosystem extractors are
installed lazily at the measure stage; the versions used for the published numbers are
in `scripts/ENVIRONMENT.md`. If a version differs, expect identical values for the
git-history metrics (CCI) and possibly small deviations in import-graph edge counts;
any such deviation is a tool-version effect, not a protocol effect.

## Stage 1: Calibration (precondition; do not skip)

```bash
make calibrate
```

Runs the full metric suite on the group D reference implementations. Pass criteria are
pre-registered in EXPERIMENT_DESIGN.md ("Calibration contract"): monotonicity of
violation_rate, cycle count, and Newman Q across the staged reference system's levels,
plus ordering checks (D beats C medians on partition quality metrics). Results and any
instrument amendments land in `analysis/CALIBRATION.md`. If calibration fails, the
instrument must be fixed and the whole D set re-run; subject data collected against a
failing instrument is invalid.

A supplementary staged reference (`railswhey/app`, 28 branches of one Rails
application) was added after the verdict. It reproduces on its own from
`data/raw/railswhey-app/commands.sh`: clone, extract each pinned stage, generate the
maps (`scripts/railswhey_map.py`), build the graphs (`scripts/railswhey_graph.py`),
draw the ISI samples (`scripts/railswhey_isi.py`), and assemble the per-stage metrics
and series table (`scripts/railswhey_metrics.py`). It needs only python3.13,
networkx, cloc, and git, and runs in under a minute.

## Stage 2: Screening

```bash
make screen
```

For each candidate in `repos.json` (groups A, B, C): verify the inclusion criteria
(monolith status at HEAD, activity, history depth, size, defensible module map), pin
the SHA, classify the merge convention, and write the row to `data/repos.csv` with
`included` = yes/no and a reason code for every exclusion. The module map for each
included repo is written to `data/module-maps/<repo>.md` at this stage and frozen.
Blind-screening rule: no Study B metric may be computed before the repo's row and map
are frozen; no exclusion may cite a metric value.

Screening is judgment work (roughly 30-60 minutes per repo when done manually); the
module-map logs are the reviewable artifact.

## Stage 3: Per-repo measurement

```bash
make measure              # all included repos
make measure REPO=<name>  # one repo
```

Per repo, in order: clone at the pinned SHA (full history for corpus subjects; CCI
needs it), Study A adoption checklist to `data/raw/<repo>/adoption.json`, declared
graph from the ground-truth artifact, actual graph via the per-ecosystem extractor,
Study B metrics to `data/raw/<repo>/metrics.json`, and every executed command appended
to `data/raw/<repo>/commands.sh`. Time-box policy: a corpus repo gets a bounded effort
budget; a repo that defeats a tool yields `n/c` values with reason codes and stays in
the corpus (dropping it would bias the sample against hard-to-measure repos).

Clones live in `workdir/` (gitignored). Disk budget: 40-80 GB for the full corpus.

## Stage 4: Aggregation

```bash
make aggregate
```

Collects all `data/raw/**` outputs into `data/derived/study_a.csv` (adoption census)
and `data/derived/study_b_long.csv` (one row per repo x metric x window). Column
definitions: `data/DICTIONARY.md`; the enforced machine-readable schema is
`data/datapackage.json`, and `make validate` runs automatically after this stage
(types, enums, primary and foreign keys, cross-field rules such as
"computable=false requires an nc_reason"). Aggregation is a pure function of
`data/raw/`; it never recomputes metrics. You can also validate at any time:

```bash
make validate
```

## Stage 5: Analysis and figures

```bash
make figures
```

Regenerates the distribution figures (proposed default marked on each), the
threshold-sensitivity sweeps, the enforcement-split comparisons (pooled and
within-Rails), and the metric-vs-module-count granularity views from the derived
tables. The narrative write-up is `analysis/FINDINGS.md`; every number in it must be
traceable to `data/` by repo and SHA.

## Verifying a single published number

1. Find the repo and SHA in `data/repos.csv`.
2. Open `data/raw/<repo>/commands.sh`; locate the command(s) for the metric.
3. Clone at the SHA, run the commands with the tool versions from `scripts/ENVIRONMENT.md`.
4. Compare with `data/raw/<repo>/metrics.json`.

If step 4 disagrees, please report it: an unreproducible value is a defect in this
package, not a rounding footnote.
