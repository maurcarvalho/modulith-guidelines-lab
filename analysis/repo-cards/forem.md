# forem/forem

- Group C | ruby-rails | 157164 application LOC | 26 modules (structural) | squash
- Pinned SHA: `37f7fa603dbf924ccdadc5862f4c46f4090ebf6e`

## Metrics

| Metric | Value |
|---|---|
| violations | n/c (no-declared-graph) |
| violation_rate | n/c (no-declared-graph) |
| declared_unused_edges | n/c (no-declared-graph) |
| cycles | 1 |
| largest_cycle_size | 24 |
| newman_q | 0.0593 |
| dependency_attraction | 0.9259 |
| complexity_concentration | 5.717 |
| api_boundary_ratio | n/c (no-public-surface-convention) |
| contract_stability | n/c (no-release-tags) |
| instability_mean | 0.5329 |
| module_map_coverage | 0.366 |
| graph_precision | scan-verified |
| guarded_violations | n/c (no-declared-graph) |
| cci n50 | 0.34 |
| cci n200 | 0.26 |
| cci months12 | 0.2383 |
| cci per_pr | 0.34 |
| isi | 0 (n=20, verified 0) |

## Adoption (Study A)

- boundary_decl: none
- boundary_enforcement: none
- boundary_ci_blocking: None
- ci_scope: whole-repo
- observability: statsd
- observability_module_attributed: False
- schema_separation: False
- versioned_contracts: False
- compensation_logic: False

## Invisible channels (counted sites)

- ar_class_name: 68
- polymorphic_associations: 21
- constantize_or_safe_constantize: 34
- const_get: 2
- liquid_register_tag: 74
- sidekiq_string_class_dispatch: 0

## Verdict: coupled-monolith

Factual description of measured structure (group C): 84 directed edges among 26 named modules + residual core; 24 of 27 nodes form one strongly connected component; newman_q 0.059 on 3,850 file-level edges; dependency_attraction 0.93 with the residual core (which holds every flat ActiveRecord model) as the attractor (fan_in 25); named->core references account for 1,784 of 2,938 cross-module sites; CCI 0.34 (N=50) and 0.24 (12 months) above the paper's 0.2 default; ISI sample 0/20 contract-level, 17/20 model-level.

*Evidence: data/raw/forem/ ; map: data/module-maps/*
