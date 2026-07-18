# opf/openproject

- Group B | ruby-rails | 396804 application LOC | 30 modules (explicit-config) | merge-commit
- Pinned SHA: `deefa5d02dcc079dd9f184e1560be3d8cee92788`

## Metrics

| Metric | Value |
|---|---|
| violations | 74 |
| violation_rate | 0.925 |
| declared_unused_edges | 0 |
| cycles | 1 |
| largest_cycle_size | 19 |
| newman_q | 0.2925 |
| dependency_attraction | 0.9677 |
| complexity_concentration | 19.24 |
| api_boundary_ratio | n/c (no-public-surface-convention) |
| contract_stability | 0.9934 |
| instability_mean | 0.6702 |
| module_map_coverage | 0.398 |
| graph_precision | scan-verified |
| guarded_violations | 0 |
| cci n50 | 0.1 |
| cci n200 | 0.12 |
| cci months12 | 0.0999 |
| cci per_pr | n/c (no-pr-linkage) |
| isi | 0.25 (n=20, verified 0) |

## Adoption (Study A)

- boundary_decl: gemspec
- boundary_enforcement: none
- boundary_ci_blocking: None
- ci_scope: path-filtered
- observability: otel
- observability_module_attributed: False
- schema_separation: True
- versioned_contracts: False
- compensation_logic: False

## Invisible channels (counted sites)

- notifications_pubsub_subscribe: 25
- notifications_pubsub_send: 32
- redmine_hooks_call_hook: 58
- hook_listener_classes: 10
- constantize_const_get: 123
- acts_as_op_engine_registrations: 30
- class_name_associations_cross_module: 37
- monkey_patch_files: 64

*Evidence: data/raw/openproject/ ; map: data/module-maps/*
