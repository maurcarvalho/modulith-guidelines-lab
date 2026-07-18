# home-assistant/core

- Group A | python | 1100324 application LOC | 1355 modules (explicit-config) | squash
- Pinned SHA: `57c3b9fc31a609ae1d4028f412b127fd492d6e49`

## Metrics

| Metric | Value |
|---|---|
| violations | 4022 |
| violation_rate | 0.897 |
| declared_unused_edges | 179 |
| cycles | 3 |
| largest_cycle_size | 70 |
| newman_q | 0.2039 |
| dependency_attraction | 0.5675 |
| complexity_concentration | 2.798 |
| api_boundary_ratio | n/c (no-public-surface-convention) |
| contract_stability | 0.9983 |
| instability_mean | 0.932 |
| module_map_coverage | 0.98 |
| graph_precision | tool-resolved |
| guarded_violations | 4022 |
| cci n50 | 0.16 |
| cci n200 | 0.075 |
| cci months12 | 0.0932 |
| cci per_pr | 0.16 |
| isi | 0.85 (n=20, verified 1) |

## Adoption (Study A)

- boundary_decl: manifest
- boundary_enforcement: structural
- boundary_ci_blocking: True
- ci_scope: affected-only
- observability: prometheus
- observability_module_attributed: True
- schema_separation: True
- versioned_contracts: False
- compensation_logic: False

## Invisible channels (counted sites)

- hass_data_registry_access: 1902
- event_bus_fire: 168
- service_call_sites: 243
- platform_forward_entry_setups: 873
- dynamic_integration_import: 53
- dispatcher_signals: 1534

## Verdict: partially-modular

Change coupling is excellent (CCI 0.16/0.075/0.093 at n50/n200/12mo, well under the 0.2 default) and sampled ISI is 0.85 (17/20 contract-level), dependency attraction 0.5675 and contract stability 0.9983 all pass the paper's gates. But the declared boundary system covers only 10.3% of the actual import structure: 4,022 of 4,484 cross-integration edges (89.7%) are absent from manifests, every one sanctioned by hassfest's own 75-domain blanket allow-list, platform-file idiom, or grandfather list, and the enforced-acyclic declared graph coexists with a 70-integration cycle in actual imports (newman_q 0.204). The manifest mechanism governs setup ordering and hassfest makes it blocking, but the import-boundary discipline it appears to promise is institutionally waived for the platform core.

*Evidence: data/raw/home-assistant/ ; map: data/module-maps/*
