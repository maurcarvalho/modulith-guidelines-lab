# Module map: zulip/zulip

- Clone URL: https://github.com/zulip/zulip.git
- Pinned SHA: 7b3d58146f52c752c5d8cde3bd4e9ed0cd6daed0
- Clone date: 2026-07-17
- Group: B (claimed mechanism: well-factored Django apps; ground truth: zerver/ + apps)
- Frozen at screening (Phase 2, blind: no Study B metrics computed)

## Chosen method

Explicit boundary config (playbook §2 priority 1): Django's app registry. The
in-repo apps are declared in `zproject/computed_settings.py` `INSTALLED_APPS`
(`confirmation`, `zerver`, conditionally `pgroonga`) plus `EXTRA_INSTALLED_APPS`
defaults (`analytics` in `zproject/default_settings.py:455`; `zilencer`,
`analytics`, `corporate` in `zproject/dev_settings.py:80`, enabled in Zulip Cloud
production). Each app is a top-level package with its own `migrations/` (and
`zerver/apps.py` for the core). Django apps declare module IDENTITY only, never
inter-app edges: expect `edges_declared = {"nc": "no-declared-graph"}` at
measurement time. No import-linter config exists (no `.importlinter`, nothing in
`pyproject.toml`; ruff's `TID` selector is tidy-imports style, with no
banned-module configuration).

## The zerver decision (the key judgment for this repo)

Zulip is a single Django deployable, and ~90% of its backend lives in one app,
`zerver`. The stack playbook flags exactly this: the defensible options were
(a) apps-as-modules with zerver as the dominant remainder, or (b) mapping
zerver's internal partitions. Option (b) was REJECTED: `zerver`'s subdirectories
(`lib/`, `actions/`, `views/`, `models/`, `worker/`, `management/`) are layer
directories, which the protocol explicitly disqualifies as modules; the few
genuine subsystems (`tornado/` real-time push, `data_import/`, `webhooks/` with
93 integration dirs) are undeclared structural conventions and mixing them with
app-level units would produce a mixed-granularity map. Decision: option (a).

- Named modules = the 5 satellite in-repo apps (analytics, confirmation,
  corporate, zilencer, pgroonga): genuine domain partitions (usage analytics,
  email-confirmation keys, billing/Zulip Cloud, mobile push bouncer, Groonga
  full-text search integration).
- `zerver` (+ `zproject` project wiring) = RESIDUAL module `zerver-core`, per
  the protocol's residual rule: it is the framework-core remainder; metrics
  involving it describe the remainder, not a designed module.
- `module_map_coverage` = 86 / 824 = **0.1044** (basis: non-test, non-migration
  Python source files: named apps 16+5+38+26+1 = 86; residual zerver 720 +
  zproject 18 = 738). This is the honest screening datum for the "well-factored
  Django apps" claim: the declared app mechanism covers ~10% of backend files;
  the claimed factoring of the remaining 90% lives INSIDE one app, invisible to
  the app boundary mechanism.
- `pgroonga` is marginal (1 non-migration Python file); counted as named because
  it is a declared app, flagged here so no one mistakes it for a substantial
  module. The 3-named minimum is met by analytics/confirmation/corporate/
  zilencer alone.

## Module list (name -> path globs)

See `data/module-maps/zulip.json` (canonical). Summary:

- analytics: `analytics/**`, `templates/analytics/**`
- confirmation: `confirmation/**`, `templates/confirmation/**`
- corporate: `corporate/**`, `templates/corporate/**`
- zilencer: `zilencer/**`, `templates/zilencer/**`
- pgroonga: `pgroonga/**`
- zerver-core (residual): `zerver/**`, `zproject/**`, `templates/zerver/**`,
  `templates/two_factor/**`, root `templates/*.html`

## Scope decisions

- `web/**` (~130k LOC TS/CSS/Handlebars frontend workspace compiled into the
  same deployable) COUNTS toward loc_application but is scoped OUT of the module
  map (unmapped, not excluded): the claimed mechanism is Django apps, which do
  not partition the frontend. Commits touching only `web/` are skipped by the
  CCI denominator rule (unmapped paths).
- `templates/<app>/**` HTML is assigned to the owning app (corporate holds 81 of
  the 216 app templates).

## Exclusions (canonical list, reused by LOC / graph / CCI)

