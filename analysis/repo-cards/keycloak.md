# keycloak/keycloak

- Group B | jvm | 488475 application LOC | 19 modules (explicit-config) | mixed
- Pinned SHA: `33695405ea86a5741dbe07f406b10a02aacb5a4b`

## Metrics

| Metric | Value |
|---|---|
| violations | 14 |
| violation_rate | 0.1892 |
| declared_unused_edges | 14 |
| cycles | 1 |
| largest_cycle_size | 4 |
| newman_q | 0.2253 |
| dependency_attraction | 0.8947 |
| complexity_concentration | 5.903 |
| api_boundary_ratio | 0.9732 |
| contract_stability | 0.9644 |
| instability_mean | 0.6358 |
| module_map_coverage | 1 |
| graph_precision | scan-verified |
| guarded_violations | 0 |
| cci n50 | 0.36 |
| cci n200 | 0.385 |
| cci months12 | 0.3486 |
| cci per_pr | 0.36 |
| isi | 0.45 (n=20, verified 0) |

## Adoption (Study A)

- boundary_decl: other
- boundary_enforcement: structural
- boundary_ci_blocking: True
- ci_scope: path-filtered
- observability: otel
- observability_module_attributed: False
- schema_separation: False
- versioned_contracts: False
- compensation_logic: True

## Invisible channels (counted sites)

- meta_inf_services_files: 219
- meta_inf_services_registration_lines: 832
- meta_inf_services_module_edges: 25
- getprovider_sites: 973
- getprovider_two_arg_sites: 169
- getprovider_string_literal_id_sites: 9
- class_forname_sites: 13
- serviceloader_load_sites: 9
- freemarker_templates: 123
- quarkus_buildstep_sites: 30
- jpa_entity_annotations: 74
- protostream_prototypeid_sites: 79

## Verdict: partially-modular

The Maven+SPI mechanism is real and structurally CI-enforced: 74 declared vs 74 actual edges, zero transitive-closure violations, 97.3% of 19,616 cross-module sites hitting the declared contract tier, and contract stability 0.9644 across the two latest minors. But the partition is a hub-and-spoke shared kernel, not a set of independent domains: dependency_attraction 0.8947 (common feeds 17 of 19 modules), six god modules including the 1,528-public-type services monolith module, CCI 0.35-0.39 in every window (well above the paper's 0.2 default), and an ISI of 0.45 whose other half is uniformly shared-domain-model coupling.

*Evidence: data/raw/keycloak/ ; map: data/module-maps/*
