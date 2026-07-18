# ietf-tools/datatracker

- Group C | python | 125143 application LOC | 33 modules (explicit-config) | squash
- Pinned SHA: `a828b395dd0c275ae2b1e9ab6ac4e0343f7708d0`

## Metrics

| Metric | Value |
|---|---|
| violations | n/c (no-declared-graph) |
| violation_rate | n/c (no-declared-graph) |
| declared_unused_edges | n/c (no-declared-graph) |
| cycles | 1 |
| largest_cycle_size | 24 |
| newman_q | 0.2005 |
| dependency_attraction | 0.9118 |
| complexity_concentration | 8.011 |
| api_boundary_ratio | n/c (no-public-surface-convention) |
| contract_stability | 1 |
| instability_mean | 0.6671 |
| module_map_coverage | 0.9481 |
| graph_precision | tool-resolved |
| guarded_violations | 0 |
| cci n50 | 0.2 |
| cci n200 | 0.185 |
| cci months12 | 0.2025 |
| cci per_pr | 0.2 |
| isi | 0.4 (n=20, verified 1) |

## Adoption (Study A)

- boundary_decl: other
- boundary_enforcement: none
- boundary_ci_blocking: None
- ci_scope: path-filtered
- observability: otel
- observability_module_attributed: False
- schema_separation: True
- versioned_contracts: False
- compensation_logic: False

## Invisible channels (counted sites)

- string_fk_cross_app: 10
- string_fk_total: 51
- apps_get_model_runtime: 1
- importlib_import_module_runtime: 3
- django_signal_wiring_sites: 6
- celery_shared_task_defs: 47
- dbtemplate_db_path_dispatch_sites: 21
- mailtrigger_slug_dispatch_sites: 121
- settings_dotted_string_refs: 49

## Verdict: coupled-monolith

Factual description of measured structure (group C control): the native Django app partition is near-total (33 named apps, coverage 0.948), but the measured graph over it is dense and entangled: 240 directed edges over 34 nodes, a single SCC containing 24 modules (every domain app; only small leaf apps like status, redirects, and the four secr-* apps stay out), dependency_attraction 0.9118 (utils is imported by 31 of 33 other modules and itself imports doc back), and newman_q 0.2005 on 466 files. Coupling quality matches: ISI 0.40 (8/20 contract, and every domain-to-domain sampled site is model- or functional-level), with 121 mailtrigger slug-dispatch and 21 dbtemplate path-dispatch sites riding invisibly on top. Change coupling sits exactly at the paper's boundary: CCI n50 0.20, n200 0.185, 12mo 0.2025. Nothing declares or checks inter-app edges (no import-linter, no boundary CI), which is expected for this control: high-coverage native units without enforcement, and the full-partition metrics are meaningful precisely because coverage is high.

*Evidence: data/raw/datatracker/ ; map: data/module-maps/*
