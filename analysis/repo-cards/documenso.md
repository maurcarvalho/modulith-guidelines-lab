# documenso/documenso

- Group B | ts-js | 166968 application LOC | 11 modules (explicit-config) | squash
- Pinned SHA: `40472bc26c1a78f4c77507e967253a0b2a68d3e7`

## Metrics

| Metric | Value |
|---|---|
| violations | 19 |
| violation_rate | 0.4872 |
| declared_unused_edges | 0 |
| cycles | 1 |
| largest_cycle_size | 10 |
| newman_q | 0.2059 |
| dependency_attraction | 0.8182 |
| complexity_concentration | 6.384 |
| api_boundary_ratio | 0.0738 |
| contract_stability | 0.9975 |
| instability_mean | 0.5406 |
| module_map_coverage | 1 |
| graph_precision | tool-resolved |
| guarded_violations | 0 |
| cci n50 | 0.38 |
| cci n200 | 0.425 |
| cci months12 | 0.3868 |
| cci per_pr | 0.38 |
| isi | 0.15 (n=20, verified 0) |

## Adoption (Study A)

- boundary_decl: manifest
- boundary_enforcement: none
- boundary_ci_blocking: None
- ci_scope: whole-repo
- observability: other
- observability_module_attributed: False
- schema_separation: False
- versioned_contracts: True
- compensation_logic: False

## Invisible channels (counted sites)

- job_registry_definitions: 30
- job_trigger_sites: 46
- webhook_event_reference_sites: 86
- trpc_procedures: 272
- trpc_subrouters: 15

## Verdict: partially-modular

Module identity is genuinely declared (16 workspace packages, 11 product modules, coverage 1.0) and the declared graph is fully used (0 unused edges), but nothing enforces it: 19 of 39 actual edges (48.7%) are undeclared imports that resolve only through npm hoisting, and 10 of 11 modules form one strongly connected component (upward package->app type imports included). CCI 0.38-0.43 is roughly double the paper's 0.2 default, dependency attraction 0.82 sits at the threshold (lib: fan-in 9 of a possible 10), and ISI 0.15 with api_boundary_ratio 0.07 shows integration happens by deep imports into module internals and the shared Prisma model, not through contracts. Contract stability 0.9975 across v2.14.0->v2.15.0 is the one strong pass.

*Evidence: data/raw/documenso/ ; map: data/module-maps/*
