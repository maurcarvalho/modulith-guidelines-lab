# PostHog/posthog

- Group B | python | 2383998 application LOC | 74 modules (explicit-config) | squash
- Pinned SHA: `09130e65b6212bc0a8314741c478ca9924358b3b`

## Metrics

| Metric | Value |
|---|---|
| violations | 3 |
| violation_rate | 0.0089 |
| declared_unused_edges | 82 |
| cycles | 1 |
| largest_cycle_size | 56 |
| newman_q | 0.4097 |
| dependency_attraction | 0.8919 |
| complexity_concentration | 25.04 |
| api_boundary_ratio | 0.2898 |
| contract_stability | 0.9388 |
| instability_mean | 0.5767 |
| module_map_coverage | 0.742 |
| graph_precision | tool-resolved |
| guarded_violations | 3 |
| cci n50 | 0.32 |
| cci n200 | 0.23 |
| cci months12 | 0.2553 |
| cci per_pr | 0.32 |
| isi | 0.35 (n=20, verified 0) |

## Adoption (Study A)

- boundary_decl: other
- boundary_enforcement: dedicated-tool
- boundary_ci_blocking: True
- ci_scope: affected-only
- observability: otel
- observability_module_attributed: False
- schema_separation: True
- versioned_contracts: False
- compensation_logic: False

## Invisible channels (counted sites)

- django_string_fk: 407
- apps_get_model: 44
- importlib_import_module: 26
- import_string: 1
- signal_receivers: 158
- signal_definitions: 21
- celery_send_task: 2
- celery_task_decorators: 212

*Evidence: data/raw/posthog/ ; map: data/module-maps/*
