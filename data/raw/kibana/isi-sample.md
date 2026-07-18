# ISI sample: elastic/kibana

- Repo: elastic/kibana
- Clone URL: https://github.com/elastic/kibana.git
- Pinned SHA: e637780dd067ba174b6223065da80671b96c6367
- Clone date: 2026-07-17
- Stage: Phase 3 full evaluation (giant-repo sampling active, protocol step 10)
- Draw: two-stage fixed design, seed 20260718 (+1 for the site stage, see
  scripts/kibana_sampled.py). Frame = module pairs incident to the 20 sampled
  modules (10 most central + 10 stratified random), pair drawn proportional to
  reference-site weight, then one uniform-random non-test site within the pair.
- Sites drawn: 20. Classifier: evaluator agent (LLM first pass per lab AI-use
  controls); every snippet logged below; researcher verification of a 10%
  subsample happens at the FINDINGS stage.
- Levels (Khononov): intrusive (reaches implementation internals) < functional
  (shares/invokes business logic) < model (couples to the counterpart's domain
  model) < contract (integration-specific published interface).
- Ecosystem note: all 20 sites resolve through `@kbn/<pkg>` ids, Kibana's
  enforced public-boundary idiom; classification below distinguishes published
  utility/plugin contracts from shared-domain-model packages.

## Result

ISI = contract-level / total = **17 / 20 = 0.85**
Levels: contract 17, model 3, functional 0, intrusive 0.

