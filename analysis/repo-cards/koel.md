# koel/koel

- Group C | php | 63083 application LOC | 8 modules (structural) | squash
- Pinned SHA: `81a3ca88d727bbe51ccb4054b2a2ff3a796e19a4`

## Metrics

| Metric | Value |
|---|---|
| violations | n/c (no-declared-graph) |
| violation_rate | n/c (no-declared-graph) |
| declared_unused_edges | n/c (no-declared-graph) |
| cycles | 1 |
| largest_cycle_size | 9 |
| newman_q | 0.1259 |
| dependency_attraction | 0.8889 |
| complexity_concentration | 6.625 |
| api_boundary_ratio | n/c (no-public-surface-convention) |
| contract_stability | 1 |
| instability_mean | 0.4796 |
| module_map_coverage | 0.264 |
| graph_precision | scan-verified |
| guarded_violations | n/c (no-declared-graph) |
| cci n50 | 0.54 |
| cci n200 | 0.325 |
| cci months12 | 0.325 |
| cci per_pr | 0.551 |
| isi | 0.3 (n=20, verified 1) |

## Adoption (Study A)

- boundary_decl: none
- boundary_enforcement: none
- boundary_ci_blocking: None
- ci_scope: path-filtered
- observability: none
- observability_module_attributed: None
- schema_separation: False
- versioned_contracts: False
- compensation_logic: False

## Invisible channels (counted sites)

- di_container_binding_sites: 13
- facade_accessors: 5
- facade_use_sites: 45
- event_listener_map_entries: 8
- event_listener_class_refs: 17
- observed_by_attributes: 9
- morph_map_string_aliases: 6
- config_app_class_refs: 8
- routes_app_class_refs: 166
- eloquent_string_relations: 0

## Verdict: coupled-monolith

All 9 mapped modules form a single strongly connected component; the residual core holds 73.6% of backend files (coverage 0.264), attracts references from all 8 named modules (dependency attraction 0.889), and concentrates 6.6x the average symbol surface. newman_q 0.126 on 2,381 file-level edges, CCI n50 0.54 (per-PR 0.551) against the paper's 0.2 default, and ISI 0.30 against the 0.8 default. Factual description of measured structure for a group C control; the named modules are emergent islands (Subsonic API, external integrations), not designed boundaries.

*Evidence: data/raw/koel/ ; map: data/module-maps/*
