# Module map: TryGhost/Ghost

- Clone URL: https://github.com/TryGhost/Ghost.git
- Pinned SHA: 6e15b9d5bcceffcfef78e488f30692ce370ba928
- Clone date: 2026-07-17
- Group: B (claimed mechanism: "decomposed into packages while staying a monolith")
- Frozen at screening (Phase 2, blind: no Study B metrics computed)

## Chosen method

Explicit boundary config (playbook §2 priority 1): `pnpm-workspace.yaml` declares the
workspace globs (`ghost/*`, `apps/*`, `koenig/*`, `packages/**`, plus tooling
workspaces `configs/*`, `scripts`, `e2e`), and every module carries its own
`package.json` manifest with `workspace:` dependency declarations. pnpm uses an
isolated (non-hoisted per-package) node_modules layout, so a cross-package import
must be declared to resolve: the manifest is both the identity artifact AND a
dependency declaration (expect a computable declared graph at measurement time).
A second explicit boundary artifact exists at the root: `.dependency-cruiser.cjs`
(160 lines, 9 `forbidden` rules, all severity `error`) declaring layer boundaries
inside `ghost/core/core/` (shared/frontend/server separation with a named proxy
seam and explicit leak allowlists) and app-layer rules over `apps/*`
(shade/admin-x-design-system as leaves, framework below feature apps, public UMD
apps forbidden from admin libs). Run blocking in CI (`job_lint` step
"Lint boundaries" in `.github/workflows/ci.yml`, root script `lint:boundaries`).

## Ground-truth deviation (the key judgment for this repo)

repos.json claims ground truth "ghost/* (workspaces)". At this HEAD `ghost/*`
contains only TWO workspaces: `ghost/core` (the Node/Express Ghost server) and
`ghost/admin` (the legacy Ember admin client). The historic ~70 `ghost/*` packages
of the 2022-2023 decomposition era were consolidated back into `ghost/core`
(visible in `ghost/core/core/server/services/*`). The package decomposition at HEAD
lives in the OTHER workspace groups: `apps/*` (React admin + public UI apps),
`koenig/*` (editor packages, merged in from the former TryGhost/Koenig repo), and
`packages/*` (shared backend libraries). Decision: modules = workspace packages
across all four product groups; the ground-truth mechanism (workspace packages) is
present, but the specific `ghost/*` glob no longer carries the decomposition.

## Residual decision

`ghost/core` is marked RESIDUAL. It is a named workspace package, but it is the
consolidated monolith remainder: the entire backend domain (server, models, API,
services, data/schema, migrations, theme-rendering frontend) lives inside it as
internal directories, not workspace boundaries. Treating it as one designed module
among 34 would misdescribe the system; metrics involving it describe the monolith
remainder. Named modules = the 33 other product workspace packages.

- module_map_coverage = 2721 / (2721 + 1613) mapped source files = **0.6278**.
  37.2% of mapped source FILES live in the residual `ghost/core`; note core files
  are on average much larger, so the residual's LOC share is higher than its file
  share (the honest picture: a large backend monolith with a genuinely
  package-modular frontend/editor periphery).

## Module list (name -> path globs)

33 named modules (workspace packages):

