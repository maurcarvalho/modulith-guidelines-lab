# Module map: nextcloud/server

- Clone URL: https://github.com/nextcloud/server.git
- Pinned SHA: 89adeb73423b48d82bca13830b4eca567f75cf3d
- Clone date: 2026-07-17
- Group: B (claimed mechanism: apps on a shared core)
- Frozen at screening (Phase 2, blind: no Study B metrics computed)

## Chosen method

Explicit boundary config (playbook §2 priority 1): every directory under `apps/`
carries an `appinfo/info.xml` manifest (32/32 verified at HEAD), the artifact
Nextcloud itself uses to declare an app's identity, metadata, version constraints,
and registration hooks. The ground-truth artifact from repos.json
(`apps/*/appinfo/info.xml`) was found exactly as claimed.

## info.xml dependency completeness (checked per invocation instructions)

All 32 manifests contain a `<dependencies>` element, but its children are platform
constraints only: `<nextcloud min-version max-version>` in 32/32, occasional
`<lib>` (2) and `<command>` (34) entries for PHP extensions and shell binaries.
The info.xml schema has NO app-to-app dependency element and zero such declarations
exist at HEAD (`grep -rE '<(app|depends)' apps/*/appinfo/info.xml` returns nothing).
Consequence for measurement: manifests declare module IDENTITY only; expect
`edges_declared = {"nc": "no-declared-graph"}` at measurement time.

## Core-vs-apps scope decision (the key judgment for this repo)

Nextcloud server is a single PHP deployable: one entry point set (`index.php`,
`remote.php`, `public.php`, `ocs/`, `cron.php`, `occ`), one root `composer.json`,
and apps loaded into the same PHP process by the core app manager (`lib/private/`,
`OC\App`). The 31 production apps bundled in `apps/` are the claimed modularity
mechanism; `lib/` (OC private core + OCP public API) plus `core/` (base UI/routes)
form the shared core the mechanism sits on. Decision: BOTH are in scope as one
system. Named modules = the 31 production apps; the shared core is the RESIDUAL
module. Metrics involving the residual describe the platform remainder, not a
designed module.

- `apps/testing` is EXCLUDED from the map and from loc_application: it is a
  test-support app (integration-test endpoints), not in `core/shipped.json`
  defaultEnabled/alwaysEnabled lists; classified as test scaffolding under the
  playbook tests policy (1,649 LOC).
- module_map_coverage = 2347 / (2347 + 2547) mapped source files = **0.4796**.
  52.0% of mapped source files live in the residual core: a large shared platform
  with a genuinely partitioned app periphery.

## Module list (name -> path globs)

31 named modules, one per production app: `apps/<name>/**` for each of:
admin_audit, appstore, cloud_federation_api, comments, contactsinteraction,
dashboard, dav, encryption, federatedfilesharing, federation, files,
files_external, files_reminders, files_sharing, files_trashbin, files_versions,
lookup_server_connector, oauth2, profile, provisioning_api, settings, sharebymail,
systemtags, theming, twofactor_backupcodes, updatenotification, user_ldap,
user_status, weather_status, webhook_listeners, workflowengine.

Residual module `core`: `lib/**` (OC private + OCP public API), `core/**`,
`ocs/**`, `ocs-provider/**`, `themes/**`, `config/**`, `resources/**`, root
entry-point files (`index.php`, `console.php`, `cron.php`, `occ`, `public.php`,
`remote.php`, `status.php`, `version.php`).

- Frontend application code (Vue/TS under `apps/<name>/src/` and `core/src/`) is
  compiled into the same deployable (`dist/` is the build output); it counts
  toward loc_application and belongs to the owning app's module.
- `themes/**` (example theme) assigned to core.

## Exclusions (canonical list, reused by LOC / graph / CCI)

See `data/module-maps/nextcloud.json` "exclude". Rationale: `3rdparty/` is a
vendored submodule (empty in a blob-filtered clone); `dist/` is built frontend
output; `vendor-bin/` vendored tooling; `apps/*/composer/` are generated
per-app autoloaders; `build/` dev tooling and checker scripts; `contribute/`
docs; `tests/`, `__tests__/`, `__mocks__/`, `cypress/`, `**/tests/**`,
`**/fixtures/**` per the tests policy; `**/l10n/**` are generated translation
files (the bulk of the repo's JSON and much of its raw JavaScript line count);
`apps/testing/` test scaffolding (decision above).

## Boundary-adjacent conventions (logged for the measurement phase)

- Public-surface convention EXISTS: `lib/public/` (OCP namespace) is the declared
  API for apps; `lib/private/` (OC namespace) is core-internal by convention.
  `psalm-ocp.xml` + `build/psalm/OcpSinceChecker.php` enforce annotation discipline
  (@since, Consumable/Implementable attributes) on the OCP surface in CI
  (`.github/workflows/static-code-analysis.yml`). This is NOT reference
  enforcement: nothing prevents an app from importing `OC\*` internals or another
  app's `OCA\*` classes; hence boundary_enforcement = none, with this logged as
  boundary-adjacent practice. API Boundary Ratio is computable (OCP vs OC / OCA
  cross-module references).
- Known invisible channels for the measurement phase: OCP event dispatcher
  (typed events consumed across apps), DI container wiring via
  `Application::register()` bootstrap hooks (IBootstrap), `info.xml` registration
  elements (background-jobs, repair-steps, commands: string class references),
  capabilities/registry lookups via `\OC::$server->get()`, and app-enablement
  gates (`appManager->isEnabledForUser(...)`-guarded cross-app calls: the
  guarded-edge idiom here).

## Bot / service accounts found (Amendment 2 audit)

`dependabot[bot]`, `copilot-swe-agent[bot]` (caught by the standard pattern);
per-repo service accounts: `nextcloud-command <nextcloud-command@users.noreply.github.com>`
(CI compile/autofix commits), `Nextcloud bot <bot@nextcloud.com>` (translation sync).
`greta`, `Git'Fellow`, `provokateurin`, `skjnldsv`, `nfebe` are humans.
