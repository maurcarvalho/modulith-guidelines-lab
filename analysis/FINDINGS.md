# Findings

**Status: skeleton, written before data collection.** The section structure, figure
inventory, and draft captions below were committed before any subject repository was
measured; numbers replace placeholders after the data freeze. Every number must be
traceable to `data/` by repo and SHA.

## Deliverable inventory

The paper budget is ~1.5 pages: figures F1-F4 and tables T1, T3, T5 are
paper-candidates; everything else is artifact-only depth.

| ID | Type | Content | Destination |
|---|---|---|---|
| T1 | table | Corpus: 30 repos, group, ecosystem, LOC, history, modules, map method | paper + artifact |
| F1 | figure | Selection flow: roster → screened → excluded (by reason) → included | paper + artifact |
| T2 | table | Calibration results (group D + staged-reference monotonicity) | artifact (paper cites verdict) |
| T3 | table | Study A prevalence with enforcement split | paper + artifact |
| F2 | figure | CCI distributions, three windows, default marked | paper + artifact |
| F3 | figure | Remaining threshold metrics: strip plots with defaults marked | paper + artifact |
| F4 | figure | Enforced vs unenforced split (flagship metrics) | paper + artifact |
| T4 | table | Cliff's delta: pooled and within-Rails contrasts | artifact (paper cites headline values) |
| T5 | table | Sensitivity: per-threshold verdict (confirm / reframe / revise) | paper + artifact |
| F5 | figure | Granularity views: metric vs module count | artifact |
| T6 | table | Reliability: module-map agreement, ISI human-LLM agreement | artifact (paper cites values) |
| F6 | figure | Metric agreement: Spearman correlation matrix across threshold metrics | artifact (paper cites the dissociation) |
| T7 | table | Operationalization matrix: metric x ecosystem, method + graph_precision tier | artifact (paper cites summary) |
| T8 | table | Invisible-channel counts by ecosystem (string_reference_channels summary) | artifact |
| — | cards | Auto-generated repo cards, one per corpus repo | artifact appendix |

## 1. Corpus (RQ criteria audit)

[T1, F1. Placeholder: ecosystem spread, size range, module-count range, map-method
counts, exclusion counts by reason.]

## 2. Instrument calibration

[T2. Summary verdict + pointer to analysis/CALIBRATION.md, including any amendments.]

## 3. RQ1: Guideline adoption prevalence (Study A)

[T3. Placeholder headline: "X of 30 structurally modular repositories declare
boundaries; Y verify them in CI, blocking." Per-guideline prevalence with the
declared+blocking / declared+advisory / structural-only / absent split.]

## 4. RQ2: Metric distributions and default placement (Study B)

[F2, F3. Per metric: n computable (with n/c reasons), median, IQR, P5-P95, and where
the proposed default falls. CCI reported per window and alongside merge conventions.]

## 4b. Metric agreement across dimensions

[F6, T7. Spearman correlations among threshold metrics; the pilot preview: change
coupling and structural coupling dissociate (low CCI with failing structural gates
and vice versa), which is the empirical case for composite gates. Operationalization
matrix reported alongside so cross-ecosystem comparability is explicit. T8 summarizes
counted invisible channels per ecosystem.]

## 5. RQ3: Discrimination by enforcement

[F4, T4. Pooled contrast and within-Rails contrast; Cliff's delta with overlap
description. Group C control observations reported here, prominently if any control
outscores the A/B median.]

## 6. RQ4: Threshold sensitivity

[T5. Sweep summary per threshold-bearing metric; one verdict per default:
confirm / reframe / revise, each with its one-sentence evidence.]

## 7. Granularity

[F5. Metric vs module count; note any default whose meaning is granularity-bound.]

## 8. Case vignettes

[Three: one enforced exemplar, one unenforced with high CCI, one surprise.
Verdict labels appear here only.]

## 9. Reliability of judgment steps

[T6. Module-map second-pass agreement (percent, kappa, 5 repos); ISI human-LLM
agreement on the verified sample. Disagreement notes.]

## 10. Threats to validity

[Instantiate the four-category register from EXPERIMENT_DESIGN.md with what actually
happened: realized n/c prevalence, realized strata sizes, amendments made.]

## 11. Limitations and honest summary

[What the data can and cannot support; the population statement, verbatim.]
