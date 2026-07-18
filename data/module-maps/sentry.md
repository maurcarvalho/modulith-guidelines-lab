# Module map: getsentry/sentry

- URL: https://github.com/getsentry/sentry
- SHA: cd97a3d139ee7bbd1f8c983824435d574fd0d578
- Clone date: 2026-07-17
- Group: B (historically monolithic Django platform)
- Evaluator: Python modularity evaluator (screening pass, blind: no Study B metrics)
- Protocol: agents/EVALUATION-PROTOCOL.md at lab HEAD, 2026-07-17

## Chosen method

**structural** (playbook §2 priority 3: Django apps). The unit list is read from an
explicit runtime registration, `INSTALLED_APPS` in `src/sentry/conf/server.py`
(lines 453-507 at the pinned SHA), which declares 36 sentry-owned Django sub-apps
alongside the giant root app `sentry`. Django's app registry declares module
IDENTITY only, no dependency edges: Study B `edges_declared` will be n/c
`no-declared-graph`.

**import-linter re-verification (seed instruction):** searched the whole working
tree for `.importlinter`, `[tool.importlinter]`, `import_linter`, `lint-imports`,
and `grimp` across *.py/*.toml/*.cfg/*.txt/*.yml: ZERO hits at HEAD. Sentry has no
import-linter configuration at the pinned commit despite its historical association
with the tool. A pickaxe over `pyproject.toml`/`setup.cfg`/`.importlinter` paths
found no importlinter-touching commits either.

**Frontend second partition (NOT this map):** `eslint.config.ts` (block
`plugin/boundaries`, lines ~1198-1420) configures `eslint-plugin-boundaries`
(strict preset, `boundaries/dependencies: error`, default disallow) over coarse
product zones: `core` (static/app/components/core), `sentry` (static/app),
`getsentry` (static/gsApp), `gsAdmin` (static/gsAdmin), plus test/story/config
zones. This declares and enforces edges between product tiers of the TypeScript
frontend, not between the backend domain modules mapped here. It is recorded as
boundary-practice evidence in screening, never merged into this map.

## Module list

36 named modules, each a sentry-owned Django app from INSTALLED_APPS, mapped to its
package directory under `src/sentry/` (globs in sentry.json). Nested app configs are
folded into their declared parent app: `sentry.analytics.events` -> `analytics`;
`sentry.sentry_metrics.indexer.postgres.apps.Config` -> `sentry_metrics`.

analytics, auth_v2, incidents, deletions, discover, services_nodestore
(src/sentry/services/nodestore), users, sentry_apps, integrations, notifications,
flags, monitors, processing_errors, uptime, tempest, replays, release_health,
search, sentry_metrics, snuba, eventstream, auth_provider_google
(src/sentry/auth/providers/google), auth_provider_fly
(src/sentry/auth/providers/fly), issues, feedback, hybridcloud, relocation,
remote_subscriptions, data_secrecy, workflow_engine, explore, insights, preprod,
releases, seer, scm.

File weight (Python files per module, largest first): integrations 520,
workflow_engine 236, notifications 199, seer 198, preprod 150, issues 144,
analytics 123, sentry_apps 105, search 93, replays 87, hybridcloud 79, users 72,
monitors 71, uptime 62, sentry_metrics 58, snuba 57, incidents 52, deletions 52,
releases 28, feedback 27, relocation 25, explore 23, discover 22, auth_v2 16,
data_secrecy 13, scm 13, services_nodestore 12, tempest 12, eventstream 10,
flags 9, release_health 9, processing_errors 8, insights 7, auth_provider_fly 6,
auth_provider_google 5, remote_subscriptions 5. Total named: 2,608 files.

## Residual

`sentry_core` (marked residual, does not count toward the 3-named minimum): the
unregistered remainder of `src/sentry/` — api/, models/, web/, ingest/, grouping/,
event_manager, eventstore/, middleware/, tasks/, taskworker/, db/, utils/, conf/,
silo/, services/ (minus nodestore), auth/ (minus the two provider apps), etc.
Coverage: 2,608 named / 4,556 mapped .py files = **0.572**; the residual holds 43%
of mapped backend files. Metrics touching the residual describe the legacy
remainder of the platform, not a designed module.

## Exclusions (canonical list, one consumer set: LOC, graph, CCI)

- `tests/**` (repo-level test tree), `fixtures/**`, `src/sentry/testutils/**`
  (test-support package; custom flake8 rule S007 bans importing it in prod code).
  Tests policy: excluded from cross-module edges; module-owned test files still
  count for CCI per protocol step 7 (Study B stage).
- `src/sentry/locale/**` (i18n .po data), `src/sentry/static/**` (bundled/legacy
  static assets), `src/sentry/migrations/**` (generated schema scaffolding; logged
  decision: counted in loc_total, excluded from loc_application and the map).
- Vendored third-party forks in src/: `src/bitfield/**`, `src/django_picklefield/**`,
  `src/social_auth/**`, `src/sudo/**`.
- `node_modules/**`, `.git/**`.
- Frontend `static/app/**`, `static/gsApp/**`, `static/gsAdmin/**`, `static/less/**`:
  INSIDE the deployable, counted toward loc_application (minus *.spec.*, *.stories.*,
  *.snapshots.*, *.figma.tsx, fixtures), but OUT of this backend module-graph scope
  (scope decision logged; the frontend has its own coarse zone partition, above).
- `src/apigw/**` (silo-aware SaaS routing sidecar, ~8 files) and `src/flagpole/**`
  (feature-flag helper package): in the repo and the runtime distribution but not
  part of the `sentry` Django package; excluded from the module map, counted in
  loc_application.

## Known invisible channels (to quantify at Study B, never merged into edges)

Django string FKs (`ForeignKey("app.Model")`), `apps.get_model`, settings-string
backends (server.py is full of dotted-path options), Django signals/@receiver,
Celery/taskworker task names, Sentry's own registry patterns (integrations
registry, plugin entry points in setup.cfg `sentry.apps`/`sentry.plugins`), silo
RPC (`sentry.hybridcloud.rpc` service stubs by name), feature-flag handlers.

## Guarded edges

To be annotated at Study B (defensive `try: import` / `features.has` gating).
