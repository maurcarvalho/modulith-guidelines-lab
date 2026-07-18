# ISI sample: PostHog/posthog

- Repo: PostHog/posthog
- Clone URL: https://github.com/PostHog/posthog.git
- Pinned SHA: 09130e65b6212bc0a8314741c478ca9924358b3b
- Clone date: 2026-07-17
- Design: fixed two-stage draw (protocol step 9): module pairs drawn with
  probability proportional to their cross-module import-site weight, then one
  uniform-random non-test site within the drawn pair; duplicates redrawn.
  Seed 20260718 (scripts/posthog_metrics.py; site universe =
  data/raw/posthog/import_sites.json, 6,317 grimp-resolved cross-named-module
  import sites, tests/evals/migrations excluded upstream).
- Classification: Khononov four levels (contract / model / functional /
  intrusive), LLM first pass by the evaluator agent; every site re-read in
  source before classification; researcher verification pending at FINDINGS
  stage (verified_share 0.0). Repo-specific convention applied: a target
  inside `products.<name>.backend.facade.*`, the generated `posthog/schema.py`
  contract, or a documented designed extension point counts as contract; a
  Django model class as model; behavior/utility invocation outside the facade
  as functional; no site reached private implementation state (intrusive: 0).

## Result

ISI = contract / total = **7 / 20 = 0.35** (paper default >= 0.8).
Levels: contract 7, model 9, functional 4, intrusive 0.
Dominant pattern: shared-core model coupling; the `posthog` core's Django
models (Team above all) are imported directly by products, the sanctioned
integration style for core entities.

## Sites

1. `products.web_analytics.backend.api.heatmaps_api:45` -> products.cohorts
   `from products.cohorts.backend.models.cohort import Cohort`
   **model** — imports a sibling product's Django model class directly (not via
   the cohorts facade).
2. `products.tracing.backend.models:5` -> posthog
   `from posthog.models.scoping.root_mixin import TeamScopedRootMixin`
   **model** — inherits the core's abstract team-scoped model base; shared
   model machinery (documented for reuse, but couples schema semantics).
3. `products.cohorts.backend.models.dependencies:16` -> posthog
   `from posthog.models.team.team import Team`
   **model** — canonical core-entity model import.
4. `products.replay_vision.backend.scanner_access:8` -> posthog
   `from posthog.models.team import Team`
   **model** — core Team model.
5. `posthog.plugins.site:122` -> products.cdp
   `from products.cdp.backend.models.hog_functions.hog_function import HogFunction`
   **model** — core reaches a product's model class directly (reverse
   direction of the hub coupling).
6. `products.warehouse_sources.backend.temporal.data_imports.pipelines.pipeline_v3.duckgres.backfill:55` -> posthog
   `from posthog.models import DuckgresSinkSchemaState`
   **model** — core model import.
7. `ee.hogai.core.title_generator.nodes:10` -> posthog
   `from posthog.schema import HumanMessage`
   **contract** — posthog/schema.py is the generated schema module (pydantic
   models generated from the shared JSON schema): an integration-specific
   message contract.
8. `products.notifications.backend.facade.enums:5` -> posthog
   `from posthog.scopes import APIScopeObject`
   **contract** — published API-scope Literal enum, maintained as a
   cross-surface contract (kept in sync with frontend/MCP per file header).
9. `ee.hogai.chat_agent.runner:14` -> products.posthog_ai
   `from products.posthog_ai.backend.models.assistant import Conversation`
   **model** — product model class imported by ee.
10. `ee.hogai.eval.ci.max_tools.eval_upsert_dashboard:22` -> products.posthog_ai
    `from products.posthog_ai.backend.models.assistant import Conversation`
    **model** — same model coupling from ee's eval-CI code (ee/hogai/eval is
    inside tach's checked scope, unlike products/*/evals; kept).
11. `products.tasks.backend.temporal.process_task.activities.forward_pending_message:7` -> posthog
    `from posthog.temporal.common.logger import get_logger`
    **functional** — invokes core temporal logging utility (behavior, not
    data, not a published contract surface).
12. `products.posthog_ai.backend.message_routing:43` -> products.tasks
    `from products.tasks.backend.facade.temporal import execute_task_processing_workflow, signal_task_followup_message`
    **contract** — sibling-product integration through the tasks facade, the
    documented public interface.
13. `products.signals.backend.management.commands.emit_signals_from_llm:10` -> posthog
    `from posthog.models import Team`
    **model** — core Team model.
14. `posthog.temporal.ai.slack_app.activities.messaging:224` -> products.slack_app
    `from products.slack_app.backend.feature_flags import is_slack_app_bot_prs_enabled`
    **functional** — core invokes a product-internal helper function (not via
    a facade).
15. `ee.hogai.core.agent_modes.presets.session_replay:104` -> products.replay_vision
    `from products.replay_vision.backend.max_tools import SearchReplayVisionObservationsTool`
    **functional** — imports a product's Max-tool class outside its facade
    (replay_vision has a facade/ dir); behavior coupling to internals, though
    max_tools is a recognized repo-wide registration idiom.
16. `products.warehouse_sources.backend.temporal.data_imports.pipelines.pipeline_v3.kafka.consumer:17` -> posthog
    `from posthog.exceptions_capture import capture_exception`
    **functional** — core error-capture utility invocation.
17. `posthog.api.my_notifications:21` -> products.notebooks
    `from products.notebooks.backend.facade import api as notebooks`
    **contract** — core integrates with a product exclusively through its
    facade.
18. `posthog.temporal.ai.slack_app.activities.messaging:225` -> products.tasks
    `from products.tasks.backend.facade import api as tasks_facade`
    **contract** — facade integration.
19. `products.experiments.backend.hogql_queries.experiment_funnels_query_runner:27` -> posthog
    `from posthog.hogql_queries.query_runner import QueryRunner`
    **contract** — subclassing the core's abstract QueryRunner(ABC, Generic),
    the designed extension point every product's query runners implement.
20. `products.signals.backend.routes:1` -> posthog
    `from posthog.api.routing import RouterRegistry`
    **contract** — RouterRegistry is explicitly designed integration
    ("passed to each product's register_routes(routers) so products register
    their endpoints ... without importing core router globals").

## Notes

- Sites 1 and 5 bypass existing facades of the target products (cohorts, cdp);
  under the repo's own convention these are the coupling styles the
  importlinter/facade program is trying to burn down.
- The pair-weighted first stage makes `-> posthog` pairs dominate (the core
  holds 66/74 fan-in); the 0.35 ISI is therefore mostly a statement about
  core-model coupling, not about product-to-product integration, which is
  facade-mediated in 3 of the 4 sampled product-to-product sites (12; vs 1, 15).