| # | src -> dst | site | level |
|---|---|---|---|
| 0 | @kbn/uptime-plugin -> @kbn/i18n | x-pack/solutions/observability/plugins/uptime/common/translations.ts:8 `import { i18n } from '@kbn/i18n';` | contract: published utility API (i18n.translate), root entrypoint |
| 1 | @kbn/search-playground -> @kbn/i18n | x-pack/solutions/search/plugins/search_playground/public/components/query_mode/query_viewer.tsx:19 `import { i18n } from '@kbn/i18n';` | contract: same published utility API |
| 2 | @kbn/uptime-plugin -> @kbn/config-schema | x-pack/solutions/observability/plugins/uptime/server/legacy_uptime/routes/index_state/get_index_status.ts:8 `import { schema } from '@kbn/config-schema';` | contract: validation-schema builder API, root entrypoint |
| 3 | @kbn/data-plugin -> @kbn/es-query | src/platform/plugins/shared/data/common/search/expressions/exists_filter.ts:13 `import { buildFilter, FILTERS } from '@kbn/es-query';` | model: couples to the shared query/filter domain model (Filter shape + FILTERS enum) |
| 4 | @kbn/security-solution-plugin -> @kbn/inference-connectors | x-pack/solutions/security/plugins/security_solution/public/onboarding/.../ai_connector/types.ts:8 `import type { AIConnector } from '@kbn/inference-connectors';` | contract: type-only import of a published integration type |
| 5 | @kbn/infra-plugin -> @kbn/i18n | x-pack/solutions/observability/plugins/infra/public/alerting/common/criterion_preview_chart/criterion_preview_chart.tsx:13 `import { i18n } from '@kbn/i18n';` | contract |
| 6 | @kbn/maintenance-windows-plugin -> @kbn/core | x-pack/platform/plugins/shared/maintenance_windows/server/index.ts:8 `import type { PluginConfigDescriptor, PluginInitializerContext } from '@kbn/core/server';` | contract: core plugin-lifecycle contract types (the DI contract itself) |
| 7 | @kbn/vis-type-timeseries-plugin -> @kbn/i18n | src/platform/plugins/shared/vis_types/timeseries/public/application/components/series_config.js:10 `import { i18n } from '@kbn/i18n';` | contract |
| 8 | @kbn/core-node-server-internal -> @kbn/logging | src/core/packages/node/server-internal/src/node_service.ts:16 `import type { Logger } from '@kbn/logging';` | contract: published Logger interface, type-only |
| 9 | @kbn/field-utils -> @kbn/data-views-plugin | src/platform/packages/shared/kbn-field-utils/src/components/field_icon/index.tsx:11 `import { type DataViewField } from '@kbn/data-views-plugin/common';` | model: couples to the DataView field domain model of another plugin (sanctioned common entry, still model-level knowledge) |
| 10 | @kbn/core-saved-objects-server-internal -> @kbn/logging | src/core/packages/saved-objects/server-internal/src/routes/find.ts:15 `import type { Logger } from '@kbn/logging';` | contract |
| 11 | @kbn/data-visualizer-plugin -> @kbn/i18n | x-pack/platform/plugins/private/data_visualizer/public/application/index_data_visualizer/hooks/esql/use_esql_overall_stats_data.ts:11 `import { i18n } from '@kbn/i18n';` | contract |
| 12 | @kbn/data-plugin -> @kbn/react-kibana-mount | src/platform/plugins/shared/data/public/search/session/sessions_mgmt/components/table/actions/delete_button.tsx:14 `import { toMountPoint } from '@kbn/react-kibana-mount';` | contract: published mounting utility |
| 13 | @kbn/alerting-plugin -> @kbn/es-query | x-pack/platform/plugins/shared/alerting/server/rules_client/common/build_kuery_node_filter.ts:8 `import type { KueryNode } from '@kbn/es-query';` | model: couples to the KQL AST domain model (type-only but model-shaped) |
| 14 | @kbn/telemetry-plugin -> @kbn/core | src/platform/plugins/shared/telemetry/server/routes/telemetry_last_reported.ts:11 `import type { IRouter, SavedObjectsClient } from '@kbn/core/server';` | contract: core service contract interfaces |
| 15 | @kbn/entity-store -> @kbn/core | x-pack/solutions/security/plugins/entity_store/public/components/app.tsx:10 `import type { CoreStart } from '@kbn/core/public';` | contract: core lifecycle contract type |
| 16 | @kbn/enterprise-search-plugin -> @kbn/i18n | x-pack/solutions/search/plugins/enterprise_search/public/applications/enterprise_search_content/components/search_index/pipelines/pipelines_json_configurations.tsx:24 `import { i18n } from '@kbn/i18n';` | contract |
| 17 | @kbn/index-management-plugin -> @kbn/i18n-react | x-pack/platform/plugins/shared/index_management/public/application/sections/home/enrich_policies_list/empty_states/loading_state.tsx:10 `import { FormattedMessage } from '@kbn/i18n-react';` | contract: published React component API |
| 18 | @kbn/security-solution-plugin -> @kbn/securitysolution-es-utils | x-pack/solutions/security/plugins/security_solution/server/lib/timeline/routes/draft_timelines/get_draft_timelines/index.ts:9 `import { transformError } from '@kbn/securitysolution-es-utils';` | contract: published error-adapter utility, root entrypoint |
| 19 | @kbn/monitoring-plugin -> @kbn/i18n-react | x-pack/platform/plugins/private/monitoring/public/components/no_data/no_data.js:28 `import { FormattedMessage } from '@kbn/i18n-react';` | contract |

## Reading

The sample saturates near the contract level: 17/20 sites integrate through
deliberately published package/plugin entrypoints (utility APIs, core plugin
lifecycle contracts, type-only interface imports). The 3 model-level sites all
couple to shared domain-model packages (`@kbn/es-query` twice,
`@kbn/data-views-plugin/common` once): Kibana externalizes its domain models
into named packages, which makes model coupling explicit and boundary-visible
but still model-level in Khononov's terms. No functional or intrusive site was
drawn; deep imports bypassing entrypoints exist in the population (10.6% of
sites repo-wide) but none landed in this seeded sample. The i18n concentration
(7/20) reflects the weight-proportional pair draw: @kbn/i18n is the
highest-fan-in module (441 inbound edges).
