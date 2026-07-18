# Module map: medusajs/medusa

- Repo: medusajs/medusa
- Clone URL: https://github.com/medusajs/medusa.git
- Pinned SHA: b15b8522126f094eeb435a0c479d25837a63c260
- Clone date: 2026-07-17
- Evaluator agent: ts-modularity-evaluator (screening pass, Phase 2)
- Protocol state: lab commit b8ea7ba
- Group: B; mechanism claimed: "modules"; ground truth: packages/modules/*

## Chosen method

**explicit-config** (playbook §2 priority 1). Medusa is a Yarn 3 workspace monorepo
(root package.json `workspaces`; `turbo.json` build graph). Module identity is
declared twice, consistently:

1. Every module is its own workspace package under `packages/modules/<name>/` with a
   `package.json` declaring its name (`@medusajs/<name>`) and its dependencies on
   other workspace packages (e.g. packages/modules/product/package.json).
2. The application shell registers each module by name in
   `packages/medusa/src/modules/*.ts` (one registration file per module), matching
   the ground-truth claim.

Provider adapter packages live under `packages/modules/providers/<name>/` and are
also declared workspace packages (root package.json workspaces list includes
`packages/modules/providers/*`).

## Module list (name -> path globs)

48 named units, three categories (category recorded for analysis slicing):

**Commerce domain modules (21)**: api-key, auth, cart, currency, customer,
fulfillment, inventory, order, payment, pricing, product, promotion, rbac, region,
sales-channel, settings, stock-location, store, tax, translation, user
(adjacent domains draft-order and loyalty live in packages/plugins and are NOT
mapped; see exclusions)
- glob per module: `packages/modules/<name>/**`

**Infrastructure modules (13)**: analytics, cache-inmemory, cache-redis, caching,
event-bus-local, event-bus-redis, file, index, link-modules, locking, notification,
workflow-engine-inmemory, workflow-engine-redis
- glob per module: `packages/modules/<name>/**`

**Provider adapters (14)**: analytics-local, analytics-posthog, auth-emailpass,
auth-github, auth-google, caching-redis, file-local, file-s3, fulfillment-manual,
locking-postgres, locking-redis, notification-local, notification-sendgrid,
payment-stripe
- glob per provider: `packages/modules/providers/<name>/**`

Full machine-readable list in medusa.json (same directory).

## Residual

`framework-core` (residual = true): everything else under `packages/` that is part
of the deployable platform but not a module package. Composition by source-file
count (TS/TSX/JS, tests and dist excluded): admin/dashboard 1818,
core/core-flows 824, medusa (app shell: API routes, loaders, module registrations)
751, core/types 705, core/utils 318, core/framework 94, core/js-sdk 60,
plus admin tooling, cli/*, design-system/*, medusa-telemetry, eslint-plugin,
modules-sdk, orchestration, query, workflows-sdk.

Notable: `packages/core/core-flows` (824 files) holds the workflow layer, i.e. the
cross-module business logic; it is as large as all 34 module packages combined
(824 files). Medusa's architecture doc (www/apps/book/.../introduction/architecture)
places the opinionated business logic in workflows ABOVE modules by design, so a
large residual is architectural intent, not mapping failure; metrics touching the
residual describe the framework+workflow remainder, not a designed module.

## Coverage

module_map_coverage = files in named modules / all mapped files
= (824 module files + 62 provider files) / 6995 source files under packages/
= **0.127**.

## Exclusions (one canonical list, reused by LOC, graph, CCI)

- `www/**` (documentation website apps; 229 MB, includes ~2.3M lines of generated
  JSON/YAML API references) — not part of the deployable
- `integration-tests/**` (tests)
- `packages/generated/**` (generated)
- `packages/plugins/**` (draft-order, loyalty: optional plugin packages, not
  modules; logged, not mapped)
- `packages/medusa-test-utils/**` (test tooling)
- `**/__tests__/**`, `**/__mocks__/**`, `**/__fixtures__/**`, `**/__snapshots__/**`,
  `*.spec.*`, `*.test.*`, `*.d.ts` (tests policy: test dirs excluded from
  cross-module edges and LOC; module-owned tests still count for CCI per protocol §7)
- `**/dist/**`, `**/node_modules/**`, `.yarn/**` (build output / vendored)
- `thoughts/`, `memory/`, `CLAUDE.md`, `scripts/` at repo root (maintainer notes and
  repo tooling)

## Guarded-edge annotations

None recorded at screening (blind rule: no dependency graph extracted). To be
annotated in the full evaluation pass.

## Boundary enforcement notes (screening stratification evidence)

- boundary_decl = manifest: per-package `package.json` dependencies between
  `@medusajs/*` workspace packages.
- boundary_enforcement = structural: per-package TypeScript builds ordered by the
  turbo dependency graph; published npm packages can only resolve declared deps.
  CAVEAT: `.yarnrc.yml` sets `nodeLinker: node-modules` (hoisting), so inside the
  monorepo an undeclared `@medusajs/*` import can still resolve at runtime;
  enforcement is real at publish/consume time but leaky in-repo.
- Partial dedicated rules exist: the CI-blocking `lint:medusa` job
  (.github/workflows/action.yml, job `lint-medusa`) runs `@medusajs/eslint-plugin`
  convention rules, which include genuine boundary rules on the data-model channel:
  `link-no-cross-module-relationship` (forbids direct cross-module ORM
  relationships, forcing module links), `no-mikroorm-direct-import`,
  `import-from-framework-not-internal`. These do not check general cross-module
  imports, so the enforcement classification stays `structural`.

## Adapter deltas from the paper's metric definitions

None at screening. Note for the full pass: Medusa's designed inter-module channels
are module links (link-modules), the workflow layer (core-flows), and the event bus;
these are runtime registry channels invisible to import graphs and must be counted
under string_reference_channels, never merged into graph edges.
