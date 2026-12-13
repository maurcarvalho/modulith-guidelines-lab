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

## data/module-maps/<repo>.md + <repo>.json (one pair per included repo, frozen at screening)

The .md is the free-form log with mandatory sections: chosen method; module list
(name -> path globs); exclusions (vendored, generated, tests policy); residual-module
decision and coverage; guarded-edge annotations; adapter deltas from the paper's
metric definitions, if any. The .json is the machine-readable map
({"modules": {name: [globs]}, "exclude": [globs], "residual": name-or-null}) consumed
by every downstream computation (LOC scoping, graph, CCI): one canonical exclusion
list, zero drift.

## data/raw/<repo>/adoption.json (Study A)

| Field | Type | Definition |
|---|---|---|
| boundary_decl | enum | packwerk, nx-boundaries, dep-cruiser, import-linter, archunit, spring-modulith, eslint-boundaries, deptrac, gemspec, manifest, csproj, other, none |
| boundary_enforcement | enum | dedicated-tool (a boundary checker runs), structural (build/compile system enforces references: per-gem CI isolation, csproj references, hassfest), none |
| boundary_ci_blocking | bool/null | true if the enforcement (dedicated or structural) fails the pipeline; null when boundary_enforcement = none |
| codeowners_per_module | bool | CODEOWNERS (or equivalent) maps owners to module paths |
| lint_budgets_per_module | bool | per-module lint/violation budgets tracked |
| schema_separation | bool | per-module DB schemas, databases, or migration ownership |
| versioned_contracts | bool | INTER-MODULE event/schema version fields or registries present; versioning of the external client-facing API alone does NOT count |
| compensation_logic | bool | saga, compensation, or outbox patterns present |
| ci_scope | enum | affected-only (module-graph-driven), path-filtered (language/area path filters, not module-scoped), whole-repo |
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
| url / sha / clone_date | clone URL, pinned commit, and clone date (every per-repo artifact is self-contained; traceability duplicate of repos.csv) |
| loc_total / loc_application | repo-wide minus vendored / size-gate scope (excl. tests, locales, fixtures, data assets) |
| module_map_coverage | files in named modules / all mapped files (1.0 when no residual module) |
| modules_declared / modules_detected | module counts from ground truth vs module map |
| edges_declared / edges_actual | module-graph edge counts |
| violations / violation_rate | actual edges absent from the DIRECT declared graph; rate over edges_actual |
| declared_unused_edges | declared edges with no observed reference |
| string_reference_channels | REQUIRED object of counted runtime-coupling channels invisible to the static graph (string FKs, signals, hooks registries, DI wiring); zero is a value, absence is a protocol violation; counts only, never merged into edges silently |
| guarded_violations | violation edges that are guarded/optional integrations (defined?-style idioms); subset of violations |
| graph_precision | enum: tool-resolved (real resolver), scan-verified (regex scan, edges spot-verified), heuristic (unverified scan); analyses weight and filter by this tier |
| measurement_minutes | object: wall-clock minutes per stage {map, graph, cci, adoption, isi, total}; feeds the adoption-cost evidence |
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
| metric-degenerate | the metric's rule is structurally inert or meaningless at this repo's scale (e.g., god_modules below 8 modules or median fan < 1); in the smell study also a module map at or below 0.17 coverage, and a schema with fewer than two owning modules |
| no-table-ownership-map | smell study only: the repository declares no relational schema, or fewer than half of its tables have an owner in a named module under the ownership chain |
| no-composition-root | smell study only: the repository ships modules or a library and contains no application shell of its own |

Adding a code requires editing this file in the same commit that first uses it.

## Smell study eligibility gate

Procedure: `analysis/SMELL-RULEBOOKS.md`, Part 1. The frozen Study A and Study B
tables are not changed by these files.

### data/raw/<repo>/smells/gate.json (gates G-3 and G-4)

