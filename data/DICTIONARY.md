# Data Dictionary

Every file under `data/` conforms to the schemas below. Fields not listed here do not
exist; consumers should treat unknown fields as errors.

The flat tables are additionally governed by the machine-readable schema in
`datapackage.json` (standard Frictionless tabular-data-package: types, enums,
patterns, primary and foreign keys). `make validate` (stdlib-only,
`scripts/validate.py`) enforces it plus the cross-field rules stated here, and runs
automatically after the screen and aggregate stages. This file and `datapackage.json`
must change in the same commit.

## data/repos.csv (one row per screened candidate, included or not)

| Column | Type | Definition |
|---|---|---|
| name | string | `owner/repo` as on the hosting platform |
| url | string | clone URL |
| sha | string | pinned full commit SHA at clone time; all metrics refer to this tree |
| group | enum | A, B, C, D, X per repos.json group semantics |
| ecosystem | enum | ruby-rails, ts-js, python, php, jvm, dotnet, go, elixir, other |
| loc | integer | application-code LOC from cloc/tokei at the pinned SHA (vendored/generated excluded per module-map log) |
| commits24mo | integer | commits in the 24 months before the pin date, merges excluded |
| modules | integer | module count from the frozen module map; doubles as the granularity covariate |
| map_method | enum | explicit-config, documented, structural (playbook §2 priority order) |
| merge_convention | enum | squash, merge-commit, rebase, mixed |
| included | boolean | corpus membership decision, frozen at screening |
| exclusion_reason | code | empty when included; else one code from the screening-exclusion vocabulary below |

### Closed screening-exclusion vocabulary (repos.csv only)

| Code | Meaning |
|---|---|
| fails-monolith-criterion | not a single-deployable application/platform at HEAD |
| fails-activity-gate | fewer than 200 commits in the last 24 months |
| fails-history-gate | less than 2 years of commit history |
| fails-size-gate | under 50k LOC of application code |
| no-defensible-module-map | no mapping method of the protocol applies with >= 3 modules |
| license-restriction | license or terms prevent the analysis |
| clone-failed | repository unavailable or clone failed at screening |
| out-of-population | group X/TOOL entry screened only for the record |
| not-selected-stratification | passed all gates but not drawn in the ecosystem/enforcement stratification to 30 |

## data/module-maps/<repo>.md (one per included repo, frozen at screening)

Free-form log with mandatory sections: chosen method; module list (name -> path
globs); exclusions (vendored, generated, tests policy); adapter deltas from the paper's
metric definitions, if any.

## data/raw/<repo>/adoption.json (Study A)

| Field | Type | Definition |
|---|---|---|
| boundary_decl | enum | packwerk, nx-boundaries, dep-cruiser, import-linter, archunit, spring-modulith, eslint-boundaries, deptrac, other, none |
| boundary_ci_blocking | bool/null | true if a boundary check fails the pipeline; null when boundary_decl = none |
| codeowners_per_module | bool | CODEOWNERS (or equivalent) maps owners to module paths |
| lint_budgets_per_module | bool | per-module lint/violation budgets tracked |
| schema_separation | bool | per-module DB schemas, databases, or migration ownership |
| versioned_contracts | bool | event/schema version fields or registries present |
| compensation_logic | bool | saga, compensation, or outbox patterns present |
| ci_scope | enum | affected-only, whole-repo |
| observability | enum | otel, prometheus, statsd, other, none |
| observability_module_attributed | bool/null | instrumentation carries module identity; null when observability = none |
| evidence | object | per-field pointer to the file(s) that ground the answer |

## data/raw/<repo>/metrics.json (Study B)

All numeric fields are either a number or an object `{"nc": "<reason-code>"}`. Never null, never absent.

| Field | Definition |
|---|---|
| cci.n50 / cci.n200 / cci.months12 | Change Coupling Index per window: commits touching >= 2 modules / commits counted |
| cci.per_pr | per-PR aggregated CCI sensitivity variant |
| cci.commits_counted | per-window denominator after exclusions |
| dependency_attraction | max inbound module edges / module count |
| complexity_concentration | largest module public surface / average public surface |
| api_boundary_ratio | cross-module references hitting the public surface / all cross-module references |
| contract_stability | retained exports / previous exports between the two latest minor releases |
| isi.value | contract-level classifications / total classified sample |
| isi.sample_size / isi.verified_share | sample size and researcher-verified share |
| modules_declared / modules_detected | module counts from ground truth vs module map |
| edges_declared / edges_actual | module-graph edge counts |
| violations / violation_rate | actual edges absent from the declared graph; rate over edges_actual |
| cycles / largest_cycle_size | SCCs with > 1 module; size of the largest |
| fan_in_max / fan_in_median / fan_out_max / fan_out_median | module-graph degrees |
| instability_mean | mean Martin instability Ce / (Ca + Ce) |
| newman_q | modularity of the actual graph on the declared (fallback: mapped) partition |
| god_modules | list of modules with fan-in or fan-out > 3x the median |

## data/derived/study_a.csv

One row per repo: `name,group,ecosystem` plus every adoption.json field flattened.
Pure aggregation of `data/raw/**/adoption.json`; no new judgment.

## data/derived/study_b_long.csv

Long format: `name,group,ecosystem,enforced,metric,window,value,computable,nc_reason`.
`enforced` = true when boundary_decl != none AND boundary_ci_blocking = true.
`window` is empty for windowless metrics.

## Closed n/c reason vocabulary (metric non-computability, metrics.json and study_b_long.csv)

| Code | Meaning |
|---|---|
| no-declared-graph | repo declares no boundaries (expected for group C); violations undefined |
| no-public-surface-convention | ecosystem/repo has no public-surface convention; ratio metrics undefined |
| no-pr-linkage | commits carry no PR references; per-PR CCI undefined |
| no-release-tags | fewer than two minor release tags; contract stability undefined |
| insufficient-history | history shorter than the metric window |
| tooling-failed | extractor errored on this codebase (details in commands.sh) |
| timeboxed-out | effort budget exhausted before the metric completed |
| sampled-out | outside the sampling frame on a giant repo (sampling criteria in metrics.json) |

Adding a code requires editing this file in the same commit that first uses it.
