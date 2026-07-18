# Module map: PostHog/posthog

- Repo: PostHog/posthog
- Clone URL: https://github.com/PostHog/posthog.git
- Pinned SHA: 09130e65b6212bc0a8314741c478ca9924358b3b
- Clone date: 2026-07-17
- Evaluator agent: python-modularity-evaluator (Phase 2 screening, group B)
- Protocol state: lab tree at screening time (EVALUATION-PROTOCOL.md + MEASUREMENT_PLAYBOOK.md as of 2026-07-17)
- Frozen at screening (blind rule respected: no Study B metric computed; no
  dependency graph, no co-change, no ISI)

## Chosen method

Explicit boundary config (playbook §2 priority 1). The repo carries a root
`tach.toml` (Tach, a Python import-boundary tool of the import-linter family)
with 75 `[[modules]]` entries: the special `<root>` plus 74 named modules,
each with an explicit `depends_on` list (a DECLARED dependency graph, not just
declared units; not extracted at screening, blind rule). The named modules are
`posthog` (the Django core), `ee`, three `common.*` utility modules
(`common.hogql_parser`, `common.hogvm.python`, `common.alerting`), and 69
`products.*` modules mapping 1:1 to `products/<name>/` directories: exactly
the repos.json ground-truth claim ("products/*"). The repo's own
`products/architecture.md` documents the design: one product = one Django app
(`products/<name>/backend/`) = one tach module = one Turbo package, with a
facade (`facade/api.py`) as the only public interface. A complementary
`[tool.importlinter]` section in `pyproject.toml` enforces the intra-product
facade pattern (`presentation must use facade` forbidden-contract with an
explicit TODO allowlist of existing violations).

The map is derived mechanically from `tach.toml` (`path = "..."` entries);
command sequence in `data/raw/posthog/commands.sh`.

## Module list

74 named modules, keyed by tach module path, one directory glob each
(machine-readable full list: `data/module-maps/posthog.json`):

- `posthog` -> `posthog/**` (Django core app: api, hogql, models, tasks, ...)
- `ee` -> `ee/**` (enterprise edition overlay)
- `common.hogql_parser` -> `common/hogql_parser/**` (C++ parser extension)
- `common.hogvm.python` -> `common/hogvm/python/**`
- `common.alerting` -> `common/alerting/**`
- `products.<name>` -> `products/<name>/**` for the 69 products declared in
  tach.toml (access_control, actions, agent_platform, ai_gateway,
  ai_observability, alerts, analytics_platform, annotations, approvals,
  batch_exports, business_knowledge, cdp, cohorts, conversations,
  customer_analytics, dashboards, data_catalog, data_modeling, data_tools,
  data_warehouse, demo, early_access_features, endpoints,
  engineering_analytics, error_tracking, event_definitions, experiments,
  exports, feature_flags, field_notes, growth, legal_documents, links,
  live_debugger, llm_analytics, logs, managed_migrations, marketing_analytics,
  mcp_analytics, mcp_store, messaging, metrics, notebooks, notifications,
  platform_features, posthog_ai, product_analytics, product_tours, pulse,
  reminders, replay, replay_vision, revenue_analytics, review_hog, signals,
  skills, slack_app, stamphog, streamlit_apps, surveys, tasks, tracing,
  user_interviews, visual_review, warehouse_sources, warehouse_sources_queue,
  web_analytics, wizard, workflows)

The >= 3 named DOMAIN modules gate is satisfied overwhelmingly: the 69
products are domain-oriented feature units with per-product ownership
(`products/<name>/product.yaml` `owners:` lists plus a root `owners.yaml`
team registry).

Scope note: tach enforces the PYTHON import boundary, but each module's glob
covers the whole product directory (backend + frontend + manifest.tsx), so
LOC scoping and CCI attribute product-owned frontend code to its product.
The later graph extraction is Python-scoped (tach/grimp); that scope decision
is logged here per protocol step 2.

## Residual module

`root-residual`: files inside the map scope (the Django deployable) not owned
by a named module:

- `frontend/**`: the shared React app shell (bundled into the same deployable
  image by the root Dockerfile's frontend-build stage; much legacy per-product
  UI still lives under `frontend/src/scenes/`)
