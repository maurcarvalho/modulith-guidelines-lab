# zulip/zulip

- Group B | python | 318308 application LOC | 5 modules (explicit-config) | rebase
- Pinned SHA: `7b3d58146f52c752c5d8cde3bd4e9ed0cd6daed0`

## Metrics

| Metric | Value |
|---|---|
| violations | n/c (no-declared-graph) |
| violation_rate | n/c (no-declared-graph) |
| declared_unused_edges | n/c (no-declared-graph) |
| cycles | 1 |
| largest_cycle_size | 5 |
| newman_q | 0.0673 |
| dependency_attraction | 0.6667 |
| complexity_concentration | 5.447 |
| api_boundary_ratio | n/c (no-public-surface-convention) |
| contract_stability | 1 |
| instability_mean | 0.499 |
| module_map_coverage | 0.1044 |
| graph_precision | tool-resolved |
| guarded_violations | n/c (no-declared-graph) |
| cci n50 | 0 |
| cci n200 | 0.025 |
| cci months12 | 0.0525 |
| cci per_pr | n/c (no-pr-linkage) |
| isi | 0 (n=20, verified 1) |

## Adoption (Study A)

- boundary_decl: other
- boundary_enforcement: none
- boundary_ci_blocking: None
- ci_scope: whole-repo
- observability: other
- observability_module_attributed: False
- schema_separation: True
- versioned_contracts: False
- compensation_logic: False

## Invisible channels (counted sites)

- zilencer_enabled_guard_sites: 47
- corporate_enabled_guard_sites: 47
- billing_enabled_guard_sites: 67
- cross_app_string_fk: 0
- cross_app_relational_fields_class_based: 13
- apps_get_model_nonmigration: 0
- importlib_import_module_or_import_string: 10
- django_receiver_sites: 3
- signal_connect_sites: 19
- queue_worker_assign_queue_sites: 17
- queue_json_publish_sites: 70
- settings_dotted_path_string_refs: 50

## Verdict: coupled-monolith

The declared app mechanism covers 10.4% of backend files; the other ~90% is one residual app whose claimed internal factoring is invisible to any boundary mechanism. Five of six partition nodes form a single strongly connected component, newman_q on the file graph is 0.067, ISI is 0.0 (6 model, 11 functional, 3 intrusive of 20 sites, zero contract), and the coverage-conditioned CCI shows 26.5-33.7% of boundary-exercising commits crossing modules against the paper's 0.2 default. The one real discipline is runtime optionality: 31 of 36 core-to-corporate/zilencer import sites are settings-flag guarded, but analytics and confirmation are hard bidirectional dependencies of the core.

*Evidence: data/raw/zulip/ ; map: data/module-maps/*
