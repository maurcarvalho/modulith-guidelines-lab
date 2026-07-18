# plausible/analytics

- Group B | elixir | 92164 application LOC | 24 modules (structural) | squash
- Pinned SHA: `53c831a8416d3db221416cd5504b74edc609356b`

## Metrics

| Metric | Value |
|---|---|
| violations | n/c (no-declared-graph) |
| violation_rate | n/c (no-declared-graph) |
| declared_unused_edges | n/c (no-declared-graph) |
| cycles | 1 |
| largest_cycle_size | 25 |
| newman_q | 0.226 |
| dependency_attraction | 0.96 |
| complexity_concentration | 10.76 |
| api_boundary_ratio | 0.3111 |
| contract_stability | 0.9841 |
| instability_mean | 0.5243 |
| module_map_coverage | 0.392 |
| graph_precision | scan-verified |
| guarded_violations | 0 |
| cci n50 | 0.42 |
| cci n200 | 0.405 |
| cci months12 | 0.4256 |
| cci per_pr | 0.42 |
| isi | 0.4 (n=20, verified 1) |

## Adoption (Study A)

- boundary_decl: none
- boundary_enforcement: none
- boundary_ci_blocking: None
- ci_scope: path-filtered
- observability: otel
- observability_module_attributed: True
- schema_separation: False
- versioned_contracts: False
- compensation_logic: False

## Invisible channels (counted sites)

- pubsub_broadcast_subscribe_sites: 1
- oban_insert_sites: 10
- oban_worker_modules: 24
- oban_cron_entries_config: 17
- oban_queues_config: 23
- ee_ce_on_ee_on_ce_macro_sites: 167
- ee_ce_predicate_sites: 58
- apply_dynamic_dispatch_sites: 6
- application_env_sites: 94
- cross_module_ecto_schema_ref_sites: 741
- shared_schema_table_sources: 2

## Verdict: coupled-monolith

The Phoenix-context partitioning is real naming discipline but not a boundary system: no declaration, no checker, and the measured structure contradicts the claim. All 25 mapped modules (24 contexts + web-layer residual) form a single SCC, and a 16-context SCC survives even with the residual removed; 22 of the named-to-named module pairs are reciprocal. Dependency attraction is 0.96 (core is referenced by all 24 contexts), newman_q on the file graph is 0.226, and CCI is 0.42 at n50 (0.24-0.28 counting designed contexts only), both far above the paper's 0.2 default. ISI is 0.40 with contract-level integration at 1/8 among strictly context-to-context sites: cross-context coupling is dominated by Ecto model sharing (741 schema-targeting sites, 27% of all cross-module references) and direct internal-service calls. Only contract_stability (0.984) passes its default, consistent with a fast-moving but API-name-stable codebase.

*Evidence: data/raw/plausible/ ; map: data/module-maps/*