- `common/**` subtrees without a tach module (esbuilder, ingestion,
  migration_utils, plugin_transpiler, replay-headless, replay-shared,
  storybook, tailwind)
- root-level Python (manage.py, pytest_boot_gc.py, ...; tach's `<root>`)
- 11 product stub dirs present under `products/` but NOT declared in
  tach.toml, all frontend-only or near-empty stubs (py/ts file counts at the
  pin: core_events 1/4, games 0/3, groups 0/4, ingestion 0/0, integrations
  0/3, persons 0/4, session_replay 0/1, session_summaries 0/12, subscriptions
  1/43, support 1/0, toolbar 0/1)

Coverage over the mapped source scope (py/ts/tsx/js/jsx/scss/css/html/sql/
cpp/h files under posthog+products+ee+common+frontend, tests and fixtures
excluded): **12,587 named / 16,962 total = 0.742**. The residual is dominated
by the shared `frontend/` shell (~4k files); over Python files alone coverage
is far higher. Largest named modules by file count: posthog 3,595 (a giant
core: a Study B observation, not a screening judgment), products.warehouse_sources
2,746, ee 519, products.ai_observability 439.

## Exclusions (canonical list, one for LOC + graph + CCI)

See `exclude` in `data/module-maps/posthog.json`. Classes:

- VCS/deps/caches: .git, node_modules, __pycache__
- Out-of-deployable satellite services (monolith-criterion judgment below):
  `nodejs/` (the plugin-server successor: "Node.js services for PostHog:
  ingestion pipeline, CDP, session recording", built as a separate image via
  Dockerfile.node), `rust/` (capture, feature-flags, cyclotron etc., separate
  images), `livestream/` (Go service, own Dockerfile), `services/`
  (agent-proxy, llm-gateway, mcp, oauth-proxy, stripe-app), `cli/`
- Tooling/infra/docs: tools/, playwright/, terraform/, docs/, agent-os/,
  devenv/, docker/, funnel-udf/, proto/, share/, patches/, packages/ (vendored
  quill fork), bin/, posthog/clickhouse/hcl/ (HCL infra config)
- Tests policy: EXCLUDE test dirs and test-named files from LOC/graph/CCI
  scope at screening freeze (test/tests/__tests__/__snapshots__/fixtures/
  testdata/mocks/e2e/evals + test_*.py, *.test.ts(x), *.spec.ts(x),
  conftest.py, *.stories.ts(x)). NOTE the protocol's CCI rule ("module-owned
  test files count as module files") overrides the test-dir exclusion for
  CCI at measurement time; the exception is logged here.
- Generated: `**/migrations/**` (Django auto-generated; adapter delta: Study A
  schema_separation evidence will still read per-product migration ownership
  from these dirs even though they are excluded from LOC/graph), lockfiles
  (pnpm-lock.yaml, uv.lock)
- tach.toml's own excludes honored: products/*/evals,
  products/posthog_ai/eval_harness (dev/CI harness)

## Monolith-criterion judgment (screening gate c, logged)

The repo is a multi-runtime monorepo: Django backend + React frontend, Node
services (`nodejs/`), Rust services (`rust/`), a Go livestream service, and
small satellites (`services/`). Judgment: PASSES as a single-deployable
platform, with the measured application being the Django monolith. Evidence:
the root Dockerfile builds ONE self-hosted production image (frontend-build
stage bakes the React bundle into the Django image; header comment: "PostHog
Cloud uses this same image"); in `docker-compose.hobby.yml` the `web`,
`worker`, and `temporal-django-worker` services all run that single
`$POSTHOG_APP_TAG` image, while `nodejs/` products run a separate
`-node` image and rust services build from `rust/`. Precedent: the gitlabhq
screening (in-repo Go sidecar `workhorse/` excluded from application scope,
platform passes). The satellite services are excluded from the map scope and
from loc_application; this is the most attackable judgment of this screening
and is recorded as such. The repos.json ground truth names "plugin-server":
at this SHA the plugin-server lives under `nodejs/` (renamed), outside the
Django deployable; the products/* map is the frozen boundary artifact.

## Guarded-edge annotations

None found at screening depth. Candidate idiom for the full evaluation:
`[tool.importlinter]` `ignore_imports` TODO allowlist (~50 explicitly
grandfathered violations of the facade contract in pyproject.toml lines
505-620) — declared-and-tolerated violations, to be annotated rather than
double-counted when the graph is extracted.

## Bot / service accounts (Amendment 2 audit, 24-month window)

Standard pattern matches: posthog[bot] (470), mendral-app[bot] (413),
scheduled-actions-posthog[bot] (203), posthog-js-upgrader[bot] (157),
dependabot[bot] (52), inkeep[bot] (45), releaser-posthog-cli[bot] (21),
tests-posthog[bot] (17), clickhouse-sync-posthog[bot] (10),
wiz-7ad640923b[bot] (1), renovate[bot] (1). Per-repo service account added
to the exclusion set: **PostHog Bot <69588470+posthog-bot@users.noreply.github.com>**
(365 commits/24mo; matched by adding `posthog-bot` to the pattern).

## Adapter deltas from the paper's metric definitions

- Module graph will be Python-scoped (tach/grimp) while module identity spans
  backend+frontend directories; frontend-only coupling between products is
  invisible to that graph (to be counted under string_reference_channels /
  caveats at measurement time).
- `**/migrations/**` excluded from LOC/graph/CCI as generated, yet used as
  Study A schema-separation evidence (see Exclusions).

## Measurement-time annotations (Phase 3 full evaluation, 2026-07-18)

The frozen map above is unchanged; this section records the guarded-edge and
scope annotations the protocol requires at measurement time.

- **Violation set (canonical, tach semantics)**: 3 actual edges outside the
  declared direct graph, ALL guarded by `if TYPE_CHECKING:` (typing-only
  imports; tach ignores them, hence `tach check` passes clean while grimp
  parses them): ee -> products.slack_app (ee/hogai/chat_agent/runner.py:25,
  ee/hogai/core/runner.py:9), products.access_control ->
  products.event_definitions (backend/property_access_control.py:90),
  products.early_access_features -> products.surveys
  (management command migrate_enrollments_to_waitlist_surveys.py:9).
  guarded_violations = 3 = violations.
- **Utility-module rule (logged merging rule)**: tach marks
  common.hogql_parser, common.hogvm.python, common.alerting `utility = true`
  (usable by any module without declaration). 6 raw undeclared edges into
  utility modules (posthog/endpoints/error_tracking/product_analytics/
  web_analytics -> common.hogvm.python; logs -> common.alerting) are counted
  as DECLARED in the canonical numbers; the raw-direct variant (9 violations)
  is in graph.json.
- **`# tach-ignore` inline suppressions**: 5 occurrences at the pin, all in
  products/signals/backend/test/ files (outside the graph scope; test-only
  coupling to products.tasks models). No production tach-ignore.
- **importlinter grandfathered allowlist**: ~90 ignore_imports entries in
  pyproject.toml, all intra-product facade-bypass (presentation -> backend
  internals) except 2 cross-product entries (products.logs presentation ->
  products.exports.backend.models.exported_asset and ->
  products.cdp.backend.models.hog_functions.hog_function); both target
  modules ARE in products.logs' tach depends_on, so they are declared edges,
  annotated here as facade-bypass debt, not boundary violations.
- **Declared graph is itself cyclic**: tach.toml's depends_on graph contains
  a 62-module SCC (posthog core declares depends_on 58 modules while 66
  modules depend on it; forbid_circular_dependencies unset). The actual
  graph's single 56-module SCC is therefore a declared/tolerated structure,
  not enforcement drift.
- **Scope notes**: ee/hogai/eval (eval-CI code) is inside tach's checked
  scope (tach excludes only products/*/evals + eval_harness) and stays in
  the graph. products.slack_app has no backend/facade dir; 35/69 products
  have one (facade rollout in progress per architecture.md).
- **Adapter deltas exercised**: complexity_concentration uses the
  path-derived public def/class symbol surface (no Python export convention
  repo-wide); api_boundary_ratio computed only over sites whose target is a
  products.* module (facade convention scope); contract_stability computed
  on tags 1.42.0 vs 1.43.1 (2023, pre-products/ tree: posthog+ee only).
