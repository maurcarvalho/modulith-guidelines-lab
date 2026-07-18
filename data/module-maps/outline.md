# Module map: outline/outline

- Clone URL: https://github.com/outline/outline.git
- Pinned SHA: 452961ee6b48e42a79c88307683276e74169dbfe
- Clone date: 2026-07-17
- Group: C (control, no strong modularity claim)
- Ecosystem: ts-js (TypeScript Node/Koa backend + React SPA, single deployable)
- Evaluator: TypeScript/JavaScript modularity evaluator (screening, Phase 2)
- Protocol state: lab commit b8ea7ba
- Frozen at screening (Phase 2). Machine-readable twin: data/module-maps/outline.json

## Chosen method

`explicit-config` (playbook §2 first priority), applied to the plugin periphery:
each `plugins/<name>/` directory is a self-contained feature module discovered at
runtime by glob (`server/utils/PluginManager.ts:151` loads
`plugins/*/server/index.[jt]s`) and declared by a `plugin.json` manifest
(id, name, priority, description) that `build.js` copies into the build. 20 of the
23 plugin directories carry a manifest; `plugins/enterprise/` (client-only stub in
the OSS tree, 1 file), `plugins/iframely/`, and `plugins/storage/` follow the same
directory convention without a manifest and are kept as named modules under the
directory convention (logged judgment).

The application core is layer-first and declares nothing: `server/` is organized by
technical layer (models, policies, presenters, commands, routes, queues, emails,
middlewares) and `shared/` by utility area. The domain-named directories under
`server/routes/api/<resource>/` (36 of them: documents, collections, users, ...)
are subdivisions of the route layer only; the corresponding models, policies,
presenters, and commands are flat files in their layer directories. Per protocol,
layer directories are not modules, so no domain directory partition exists in the
core: it is the residual. There is no boundary-checking tooling anywhere: no
.dependency-cruiser config, no nx/turbo/lerna/pnpm workspaces, no
eslint-plugin-boundaries; the single `no-restricted-imports` rule in `.oxlintrc.json`
wraps four prosemirror-tables functions (library hygiene, not a module boundary).

## Module list (name -> path globs, non-test TS/JS file counts at SHA)

| Module | Globs | Files |
|---|---|---|
| webhooks | plugins/webhooks/** | 19 |
| slack | plugins/slack/** | 16 |
| passkeys | plugins/passkeys/** | 13 |
| notion | plugins/notion/** | 13 |
| gitlab | plugins/gitlab/** | 13 |
| github | plugins/github/** | 13 |
| linear | plugins/linear/** | 11 |
| figma | plugins/figma/** | 10 |
| oidc | plugins/oidc/** | 9 |
| discord | plugins/discord/** | 7 |
| slab | plugins/slab/** | 6 |
| google | plugins/google/** | 6 |
| azure | plugins/azure/** | 6 |
| zapier | plugins/zapier/** | 3 |
| umami | plugins/umami/** | 3 |
| storage | plugins/storage/** | 3 |
| matomo | plugins/matomo/** | 3 |
| iframely | plugins/iframely/** | 3 |
| googleanalytics | plugins/googleanalytics/** | 3 |
| email | plugins/email/** | 3 |
| diagrams | plugins/diagrams/** | 3 |
| search-postgres | plugins/search-postgres/** | 2 |
| enterprise | plugins/enterprise/** | 1 |
| core (RESIDUAL) | server/**, shared/** | 834 (server 554 + shared 280) |

Named modules: 23. Residual: core.
`module_map_coverage` = 169 / 1003 = 0.169 (files in named modules / all mapped
non-test TS/TSX files in plugins+server+shared).

## Scope and exclusions (one canonical list, reused by LOC scoping, graph, CCI)

- `app/**` (React SPA, ~80.6k LOC TS) is scoped OUT of the module map: frontend
  workspace outside the backend module structure. It still counts toward
  loc_application per protocol (decision logged here). Plugin client code
  (`plugins/*/client/`) stays with its plugin: module identity is the directory.
- Excluded from all measurements: `**/*.test.*`, `**/test/**`, `**/__tests__/**`,
  `**/__mocks__/**`, `server/migrations/**` (schema migration scripts),
  `shared/i18n/locales/**` (locale JSON), `build/**`, `public/**`, `docs/**`,
  `patches/**` (vendored patch-package diffs), `node_modules/**`.
- Tests policy: module-owned tests excluded from cross-module edges; they count as
  module files for CCI per protocol step 7.

## Residual-module decision

`core` (server/ + shared/) is the unpartitioned remainder: all domain entities
(Document, Collection, Comment, User, Group, Share, Revision, ...) live as flat
files across layer directories. Metrics involving `core` describe the remainder of
a control repo, not a designed module. Low coverage (0.169) is the expected shape
of this control: only the integration periphery is modular; the knowledge-base
domain core is a single blob.

## Guarded-edge annotations

No declared graph exists (group C), so no violation edges to annotate. Full
evaluation (2026-07-18) recorded the guarded wiring on the runtime channel instead:
12 of the 17 hook-registering plugin server indexes wrap `PluginManager.add` in an
env-credential guard (`if (enabled)`, e.g. `plugins/slack/server/index.ts`
requires SLACK_CLIENT_ID + SLACK_CLIENT_SECRET). The 4 static core->plugin import
edges are unguarded hard imports (`server/models/AuthenticationProvider.ts:30-32`
under a "TODO: Avoid this hardcoding of plugins" comment, and `shared/schema.ts:11`
importing `plugins/notion/shared/types`); they bypass the plugin entrypoint
convention (plugins/*/server/index).

## Invisible channels to quantify at full evaluation (not merged into edges)

- `PluginManager` hook registry: plugins register into `Hook` slots
  (AuthProvider, EmailTemplate, Processor, Task, API routes, ...); core discovers
  them by glob at startup. This is the primary core<->plugin coupling channel and
  is invisible to import graphs in the core->plugin direction.
- Sequelize model associations and string-based model/scope references.
- Event/queue bus: `server/queues` processors and tasks dispatch on string event
  names.
- Dynamic `import()` in the SPA route/scene code (out of map scope, noted).

## Adapter deltas from the paper's metric definitions

Recorded at full evaluation (2026-07-18):

1. complexity_concentration and contract_stability use the path-derived
   exported-symbol surface as the public-surface proxy (playbook §4 split): outline
   has no public-surface convention in core (no barrels, no @internal, no exports
   maps). api_boundary_ratio stays n/c `no-public-surface-convention`; the
   plugin-side entrypoint convention (plugins/*/server/index) covers only the 4
   core->plugin edges, and 0 of 4 go through it.
2. contract_stability compares tags v1.8.0 -> v1.9.0 (two latest repo-global
   minors; v1.9.1 patch and v1.9.2-0 prerelease skipped) over (filepath, exported
   symbol) pairs in server/+shared/+plugins/.
3. Channel-merging rule: PluginManager Hook registry, Sequelize string scopes, and
   the string event bus are counted in string_reference_channels and NEVER merged
   into graph edges.
4. CCI consumes the frozen map globs directly (scripts/git_cci.py has no exclude
   support): locale/migration paths under server|shared match the residual glob and
   count as core touches; single-module effect only, and translation-sync commits
   are bot-excluded (Translate-O-Tron).
