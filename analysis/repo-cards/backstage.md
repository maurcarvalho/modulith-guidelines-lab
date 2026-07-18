# backstage/backstage

- Group B | ts-js | 326783 application LOC | 229 modules (explicit-config) | merge-commit
- Pinned SHA: `79c1d5836203d1876c6fde9b9a19c517236331d6`

## Metrics

| Metric | Value |
|---|---|
| violations | 100 |
| violation_rate | 0.0616 |
| declared_unused_edges | 114 |
| cycles | 2 |
| largest_cycle_size | 74 |
| newman_q | 0.5898 |
| dependency_attraction | 0.9825 |
| complexity_concentration | 23.29 |
| api_boundary_ratio | 0.9751 |
| contract_stability | 1 |
| instability_mean | 0.7292 |
| module_map_coverage | 1 |
| graph_precision | scan-verified |
| guarded_violations | 100 |
| cci n50 | 0.3 |
| cci n200 | 0.22 |
| cci months12 | 0.2112 |
| cci per_pr | n/c (no-pr-linkage) |
| isi | 0.9 (n=20, verified 0) |

## Adoption (Study A)

- boundary_decl: manifest
- boundary_enforcement: dedicated-tool
- boundary_ci_blocking: True
- ci_scope: affected-only
- observability: otel
- observability_module_attributed: True
- schema_separation: True
- versioned_contracts: True
- compensation_logic: False

## Invisible channels (counted sites)

- api_refs_di: 72
- extension_points: 43
- service_refs_di: 49
- route_refs: 47
- events_service_wiring: 67
- signals_service_wiring: 7
- config_guarded_dynamic_imports: 1
- computed_dynamic_imports: 27
- codegen_template_string_imports: 2

## Verdict: modular

A 229-package plugin platform whose boundary mechanism is the most complete in the TS corpus: manifests declare both units and edges (1,273 prod edges), an in-repo ESLint plugin enforces them CI-blocking, and the measured Enforcement Gap on the policed channel is literally zero (0 undeclared value imports in linted files; the 100 headline violation edges are all waiver-annotated build-time package.json version-pin reads, guarded_violations=100). Structure metrics confirm the design: api_boundary_ratio 0.975, contract_stability 1.0 across v1.52.0->v1.53.0 (715/715 sampled symbols retained), ISI 0.90 with 18/20 sites at contract level, and a production value graph with no cycle larger than 2 (3 of 5 two-cycles are the sanctioned @internal inline channel). The paper's default gates still flag it: CCI n50 0.30 > 0.2 (co-change measured over an unusually fine 229-module partition), dependency attraction 0.98 > 0.8 (0.50 on the production variant; the max is the repo's own CLI referenced by every package's lint config), complexity concentration 23.3 > 3.0 (the design-system package vs a 19.5-export mean), which is threshold-sensitivity evidence, not coupling pathology. Verdict: modular.

*Evidence: data/raw/backstage/ ; map: data/module-maps/*
