# magento/magento2

- Group B | php | 1107132 application LOC | 222 modules (explicit-config) | merge-commit
- Pinned SHA: `515d3dd3f21d961885d965a4dbea36c818ef0779`

## Metrics

| Metric | Value |
|---|---|
| violations | 20 |
| violation_rate | 0.0214 |
| declared_unused_edges | 208 |
| cycles | 2 |
| largest_cycle_size | 48 |
| newman_q | 0.1463 |
| dependency_attraction | 0.518 |
| complexity_concentration | 35.14 |
| api_boundary_ratio | 0.2194 |
| contract_stability | 1 |
| instability_mean | 0.7326 |
| module_map_coverage | 0.8016 |
| graph_precision | scan-verified |
| guarded_violations | 20 |
| cci n50 | 0.18 |
| cci n200 | 0.14 |
| cci months12 | 0.1912 |
| cci per_pr | n/c (no-pr-linkage) |
| isi | 0.45 (n=20, verified 0) |

## Adoption (Study A)

- boundary_decl: manifest
- boundary_enforcement: dedicated-tool
- boundary_ci_blocking: False
- ci_scope: path-filtered
- observability: other
- observability_module_attributed: False
- schema_separation: True
- versioned_contracts: True
- compensation_logic: False

## Invisible channels (counted sites)

- di_xml_cross_module_type_refs: 1247
- di_xml_plugins_total: 604
- events_xml_cross_module_observers: 11
- layout_xml_cross_module_class_refs: 646
- webapi_xml_cross_module_service_refs: 0
- graphql_cross_module_resolver_refs: 0
- fqcn_inline_sites_cross_module: 12276

*Evidence: data/raw/magento2/ ; map: data/module-maps/*
