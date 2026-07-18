# instructure/canvas-lms

- Group B | ruby-rails | 1050747 application LOC | 58 modules (explicit-config) | rebase
- Pinned SHA: `1c9f0bb8013ed69c4f2efe11fd483025469b7e6c`

## Metrics

| Metric | Value |
|---|---|
| violations | 19 |
| violation_rate | 0.2209 |
| declared_unused_edges | 31 |
| cycles | 1 |
| largest_cycle_size | 12 |
| newman_q | 0.036 |
| dependency_attraction | 0.2203 |
| complexity_concentration | 6.815 |
| api_boundary_ratio | n/c (no-public-surface-convention) |
| contract_stability | n/c (no-release-tags) |
| instability_mean | 0.2563 |
| module_map_coverage | 0.105 |
| graph_precision | scan-verified |
| guarded_violations | 1 |
| cci n50 | 0 |
| cci n200 | 0.07 |
| cci months12 | 0.0636 |
| cci per_pr | n/c (no-pr-linkage) |
| isi | 0.55 (n=20, verified 0) |

## Adoption (Study A)

- boundary_decl: gemspec
- boundary_enforcement: structural
- boundary_ci_blocking: True
- ci_scope: path-filtered
- observability: statsd
- observability_module_attributed: False
- schema_separation: False
- versioned_contracts: False
- compensation_logic: False

## Invisible channels (counted sites)

- constantize_const_get_host: 81
- constantize_const_get_gems: 19
- class_name_string_cross_module: 2
- ar_macro_acts_as_list: 21
- ar_macro_has_attachment: 4
- ar_macro_simply_versioned: 12
- ar_macro_broadcast_policy: 64
- ar_macro_suspend_callbacks: 36
- ar_macro_acts_as_url: 1
- ar_macro_add_crumb: 154
- ar_macro_set_policy: 74
- workflow_dsl_blocks: 83
- canvas_plugin_register: 4
- defined_guard_cross_module_sites: 4
- monkey_patch_core_reopens: 80

## Verdict: coupled-monolith

The 58-unit vendored-gem mechanism is real, declared (98 edges), and structurally CI-enforced, but it covers 10.5% of backend files; the residual host holds the other 89.5%, is the graph's only god module (fan-in 13, fan-out 49 vs medians 1/0), and anchors the single 12-member cycle because enforcement is one-directional: gem->gem stays clean (5 undeclared edges) while 13 gem->host edges are structurally undeclarable and violation rate reaches 0.2209. Newman Q of 0.036 on the file graph and canonical CCI of 0.0-0.07 driven by host-only commits say the designed modules sit at the periphery of an unpartitioned core.

*Evidence: data/raw/canvas-lms/ ; map: data/module-maps/*
