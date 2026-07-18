# shopware/shopware

- Group B | php | 741464 application LOC | 12 modules (explicit-config) | squash
- Pinned SHA: `c3c746c98dd61c81d43977866d6c3ed77521184c`

## Metrics

| Metric | Value |
|---|---|
| violations | 63 |
| violation_rate | 0.75 |
| declared_unused_edges | 0 |
| cycles | 1 |
| largest_cycle_size | 12 |
| newman_q | 0.1393 |
| dependency_attraction | 0.9231 |
| complexity_concentration | 3.497 |
| api_boundary_ratio | 0.7396 |
| contract_stability | 1 |
| instability_mean | 0.5629 |
| module_map_coverage | 0.9051 |
| graph_precision | scan-verified |
| guarded_violations | 1 |
| cci n50 | 0.3 |
| cci n200 | 0.3 |
| cci months12 | 0.2507 |
| cci per_pr | 0.3 |
| isi | 0.9 (n=20, verified 0) |

## Adoption (Study A)

- boundary_decl: other
- boundary_enforcement: dedicated-tool
- boundary_ci_blocking: True
- ci_scope: path-filtered
- observability: other
- observability_module_attributed: False
- schema_separation: False
- versioned_contracts: False
- compensation_logic: True

## Invisible channels (counted sites)

- di_xml_cross_module_class_refs: 552
- di_xml_shopware_class_refs_total: 3036
- php_string_fqcn_cross_module: 22
- event_subscriber_classes: 204
- dal_repository_string_ids_php: 158
- dal_repository_string_ids_xml: 421
- twig_sw_extends: 73
- admin_js_module_register: 69

## Verdict: partially-modular

The bundle tier behaves like a designed boundary: 3 declared edges all used, contract stability 1.0 across minors, ABR 0.74 against an enforced @internal convention, ISI 0.90 contract-level. But the declared graph covers only the 4-package tier; the 9 Core domain bundles exchange 55 undeclared edges, every module leans on Core.Framework (dependency attraction 0.92, complexity concentration 3.5), 12 of 13 modules sit in one SCC, and CCI is 0.25-0.30, above the paper's 0.2 default. Even the enforced tier leaks: 8 explicitly forbidden Core->satellite edges survive behind 13 inline @phpstan-ignore suppressions, a measured escape-hatch enforcement gap.

*Evidence: data/raw/shopware/ ; map: data/module-maps/*
