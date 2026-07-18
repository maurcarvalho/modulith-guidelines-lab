# Module map: twentyhq/twenty (frozen at screening)

- Repo: twentyhq/twenty
- Clone URL: https://github.com/twentyhq/twenty.git
- Pinned SHA: dcd6683cac80aa3d0c9ec199372cacc8020b5e64
- Clone date: 2026-07-17
- Evaluator agent: ts-js-evaluator (screening mode, Phase 2; blind rule honored: no dependency graph, no co-change, no ISI)
- Protocol state: lab working tree at screening date (lab repo pre-initial-commit; protocol files EVALUATION-PROTOCOL.md + MEASUREMENT_PLAYBOOK.md as of 2026-07-17)

## Chosen method

`explicit-config` (playbook §2 priority 1), two declared tiers, both explicit:

1. **Workspace package tier (Nx)**: `nx.json` (workspaceLayout apps/libs = `packages/`),
   per-package `project.json` with `tags` (`scope:backend`, `scope:frontend`,
   `scope:shared`), enforced by the custom oxlint rule
   `twenty/enforce-module-boundaries` (packages/twenty-oxlint-rules/rules/enforce-module-boundaries.ts,
   a port of `@nx/enforce-module-boundaries` after the repo's ESLint-to-oxlint
   migration), configured in `packages/twenty-server/.oxlintrc.json` (scope:backend ->
   scope:shared|backend) and `packages/twenty-front/.oxlintrc.json` (scope:frontend ->
   scope:shared|frontend), severity "error".
2. **In-app module tier (NestJS)**: the backend declares modules as first-class NestJS
   `*.module.ts` units organized in three declared families:
   `packages/twenty-server/src/modules/*` (product domain),
   `src/engine/core-modules/*` (platform), `src/engine/metadata-modules/*`
   (metadata engine). Root `CLAUDE.md` documents "NestJS modules for feature
   organization". This tier declares module identity only; dependency constraints
   exist only at the package tier (three coarse scopes).

## Module-naming rule (objective, applied programmatically)

A NAMED module is (a) a direct subdirectory of one of the three declared families
containing at least one `*.module.ts` NestJS declaration, family-qualified to avoid
collisions (`modules/messaging` vs `core-modules/messaging` both exist), or (b) a
backend-consumed workspace lib package (`pkg/twenty-shared`, `pkg/twenty-emails`,
`pkg/twenty-client-sdk`, per `packages/twenty-server/package.json` dependencies).

Counts at the pinned SHA:

| Family | Dirs | With `*.module.ts` (named) |
|---|---|---|
| src/modules (product domain) | 22 | 17 |
| src/engine/core-modules (platform) | 77 (excl. `__mocks__`) | 70 |
| src/engine/metadata-modules (metadata) | 73 | 56 |
| backend lib packages | 3 | 3 |
| **Total named** | | **146** |

Family dirs WITHOUT a `*.module.ts` (5 + 8 + 17, mostly single-file standard-object
entity dirs such as `modules/person`, `modules/company`, `modules/opportunity`,
`modules/attachment`, and `metadata-modules/flat-*` entity buckets) go to the
residual, not to named modules: they declare data shapes, not modules.

## Residual

`server-platform-infra` (marked `residual` in the JSON; does not count toward the
3-named minimum): remainder of `packages/twenty-server/src` (engine infrastructure:
`api`, `twenty-orm`, `workspace-manager`, `guards`, `decorators`, `middlewares`,
`subscriptions`, `dataloaders`, caches, `database/`, `command/`, `queue-worker/`,
`utils/`, `filters/`, `constants/`, root files) plus the family dirs without module
declarations listed above.

## Coverage

`module_map_coverage` = files in named modules / all mapped files
= 4504 / 6638 = **0.679** (non-test `.ts` files over `packages/twenty-server/src` +
the 3 lib package `src/` trees, after the canonical exclusions). Largest named
modules by file count: pkg/twenty-shared 676, modules/workflow 294,
modules/messaging 221, core-modules/application 216, metadata-modules/ai 165.

## Scope decisions (logged; the study's most attackable judgments)

- **Deployable**: single platform image `twentycrm/twenty` runs both `server` and
  `worker` services (packages/twenty-docker/docker-compose.yml); the React SPA
  (twenty-front) is built into the same product. Application closure used for
  `loc_application`: twenty-server, twenty-front, twenty-shared, twenty-ui,
  twenty-emails, twenty-front-component-renderer, twenty-client-sdk, twenty-sdk.
- **Frontend scoped OUT of the module graph** (twenty-front, twenty-ui,
  twenty-front-component-renderer, twenty-sdk): it counts toward `loc_application`
  per protocol step 2, but the frozen module map covers the backend platform + its
  lib closure. twenty-front has its own `src/modules/*` feature tree (~60 dirs
  mixing domain and UI-technical concerns); mapping it would duplicate domain names
  across packages whose only cross-package channel is the GraphQL API, not imports.
  Precedent: chatwoot (Vue SPA scoped out), gitlabhq (workhorse scoped out).
- **Non-application packages excluded entirely**: twenty-website (separate marketing
  deployable), twenty-docs, twenty-zapier, twenty-cli, twenty-e2e-testing,
  twenty-docker, twenty-apps, twenty-companion, twenty-claude-skills,
  twenty-codex-plugin, twenty-oxlint-rules, twenty-utils (consumed by no deployable
  entry point), create-twenty-app.

## Exclusions (canonical list, in twenty.json `exclude`)

node_modules, dist, build, coverage, `generated`/`generated-metadata`/
`generated-admin` dirs (GraphQL codegen), `locales` (i18n), tests
(`*.spec.ts`, `*.integration-spec.ts`, `*.test.ts(x)`, `__tests__`, `__mocks__`,
`testing`, `.storybook`, `*.stories.*`). Tests are excluded from cross-module edges
per playbook; module-owned test files still count as module files for CCI (Phase 3).

## Guarded-edge annotations

None recorded at screening (blind rule: no graph extracted). To be annotated in
Phase 3.

## Adapter deltas from the paper's metric definitions

None at screening. Phase 3 note: the declared dependency graph exists only at the
package tier (workspace package.json deps + oxlint scope constraints); the 143
NestJS-tier modules declare identity but no edges, so Study B `edges_declared` at
the NestJS tier will be n/c `no-declared-graph` while package-tier edges are
declared and enforceable.

## Bot / service accounts (Amendment 2 audit)

Standard pattern matches found in 24-month history: `github-actions[bot]` (1508),
`dependabot[bot]` (90), `gitstart-app[bot]` (48), `twenty-pr[bot]` (20). Author
audit of the remaining top authors found no additional per-repo service accounts.
