# outline/outline

- Group C | ts-js | 180887 application LOC | 23 modules (explicit-config) | squash
- Pinned SHA: `452961ee6b48e42a79c88307683276e74169dbfe`

## Metrics

| Metric | Value |
|---|---|
| violations | n/c (no-declared-graph) |
| violation_rate | n/c (no-declared-graph) |
| declared_unused_edges | n/c (no-declared-graph) |
| cycles | 1 |
| largest_cycle_size | 5 |
| newman_q | 0.0773 |
| dependency_attraction | 0.875 |
| complexity_concentration | 21.78 |
| api_boundary_ratio | n/c (no-public-surface-convention) |
| contract_stability | 0.9967 |
| instability_mean | 0.8709 |
| module_map_coverage | 0.169 |
| graph_precision | scan-verified |
| guarded_violations | n/c (no-declared-graph) |
| cci n50 | 0.14 |
| cci n200 | 0.08 |
| cci months12 | 0.084 |
| cci per_pr | 0.14 |
| isi | 0 (n=20, verified 1) |

## Adoption (Study A)

- boundary_decl: manifest
- boundary_enforcement: none
- boundary_ci_blocking: None
- ci_scope: path-filtered
- observability: statsd
- observability_module_attributed: False
- schema_separation: False
- versioned_contracts: False
- compensation_logic: False

## Invisible channels (counted sites)

- hooks_registry_registrations: 39
- hooks_registry_env_gated_plugin_indexes: 12
- plugin_glob_discovery_sites: 1
- sequelize_scope_string_sites: 53
- event_names_distinct: 84
- processor_event_subscription_declarations: 26

## Verdict: coupled-monolith

Factual description of measured structure (group C): 83% of mapped files (module_map_coverage 0.169) sit in the unpartitioned residual core, which attracts inbound edges from all 21 edge-bearing plugins (dependency_attraction 0.875 > 0.8 default, fan-in 21 vs median 0) and concentrates 21.8x the average exported-symbol surface; ISI is 0.0 (0 contract, 6 model, 14 functional of 20 sites) and newman_q on the 4,484-edge file graph is 0.077. The periphery itself is disciplined: 21 of 23 plugins depend only on core, zero plugin-to-plugin edges, and the single cycle (size 5) exists only because core hard-imports 3 auth plugins and 1 notion type under a TODO comment; CCI (n50 0.14, n200 0.08) is under the 0.2 default, consistent with most change landing inside the single core.

*Evidence: data/raw/outline/ ; map: data/module-maps/*
