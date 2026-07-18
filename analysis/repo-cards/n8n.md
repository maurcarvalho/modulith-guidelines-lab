# n8n-io/n8n

- Group B | ts-js | 1543099 application LOC | 56 modules (explicit-config) | squash
- Pinned SHA: `26caaa876f2b787cd665631ce9cf656fd4abca01`

## Metrics

| Metric | Value |
|---|---|
| violations | 3 |
| violation_rate | 0.0173 |
| declared_unused_edges | 12 |
| cycles | 1 |
| largest_cycle_size | 2 |
| newman_q | 0.5187 |
| dependency_attraction | 0.375 |
| complexity_concentration | 14.86 |
| api_boundary_ratio | 0.9868 |
| contract_stability | 0.9932 |
| instability_mean | 0.4742 |
| module_map_coverage | 1 |
| graph_precision | tool-resolved |
| guarded_violations | 0 |
| cci n50 | 0.32 |
| cci n200 | 0.5 |
| cci months12 | 0.3947 |
| cci per_pr | 0.32 |
| isi | 0.65 (n=20, verified 0) |

## Adoption (Study A)

- boundary_decl: manifest
- boundary_enforcement: dedicated-tool
- boundary_ci_blocking: True
- ci_scope: affected-only
- observability: otel
- observability_module_attributed: False
- schema_separation: False
- versioned_contracts: True
- compensation_logic: False

## Invisible channels (counted sites)

- di_service_decorators: 659
- di_container_get: 1107
- event_service_emit: 184
- scaling_pubsub_publish: 3
- dynamic_import_computed: 18
- vite_virtual_icons_imports: 239
- node_type_string_refs: 958
- fs_path_cross_package: 6
- load_class_in_isolation: 3

*Evidence: data/raw/n8n/ ; map: data/module-maps/*
