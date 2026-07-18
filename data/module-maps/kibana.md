# Module map: elastic/kibana

- Repo: elastic/kibana
- Clone URL: https://github.com/elastic/kibana.git
- Pinned SHA: e637780dd067ba174b6223065da80671b96c6367
- Clone date: 2026-07-17
- Evaluator agent: ts-modularity-evaluator (Phase 2 screening, group A)
- Protocol state: lab tree at screening time (EVALUATION-PROTOCOL.md + MEASUREMENT_PLAYBOOK.md as of 2026-07-17)
- Frozen at screening (blind rule respected: no Study B metric computed; no
  dependency graph, no co-change, no ISI)

## Chosen method

Explicit boundary config (playbook §2 priority 1). Kibana's own boundary
mechanism is the `kibana.jsonc` manifest: every plugin and every package in
the tree carries one, declaring `id` (the `@kbn/...` name), `type`, `owner`
(team), `group` (platform | security | observability | search | ...), and
`visibility` (shared | private). Plugin manifests additionally declare
`plugin.id` plus `requiredPlugins` / `optionalPlugins` dependency lists
(declared edges; NOT extracted at screening, blind rule). This matches the
repos.json ground-truth claim ("kibana.jsonc per plugin/package").

The map is derived MECHANICALLY, not hand-enumerated: enumerate all
`kibana.jsonc` files, parse each (JSONC-tolerant), keep every manifest whose
declared `type` is `plugin`, `shared-common`, `shared-browser`,
`shared-server`, or `core` AND whose path is not inside a test/example tree
(path segments: test, tests, fixtures, examples, plugin_functional,
test_suites, dev-tools, ...). Command sequence in
`data/raw/kibana/commands.sh`; full parsed manifest inventory in
`data/raw/kibana/manifests_all.json`.

## Module list (counts + method, per protocol for giant enumerations)

- Total `kibana.jsonc` manifests at the pinned SHA: **1,428** (zero parse failures)
- Excluded from the map: **198** = manifests in test/example trees (152 by
  path: `examples/`, `x-pack/examples/`, `*/test/plugin_functional/`,
  `test_suites/`, ...) plus manifests with declared type `functional-tests`
  (24), `test-helper` (20), or `tooling` (2) in production paths
- **Named modules: 1,230**, keyed by manifest `id`, one glob each
  (`<manifest dir>/**`). Machine-readable full list:
  `data/module-maps/kibana.json`
- Type distribution: shared-common 508, shared-browser 268, plugin 247,
  shared-server 206, core 1
- Manifest `group` distribution: platform 1,119, security 51, observability
  34, search 16, vectordb 2, workplaceai 2, undeclared 6
- Top-level location: src/ 801 minus exclusions, x-pack/ 412 minus
  exclusions, packages/ 63 minus exclusions (counts before type filter)

The >= 3 named DOMAIN modules gate is satisfied overwhelmingly: the 247
plugins alone are domain-oriented feature units (dashboard, discover, fleet,
security_solution, ...), each with a declared owner team.

## Residual module

`kibana-tooling-residual`: files under `src/`, `x-pack/`, `packages/` not
owned by any named module directory. Content is dev/build tooling and CLI
scaffolding: `src/dev/**`, `src/cli*/**`, `packages/kbn-optimizer`,
`packages/kbn-docs-utils`, `packages/kbn-eslint-plugin-*`, x-pack build
scripts, etc. Coverage over the mapped source scope (ts/tsx/js/jsx/mjs files
under src+x-pack+packages, tests and examples excluded): **62,472 files in
named modules / 64,407 mapped = 0.970**. The residual does not count toward
the 3-named minimum.

## Exclusions (one canonical list, in kibana.json `exclude`)

- Tests: any path segment test/tests/__tests__/__mocks__/__fixtures__/
  fixtures/mocks/e2e/cypress/test_suites/integration_tests/storybook; file
  suffixes `.test.*`, `.spec.*`, `.stories.*`, `.mock.*`. Policy: excluded
  from the map scope at screening; the CCI stage will re-include
  module-owned test files per protocol step 7 (test co-change is co-change).
