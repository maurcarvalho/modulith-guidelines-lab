# solidusio/solidus

- Group B | ruby-rails | 67218 application LOC | 7 modules (explicit-config) | merge-commit
- Pinned SHA: `d4463ad0109036caf507624ad521dd9879406bd9`

## Metrics

| Metric | Value |
|---|---|
| violations | 11 |
| violation_rate | 0.5789 |
| declared_unused_edges | 1 |
| cycles | 1 |
| largest_cycle_size | 5 |
| newman_q | 0.3574 |
| dependency_attraction | 0.8571 |
| complexity_concentration | 3.078 |
| api_boundary_ratio | n/c (no-public-surface-convention) |
| contract_stability | 0.9989 |
| instability_mean | 0.581 |
| module_map_coverage | 0.915 |
| graph_precision | scan-verified |
| guarded_violations | 10 |
| cci n50 | 0.1 |
| cci n200 | 0.13 |
| cci months12 | 0.1104 |
| cci per_pr | n/c (no-pr-linkage) |
| isi | 0.1 (n=20, verified 0) |

## Adoption (Study A)

- boundary_decl: gemspec
- boundary_enforcement: structural
- boundary_ci_blocking: True
- ci_scope: whole-repo
- observability: none
- observability_module_attributed: None
- schema_separation: True
- versioned_contracts: False
- compensation_logic: False

## Invisible channels (counted sites)

- cross_module_string_constant_sites: 47
- class_name_string_associations: 169
- class_name_attribute_di_points: 63
- constantize_sites: 21
- bus_publish_sites: 11
- bus_subscriber_registrations: 3
- engine_initializers: 34
- prepend_patch_sites: 32
- deface_overrides: 0

## Verdict: partially-modular

The declared 9-edge gem graph is real and CI-enforced structurally (per-gem isolated bundles and test apps, blocking on every PR), change coupling is low (CCI 0.10 at N=50, 0.13 at N=200, 0.11 over 12 months, all under the 0.2 default), and the released surface is stable (contract_stability 0.9989). But the boundaries are permeable by design where enforcement cannot see: 11 of 19 actual edges (58%) are undeclared, 10 of them guarded optional integrations that close a 5-module cycle, core attracts 6 of 7 modules (dependency_attraction 0.86, over the 0.8 gate) and holds 3.1x the average surface (complexity_concentration 3.08, at the 3.0 gate), and ISI is 0.10 against a 0.8 gate: integration is overwhelmingly direct sharing of core's ActiveRecord domain model, with newman_q 0.36 on the file graph.

*Evidence: data/raw/solidus/ ; map: data/module-maps/*
