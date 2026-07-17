# Instrument Calibration

**Status: not yet run.** Pass criteria are pre-registered in EXPERIMENT_DESIGN.md
("Calibration contract") and restated here verbatim at execution time. No subject
repository is measured before this file records a pass.

## Monotonicity check (staged reference system)

Expectation: across the staged reference's levels (increasing designed modularity),
violation_rate is non-increasing, cycle count is non-increasing, Newman Q is
non-decreasing. Exempt: CCI, Contract Stability, Dependency Attraction, ISI
(reasons in EXPERIMENT_DESIGN.md).

| Level | violation_rate | cycles | newman_q |
|---|---|---|---|
| (level 1) | | | |
| (level 2) | | | |
| (level 3) | | | |

Verdict: [pass / fail per metric]

## Ordering check (group D vs group C medians)

Computed on metrics not requiring a declared graph: Newman Q (module-map partition),
cycles per module, mean instability. Note: group C values arrive only after subject
measurement begins; this check is finalized then, against frozen D values recorded
here first.

| Metric | D median | C median | Expected | Observed |
|---|---|---|---|---|
| newman_q | | | D > C | |
| cycles_per_module | | | D < C | |
| instability_mean | | | D < C | |

## Architecture self-tests (D repos that ship them)

| Repo | Test suite | Result |
|---|---|---|
| (kgrzybek reference) | NetArchTest suite | |
| (spring-modulith reference) | Modulith verification tests | |

## Group D results table

[One row per D repo: full metrics.json summary.]

## Amendment log

Numbered, dated, append-only. Any instrument change after the first D results lands
here; after any amendment the entire D set re-runs. Per-repo tuning is prohibited.

| # | Date | What changed | Why | D set re-run? |
|---|---|---|---|---|
| — | | (none yet) | | |

## Final verdict

[Calibration passed / failed, date, and the commit SHA of the instrument state that
passed.]
