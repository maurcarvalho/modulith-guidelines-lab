# Sylius/Sylius

- Group B | php | 114535 application LOC | 41 modules (explicit-config) | merge-commit
- Pinned SHA: `9ab28ca4b5ad5797216fe14e72e4d6cfe29c3fdb`

## Metrics

| Metric | Value |
|---|---|
| violations | 94 |
| violation_rate | 0.6026 |
| declared_unused_edges | 10 |
| cycles | 2 |
| largest_cycle_size | 2 |
| newman_q | 0.3494 |
| dependency_attraction | 0.1951 |
| complexity_concentration | 9.273 |
| api_boundary_ratio | 0.7709 |
| contract_stability | 1 |
| instability_mean | 0.3029 |
| module_map_coverage | 0.996 |
| graph_precision | scan-verified |
| guarded_violations | 85 |
| cci n50 | 0.6 |
| cci n200 | 0.4 |
| cci months12 | 0.2542 |
| cci per_pr | n/c (no-pr-linkage) |
| isi | 0.35 (n=20, verified 0) |

## Adoption (Study A)

- boundary_decl: manifest
- boundary_enforcement: dedicated-tool
- boundary_ci_blocking: True
- ci_scope: whole-repo
- observability: none
- observability_module_attributed: None
- schema_separation: False
- versioned_contracts: False
- compensation_logic: False

## Invisible channels (counted sites)

- di_config_class_refs: 564
- doctrine_mapping_refs: 214
- twig_template_refs: 46

*Evidence: data/raw/Sylius/ ; map: data/module-maps/*
