# elastic/elasticsearch

- Group A | jvm | 2212673 application LOC | 182 modules (explicit-config) | squash
- Pinned SHA: `1ced785cfb634fcaa70eaf653b82b380a70fd837`

## Metrics

| Metric | Value |
|---|---|
| violations | 278 |
| violation_rate | 0.4212 |
| declared_unused_edges | 83 |
| cycles | 0 |
| largest_cycle_size | 0 |
| newman_q | 0.2886 |
| dependency_attraction | 0.8242 |
| complexity_concentration | 53.8 |
| api_boundary_ratio | 0.9906 |
| contract_stability | 0.9923 |
| instability_mean | 0.8143 |
| module_map_coverage | 1 |
| graph_precision | scan-verified |
| guarded_violations | 132 |
| cci n50 | 0.28 |
| cci n200 | 0.22 |
| cci months12 | 0.263 |
| cci per_pr | 0.2753 |
| isi | 0.4 (n=20, verified 0) |

## Adoption (Study A)

- boundary_decl: other
- boundary_enforcement: structural
- boundary_ci_blocking: True
- ci_scope: whole-repo
- observability: otel
- observability_module_attributed: True
- schema_separation: True
- versioned_contracts: True
- compensation_logic: False

## Invisible channels (counted sites)

- meta_inf_services: 95
- named_writeable_registry_entries: 914
- named_xcontent_registry_entries: 232
- class_forname: 30
- serviceloader_load: 15
- esplugin_extended_plugins: 123

## Verdict: modular

182 build-declared modules with a fully acyclic actual graph (0 SCCs among 660 edges), compiler-enforced JPMS boundaries on the platform core (api_boundary_ratio 0.9906, contract_stability 0.9923), and a raw violation rate of 0.42 that collapses to 3 edges once Gradle api-transitivity is honored: the Enforcement Gap here is transitive classpath leakage, not rogue dependencies. The costs of the hub-and-spoke design are equally measurable: server attracts 150 of 182 modules (dependency_attraction 0.8242, above the 0.8 default), holds a 53.8x public-surface concentration, and CCI sits at 0.22-0.28 across windows, above the paper's 0.2 default.

*Evidence: data/raw/elasticsearch/ ; map: data/module-maps/*
