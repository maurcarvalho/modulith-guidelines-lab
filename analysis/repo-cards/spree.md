# spree/spree

- Group B | ruby-rails | 136998 application LOC | 5 modules (explicit-config) | mixed
- Pinned SHA: `3b2a8625f1009f9ff9d12468c039702bf2697baf`

## Metrics

| Metric | Value |
|---|---|
| violations | 4 |
| violation_rate | 0.4444 |
| declared_unused_edges | 2 |
| cycles | 1 |
| largest_cycle_size | 4 |
| newman_q | 0.1964 |
| dependency_attraction | 0.8 |
| complexity_concentration | 3.048 |
| api_boundary_ratio | n/c (no-public-surface-convention) |
| contract_stability | 0.9836 |
| instability_mean | 0.569 |
| module_map_coverage | 0.997 |
| graph_precision | scan-verified |
| guarded_violations | 3 |
| cci n50 | 0.54 |
| cci n200 | 0.44 |
| cci months12 | 0.3752 |
| cci per_pr | 0.3742 |
| isi | 0.7 (n=20, verified 0) |

## Adoption (Study A)

- boundary_decl: gemspec
- boundary_enforcement: structural
- boundary_ci_blocking: True
- ci_scope: path-filtered
- observability: none
- observability_module_attributed: None
- schema_separation: False
- versioned_contracts: False
- compensation_logic: False

## Invisible channels (counted sites)

- class_name_string: 355
- constantize_const_get: 54
- di_container_spree_dependencies: 85
- rails_config_spree_registry: 82
- events_publish: 7
- events_subscribe: 8
- webhook_emit: 19

## Verdict: partially-modular

The declared engine graph is real and structurally enforced (per-gem CI with isolated Gemfiles, blocking on PRs), and 3 of the 4 undeclared edges are guarded optional back-edges from core (safe_constantize/defined?/rescue idioms) that create the only cycle (4-module SCC). But the system is core-centric: dependency_attraction 0.8 sits exactly at the paper default, admin->core alone carries 2,422 reference sites, newman_q is 0.1964 on the file graph, ISI 0.70 is below the 0.8 default with 6/20 sampled sites coupling directly to core's ActiveRecord models, and CCI is far above the 0.2 default (n50 0.54, n200 0.44, months12 0.375): boundaries exist and are respected in the declared direction, while change behavior and model coupling remain monolithic.

*Evidence: data/raw/spree/ ; map: data/module-maps/*
