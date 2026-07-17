# Module map: mgce/modular-monolith-nodejs ("Travelhoop")

- URL: https://github.com/mgce/modular-monolith-nodejs.git
- SHA: 83adcbcf87f66668b4509c743a8907a7d35a0743
- Clone date: 2026-07-17
- Group: D (calibration, expected HIGH modularity)

## Chosen method

**explicit-config** (playbook §2 tier 1). The repo is a Rush workspace monorepo
(`rush.json` declares 10 projects); every module is a workspace package with its own
`package.json`, and the declared dependency graph is the set of
`@travelhoop/*` entries in each package's `dependencies`. This matches the
repos.json ground-truth claim `src/modules/*` (the four domain modules) and extends
it with the shared and app packages that rush.json equally declares.

## Module list (9 modules; toolchain excluded)

| Module | Package name | Path glob |
|---|---|---|
| user | @travelhoop/user-module | src/modules/user/** |
| couch | @travelhoop/couch-module | src/modules/couch/** |
| booking | @travelhoop/booking-module | src/modules/booking/** |
| review | @travelhoop/review-module | src/modules/review/** |
| abstract-core | @travelhoop/abstract-core | src/shared/abstract-core/** |
| infrastructure | @travelhoop/infrastructure | src/shared/infrastructure/** |
| shared-kernel | @travelhoop/shared-kernel | src/shared/kernel/** |
| app | @travelhoop/app | src/app/travelhoop/** |
| scheduler | @travelhoop/scheduler | src/app/scheduler/** |

Named domain modules: 4 (user, couch, booking, review) >= 3 minimum. The shared-*
and app packages are infrastructure/composition modules, kept in the graph because
rush.json declares them as first-class projects. No residual module; coverage 1.0
(every file under src/ maps to exactly one package).

`@travelhoop/toolchain` (tools/toolchain) is excluded: build tooling only, appears
exclusively in devDependencies, ships no application code.

## Exclusions (canonical list, shared by LOC, graph, CCI)

- node_modules/**, **/build/**, **/dist/** (generated)
- common/** (Rush machinery + pnpm-lock.yaml, 7123 lines of lockfile YAML)
- tools/toolchain/** (build tooling), docs/**, docker/**
- Tests (`**/*.test.ts`, `**/src/tests/**`): excluded from loc_application, from
  module-graph edges, and from ISI sampling; module-owned test files DO count as
  module files for CCI per protocol §7.

## Declared graph (17 edges, from package.json workspace dependencies)

- app -> abstract-core, infrastructure, user, couch, booking, review
- infrastructure -> abstract-core, shared-kernel
- booking -> abstract-core, infrastructure, shared-kernel
- couch -> abstract-core, infrastructure
- user -> abstract-core, infrastructure
- review -> abstract-core, infrastructure
- scheduler -> (none internal)

## Guarded / runtime-wired edge annotations

- The 4 declared edges app -> {user, couch, booking, review} have ZERO static import
  sites: `src/app/travelhoop/src/module.loader.ts` scans
  `node_modules/@travelhoop/*-module` at runtime with `readdirSync` + dynamic
  `require(path)`. They are recorded as `declared_unused_edges` (statically unused)
  and counted in `string_reference_channels.dynamic_module_require`. They are wired,
  intentionally, through the filesystem, exactly the plugin-loading pattern the
  protocol calls an invisible channel. Not merged into edges_actual.
- scheduler -> app is an undeclared RUNTIME edge over HTTP
  (`src/app/scheduler/src/http.client.ts`, one call site in
  `jobs/finish-bookings.job.ts`). Counted as `internal_http_calls: 1`, not as a
  static violation (no parsed reference).
- Domain modules never import each other statically. Peer integration is exclusively
  event-based over a Redis queue (rsmq) with LOCAL COPIES of event contracts
  (docs/adr/0005-use-local-contract-for-integration-events.md): e.g. couch publishes
  `CouchCreated` and booking defines its own `CouchCreated` class; routing matches on
  the class-name string (`EventSubscribersMeta.name`). 2 publish sites, 5
  string-bound subscription sites.

## Adapter deltas from the paper's metric definitions

- Actual graph built with dependency-cruiser 16.10.4 + typescript 5.x using a
  synthetic `tsconfig.depcruise.json` (repo tsconfigs extend a toolchain include
  resolved through node_modules, which is not installed): paths map each
  `@travelhoop/*` package name to its `src/index.ts`. All internal imports resolved
  (unresolved list contains only external npm packages + the toolchain eslint patch).
- `--ts-pre-compilation-deps` ON, so type-only imports count as edges (protocol
  rule). Sensitivity: without the flag (post-compilation graph) cross-module import
  sites drop from 125 to 45, i.e. ~64% of cross-module references vanish at
  compilation (types/interfaces); recorded in caveats.
- Public surface per module = exported symbols reachable from the package entrypoint
  (`main`/barrel closure over `export * from` chains). Domain modules export exactly
  1 symbol (default AppModule descriptor); infrastructure exports 31.
- CCI 12-month window anchored at clone date minus 12 months (2025-07-17), per the
  pilot script convention; the repo's last commit is 2022-08-02, so the window is
  empty -> n/c insufficient-history.