| Field | Definition |
|---|---|
| table_ownership.relational_schema | the repository declares at least one relational table for application state |
| table_ownership.schema_source / evidence | where the table list was read, with file pointers |
| table_ownership.tables_total | tables at the pinned SHA after removing framework bookkeeping tables (listed in `excluded_bookkeeping`) |
| table_ownership.owned_named / residual / no_model / unmapped | tables by owner status; they sum to `tables_total` |
| table_ownership.owned_share | owned_named / tables_total |
| table_ownership.owning_modules | distinct named modules that own at least one table |
| table_ownership.owned_named_narrow / owned_share_narrow / owning_modules_narrow | the same three values under steps 1 and 2 of the ownership chain only (rulebook Amendments 8 and 9); the unsuffixed values are the full reading, steps 1 to 3 |
| table_ownership.owner_conflicts / owner_conflict_tables | tables where a later step names another named module than the step that decided; the earlier step stands |
| table_ownership.dominant_owner | named module owning more than half of the owned tables under the full reading, else null |
| table_ownership.tables[].owner_basis | `entity-class`, `mapping-declaration`, `schema-declaration`, or null when the table has no owner |
| table_ownership.tables | one record per table: table, model_file, module, status; `declared_in` and `declared_in_module` are the file and module found at step 3 of the ownership chain |
| app_shell.exists / paths / code_files / loc | application-shell files at the designated assembly locations, wherever they sit in the module map |
| caveats | every rule ambiguity met on this repository |

### data/raw/<repo>/smells/a3_preconditions.json (gate G-6)

| Field | Definition |
|---|---|
| t0_sha | last first-parent commit dated at least 12 months before the pinned commit |
| history_24mo | first-parent history reaches back 24 months |
| coverage_pin / coverage_t0 | files in named modules over files in any module, recomputed the same way on both trees; a stability check, not the frozen `module_map_coverage` |
| coverage_basis | `map-globs`, or `extension-scope` where the map names a residual without globs |
| coverage_stable | absolute difference of the two coverages at most 0.10 |
| linked_named_pairs | unordered pairs of named modules joined by an edge of the frozen graph |
| clone_shallow | the local clone has no history; the history fields are then null (unknown) |

### data/derived/smells_gate_values.csv

One row per repository: the gate values above, plus `map_coverage` (frozen) and
`public_surface` (api_boundary_ratio computable in `study_b_long.csv`).
`a3_structural` is true when the repository passes G-1 and all of G-6. Exposure
counts are not part of it.

### data/derived/smells_eligibility.csv

Long format: `name,group,ecosystem,smell,status,nc_reason`. `status` is
`eligible`, `not-eligible`, or `pending` (SC3 and DC2 until gate G-5 is
computed). `nc_reason` is required when `status` is `not-eligible` and uses the
closed vocabulary above. When several gates fail, map coverage is reported first.

### data/derived/smells_long.csv

Long format: `name,group,ecosystem,smell,measure,reading,value,numerator,denominator,instrument,note`.
One row per repository, smell, measure, and reading, only for smells the
repository is eligible for. Collected by `scripts/smells_long.py` from
`data/raw/<repo>/smells/values_*.json`. Definitions of the measures:
`analysis/SMELL-RULEBOOKS.md`, Part 3.

| Field | Definition |
|---|---|
| measure | name of the rate, for example `scc_module_share`, `cross_owner_link_share_fk`, `cross_owner_site_share` |
| reading | `frozen` (restated from Study B), `narrow` or `full` (table ownership under steps 1 and 2, or steps 1 to 3, of the ownership chain), `full-without-dominant-owner` (full reading without the tables of the dominant owner), `all` (independent of ownership), `symbol` (symbol-graph reading of BE1), `no-wiring-exclusion` (EV3 without the wiring exclusion, an upper bound) |
| value / numerator / denominator | the rate and its counts; counts are empty where the frozen value carries none; value is empty when the denominator is zero |
| instrument | instrument of the plan (`I1`, `I5`, ...) or `frozen Study B` |

### data/raw/<repo>/smells/data.json and values_*.json

`data.json` holds the links and the query and write sites extracted by the
data-layer scripts (`scripts/smells_data_<layer>.py`); its fields are listed in
the docstring of `scripts/smells_data.py`. `values_frozen.json` and
`values_data.json` hold the rows that `smells_long.csv` collects.

