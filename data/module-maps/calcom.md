# Module map: calcom/cal.com

- Clone URL: https://github.com/calcom/cal.com.git
- Pinned SHA: f00434927386c9ecdcbd7e6c5f82d22044a245bc
- Clone date: 2026-07-17
- Frozen at: Phase 2 screening (blind rule honored: no dependency graph, CCI, or ISI computed)
- Machine-readable map: data/module-maps/calcom.json (canonical for all downstream computation)

## Chosen method

`explicit-config` (MEASUREMENT_PLAYBOOK.md §2 priority 1). Module identity is declared
by the Yarn workspace manifests: the root `package.json` `workspaces` globs
(`apps/*`, `apps/api/*`, `packages/*`, `packages/embeds/*`, `packages/features/*`,
`packages/app-store`, `packages/app-store/*`, `packages/platform/*`, plus example
globs) and each workspace's own `package.json` with a `name` and a
`dependencies` block. This matches the repos.json claimed mechanism
"package monorepo + app store" and the ground-truth artifact `packages/*, apps/*`.

## Module list

107 named modules = every workspace directory with a named `package.json` under
`apps/` and `packages/`, minus the exclusions below. Full name -> glob list is in
`calcom.json`. Composition:

- 81 app-store integration apps (`packages/app-store/<app>/**`, each a named
  workspace, e.g. `@calcom/googlecalendar`, `@calcom/stripepayment`,
  `@calcom/zoomvideo`). These are the "app store" plugin mechanism: domain-oriented
  integration modules.
- 26 core modules: `@calcom/web` (apps/web, the Next.js deployable host),
  `@calcom/api-proxy` (apps/api), `@calcom/api-v2` (apps/api/v2, NestJS platform
  API), `@calcom/app-store` (packages/app-store shared glue `_lib`/`_components`/
  `_utils` plus ~30 app dirs that have no own package.json, e.g. amie, chatbase,
  deel), `@calcom/features` (packages/features, the domain feature layer: bookings,
  eventtypes, availability, calendars, insights, webhooks, ...), `@calcom/feature-auth`
  (packages/features/auth, the only features/* sub-workspace), `@calcom/lib`,
  `@calcom/trpc`, `@calcom/prisma`, `@calcom/kysely`, `@calcom/emails`,
  `@calcom/ui`, `@coss/ui`, `@calcom/types`, `@calcom/dayjs`, `@calcom/i18n`,
  `@calcom/debugging`, `@calcom/app-store-cli`, `@calcom/embed-core`,
  `@calcom/embed-react`, `@calcom/embed-snippet`, `@calcom/atoms`,
  `@calcom/platform-constants`, `@calcom/platform-enums`,
  `@calcom/platform-libraries`, `@calcom/platform-types`, `@calcom/platform-utils`.

Domain/utility split for analysis slicing: domain = the 81 app-store apps +
app-store, features, feature-auth, emails, sms-remainder, embeds (3), trpc, atoms,
web, api-proxy, api-v2; utility/infra = lib, ui, coss-ui, types, dayjs, i18n,
kysely, prisma, debugging, app-store-cli, platform-constants/enums/types/utils/
libraries.

**Nested-glob precedence rule**: three parent workspaces have globs that contain
nested workspaces (`@calcom/app-store` contains the 81 app workspaces;
`@calcom/features` contains `@calcom/feature-auth`; `@calcom/api-proxy` contains
`@calcom/api-v2`). Most-specific glob wins: a file matches the deepest module glob
that covers it.

## Exclusions (canonical list, reused by LOC, graph, and CCI)

- Vendored/generated dirs: `node_modules`, `.git`, `.yarn`, `.next`, `.turbo`,
  `dist`, `build`, `coverage`.
- Tests policy (screening LOC scope; NOTE for Phase 3: module-owned test files
  count as module files for CCI per protocol): `__tests__`, `__mocks__`,
  `__snapshots__`, `__checks__`, `playwright`, `e2e`, `test`, `tests`, `fixtures`,
  `mocks`, `test-results`, `*.test.*`, `*.spec.*`, `*.e2e-spec.*`,
  `*.integration-test.*`, `*.stories.*`.
- Generated files: `*.generated.*` (packages/app-store/apps.*.generated.ts etc.,
  produced by app-store-cli), `*.d.ts`.
- Locale/i18n data: `locales` dirs (apps/web/public/static/locales JSON).
- Non-application workspaces excluded from the map: `apps/docs` (Mintlify docs
  site), `example-apps/*`, `packages/app-store/templates/*` (scaffolding
  templates), `packages/platform/examples/*`, `packages/tsconfig` and
  `packages/config` (config-only, no application source), `packages/testing`
  (test infrastructure), plus repo-root `docs/`, `agents/`, `__checks__/`.

## Residual decision and coverage

`residual: null`. Coverage of in-scope files by named modules: **0.9971**
(6151 of 6169 files). The 18 unmapped files are `packages/sms/**` (10 files, a
small unmanifested dir with no package.json, referenced by the web app) and 8
loose docs/config files directly under `packages/embeds/` (README, mermaid
diagrams, vite.config.js). Logged as unmapped remainder, too small to justify a
residual module.

## Boundary declaration and enforcement evidence (screening facts)

- Declaration: 107 workspace `package.json` manifests with `dependencies` on
  sibling `@calcom/*` packages (declared module graph exists; extraction deferred
  to Phase 3 per the blind rule).
- Enforcement: `biome.json` (Biome linter) contains 7 `noRestrictedImports`
  error-level blocks scoped per package, forbidding specific inter-package
  directions: lib !-> app-store/features/trpc (lines 244-256); app-store !->
  features/trpc (297-301); features !-> trpc/web (321-329); trpc !-> web (349);
  testing !-> web/features (369-381); atoms !-> trpc (404-408); and an allowlist
  for apps/api/v2: "API v2 should only import from @calcom/platform-constants,
  -enums, -libraries, -types, -utils, and @calcom/prisma" (line 443). This is a
  partial directional rule set, not a full declared-graph checker; Yarn uses the
  node-modules linker (`.yarnrc.yml` nodeLinker: node-modules), so hoisting means
  undeclared workspace imports can still resolve (no structural enforcement).
- CI blocking: `.github/workflows/pr.yml` job `lint` (line 303) calls
  `lint.yml` -> `yarn lint` (= `turbo lint`, running biome); `all-checks.yml`
  line 19 includes lint and the `required` aggregate job (line 78) fails on any
  failure. Blocking.

## Known invisible channels (to quantify in Phase 3, not counted here)

App-store dynamic registry (`_appRegistry.ts`, generated `apps.*.generated.ts`
lookup maps, dynamic `import()` by app slug), tRPC router string keys, Prisma
schema as shared global data model, Next.js route-convention wiring in apps/web,
webhook/event string identifiers.