- Examples: `examples/**`, `x-pack/examples/**` (runnable demo plugins, not
  shipped in the distribution: excluded from the distributable by the build).
- Perf/test harnesses: `x-pack/performance/**`, `src/platform/test/**`,
  `x-pack/platform/test/**`, `x-pack/solutions/*/test/**`, `test/**`,
  `x-pack/test/**`.
- Docs and generated docs: `docs/**`, `dev_docs/**`, `api_docs/**`,
  `oas_docs/**`, `legacy_rfcs/**`.
- Build/vendor: `node_modules/**` (not committed), `build/**`,
  `**/target/**`, `x-pack/build_chromium/**`, `.buildkite/**`, `.github/**`.

## Scope decisions

- loc_application = code languages only (TypeScript 4,700,207; JavaScript
  119,108; CSS 8,927; SCSS 2,201; peggy 674; Handlebars 550; HTML 391;
  ANTLR 271 = **4,832,329**) over src+x-pack+packages with the exclusion
  list above. JSON/YAML/Markdown/SVG/Text/shell are data/docs/ops, excluded.
  Frontend (browser) code is part of the single deployable and counts.
- The repo is triple-licensed (Elastic License 2.0 / SSPL 1.0 / AGPL 3.0,
  LICENSE.txt); source analysis is permitted, no license gate issue.
- The measured system is the whole distributable including x-pack (in-tree,
  same build, same server process).

## Guarded-edge annotations (for the later Study B stage)

- Plugin manifests distinguish `requiredPlugins` from `optionalPlugins`:
  optional-plugin references are the ecosystem's guarded/optional edge idiom
  and must be annotated as such when the graph is extracted.
- Narrow enforcement downgrades exist in the root `.eslintrc.js`:
  `@kbn/imports/no_group_crossing_manifests` and `no_group_crossing_imports`
  are downgraded to 'warn' for 4 legacy files (root .eslintrc.js ~line 2778),
  and `no_unresolvable_imports` is 'off' for `.buildkite/**` (runs before
  bootstrap). Everything else is repo-wide 'error'.

## Adapter deltas from the paper's metric definitions

None frozen at screening. Note for Study B: Kibana declares dependency edges
at two levels (plugin manifests: requiredPlugins/optionalPlugins; packages:
`kbn_references` in per-package tsconfig.json validated by CI); the declared
graph should be read from both, and the giant-repo sampling rule
(protocol step 10) applies since loc_application is ~4.8M.

## Phase 3 annotations (2026-07-18, full evaluation; map unchanged, frozen)

- Guarded/optional edges: 664 optionalPlugins entries across plugin manifests
  are declared as optional (the ecosystem's guarded-edge idiom, resolved by
  core's plugin system at runtime with presence checks). They are part of the
  declared graph; none of the observed violations involves an optional edge.
- Violation channel: all high-site violations are script/tooling files inside
  module directories but outside the module's tsconfig project scope
  (scripts/*.ts, jest setup, openapi generators importing @kbn/setup-node-env,
  @kbn/babel-register, @kbn/openapi-{bundler,generator}). The enforcement
  suite governs the TS project scope; loose script files are its measured gap
  (103 edges, 126 of 85,859 sites on the full graph).
- declared_unused (1,810 full-graph) largely reflects requiredPlugins /
  optionalPlugins runtime DI contracts with no static import (wired by core at
  setup/start) plus kbn_references used only by excluded test files; it does
  not indicate dead declarations per se (merging rule: DI channels counted in
  string_reference_channels, never as graph edges).
- newman_q approximation: cross-module @kbn imports attach to a target-module
  entry pseudo-file (<module dir>/index) in the file-level reference graph.
- Sampling (protocol step 10, seed 20260718): central 10 = @kbn/core, i18n,
  config-schema, security-solution-plugin, i18n-react, data-plugin, logging,
  data-views-plugin, es-query, discover-plugin; stratified random 10 (by
  manifest type 4/2/2/2 per composition notes) = elastic-agent-condition-language,
  apm-data-view, test-es-server, event-annotation-common,
  core-ui-settings-browser, react-env, streams-ai, data-stream-adapter,
  apm-sources-access-plugin, serverless-workplace-ai.
