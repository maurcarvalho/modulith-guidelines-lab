# Module map — n8n-io/n8n

- Clone URL: https://github.com/n8n-io/n8n.git
- Pinned SHA: 26caaa876f2b787cd665631ce9cf656fd4abca01
- Clone date: 2026-07-17
- Frozen at: SCREENING (Phase 2), blind rule in force (no Study B metrics computed)
- Machine-readable map: data/module-maps/n8n.json (canonical; consumed by LOC, graph, CCI)

## Chosen method

**Explicit boundary config** (playbook §2 priority 1): modules are pnpm workspace
packages. `pnpm-workspace.yaml` declares the package globs (`packages/*`,
`packages/@n8n/*`, `packages/frontend/**`, `packages/extensions/**`,
`packages/testing/**`); every directory carrying a `package.json` under those globs is
a workspace package with its own name and declared `dependencies`/`devDependencies`.
This is the strongest mechanism in the TS/JS evidence order (workspace monorepo,
reinforced by a dedicated boundary checker: see Enforcement below).

73 directories carry a `package.json`. 56 are frozen as named modules; 17 are
excluded by function (below). One extra named module has no `package.json`:
`packages/@n8n/task-runner-python` (Python, `pyproject.toml`), included because it is
first-party application code shipped in the runners sidecar image alongside its JS
sibling `@n8n/task-runner`.

## Module list

Names are the package.json `name` fields; globs in data/module-maps/n8n.json.
Backbone: `n8n` (packages/cli, the deployable entrypoint), `n8n-core`,
`n8n-workflow`, `n8n-nodes-base`, `@n8n/n8n-nodes-langchain`, `@n8n/db`,
`@n8n/config`, `@n8n/di`, `@n8n/decorators`, `@n8n/permissions`, `@n8n/api-types`,
`@n8n/task-runner`, `@n8n/task-runner-python`, plus the frontend workspace
(`n8n-editor-ui`, `@n8n/design-system`, `@n8n/stores`, `@n8n/composables`,
`@n8n/rest-api-client`, `@n8n/i18n`, `@n8n/chat`, `@n8n/frontend-module-sdk`) and
the remaining `@n8n/*` runtime libraries. Full 56-name list in the JSON.

## Excluded packages (17), with reasons

| Package dir | Reason |
|---|---|
| packages/@n8n/typeorm | **vendored fork of TypeORM** (upstream ORM, maintained in-tree); vendored code is out of loc_application and out of the module graph |
| packages/testing/* (7 dirs) | test infrastructure (playwright e2e, containers, perf, janitor, code-health, rules-engine, test-impact) |
| packages/@n8n/backend-test-utils | test infrastructure |
| packages/@n8n/vitest-config, eslint-config, stylelint-config, typescript-config | dev tooling configs |
| packages/@n8n/eslint-plugin-community-nodes | dev tooling (lint plugin) |
| packages/@n8n/create-node | scaffolding template (`npm create` starter) |
| packages/@n8n/benchmark | performance-test harness |
| packages/frontend/@n8n/storybook | dev tooling (storybook host) |

Root-level `scripts/`, `docker/`, `docs/`, `assets/`, `security/`, `patches/`,
`.github/` are build/release infrastructure, excluded (not application modules).

## Exclusions (tests, generated, vendored)

One canonical exclusion list, in the JSON, reused by LOC, graph, and CCI:
node_modules, dist, .turbo, coverage, `__tests__`, `__snapshots__`, `__mocks__`,
test/, tests/, fixtures/, e2e/, mocks/, `*.test.*`, `*.spec.*`, `*.test-d.ts`,
`*.stories.ts`, `*.cy.ts`, `*.d.ts`, lockfiles (pnpm-lock.yaml, uv.lock), and the
excluded package dirs above. NOTE for CCI phase: module-owned test files count as
module files for CCI per protocol step 7; the test-file excludes above scope LOC and
the reference graph, not co-change.

## Residual decision and coverage

`residual: null`. Every application source file lives inside a workspace package
directory; there is no unnamespaced remainder. Named-module coverage of mapped
files is 1.0 by construction (the only unmapped trees are the excluded
infrastructure dirs listed above).

## Scope judgments logged (cross-examination notes)

1. **Monolith criterion**: the product is one deployable, the `n8n` Docker image
   (docker/images/n8n/Dockerfile) built by scripts/build-n8n.mjs from packages/cli
   plus its workspace dependency closure (backend + editor-ui frontend served by the
   same process). docker/images/runners and docker/images/engine are optional
   sidecar/scaling images of the same codebase (runners README: "launched as a
   sidecar container to the main n8n container", preview feature). Judged a single
   deployable platform; sidecars are not independent services with their own domains.
2. **Frontend in scope**: editor-ui and frontend libs count toward loc_application
   per protocol step 2, and are named modules (they are workspace packages with
   declared deps like any other).
3. **`@n8n/task-runner-python`** included as a named module despite not being a pnpm
   package (Python; first-party, ships in the runners image).
4. Some named modules are developer-facing published tools rather than parts of the
   deployable (`n8n-node-dev`, `@n8n/node-cli`, `@n8n/scan-community-package`,
   `@n8n/extension-sdk`, `@n8n/mcp-browser-extension`, `@n8n/local-gateway`); kept
   as named modules because they are domain-scoped workspace packages, but flagged
   here so the measurement phase can report sensitivity of graph metrics to their
   inclusion.
5. `@n8n/json-schema-to-zod` appears to be an adopted/forked utility library but is
   n8n-maintained application-facing code; kept (unlike typeorm, whose README is
   upstream TypeORM's).

## Guarded-edge annotations

None recorded at screening (blind rule: no dependency graph built). Placeholder for
measurement phase. Known TS/JS invisible channels to quantify then: dynamic
`import()`/computed `require()`, DI container tokens (`@n8n/di`), tsconfig path
aliases (e.g. `@nodes-testing/*` alias into packages/core, exempted by the repo's own
boundary ratchet), vite virtual modules (`~icons/*`, declared as
`implicitDependencies` in turbo.json).

## Adapter deltas from the paper's metric definitions

None at screening. Module = workspace package (declared deps in each package.json
form the declared graph for the measurement phase).

## Bot / service-account audit (Amendment 2)

Matched by standard pattern in the 24-month window: aikido-autofix[bot],
github-actions[bot], n8n-assistant[bot], n8n-cat-bot[bot],
n8n-release-tag-merge[bot], renovate[bot] (381 commits total excluded).
Kept as humans: Benjamin Roedell <benjaminrobot@gmail.com> ("robot" is part of a
personal address; 1 commit), "Mendral AI" <sam+githubbot@mendral.com> (ambiguous
AI-branded account, 1 reviewed CI-tweak commit #28148; retained, immaterial to the
gate either way).
