# apache/ofbiz-framework

- Group B | jvm | 568872 application LOC | 32 modules (explicit-config) | mixed
- Pinned SHA: `2bc6eefafc91857d2de72c968e1b197790f5451d`

## Metrics

| Metric | Value |
|---|---|
| violations | n/c (no-declared-graph) |
| violation_rate | n/c (no-declared-graph) |
| declared_unused_edges | n/c (no-declared-graph) |
| cycles | 2 |
| largest_cycle_size | 10 |
| newman_q | 0.119 |
| dependency_attraction | 0.9615 |
| complexity_concentration | 4.097 |
| api_boundary_ratio | n/c (no-public-surface-convention) |
| contract_stability | 0.9627 |
| instability_mean | 0.6501 |
| module_map_coverage | 0.987 |
| graph_precision | scan-verified |
| guarded_violations | n/c (no-declared-graph) |
| cci n50 | 0.24 |
| cci n200 | 0.24 |
| cci months12 | 0.2366 |
| cci per_pr | n/c (no-pr-linkage) |
| isi | 0.3 (n=20, verified 0) |

## Adoption (Study A)

- boundary_decl: manifest
- boundary_enforcement: none
- boundary_ci_blocking: None
- ci_scope: whole-repo
- observability: other
- observability_module_attributed: False
- schema_separation: False
- versioned_contracts: False
- compensation_logic: False

## Invisible channels (counted sites)

- service_dispatch_code: 1475
- service_ref_xml: 3630
- controller_service_event: 1587
- entity_ref_code: 2294
- entity_ref_xml: 4956
- component_url: 6909
- controller_request_maps: 3244

## Verdict: coupled-monolith

The 32-component manifest system declares identity but zero dependencies and nothing enforces boundaries (one merged Gradle sourceSet). The measured graph is hub-and-cycle shaped: 15 of the 25 import-visible named components sit inside two SCCs (a 10-member framework cycle and the accounting-marketing-order-party-product domain cycle), Newman Q is 0.119, and 'base' is imported by 25/26 modules (attraction 0.96; 0.78 under the all-32 denominator). CCI is 0.24 (n50/n200) against the paper's 0.2 gate, ISI 0.30 against 0.8, and the dominant coupling channel is the shared data model: 4,868 cross-component entity references in XML plus 1,943 in code, mostly into the centralized datamodel component.

*Evidence: data/raw/ofbiz-framework/ ; map: data/module-maps/*
