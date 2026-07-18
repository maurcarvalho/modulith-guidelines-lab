# Module map: strapi/strapi

- URL: https://github.com/strapi/strapi.git
- SHA: 878314aff3a80bfd0671ab10875193bf4def82ca
- Clone date: 2026-07-17
- Group: B (self-described modular platform: monorepo packages + plugin system)
- Evaluator: ts-js modularity evaluator (screening mode, Phase 2)
- Protocol: agents/EVALUATION-PROTOCOL.md; frozen at screening

## Chosen method

**explicit-config** (playbook §2 tier 1). The repo is a yarn 4 workspace monorepo
(`package.json` `workspaces: ["packages/*", "packages/*/*", ...]`) with Nx as the
task orchestrator (`nx.json`); Nx derives its project graph from the workspace
package manifests. Module identity is declared by each package's `package.json`;
the declared dependency graph (for Phase 3, not extracted here) is the set of
`@strapi/*` / workspace entries in each package's `dependencies`. This matches and
refines the repos.json ground-truth claim `packages/*`: the real workspace glob is
two-level (`packages/*/*` for core/plugins/providers/cli/generators/utils families).
`lerna.json` remains for versioned publishing only.

## Module list (37 named modules; no residual)

| Family | Modules |
|---|---|
| packages/core/* (15) | admin, content-manager, content-releases, content-type-builder, core, data-transfer, database, email, openapi, permissions, review-workflows, strapi, types, upload, utils |
| packages/plugins/* (7) | plugin-cloud, plugin-color-picker, plugin-documentation, plugin-graphql, plugin-i18n, plugin-sentry, plugin-users-permissions |
| packages/providers/* (8) | provider-email-{amazon-ses,mailgun,nodemailer,sendgrid,sendmail}, provider-upload-{aws-s3,cloudinary,local} |
| packages/cli/* (3) | cli-cloud, cli-create-strapi, cli-create-strapi-app |
| packages/generators (1) | generators |
| packages/utils/* (3) | logger, typescript-utils, upgrade |

Path globs per module are in `data/module-maps/strapi.json` (one glob each:
`packages/<family>/<name>/**`). Named domain modules comfortably exceed the 3
minimum: content-manager, content-type-builder, upload, email, permissions,
review-workflows, content-releases, i18n, users-permissions, etc. are
capability/domain partitions, not layers. Coverage 1.0 over the mapped scope
(every included file under packages/ belongs to exactly one workspace package);
residual: none.

## Exclusions (canonical list, shared by LOC, graph, CCI)

- Generated/vendored: node_modules/**, .yarn/** (vendored yarn release), **/dist/**,
  **/build/**, **/coverage/**, yarn.lock
- Non-application top-level: examples/** (sample apps), docs/**, tests/** (repo-level
  e2e + cli test suites), scripts/** (release/build tooling), templates/**, public/**,
  .github/**
- Test-utility packages: packages/admin-test-utils/**, packages/utils/api-tests/**
- Toolchain packages (devDependency-only, no shipped platform code):
  packages/utils/eslint-config-custom/**, packages/utils/tsconfig/**,
  packages/utils/vitest-config/**
- Tests policy: **/__tests__/**, **/__mocks__/**, **/tests/**, **/test/**, **/e2e/**,
  *.test.*, *.spec.* excluded from loc_application and (Phase 3) from cross-module
  edges and ISI sampling; module-owned test files DO count as module files for CCI
  per protocol §7
- Locale data: **/translations/*.json (275 files of i18n message JSON). A handful of
  small helper .ts files living inside translations/ dirs (e.g.
  packages/core/admin/admin/src/translations/languageNativeNames.ts) are swept out
  by the same dir pattern; the under-count is a few hundred lines and is logged here.

## Monolith-criterion judgment (gate c)

Strapi is a platform monorepo, framework-core-like: the packages compose ONE
deployable runtime. `@strapi/strapi` assembles the single Node process that serves
both the content API and the admin panel; plugins/providers are loaded in-process
via the plugin registry. `docker-compose.dev.yml` ships databases only (postgres,
mysql), no service topology; `examples/getstarted` is a single Strapi application.
No independently deployed services exist at HEAD. Judgment: passes the monolith
criterion as a single deployable platform; the repo ships the platform rather than
an end-user app instance (same category as other framework-core corpus entries).

## Boundary declaration and enforcement (stratification facts)

- boundary_decl = **manifest**: per-package `package.json` dependency declarations
  within yarn workspaces. `nx.json` is task-runner config only: no project tags and
  no `@nx/enforce-module-boundaries` anywhere (grep across json/js/mjs/yml/cjs found
  no enforce-module-boundaries, no dependency-cruiser).
- boundary_enforcement = **dedicated-tool**: the shared ESLint config
  (`packages/utils/eslint-config-custom/back/index.js` and `front/typescript.js`)
  sets `import/no-extraneous-dependencies: error`; 37 package-level `.eslintrc.cjs`
  files extend it. Importing a workspace package not declared in the importer's
  manifest fails lint, which is exactly the manifest-graph boundary check for this
  mechanism. Caveat: `nodeLinker: node-modules` (hoisted), so the module system
  itself would resolve undeclared imports; the lint rule is the enforcement layer.
- boundary_ci_blocking = **true**: `.github/workflows/tests.yml` runs
  `yarn nx affected --target=lint` on every pull_request, and the aggregate
  `test_result` job exits 1 when any needed job (incl. lint) fails.

## Merge convention and bot audit

- Convention: **squash** (dominant). 1600/2132 non-merge 24-month subjects end in
  `(#NNNN)`; 473 merge commits exist but 236 are branch-sync merges (main<->develop,
  develop->feature) and 237 are `Merge pull request` integrations (~13% of PR
  integrations), so squash dominates.
- Bot/service accounts (Amendment 2): `dependabot[bot]` (115 commits in 24 months).
  Author-frequency audit found no per-repo service accounts.

## Notes for Phase 3 (no metrics computed at screening; blind rule honored)

- Root build scripts pass `--nx-ignore-cycles` on every nx invocation: the task
  graph tolerates cycles among workspace projects. Recorded as a config observation
  only; actual cycle measurement belongs to Phase 3.
- Known invisible channels to quantify later: plugin registry (strapi plugin
  loading by name), content-type/UID string references (e.g. `plugin::upload.file`,
  `api::...`), DI-style `strapi.service('...')` lookups, lifecycle hooks, admin
  injection zones. NOT merged into graph edges.
- loc_tier claimed ~500k in repos.json; measured loc_application is 237,643
  (code languages only, exclusions above) and loc_total 610,862 repo-wide; the seed
  tier evidently counted tests/examples/JSON data.