See `data/module-maps/zulip.json` "exclude". Rationale: `**/tests/**`,
`**/transaction_tests/**`, `web/tests`, `web/e2e-tests` (tests policy; for CCI,
module-owned test files count as module files per the protocol's fixed rule),
`**/migrations/**` (generated schema history), `**/fixtures/**` (webhook payload
JSON and test data), `locale/**` (i18n), `static/**`, `web/icons`, `web/images`
(assets), `web/third/**` (vendored), `web/generated/**` (generated),
`docs/**`, `api_docs/**`, `starlight_help/**` (documentation), `tools/**`
(dev tooling), `scripts/**`, `puppet/**` (ops/provisioning), `patches/**`
(vendored patches), lockfiles. `zerver/openapi/zulip.yaml` (~28k lines YAML API
spec) is retained in the tree scope but excluded from loc_application by the
code-languages-only rule (data asset).

## Guarded-edge annotations (convention, not enforcement)

Cross-app imports from the core into optional apps are guarded by settings
flags, e.g. `if settings.ZILENCER_ENABLED: from zilencer...`. Counted guard
sites in `zerver/`: `ZILENCER_ENABLED` 47, `CORPORATE_ENABLED` 47. These are
runtime feature guards, not boundary enforcement; annotate matching edges as
guarded at measurement time.

## Bot / service-account audit (Amendment 2, logged for CCI)

Standard pattern: zero matches in the 24-month window. Author audit of the top
committers found no service accounts; note that `Alya Abbott` and `Tim Abbott`
match the substring "bot" but are humans (do not exclude). bot_authors = [].

## Boundary-enforcement note (stratification evidence)

No dedicated boundary checker (no import-linter, no grimp contract, no custom
cross-app import lint in `tools/lint`/`tools/linter_lib/custom_check.py`); no
boundary job in `.github/workflows/` (zulip-ci.yml runs lint/tests/mypy, none
boundary-scoped). Django itself does not enforce inter-app references.
boundary_decl = other (Django INSTALLED_APPS + app packages, units without
edges); boundary_enforcement = none; boundary_ci_blocking = null.

## Measurement-time annotations (Phase 3 full evaluation, 2026-07-18)

Frozen map unchanged; annotations only.

### Guarded-edge audit (actual graph, grimp 3.15)

Of the 15 module-level edges, the two core->optional-app edges predicted at
screening are confirmed guarded, and two more core->satellite edges are HARD:

- `zerver-core -> corporate` (30 import sites): 25 inside `settings.BILLING_ENABLED`
  / `CORPORATE_ENABLED` guards, 5 function-local lazy imports without a visible
  guard in the 6-line window (zerver/context_processors.py:100,
  zerver/models/realms.py:1161+1169, zerver/lib/workplace_users.py:71+97).
- `zerver-core -> zilencer` (6 sites): 6/6 guarded by `settings.ZILENCER_ENABLED`.
- `zerver-core -> analytics` (17 sites): 16 top-level unguarded + 1 lazy: a HARD
  reverse dependency; the core does not treat analytics as optional.
- `zerver-core -> confirmation` (27 sites): 26 top-level unguarded + 1 lazy: HARD.

Guard flags counted as channels (never merged into or subtracted from edges):
ZILENCER_ENABLED 47, CORPORATE_ENABLED 47, BILLING_ENABLED 67 sites in zerver/.

### Cross-app relational (schema) coupling

AST count of ForeignKey/OneToOneField/ManyToManyField fields in non-migration
models whose target class is owned by another app: 13 total
(analytics->zerver 5, confirmation->zerver 1, corporate->zerver 2,
corporate->zilencer 2, zilencer->zerver 3). Zero cross-app STRING FKs
(`ForeignKey("app.Model")` across apps): all string-form FKs are same-app.
These fields ride the import edges already in the graph (annotated subset, not
added). Single shared PostgreSQL schema; per-app migration ownership is
Django-native, not a repo-chosen discipline.

### CCI map variants

- Canonical: data/raw/zulip/cci-map.json = frozen map with zerver-core residual
  as a mapped module (named-first glob order so app templates match before the
  residual's `templates/*.html`).
- Sensitivity A (named-apps-only, residual dropped): data/raw/zulip/cci-named-map.json.
- Sensitivity B (named-conditioned denominator, full-partition span):
  data/raw/zulip/cci_named_conditioned.py. Rationale: module_map_coverage 0.104
  makes the canonical CCI mostly a statement about zerver-only commits
  (span=1 by construction); variant B asks how often a change that exercises a
  declared app boundary also crosses it (n200 0.265, months12 0.3368).
