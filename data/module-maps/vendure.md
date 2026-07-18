# Module map: vendure-ecommerce/vendure

- Clone URL: https://github.com/vendure-ecommerce/vendure.git
- Pinned SHA: 461da1a56a5cf701649fd74d324cec530cad4efb
- Clone date: 2026-07-17
- Group: B (workspace-monorepo modulith claim, mechanism "plugins")
- Ecosystem: ts-js (Node/NestJS headless commerce platform; Angular admin-ui and
  React dashboard frontends in the same monorepo)
- Frozen at screening (Phase 2). Machine-readable twin: data/module-maps/vendure.json
- Note: the repo's own package.json now points to github.com/vendurehq/vendure; the
  vendure-ecommerce URL redirects there. Cloned via the vendure-ecommerce URL.

## Chosen method

`explicit-config` (playbook §2 first priority). Boundary identity is declared twice,
consistently:

1. `lerna.json` `"packages": ["packages/*"]` + one `package.json` manifest per
   package with explicit `@vendure/*` dependency declarations (fixed co-versioning
   at 3.7.1, lerna fixed mode).
2. The plugin mechanism itself: `@VendurePlugin` decorator
   (`packages/core/src/plugin/vendure-plugin.ts`). Every plugin package's entry
   class carries it (admin-ui-plugin, asset-server-plugin, email-plugin,
   graphiql-plugin, harden-plugin, job-queue-plugin, telemetry-plugin), matching
   the repos.json ground truth "packages/* + VendurePlugin decorators".

## Module list (name -> path globs; app-code LOC at SHA, canonical cloc invocation)

| Module | Globs | app LOC |
|---|---|---|
| core | packages/core/** | 103403 |
| common | packages/common/** | 395 |
| admin-ui | packages/admin-ui/** | 63530 |
| dashboard | packages/dashboard/** | 65593 |
| admin-ui-plugin | packages/admin-ui-plugin/** | 872 |
| asset-server-plugin | packages/asset-server-plugin/** | 1313 |
| email-plugin | packages/email-plugin/** | 1875 |
| graphiql-plugin | packages/graphiql-plugin/** | 484 |
| harden-plugin | packages/harden-plugin/** | 177 |
| job-queue-plugin | packages/job-queue-plugin/** | 1208 |
| telemetry-plugin | packages/telemetry-plugin/** | 341 |

11 named modules, all domain/capability-oriented (commerce kernel, shared types,
two bundled admin frontends, and seven capability plugins: admin serving, assets,
email, GraphQL IDE, security hardening, job queue backends, telemetry). None are
layer directories.

## Scope decisions

- **Tooling packages scoped OUT of the module map** (developer tooling, not part of
  the deployable platform): `packages/cli` (9656 LOC), `packages/create` (2239),
  `packages/dev-server` (6301, local dev harness; also excluded by the project's own
  `scripts/check-imports.ts`), `packages/testing` (944, test utilities),
  `packages/ui-devkit` (998, UI-extension compiler). Logged as exclusions, NOT as a
  residual module: they are named, deliberate non-application packages.
- **Frontend workspaces admin-ui and dashboard kept IN** both the map and
  loc_application: they are compiled into and served by the deployable via
  admin-ui-plugin / the dashboard plugin (protocol: frontend application code inside
  the deployable counts). The evaluation phase may scope them out of the runtime
  dependency graph; that would be a graph-scope decision, not a map change.
- **Internal core plugins**: core itself hosts five `@VendurePlugin` sub-plugins
  (packages/core/src/plugin/{default-cache,default-job-queue,default-scheduler,
  default-search,redis-cache}-plugin). At screening these stay inside the `core`
  module (they are published inside @vendure/core); a finer-grained sensitivity map
  is possible in the evaluation phase.

## Residual and coverage

- residual: null
- module_map_coverage = application-code files in named modules / all
  application-code files under packages/ (post-exclusion, incl. tooling packages in
  the denominator) = 2700 / 2927 = 0.922

## Canonical exclusion list (shared by LOC, graph, CCI)

Directories: node_modules, dist, e2e, e2e-common (repo root), fixtures, i18n,
i18n-messages, locales, __tests__, test-plugins, mock-data, docs (repo root),
scripts (repo root), skills (repo root).
Files: *.spec.ts(x), *.test.ts(x), *generated* (codegen outputs: generated-types.ts,
generated-shop-types.ts, generated-graphql-{admin,shop}-errors.ts, etc.), *.d.ts.
Non-code data (JSON/YAML/Markdown/PO/SVG/Text/CSV) excluded from loc_application by
counting code languages only: TypeScript, JavaScript, HTML, SCSS, CSS, Handlebars,
GraphQL.

## Declared inter-package edges (transcribed for later phases ONLY; blind rule: no
actual graph computed at screening)

From per-package package.json `@vendure/*` entries (dependencies + devDependencies +
peerDependencies), mapped modules only:

- core -> common
- common -> (none)
- admin-ui -> common
- dashboard -> common, core
- admin-ui-plugin -> admin-ui, common, core
- asset-server-plugin -> common, core
- email-plugin -> common, core
- graphiql-plugin -> common, core
- harden-plugin -> common, core
- job-queue-plugin -> common, core
- telemetry-plugin -> common, core

(Scoped-out tooling, for the record: cli -> common, core, testing; create -> common,
core; testing -> common, core; ui-devkit -> admin-ui, common, core; dev-server ->
asset-server-plugin, cli, common, core, dashboard, email-plugin, testing, ui-devkit.)

## Guarded-edge annotations

None identified at screening (evaluation-phase concern).

## Known invisible channels for the evaluation phase (named, not counted here)

NestJS DI container (providers resolved by token at runtime), the Vendure EventBus
(publish/subscribe across plugins), `@VendurePlugin` metadata wiring (imports/
providers arrays), GraphQL schema stitching (plugins extend the schema by SDL
string), and hoisted-node_modules phantom imports that the manifest graph does not
declare. `scripts/check-imports.ts` guards only deep `@vendure/{common,core,
admin-ui}/src` imports, and runs in the release `version` script, not in PR CI.
