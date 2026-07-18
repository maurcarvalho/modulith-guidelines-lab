# Module map: backstage/backstage

- Repo: backstage/backstage
- Clone URL: https://github.com/backstage/backstage.git
- Pinned SHA: 79c1d5836203d1876c6fde9b9a19c517236331d6
- Clone date: 2026-07-17
- Evaluator agent: typescript-modularity-evaluator (Phase 2 screening, group B)
- Protocol state: lab tree at screening time (EVALUATION-PROTOCOL.md + MEASUREMENT_PLAYBOOK.md as of 2026-07-17)
- Frozen at screening (blind rule respected: no Study B metric computed)

## Chosen method

Explicit boundary config (playbook §2 priority 1): yarn workspaces. Root
`package.json` declares `"workspaces": ["packages/*", "plugins/*"]`; every one
of the 229 matched directories (71 under `packages/`, 158 under `plugins/`)
carries its own `package.json` manifest with a declared name and declared
dependencies. Module name = the npm package name from the manifest
(e.g. `@backstage/plugin-catalog-backend` -> `plugins/catalog-backend/**`);
one glob per module; machine-readable list in `data/module-maps/backstage.json`.

This matches the repos.json ground truth ("plugins/* and packages/*
(workspaces)") exactly. No Nx (`nx.json` absent), no dependency-cruiser config;
the boundary mechanism is workspace manifests enforced by the repo's own
`@backstage/eslint-plugin` (see Boundary enforcement below).

## Module list (name -> path glob)

229 named modules, one glob each, in `data/module-maps/backstage.json`:

- 158 plugins: `plugins/<dir>/**`. These are the domain/feature-oriented
  partitions: plugin families such as catalog (catalog, catalog-backend,
  catalog-common, catalog-node, catalog-react + provider modules), scaffolder,
  techdocs, search, auth (+ ~20 auth provider modules), app, permission,
  notifications, signals, events, kubernetes-common, proxy, user-settings, etc.
  Backstage's package naming encodes architecture roles in suffixes
  (`-backend`, `-common`, `-node`, `-react`, `-backend-module-*`); a family
  rollup (e.g. all catalog* packages -> one "catalog" module) is a legitimate
  alternative aggregation and is left to the analysis phase as a slice, NOT
  baked into the frozen map: the declared boundary unit under the repo's own
  mechanism is the workspace package.
- 71 packages: `packages/<dir>/**`. Framework/technical infrastructure
  (core-app-api, core-components, backend-defaults, cli + cli modules, config,
  catalog-client, catalog-model, ...) plus the reference deployable
  (`packages/app` = example-app frontend, `packages/backend` = example-backend).

Character note (logged for analysis, not a map decision): the >= 3 named
DOMAIN modules gate is satisfied by the plugin tree alone (catalog, scaffolder,
techdocs, search, auth, permission, notifications, events, ... are
domain/feature partitions); the 71 `packages/*` units are predominantly
technical framework infrastructure. The domain/technical split follows the
`plugins/` vs `packages/` top-level partition almost exactly.

## Residual module

None (`residual: null`). Every file in the mapped scope (`packages/**`,
`plugins/**`) belongs to exactly one workspace package directory.
Coverage: 9,566 of 9,567 files in the scope are inside a named module
(the one stray file is a top-level README in the plugins/ dir);
module_map_coverage = 0.9999 (report as 1.0).

## Scope decisions

- The measured system is the platform composed inside this repo:
  `packages/*` + `plugins/*` (both frontend and backend; the frontend is part
  of the deployable and counts toward loc_application per protocol step 2).
- OUTSIDE map scope (excluded from LOC-application, graph, and CCI mapping;
  canonical exclusion list in backstage.json `exclude`):
  - `microsite/**`, `docs/**`, `docs-ui/**`, `beps/**` — website/documentation,
    not the deployable (docs Markdown dominates raw repo LOC: 834k of 1.67M).
  - `contrib/**` — community contribution examples.
  - `scripts/**` — repo maintenance scripts (release tooling, verification).
  - `workspaces/**` — a NESTED yarn workspace root (`workspaces/ui`) with its
    own yarn.lock/backstage.json; scaffolding only at HEAD (97 LOC), not part
    of the root workspace graph.
  - `.yarn/**`, `**/node_modules/**`, `**/dist/**`, `**/dist-types/**`,
    `dist-storybook/**`, `yarn.lock` — vendored/generated.
- Tests policy: test files (`*.test.*`, `*.spec.*`, `*.stories.*`,
  `__mocks__`, `__fixtures__`, `__testUtils__`, `__snapshots__`, `fixtures`,
  `e2e-tests`) are excluded from LOC-application and from the future reference
  graph, but per protocol step 7 module-owned test files DO count as module
  files for CCI (test co-change is co-change): the CCI runner must apply the
  exclude list minus the test patterns. Test code is large here (~360k LOC of
  TS inside packages+plugins is test/story/fixture code vs 327k application
  code).
- Test-support packages that are themselves published workspace packages
  (`packages/test-utils`, `packages/backend-test-utils`,
  `packages/e2e-test-utils`, `packages/e2e-test`) remain named modules (they
  are declared boundary units); their file contents fall under the test
  exclusions where the patterns match.

## Monolith-criterion judgment (gate c, logged as instructed)

Judged PASS as a single deployable platform, with both sides recorded:

- FOR: at HEAD the repo contains a reference deployable that composes the
  plugin catalog into ONE platform: `packages/backend` (example-backend) loads
  27 `backend.add(import('@backstage/plugin-*'))` features plus a
  createBackendFeatureLoader yielding 4-5 search features into a single Node
  process (`packages/backend/src/index.ts`), and serves the compiled frontend
  from the same process via `@backstage/plugin-app-backend`
  (packages/backend/src/index.ts:46). `packages/app` (example-app) composes 31
  `@backstage/plugin-*` frontend packages into one SPA. One repo-root
  `app-config.yaml` configures the whole platform; root script `docker-build`
  builds ONE image (`packages/backend/Dockerfile`); `docs/deployment/`
  documents single-image Docker/K8s deployment. This composition is exactly
  the claimed mechanism ("plugin architecture (the whole product)"):
  plugins are modules deployed inside a single application, not services.
- AGAINST (logged, did not flip the judgment): the repo is simultaneously a
  framework whose 229 packages are published independently to npm
  (deploy_packages.yml "Deploy Packages", changesets-based); the in-repo app
  is named example-app/example-backend and is `private: true`; most
  third-party product plugins migrated out to backstage/community-plugins, so
  the plugin tree at HEAD is the core plugin families plus provider modules.
  The measured system is therefore the platform as composed in this repo (the
  reference deployable plus the module catalog it draws from), and Study B
  results must be read as measuring the framework monorepo's internal
  modularity, not an end-user installation.

## Boundary enforcement (stratification facts, evidence)

- boundary_decl = manifest: per-package `package.json` dependencies between
  workspace packages declare the module dependency graph (edges ARE declared
  here, unlike registry-only mechanisms).
- boundary_enforcement = dedicated-tool: in-repo `@backstage/eslint-plugin`
  (packages/eslint-plugin/) enforces the manifests at lint time. Rules enabled
  repo-wide via `plugin:@backstage/recommended` extended by the backstage-cli
  lint config (packages/cli/config/eslint-factory.js):
  - `@backstage/no-undeclared-imports`: error (import must be declared in the
    importer's package.json)
  - `@backstage/no-forbidden-package-imports`: error (no deep imports into
    another package's internals past its declared surface)
  - `@backstage/no-relative-monorepo-imports`: error (no ../ escape across
    package boundaries)
  - `@backstage/no-self-package-imports`: error
  - `@backstage/no-mixed-plugin-imports`: WARN only (architecture-role
    restrictions between plugin packages, e.g. frontend plugin importing
    another plugin's backend); annotate as the soft edge of the mechanism.
- boundary_ci_blocking = true: `.github/workflows/ci.yml` (on: pull_request)
  step "lint changed packages" runs `yarn backstage-cli repo lint --since
  origin/master` with no continue-on-error; error-severity boundary rules fail
  the pipeline. The `no-mixed-plugin-imports` rule, being warn-level, does NOT
  block: blocking applies to the manifest-consistency rules.

## Guarded-edge annotations

`packages/backend/src/index.ts` contains config-guarded dynamic plugin loads
(e.g. `if (config.has('search.elasticsearch')) yield import(...)`, and the
search feature loader). These are guarded/optional composition edges: annotate
them when the actual graph is built (Study B), do not count them as
unconditional edges.

## Adapter deltas from the paper's metric definitions

None at screening. Flag for Study B: (1) declared edges = workspace-package
dependencies in manifests (dependencies + devDependencies + peerDependencies
must be handled per playbook; `no-undeclared-imports` distinguishes prod/dev
usage); (2) public surface per package = `exports`/`main`/`types` fields plus
generated api-report.md files (api-extractor), usable for API Boundary Ratio;
(3) type-only imports share should be recorded (large `-common` packages are
type/isomorphic contract packages by design).
