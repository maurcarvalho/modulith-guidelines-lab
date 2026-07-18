# discourse/discourse

- Group B | ruby-rails | 875232 application LOC | 44 modules (explicit-config) | squash
- Pinned SHA: `30d8364f0abba8599fc0b82df0d9017b54d85d21`

## Metrics

| Metric | Value |
|---|---|
| violations | n/c (no-declared-graph) |
| violation_rate | n/c (no-declared-graph) |
| declared_unused_edges | n/c (no-declared-graph) |
| cycles | 1 |
| largest_cycle_size | 15 |
| newman_q | 0.3035 |
| dependency_attraction | 0.8889 |
| complexity_concentration | 25.05 |
| api_boundary_ratio | n/c (no-public-surface-convention) |
| contract_stability | 0.998 |
| instability_mean | 0.8096 |
| module_map_coverage | 0.3763 |
| graph_precision | scan-verified |
| guarded_violations | 27 |
| cci n50 | 0.1 |
| cci n200 | 0.135 |
| cci months12 | 0.1222 |
| cci per_pr | 0.1 |
| isi | 0.5263 (n=19, verified 1) |

## Adoption (Study A)

- boundary_decl: manifest
- boundary_enforcement: none
- boundary_ci_blocking: None
- ci_scope: whole-repo
- observability: none
- observability_module_attributed: None
- schema_separation: True
- versioned_contracts: False
- compensation_logic: False

## Invisible channels (counted sites)

- plugin_api_registrations: 1222
- discourse_plugin_registry: 295
- discourse_event_listeners: 118
- discourse_event_triggers: 185
- site_setting_gated_cross_module: 188
- defined_guarded_cross_module: 57
- ar_class_name_cross_module: 23
- ember_js_imports_plugin_to_core: 3685
- ember_js_imports_cross_plugin: 46
- ember_js_imports_core_to_plugin: 0

## Verdict: partially-modular

The claimed mechanism is real but one-directional: 44 manifest-declared plugins with per-plugin migrations and namespace-hygiene cops, yet 62.4% of mapped source sits in the residual core and every measured plugin depends on it (40/44 Ruby edges, dependency_attraction 0.8889; the other 4 integrate via Ember imports). Coupling quality is mixed: ISI 0.53 (10/19 contract-level; the rest direct AR-model and business-logic use), and a 15-module SCC threads through core because core itself reaches back into 11 plugins (109 sites, mostly defined?-guarded or SiteSetting-gated). Change coupling is low (CCI n50 0.10, n200 0.135, 12mo 0.12, all within the paper's 0.2 default), consistent with plugins being real units of work. plugin.rb declares identity, not dependencies, and no reference checker runs: the Enforcement Gap here is that boundaries are declared and socially maintained but never mechanically enforced.

*Evidence: data/raw/discourse/ ; map: data/module-maps/*
