# OrchardCMS/OrchardCore

- Group B | dotnet | 325263 application LOC | 95 modules (explicit-config) | squash
- Pinned SHA: `6b7e61a9c552f1e16147d6df13bd2ad360ca5b22`

## Metrics

| Metric | Value |
|---|---|
| violations | 443 |
| violation_rate | 0.8519 |
| declared_unused_edges | 27 |
| cycles | 1 |
| largest_cycle_size | 36 |
| newman_q | 0.5765 |
| dependency_attraction | 0.6316 |
| complexity_concentration | 7.515 |
| api_boundary_ratio | 0.5961 |
| contract_stability | 0.9471 |
| instability_mean | 0.7363 |
| module_map_coverage | 0.8394 |
| graph_precision | scan-verified |
| guarded_violations | 0 |
| cci n50 | 0.42 |
| cci n200 | 0.375 |
| cci months12 | 0.3471 |
| cci per_pr | 0.4 |
| isi | 0.85 (n=20, verified 1) |

## Adoption (Study A)

- boundary_decl: manifest+csproj
- boundary_enforcement: runtime-shell+compiler
- boundary_ci_blocking: True
- ci_scope: whole-repo
- observability: none
- observability_module_attributed: False
- schema_separation: True
- versioned_contracts: False
- compensation_logic: False

## Invisible channels (counted sites)

- manifest_feature_dependency_declarations: 185
- feature_id_string_literals_cross_module_cs: 254
- require_features_attributes: 175
- recipe_json_files_in_modules: 10
- internals_visible_to_total: 10
- internals_visible_to_cross_module: 0
- namespace_squatting_declarations: 27
- mediatr_inprocess_bus_sites: 0

## Verdict: partially-modular

OrchardCore's 95 shell-loaded modules integrate overwhelmingly through published extension points (ISI 0.85 contract-level, zero intrusive sites, zero cross-module InternalsVisibleTo), but the declared manifest graph describes runtime feature activation, not code dependencies: 443 of 520 compile-level module edges (85.2%) have no manifest counterpart, no tool checks that gap, and the actual graph contains one 36-module strongly connected component. Change coupling is high (CCI n50 0.42, twice the 0.2 default) and hub modules concentrate structure (dependency attraction 0.63 on Admin/Navigation, complexity concentration 7.5x on Users).

*Evidence: data/raw/OrchardCore/ ; map: data/module-maps/*
