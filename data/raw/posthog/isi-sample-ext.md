# ISI sample extension (sample-size sensitivity): posthog

**Unverified LLM ratings.** These labels were produced by an LLM rater applying
`analysis/ISI_Classification_Rulebook.md` (decision tree plus the Section 4
utility-function convention). No author verification was done. They serve only
the sampling-sensitivity check of `analysis/EXTENSION-PLAN.md` E3 and do not
replace the frozen 20-site value in `metrics.json`.

- Pinned SHA: 09130e65b6212bc0a8314741c478ca9924358b3b (workdir HEAD verified against `data/repos.csv`)
- Draw: `scripts/isi_ext_draw_posthog.py`, seed 20261118; two-stage, module pair proportional to its import-site weight over the 6,317-site frame of `import_sites.json`, then one uniform site in the pair; frozen-sample sites and repeats redrawn.
- Stream: `data/raw/posthog/isi_ext_candidates.json` (80 ordered sites). The
  first 60 accepted sites in stream order form the sample; a rejected site is
  replaced by the next unused stream entry.
- Each site was opened in source at the pinned SHA: the referencing code and
  the definition of the referenced target were read before labeling.

## Result

- New sites: 60. Levels: contract 29, model 20, functional 11, intrusive 0.
- ISI (60 new) = 29/60 = **0.4833**
- ISI (frozen 20) = 0.45; ISI (80 combined) = **0.475**; |new - frozen| = 0.0333
- Rejected draws: 0

## Sites

