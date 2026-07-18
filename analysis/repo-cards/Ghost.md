# TryGhost/Ghost

- Group B | ts-js | 369134 application LOC | 33 modules (explicit-config) | squash
- Pinned SHA: `6e15b9d5bcceffcfef78e488f30692ce370ba928`

## Metrics

| Metric | Value |
|---|---|
| violations | 0 |
| violation_rate | 0 |
| declared_unused_edges | 5 |
| cycles | 0 |
| largest_cycle_size | 0 |
| newman_q | 0.6792 |
| dependency_attraction | 0.1765 |
| complexity_concentration | 18.51 |
| api_boundary_ratio | 0.9981 |
| contract_stability | 0.9853 |
| instability_mean | 0.3869 |
| module_map_coverage | 0.6278 |
| graph_precision | scan-verified |
| guarded_violations | 0 |
| cci n50 | 0.54 |
| cci n200 | 0.345 |
| cci months12 | 0.22 |
| cci per_pr | 0.54 |
| isi | 0.85 (n=20, verified 0) |

## Adoption (Study A)

- boundary_decl: dep-cruiser
- boundary_enforcement: dedicated-tool
- boundary_ci_blocking: True
- ci_scope: affected-only
- observability: prometheus
- observability_module_attributed: False
- schema_separation: False
- versioned_contracts: True
- compensation_logic: True

## Invisible channels (counted sites)

- domain_events_dispatch_sites: 34
- server_events_bus_requiring_files: 26
- server_events_bus_emit_sites: 11
- adapter_manager_getAdapter_sites: 18
- ember_service_injection_sites: 482
- ember_owner_lookup_sites: 4
- url_dynamic_import_sites: 4
- ghost_head_script_injection_sites: 5
- adminx_react_mount_sites: 1

*Evidence: data/raw/Ghost/ ; map: data/module-maps/*
