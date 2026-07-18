# elastic/kibana

- Group A | ts-js | 4832329 application LOC | 1230 modules (explicit-config) | squash
- Pinned SHA: `e637780dd067ba174b6223065da80671b96c6367`

## Metrics

| Metric | Value |
|---|---|
| violations | 1 |
| violation_rate | 0.0016 |
| declared_unused_edges | 93 |
| cycles | 3 |
| largest_cycle_size | 368 |
| newman_q | 0.652 |
| dependency_attraction | 0.3585 |
| complexity_concentration | 7.488 |
| api_boundary_ratio | 0.8937 |
| contract_stability | 0.9931 |
| instability_mean | 0.4985 |
| module_map_coverage | 0.97 |
| graph_precision | scan-verified |
| guarded_violations | 0 |
| cci n50 | 0.32 |
| cci n200 | 0.335 |
| cci months12 | 0.3687 |
| cci per_pr | 0.32 |
| isi | 0.85 (n=20, verified 1) |

## Adoption (Study A)

- boundary_decl: manifest
- boundary_enforcement: dedicated-tool
- boundary_ci_blocking: True
- ci_scope: path-filtered
- observability: otel
- observability_module_attributed: True
- schema_separation: True
- versioned_contracts: True
- compensation_logic: False

## Invisible channels (counted sites)

- plugin_di_required_entries: 1463
- plugin_di_optional_entries: 667
- plugin_di_required_bundles: 391
- saved_object_type_registrations: 656
- expression_function_registrations: 174
- ui_actions_trigger_registrations: 35
- embeddable_factory_registrations: 5
- versioned_http_route_sites: 32

## Verdict: modular

Sampled violation rate 1/640 outgoing edges (0.16%; full graph 103/11,827 = 0.87%, 126 of 85,859 sites, concentrated in script files outside the TS project scope): the declared manifest + kbn_references graph is enforced by blocking CI and respected. api_boundary_ratio 0.894, ISI 0.85 (17/20 contract), contract_stability 0.993, newman_q 0.652. Reservations: CCI n50 0.32 (n200 0.335, 12mo 0.369) exceeds the paper's 0.2 default, and the actual graph carries a 368-module SCC (48% pure type-only edges; largest runtime-only SCC 39; the declared graph itself contains a 127-module SCC), so the tooling enforces edge declaration, not acyclicity.

*Evidence: data/raw/kibana/ ; map: data/module-maps/*
