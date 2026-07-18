# mastodon/mastodon

- Group C | ruby-rails | 168718 application LOC | 7 modules (structural) | squash
- Pinned SHA: `9edbe4706a94daa2ad63ee3ec6f1241cc4dd0456`

## Metrics

| Metric | Value |
|---|---|
| violations | n/c (no-declared-graph) |
| violation_rate | n/c (no-declared-graph) |
| declared_unused_edges | n/c (no-declared-graph) |
| cycles | 1 |
| largest_cycle_size | 8 |
| newman_q | 0.2232 |
| dependency_attraction | 0.875 |
| complexity_concentration | 5.556 |
| api_boundary_ratio | n/c (no-public-surface-convention) |
| contract_stability | 0.9879 |
| instability_mean | 0.5177 |
| module_map_coverage | 0.3365 |
| graph_precision | scan-verified |
| guarded_violations | n/c (no-declared-graph) |
| cci n50 | 0.26 |
| cci n200 | 0.2 |
| cci months12 | 0.1978 |
| cci per_pr | 0.26 |
| isi | 0 (n=20, verified 1) |

## Adoption (Study A)

- boundary_decl: none
- boundary_enforcement: none
- boundary_ci_blocking: None
- ci_scope: whole-repo
- observability: otel
- observability_module_attributed: False
- schema_separation: False
- versioned_contracts: False
- compensation_logic: False

## Invisible channels (counted sites)

- classname_source_type_assoc_total: 98
- classname_assoc_cross_module: 3
- constantize_const_get_sites: 2
- cross_module_concern_includes: 147
- activesupport_notifications_sites: 1

## Verdict: coupled-monolith

Factual description of measured structure (group C): all 8 partition nodes form a single strongly connected component (largest_cycle_size 8); the residual core holds 66% of mapped files, attracts edges from all 7 named modules (dependency_attraction 0.875 > 0.8 default), and concentrates 5.6x the average symbol surface; ISI is 0.0 (9 model, 11 functional, 0 contract of 20 sites) and CCI n50 is 0.26 against the paper's 0.2 default, while newman_q on the file graph is 0.22.

*Evidence: data/raw/mastodon/ ; map: data/module-maps/*
