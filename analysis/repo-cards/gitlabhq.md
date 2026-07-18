# gitlabhq/gitlabhq

- Group A | ruby-rails | 1231109 application LOC | 53 modules (explicit-config) | merge-commit
- Pinned SHA: `a0e6525514ac63625589a3f8aa84d2c35a4b25d6`

## Metrics

| Metric | Value |
|---|---|
| violations | n/c (no-declared-graph) |
| violation_rate | n/c (no-declared-graph) |
| declared_unused_edges | n/c (no-declared-graph) |
| cycles | 1 |
| largest_cycle_size | 53 |
| newman_q | 0.3551 |
| dependency_attraction | 0.9815 |
| complexity_concentration | 27.8 |
| api_boundary_ratio | n/c (no-public-surface-convention) |
| contract_stability | 0.9951 |
| instability_mean | 0.5343 |
| module_map_coverage | 0.55 |
| graph_precision | scan-verified |
| guarded_violations | n/c (no-declared-graph) |
| cci n50 | 0.24 |
| cci n200 | 0.24 |
| cci months12 | n/c (timeboxed-out) |
| cci per_pr | n/c (no-pr-linkage) |
| isi | 0.5 (n=20, verified 0) |

## Adoption (Study A)

- boundary_decl: other
- boundary_enforcement: dedicated-tool
- boundary_ci_blocking: True
- ci_scope: path-filtered
- observability: prometheus
- observability_module_attributed: True
- schema_separation: True
- versioned_contracts: False
- compensation_logic: True

## Invisible channels (counted sites)

- string_class_name: 1077
- string_class_name_namespace_qualified: 713
- constantize_sites: 124
- const_get_sites: 36
- event_store_subscriptions: 28
- event_store_publish_sites: 58
- defined_guard_sites: 164

## Verdict: partially-modular

A 1.23M-LOC Rails monolith with a real, CI-blocking boundary mechanism that polices module IDENTITY only: 53 of 71 registered bounded contexts exist in the CE tree, the RuboCop cop gates merges, but no dependency graph is declared. The measured structure splits in two: change coupling is moderate (CCI n50/n200 = 0.24 vs default 0.2; 0.12 among named contexts) and release-to-release surface stability is high (0.995), yet the dependency topology is unconstrained: 53 of 54 partition members form one strongly connected component, dependency attraction is 0.98 (every module imports the sanctioned Gitlab platform catch-all, 52% of named-context files), complexity concentration is 27.8 vs the 3.0 default, ISI is 0.50 vs 0.8, and 45% of in-scope Ruby files sit in the registry-exempted app-layer residual (coverage 0.550). Identity enforcement without edge enforcement yields real but partial modularity.

*Evidence: data/raw/gitlabhq/ ; map: data/module-maps/*
