# Module map: documenso/documenso

- Clone URL: https://github.com/documenso/documenso.git
- Pinned SHA: 40472bc26c1a78f4c77507e967253a0b2a68d3e7
- Clone date: 2026-07-17
- Group: B (claimed mechanism: turborepo packages; ground truth: packages/*, apps/*)
- Frozen at screening (Phase 2, blind rule honored: no dependency graph, CCI, or ISI computed)

## Chosen method

**explicit-config** (playbook §2 highest priority). The repo is an npm-workspaces +
Turborepo monorepo: root `package.json` declares `"workspaces": ["apps/*", "packages/*"]`,
`turbo.json` drives the task graph, and every workspace package declares its internal
dependencies as `@documenso/*` entries in its own `package.json`. `ARCHITECTURE.md`
documents the same decomposition explicitly (apps table + core packages table), so the
map is both configured and documented. The seed's ground-truth claim ("packages/*,
apps/*") is verified live: it is exactly the workspaces globs.

## Module list (name -> path globs)

11 named modules, all functional workspace packages of the single deployable platform:

| Module | Path glob | Source files (ts/tsx, tests excluded) | Character |
|---|---|---|---|
| remix | apps/remix/** | 523 | main application (React Router + Hono server; serves UI, /api/v1, /api/v2, /api/trpc, /api/jobs) |
| openpage-api | apps/openpage-api/** | 26 | public analytics API (ancillary, reads same Prisma DB) |
| api | packages/api/** | 16 | REST API v1 (ts-rest) |
| auth | packages/auth/** | 30 | authentication (OAuth, WebAuthn) |
| ee | packages/ee/** | 58 | enterprise edition features |
| email | packages/email/** | 71 | email templates + mailer transports |
| lib | packages/lib/** | 547 | core business logic (server-only / client-only / universal) |
| prisma | packages/prisma/** | 25 | database layer (Prisma schema, client, guards) |
| signing | packages/signing/** | 4 | PDF signing transports (local P12, Google Cloud KMS) |
| trpc | packages/trpc/** | 442 | tRPC API layer (API v2) |
| ui | packages/ui/** | 136 | UI component library (shadcn/Radix) |

Total mapped source files: 1878. Note on character: module identity is explicitly
declared (workspace manifests), which is what qualifies the map as explicit-config,
but roughly half the packages are technical-layer partitions (lib, trpc, api, prisma,
ui) rather than domain partitions; auth, email, signing, ee are capability-oriented.
This is logged as a finding about the project's decomposition style, not adjusted away.

## Exclusions (canonical list, reused by LOC, graph, and CCI)

- `node_modules/**` (vendored)
- `apps/docs/**` (Nextra documentation site: separate non-product deployable, 163 mdx/ts files, ~23.6k LOC)
- `packages/app-tests/**` (Playwright e2e test package, ~38.1k LOC)
- `packages/assets/**` (static binary assets: fonts, images, PDF fixtures; 0 ts files)
- `packages/tsconfig/**`, `packages/tailwind-config/**` (config-only packages, 3 files)
- `packages/lib/translations/**` (lingui .po catalogs + compiled .js, ~72.5k PO lines)
- `packages/prisma/migrations/**` (generated SQL migrations), `packages/prisma/seed/**` (seed data)
- `assets/**`, `patches/**`, `docker/**`, `scripts/**`, `.github/**` (repo tooling, not module code)
- Test files inside modules (`*.test.ts(x)`, `*.spec.ts(x)`, `*.stories.ts(x)`) excluded from LOC/file counts; per protocol they DO count as module files for CCI in Phase 3.

## Residual decision and coverage

`residual: null`. The workspaces globs cover every source directory; everything outside
the 11 named modules is an explicit exclusion (docs site, e2e tests, assets, config
packages), not an unnamespaced remainder. module_map_coverage = 1.0 over in-scope
source files (1878/1878).

## Bot / service accounts (Amendment 2 audit)

Standard pattern only: `github-actions[bot]` (30 commits in 24 months, translation
sync via crowdin workflows). No per-repo service accounts found in the top-30 author
audit. `@documenso/nodemailer-resend` is an external pinned dependency (v5.0.0), not a
workspace package.

## Guarded-edge annotations

None recorded at screening (Phase 3 concern). Known point to check later: npm
workspaces hoist all `@documenso/*` packages into the root `node_modules`, so an
import of an UNDECLARED sibling package still resolves and typechecks; declared
package.json edges are declaration without mechanical enforcement. No
dependency-cruiser / eslint-boundaries / nx config exists (lint is Biome,
`biome.json`, style-level only).

## Adapter deltas from the paper's metric definitions

None at screening. Declared graph for Phase 3 = the `@documenso/*` dependency entries
in each workspace package.json (13 internal edges among the 11 mapped modules at this
SHA, counting apps' dep lists minus excluded config/asset packages).
