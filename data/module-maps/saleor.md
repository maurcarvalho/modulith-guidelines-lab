# Module map: saleor/saleor

- Clone URL: https://github.com/saleor/saleor.git
- Pinned SHA: 5656e26e190fd42a022145591e01edec264ae398
- Clone date: 2026-07-17
- Group: B (large production app, modularity mechanism: Django apps per domain)
- Ecosystem: python (Django 5 / GraphQL API-only backend, single ASGI deployable + celery worker)
- Frozen at screening (Phase 2). Machine-readable twin: data/module-maps/saleor.json

## Chosen method

`explicit-config` (playbook §2 first priority). The module units are explicitly
declared: `INSTALLED_APPS` in `saleor/settings.py` (lines 296-340) lists 27 local
`saleor.*` Django apps, each a package under `saleor/<app>/` with its own models,
migrations, and (for most) a mirrored GraphQL subpackage. This matches the seed
ground-truth guess ("saleor/* app packages"), verified live. Per the Django
convention, `INSTALLED_APPS` declares module IDENTITY but not inter-module edges:
the declared dependency graph is n/c (`no-declared-graph`) for Phase 3 violation
metrics; unit declaration only.

No import-linter contracts exist (no `.importlinter`, no `[tool.importlinter]` in
pyproject.toml/setup.cfg); ruff is style-level only (no TID/banned-api boundary
rules); deptry checks external-package hygiene, not internal boundaries.

## Module list (27 declared apps, name -> path glob, non-test .py file counts at SHA)

| Module | Domain | .py files |
|---|---|---|
| graphql | GraphQL API layer (internally partitioned by domain) | 697 |
| order | orders, fulfillment | 311 |
| product | catalog, variants, media | 268 |
| checkout | checkout flows | 144 |
| account | customers, addresses, users | 140 |
| discount | promotions, vouchers | 121 |
| payment | payments, transactions, gateways | 118 |
| core | shared infrastructure (jwt, tasks, utils, telemetry) | 101 |
| attribute | product/page attributes | 79 |
| app | third-party app installations/extensions | 67 |
| site | site settings | 60 |
| webhook | webhook events + transport | 55 |
| warehouse | stock, reservations | 53 |
| shipping | shipping methods/zones | 49 |
| plugins | in-process plugin manager + built-in plugins | 47 |
| page | CMS pages/page types | 43 |
| giftcard | gift cards | 40 |
| channel | multi-channel | 40 |
| menu | navigation menus | 28 |
| tax | tax classes/configuration | 24 |
| invoice | invoices | 17 |
| auth | authentication backend | 15 |
| csv | import/export | 15 |
| thumbnail | image thumbnails | 11 |
| permission | permission models/enums | 10 |
| schedulers | celery beat customizations | 6 |
| seo | SEO models/helpers | 2 |
| project (RESIDUAL) | settings, urls, asgi middleware, celeryconf, translations error codes | 15 |

- Named modules: 27 (all declared in INSTALLED_APPS; residual excluded from count).
- Domain-oriented named modules comfortably exceed the 3-module gate (order,
  product, checkout, account, discount, payment, attribute, warehouse, shipping,
  giftcard, channel, tax, invoice, page, menu, ...).
- Scope: 2,576 non-test .py files under `saleor/`; 2,561 in named modules.
- **module_map_coverage = 0.994** (2561/2576).
- Judgment note: `graphql` (697 files) is an API-LAYER app mirroring the domain
  apps internally (`saleor/graphql/order/`, `saleor/graphql/product/`, ...). It is
  kept as one declared module because the declared boundary artifact says so;
  Phase 3 may report a sensitivity variant attributing `saleor/graphql/<domain>/`
  to the domain modules (decision deferred, logged here). `core`, `plugins`,
  `permission`, `auth`, `schedulers`, `thumbnail` are infrastructure-flavored but
  are declared, named app units and are kept as modules.

## Exclusions (canonical list, reused by LOC, graph, CCI)

- `**/tests/**`, `conftest.py`, `test_*.py` — test policy: excluded from LOC
  (loc_application) and from the Phase 3 graph. EXCEPTION (protocol §7): tests are
  module-owned in saleor (`saleor/<app>/tests/`, `saleor/graphql/<app>/tests/`),
  so CCI keeps them mapped to the owning module (test co-change is co-change).
  The exclude list in the .json therefore carries a `_cci_keeps_tests` marker note.
- `saleor/graphql/schema.graphql` — GENERATED schema snapshot
  (pyproject.toml poe task `build-schema.capture_stdout`); excluded everywhere.
- `saleor/static/**` (images/placeholders), `saleor/json_schemas/**` (webhook
  payload JSON-schema data), root `templates/**`, `docs/**`, `scripts/**`,
  `deployment/**`, `.github/**`, `.worktree-container/**`, `node_modules/**`,
  `uv.lock`, `package-lock.json`.
- Root `package.json` is release tooling (release-it), not a frontend workspace;
  no frontend application code exists in this repo (API-only backend).

## Known invisible channels (named at screening, to QUANTIFY in Phase 3)

- Django string references: `ForeignKey("app.Model")` string FKs,
  `apps.get_model(...)`, settings-string backends.
- Django signals: AGENTS.md §Architecture explicitly BANS signals except
  `post_migrate` ("Do not use Django signals ... Call the relevant logic
  explicitly"). An in-repo architectural rule, prompt-enforced, not lint-enforced.
- Celery tasks referenced by name; celery beat schedules in settings.
- Plugin manager (`saleor/plugins/`): runtime hook dispatch through
  `PluginsManager`; plugin entry points are appended to INSTALLED_APPS at runtime
  (`saleor/settings.py` line ~945) — a runtime module-injection channel.
- Webhook event registry (string event codes in `saleor/webhook/event_types.py`).

## Guarded-edge annotations

None recorded at screening (Phase 3 concern).

## Bot / service-account authors (Amendment 2 audit)

Standard pattern matched: `dependabot[bot]` (88 commits/24mo), `github-actions[bot]`
(3 commits/24mo). Top-25 author/email census inspected: all remaining authors are
human maintainers (saleor.io addresses) or external contributors; no per-repo
service accounts found.

## Merge convention

squash-dominant: 1,080 of 1,180 non-merge commits in 24 months carry a `(#NNNN)`
suffix; only 44 merge commits in the same window.
