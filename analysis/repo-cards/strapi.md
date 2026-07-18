# strapi/strapi

- Group B | ts-js | 237643 application LOC | 37 modules (explicit-config) | squash
- Pinned SHA: `878314aff3a80bfd0671ab10875193bf4def82ca`

## Metrics

| Metric | Value |
|---|---|
| violations | 3 |
| violation_rate | 0.0316 |
| declared_unused_edges | 11 |
| cycles | 0 |
| largest_cycle_size | 0 |
| newman_q | 0.7376 |
| dependency_attraction | 0.5946 |
| complexity_concentration | 14.33 |
| api_boundary_ratio | 0.9993 |
| contract_stability | 1 |
| instability_mean | 0.6477 |
| module_map_coverage | 1 |
| graph_precision | tool-resolved |
| guarded_violations | 0 |
| cci n50 | 0.38 |
| cci n200 | 0.34 |
| cci months12 | 0.3818 |
| cci per_pr | 0.38 |
| isi | 0.8 (n=20, verified 1) |

## Adoption (Study A)

- boundary_decl: manifest
- boundary_enforcement: dedicated-tool
- boundary_ci_blocking: True
- ci_scope: affected-only
- observability: other
- observability_module_attributed: False
- schema_separation: True
- versioned_contracts: False
- compensation_logic: False

## Invisible channels (counted sites)

- uid_plugin: 492
- uid_api: 38
- uid_admin: 640
- uid_global: 0
- registry_service: 79
- registry_plugin: 202
- registry_controller: 3
- registry_getService: 679
- eventhub_emit: 48
- eventhub_listen: 8
- hooks_register: 3
- admin_inject: 5
- admin_getplugin: 12

## Verdict: partially-modular

The declared boundary mechanism works: 95 actual edges vs 103 declared, violation rate 0.0316 (3 edges, 2 of them type-only), zero cycles, api_boundary_ratio 0.9993, newman_q 0.7376, ISI 0.80 at the paper default, contract stability 1.0. The evolution side contradicts the structure: CCI is 0.38/0.34/0.38 (n50/n200/12mo) against the 0.2 default and stays at 0.33-0.36 even after removing lerna release bumps, and complexity concentrates 14.3x in the admin plugin-SDK hub with 8 of 37 modules flagged as hubs by the god-module rule; the packages change together far more often than their clean import graph suggests, consistent with the 963 registry-lookup and 1170 UID string sites the static graph cannot see.

*Evidence: data/raw/strapi/ ; map: data/module-maps/*