- `ghost-admin` -> `ghost/admin/**` (legacy Ember admin client, built into core)
- apps/* (12): `admin`, `activitypub`, `admin-toolbar`, `admin-x-design-system`,
  `admin-x-framework`, `admin-x-settings`, `announcement-bar`, `comments-ui`,
  `portal`, `shade`, `signup-form`, `sodo-search` -> `apps/<name>/**`
- koenig/* (13): `kg-card-factory`, `kg-clean-basic-html`, `kg-converters`,
  `kg-default-cards`, `kg-default-nodes`, `kg-default-transforms`,
  `kg-html-to-lexical`, `kg-lexical-html-renderer`, `kg-markdown-html-renderer`,
  `kg-simplemde`, `kg-unsplash-selector`, `kg-utils`, `koenig-lexical`
  -> `koenig/<name>/**`
- packages/* (7): `adapter-redirects-base` -> `packages/adapters/redirects-base/**`,
  `adapter-route-settings-base` -> `packages/adapters/route-settings-base/**`,
  `adapter-scheduling-base` -> `packages/adapters/scheduling-base/**`,
  `adapter-sso-base` -> `packages/adapters/sso-base/**`,
  `custom-field-types` -> `packages/custom-field-types/**`,
  `i18n` -> `packages/i18n/**`,
  `parse-email-address` -> `packages/parse-email-address/**`

Residual module `core` -> `ghost/core/**`.

## Exclusions (canonical list, reused by LOC / graph / CCI)

See `data/module-maps/ghost.json` "exclude". Rationale:

- `configs/*` (internal eslint/tsc/vitest config packages), `scripts/`
  (release/build tooling), `e2e/` (Playwright suite), `packages/_template/`
  (scaffold, excluded from the workspace itself), `packages/testing/`
  (test-data helper package), `apps/_shared/` (two vite helper files, not a
  workspace package): tooling/test infrastructure, not domain modules.
- `**/test/`, `**/tests/`, `**/__tests__/`, `**/__mocks__/`, `**/mocks/`,
  `**/fixtures/`, `*.test.*`, `*.spec.*`, `*.stories.*`: tests policy (excluded
  from LOC and graph; module-owned tests re-enter for CCI per protocol §7).
- `packages/i18n/locales/` (60+ locales of JSON translation data), `.github/`,
  `docs/`, `adr/`, `docker/` (compose/dev images), `.agents/.claude/.codex/.cursor/
  .devcontainer/.vscode` (agent/editor config): data/config, not application code.
- Generated/vendored: `node_modules/`, `.nxcache/`, `dist/`, `build/`, `built/`,
  `umd/`, `es/`, `types/`, `coverage/`, `coverage-next/`, `pnpm-lock.yaml`,
  `ghost/core/content/themes/` (casper + source git submodules, `ignore = all`,
  empty in this clone: 0 files).

## Guarded-edge annotations

`.dependency-cruiser.cjs` encodes sanctioned/leak allowlists rather than
`defined?`-style runtime guards: `frontend-to-server-via-proxy-only` allowlists 8
files (1 sanctioned seam `core/frontend/services/proxy.js`, 5 composition-root
wirings, 3 leaks marked "fix first"); `server-not-frontend` allowlists 3 files
(1 composition root, 2 route-settings leaks). At measurement time these allowlisted
edges should be recorded as guarded/annotated violations, not clean edges.

## Known invisible channels (for the measurement phase, not counted at screening)

Adapter registry (`packages/adapters/*` base classes resolved by name/config at
runtime), Ghost's internal event bus (`server/lib/common/events`, named in the
depcruise comments), DI-by-require service singletons in `ghost/core`, Ember
resolver string lookups in `ghost/admin`, micro-frontend runtime loading (Ember
`AdminXComponent` dynamically imports React app bundles by asset URL; public apps
loaded via `{{ghost_head}}`-injected script tags), `source` export-condition dual
resolution in kg-* packages, Tinybird analytics datafiles/pipes.

## Bot/service-account audit (Amendment 2)

Standard pattern catches everything found in the 24-month window: `renovate[bot]`,
`tryghost-renovate[bot]`, and "Ghost CI" (authors as `41898282+github-actions[bot]@
users.noreply.github.com`). No non-`[bot]` service-account emails found
(`vershwal.princi@gmail.com` is a human; substring 'ci' false positive). No extra
per-repo patterns needed.

## Merge convention

squash: 55 merge commits vs 8664 non-merge in the 24-month window; 2526/3445
(73.3%) of last-6-month subjects end in `(#NNNN)` (the remainder is dominated by
renovate direct pushes to main).

## Measurement-phase annotations (Phase 3, 2026-07-18)

- **Declared graph realized**: 58 workspace: edges among the 34 mapped packages
  (40 `dependencies`, 18 `devDependencies`); actual graph 53 edges, all 53
  declared (violations 0); 5 declared edges have no observed import at HEAD
  (declared_unused_edges, listed in data/raw/ghost/metrics.json). One of the
  unused edges (admin-x-design-system -> shade, a declared dep) would VIOLATE
  the repo's own `admin-x-design-system-is-leaf` depcruise rule if ever
  imported: the manifest permits what the boundary tool forbids; the tool wins
  at import time.
- **Guarded edges verified**: the 11 allowlisted files of `.dependency-cruiser.cjs`
  (8 frontend->server, 3 server->frontend) are all INSIDE the residual
  `ghost/core`; they never appear in the module graph, so guarded_violations = 0
  at module level. The repo's own boundary lint re-executed at this SHA: exit 0.
- **Adapter delta (god modules)**: each side's 3x-median rule applied only where
  that side's median >= 1 (median fan-out 0.5 makes the fan-out rule
  structurally inert; same reading as the canvas-lms evaluation).
- **Adapter delta (public surface)**: surface = exported symbols reachable from
  each package's exports/main entrypoints, source-resolved (build outputs
  dist/es/types fall back to their src twins), following relative
  `export ... from` chains; .json entrypoints skipped. Public UMD apps
  legitimately export 0 symbols (script-tag contract). Residual core's `ghost`
  manifest exports only the bootstrap (surface 0).
- **Channel policy**: string/runtime channels (DomainEvents, server events bus,
  adapter-manager name resolution, Ember @service string DI, URL-based dynamic
  import of the koenig UMD bundle, ghost_head script injection of public apps)
  are counted in metrics.json string_reference_channels and NEVER merged into
  graph edges. The runtime app-loading channels are the real integration seam
  between core/ghost-admin and the public/editor apps; statically they surface
  only as the ghost-admin asset-delivery build wiring (3 sites).
- **Graph precision**: scan-verified. dependency-cruiser 18.0.0 (repo-pinned)
  cross-check resolved 39/53 module edges (subset, no extras); the 14
  scan-only edges use exports subpaths that point at unbuilt dist/es outputs,
  which the repo's own depcruise config documents as unresolvable-by-design
  (rules match on package-name specifiers instead).