| id | module pair | file:line | snippet | label | decided by | note |
|---|---|---|---|---|---|---|
| 1 | products.tracing -> posthog | products/tracing/backend/routes.py:1 | `from posthog.api.routing import RouterRegistry` | contract | Q4/Q4a | RouterRegistry: registration surface built for products; hides core router internals |
| 2 | posthog -> products.exports | posthog/tasks/exporter.py:14 | `from products.exports.backend.tasks.failure_handler import USER_QUERY_ERRORS, classify_failure_type` | functional | Q2 | core export task reuses the product failure-classification rule (USER_QUERY_ERRORS, classify_failure_type) outside any facade |
| 3 | ee -> posthog | ee/hogai/utils/helpers.py:41 | `from posthog.hogql_queries.ai.team_taxonomy_query_runner import TeamTaxonomyQueryRunner` | functional | Q2 | instantiates and runs a concrete core taxonomy query runner: domain behavior, not a data model or facade |
| 4 | posthog -> products.replay | posthog/temporal/session_replay/session_summary/state.py:12 | `from products.replay.backend.models.session_summaries import ExtraSummaryContext, SingleSessionSummary` | model | Q3 | product Django model SingleSessionSummary (manager call) plus its context dataclass |
| 5 | products.endpoints -> posthog | products/endpoints/backend/logic/strategies.py:33 | `from posthog.clickhouse.query_tagging import Product` | contract | Q4-NO (Section 4 utility) | query-tagging StrEnum value used as an observability tag; domain-free, plain value |
| 6 | products.notifications -> posthog | products/notifications/backend/resolvers.py:24 | `from posthog.models import OrganizationMembership` | model | Q3 | core OrganizationMembership Django model queried directly |
| 7 | products.mcp_analytics -> posthog | products/mcp_analytics/backend/management/commands/seed_mcp_sessions.py:17 | `from posthog.persons_seed import insert_seed_distinct_id, insert_seed_person, update_seed_person` | model | Q4a (mirrors 1:1) | seed helpers whose signatures mirror the persons row columns; consumer fabricates core person records |
| 8 | posthog -> products.signals | posthog/temporal/ai_observability/eval_reports/emit_signal.py:191 | `from products.signals.backend.facade.api import emit_signal` | contract | Q4/Q4a | sibling product facade function emit_signal |
| 9 | ee -> posthog | ee/clickhouse/materialized_columns/columns.py:31 | `from posthog.settings import (` | contract | Q4-NO (Section 4 utility) | settings constants (config values) |
| 10 | posthog -> products.feature_flags | posthog/tasks/scheduled.py:83 | `from products.feature_flags.backend.tasks import (` | functional | Q2 | core beat schedule composes product Celery tasks from backend.tasks, not facade.tasks; sequential degree |
| 11 | products.replay_vision -> posthog | products/replay_vision/backend/temporal/activities/embed_observation.py:20 | `from posthog.api.embedding_worker import emit_embedding_request` | contract | Q4-NO | platform embedding-request emitter called with primitives only |
| 12 | products.conversations -> posthog | products/conversations/backend/api/restore.py:31 | `from posthog.tasks.email import send_conversation_restore_email` | functional | Q2 | product-specific email task lives in core; the restore flow is split across both modules |
| 13 | products.exports -> posthog | products/exports/backend/temporal/subscriptions/insight_snapshot.py:25 | `from posthog.caching.fetch_from_cache import InsightResult, NothingInCacheResult` | model | Q3 | core cache result dataclasses InsightResult / NothingInCacheResult serialized field by field |
| 14 | products.endpoints -> posthog | products/endpoints/backend/insight_transformers.py:17 | `from posthog.schema import HogQLQueryModifiers, HogQLQueryResponse` | contract | Q4/Q4a | generated posthog.schema message models |
| 15 | ee -> posthog | ee/hogai/context/context.py:31 | `from posthog.sync import database_sync_to_async` | contract | Q4-NO (Section 4 utility) | sync-to-async decorator, domain-free |
| 16 | posthog -> products.conversations | posthog/utils.py:720 | `from products.conversations.backend.services.identity import compute_identity_hash` | functional | Q2 | core computes the conversations identity hash with a product-internal service function and the product secret; verification scheme shared across the boundary |
| 17 | products.actions -> posthog | products/actions/backend/api/action.py:26 | `from posthog.api.routing import TeamAndOrgViewSetMixin` | contract | Q4/Q4a | TeamAndOrgViewSetMixin: designed base for team-scoped viewsets (extension point, same shape as the QueryRunner precedent) |
| 18 | posthog -> products.actions | posthog/session_recordings/queries/utils.py:26 | `from products.actions.backend.models.action import Action` | model | Q3 | product Action Django model fetched by core |
| 19 | products.tasks -> posthog | products/tasks/backend/presentation/serializers.py:18 | `from posthog.api.scoped_related_fields import TeamScopedPrimaryKeyRelatedField` | contract | Q4-NO | generic team-scoped serializer field class, framework helper |
| 20 | products.product_analytics -> posthog | products/product_analytics/backend/api/insight.py:2681 | `from posthog.utils import cast_timestamp_or_now` | contract | Q4-NO (Section 4 utility) | timestamp formatting helper |
| 21 | ee -> posthog | ee/hogai/chat_agent/rag/nodes.py:17 | `from posthog.hogql_queries.ai.team_taxonomy_query_runner import TeamTaxonomyQueryRunner` | functional | Q2 | same concrete taxonomy query runner as site 3, different consumer |
| 22 | products.business_knowledge -> posthog | products/business_knowledge/backend/models/knowledge_source.py:3 | `from posthog.models.activity_logging.model_activity import ModelActivityMixin` | model | Q3 | inherits the core abstract model mixin into the product entity (precedent: model-base inheritance) |
| 23 | products.logs -> posthog | products/logs/backend/presentation/views/explain.py:34 | `from posthog.event_usage import report_user_action` | contract | Q4-NO (Section 4 utility) | usage-telemetry helper |
| 24 | products.customer_analytics -> posthog | products/customer_analytics/backend/management/commands/seed_customer_analytics_accounts.py:27 | `from posthog.models import OrganizationMembership, Team, User` | model | Q3 | core OrganizationMembership, Team, User models |
| 25 | products.mcp_analytics -> posthog | products/mcp_analytics/backend/hogql_queries/tool_tables.py:48 | `from posthog.clickhouse.query_tagging import Feature, Product, tags_context` | contract | Q4-NO (Section 4 utility) | query-tagging enums and context manager |
| 26 | products.signals -> posthog | products/signals/backend/management/commands/create_github_app.py:44 | `from posthog.egress.github.transport import github_request` | contract | Q4-NO | egress HTTP transport helper called with primitives |
| 27 | products.web_analytics -> posthog | products/web_analytics/backend/hogql_queries/web_lazy_precompute_common.py:32 | `from posthog.models import Team` | model | Q3 | core Team model |
| 28 | products.signals -> posthog | products/signals/backend/scout_harness/views.py:40 | `from posthog.api.routing import TeamAndOrgViewSetMixin` | contract | Q4/Q4a | TeamAndOrgViewSetMixin extension point |
| 29 | products.slack_app -> posthog | products/slack_app/backend/api.py:24 | `from posthog.event_usage import groups` | contract | Q4-NO (Section 4 utility) | telemetry groups helper |
| 30 | products.demo -> posthog | products/demo/backend/logic/matrix/persons_db_sync.py:27 | `from posthog.models.person.sql import SELECT_PERSON_DISTINCT_ID2S_OF_TEAM, SELECT_PERSONS_OF_TEAM` | model | Q3 | core SQL over its person tables; consumer handles raw rows and column names (read of an operational store reflecting the internal model; Q1 residue on intent) |
| 31 | posthog -> ee | posthog/urls.py:101 | `from ee.urls import (` | contract | Q4 | designed enterprise extension hook: extend_api_router() and urlpatterns behind try/except ImportError |
| 32 | ee -> posthog | ee/hogai/context/survey/context.py:1 | `from posthog.schema import HogQLQuery` | contract | Q4/Q4a | generated posthog.schema model |
| 33 | posthog -> products.tasks | posthog/temporal/ai/slack_app/eval_slack_repo_selection.py:88 | `from products.tasks.backend.facade.repo_selection import (` | contract | Q4/Q4a | product facade module (facade.repo_selection) |
| 34 | products.dashboards -> posthog | products/dashboards/backend/widget_access.py:8 | `from posthog.auth import IDJagAccessTokenAuthentication, OAuthAccessTokenAuthentication, PersonalAPIKeyAuthent` | functional | Q2 | type-switches on core authenticator classes and reads their token internals to extract scopes; scope rule must track core auth mechanisms |
| 35 | products.ai_observability -> posthog | products/ai_observability/backend/api/clustering.py:17 | `from posthog.api.monitoring import monitor` | contract | Q4-NO (Section 4 utility) | API metrics decorator |
| 36 | ee -> posthog | ee/hogai/context/survey/context.py:4 | `from posthog.models import Team, User` | model | Q3 | core Team and User models |
| 37 | products.tasks -> posthog | products/tasks/backend/models.py:39 | `from posthog.models.utils import DeletedMetaFields, UUIDModel` | model | Q3 | core abstract model bases with fields (DeletedMetaFields, UUIDModel) |
| 38 | ee -> posthog | ee/hogai/eval/schema.py:11 | `from posthog.schema import ActorsPropertyTaxonomyResponse, EventTaxonomyItem, TeamTaxonomyItem` | contract | Q4/Q4a | generated posthog.schema models |
| 39 | products.experiments -> posthog | products/experiments/backend/hogql_queries/experiment_metric_values.py:18 | `from posthog.models.team.team import Team` | model | Q3 | core Team model |
| 40 | products.replay_vision -> posthog | products/replay_vision/backend/api/observations.py:23 | `from posthog.api.streaming import sse_streaming_response` | contract | Q4-NO | generic SSE streaming response helper |
| 41 | ee -> posthog | ee/api/integration.py:9 | `from posthog.api.utils import action` | contract | Q4-NO | viewset action decorator, framework helper |
| 42 | posthog -> products.cdp | posthog/plugins/site.py:92 | `from products.cdp.backend.models.plugin import PluginConfig, PluginSourceFile` | model | Q3 | product PluginConfig / PluginSourceFile models queried by core |
| 43 | ee -> posthog | ee/api/integration.py:10 | `from posthog.models.integration import Integration, SlackIntegration, SlackIntegrationError` | model | Q3 | core Integration model queryset plus SlackIntegration wrapper |
| 44 | ee -> posthog | ee/api/vercel/vercel_sso.py:15 | `from posthog.models.organization_integration import OrganizationIntegration` | model | Q3 | core OrganizationIntegration model |
| 45 | posthog -> ee | posthog/api/rest_router.py:23 | `from ee.api.vercel import vercel_installation, vercel_product, vercel_proxy, vercel_resource` | functional | Q2 | core router imports enterprise viewset modules directly and composes them (behavior wiring outside a facade; precedent: frozen site 15) |
| 46 | products.error_tracking -> posthog | products/error_tracking/backend/hogql_queries/error_tracking_breakdowns_query_runner.py:18 | `from posthog.utils import relative_date_parse` | contract | Q4-NO (Section 4 utility) | relative date parser |
| 47 | products.wizard -> posthog | products/wizard/backend/management/commands/clear_wizard_sessions.py:31 | `from posthog.cloud_utils import is_cloud` | contract | Q4-NO (Section 4 utility) | deployment-config predicate |
| 48 | products.alerts -> posthog | products/alerts/backend/models/alert.py:16 | `from posthog.constants import AvailableFeature` | contract | Q4 | AvailableFeature enum: published feature-key constants (precedent: frozen site 8) |
| 49 | products.ai_observability -> posthog | products/ai_observability/backend/api/evaluation_summary.py:31 | `from posthog.hogql_queries.ai.ai_table_resolver import query_ai_events` | functional | Q2 | core AI-events query function taking an AST and a Team: domain behavior outside a facade |
| 50 | products.notebooks -> posthog | products/notebooks/backend/apps.py:17 | `from posthog.models.user import User` | model | Q3 | core User model |
| 51 | products.product_analytics -> posthog | products/product_analytics/backend/api/insight.py:80 | `from posthog.hogql_queries.apply_dashboard_filters import (` | functional | Q2 | dashboard filter merge and priority rules owned by core and applied by the product insight API |
| 52 | products.tasks -> posthog | products/tasks/backend/logic/services/custom_prompt_multi_turn_runner.py:16 | `from posthog.temporal.common.client import async_connect` | contract | Q4-NO | Temporal client connector, infrastructure helper with no arguments |
| 53 | products.marketing_analytics -> posthog | products/marketing_analytics/backend/api.py:20 | `from posthog.api.mixins import validated_request` | contract | Q4-NO | request-validation decorator, framework helper |
| 54 | products.visual_review -> posthog | products/visual_review/backend/presentation/views.py:28 | `from posthog.api.routing import TeamAndOrgViewSetMixin` | contract | Q4/Q4a | TeamAndOrgViewSetMixin extension point |
| 55 | posthog -> products.access_control | posthog/taxonomy/property_definition_api.py:746 | `from products.access_control.backend.property_access_control import get_restricted_property_names` | functional | Q2 | product-owned access predicate imported from a non-facade module gates core behavior (precedent: frozen site 14) |
| 56 | posthog -> ee | posthog/caching/organization_serializer_cache.py:24 | `from ee.models.explicit_team_membership import ExplicitTeamMembership` | model | Q3 | enterprise ExplicitTeamMembership model referenced by core |
| 57 | products.product_analytics -> posthog | products/product_analytics/backend/hogql_queries/paths/paths_query_runner.py:36 | `from posthog.hogql_queries.insights.funnels.utils import funnel_window_interval_unit_to_sql` | contract | Q4-NO | unit-to-SQL-keyword mapping helper, primitive in and out (borderline with Q2: funnel default) |
| 58 | products.tasks -> posthog | products/tasks/backend/temporal/process_task/activities/get_task_processing_context.py:10 | `from posthog.models import Team` | model | Q3 | core Team model |
| 59 | products.data_modeling -> posthog | products/data_modeling/backend/models/github_synced_model.py:3 | `from posthog.models.utils import CreatedMetaFields, UpdatedMetaFields, UUIDModel` | model | Q3 | core abstract model bases with fields |
| 60 | ee -> posthog | ee/hogai/llm_traces_summaries/summarize_traces.py:5 | `from posthog.models.team.team import Team` | model | Q3 | core Team model |

## Rejected draws

None. Every drawn site is a real import statement resolved by the import-graph tool.
