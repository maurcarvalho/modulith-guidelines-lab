# vendure-ecommerce/vendure

- Group B | ts-js | 239191 application LOC | 11 modules (explicit-config) | mixed
- Pinned SHA: `461da1a56a5cf701649fd74d324cec530cad4efb`

## Metrics

| Metric | Value |
|---|---|
| violations | 0 |
| violation_rate | 0 |
| declared_unused_edges | 2 |
| cycles | 0 |
| largest_cycle_size | 0 |
| newman_q | 0.6378 |
| dependency_attraction | 0.8182 |
| complexity_concentration | 6.298 |
| api_boundary_ratio | 0.9983 |
| contract_stability | 1 |
| instability_mean | 0.8283 |
| module_map_coverage | 0.922 |
| graph_precision | tool-resolved |
| guarded_violations | 0 |
| cci n50 | 0.16 |
| cci n200 | 0.125 |
| cci months12 | 0.1072 |
| cci per_pr | 0.1633 |
| isi | 0.65 (n=20, verified 1) |

## Adoption (Study A)

- boundary_decl: manifest
- boundary_enforcement: structural
- boundary_ci_blocking: True
- ci_scope: path-filtered
- observability: otel
- observability_module_attributed: False
- schema_separation: False
- versioned_contracts: False
- compensation_logic: False

## Invisible channels (counted sites)

- eventbus_publish_sites: 165
- eventbus_oftype_subscription_sites: 18
- eventbus_blocking_handler_registrations: 2
- vendure_plugin_decorator_wirings: 19
- nestjs_di_inject_token_sites: 10
- nestjs_di_provider_token_sites: 17
- graphql_sdl_api_extensions: 5
- graphql_sdl_template_files: 7
- admin_ui_compiled_app_serving_paths: 1

## Verdict: modular

All 17 observed inter-package edges are inside the 19 declared manifest edges (violations 0, cycles 0); ABR 0.9983 (single leak: telemetry-plugin deep-dist import of core's instrument-decorator, which the release-time check-imports.ts guard would not catch since it only matches /src). CCI 0.16/0.125/0.107 sits under the paper's 0.2 default in every window, contract stability across v3.6.0->v3.7.0 is 1.0 (4895/4895 exports retained). Dependency attraction 9/11=0.82 marginally exceeds the 0.8 default because the topology is a deliberate hub-and-spoke commerce kernel (common fan-in 9, core fan-in 8); ISI 0.65 falls below the 0.8 gate only under the conservative convention that shared utility-function imports are functional, not contract, coupling.

*Evidence: data/raw/vendure/ ; map: data/module-maps/*
