# Module map: grafana/grafana

- Repo: grafana/grafana
- Clone URL: https://github.com/grafana/grafana.git
- Pinned SHA: 5342253d0a4b144ab825c8ce055c7cff22fb105e
- Clone date: 2026-07-17
- Evaluator agent: generic-modularity-evaluator (Phase 2 screening, group B; Go +
  TypeScript long-tail assignment)
- Protocol state: lab tree at screening time (EVALUATION-PROTOCOL.md +
  MEASUREMENT_PLAYBOOK.md as of 2026-07-17)
- Frozen at screening (blind rule respected: no Study B metric computed; no
  dependency graph, no co-change, no ISI)

## Chosen method

Hybrid, anchored on explicit boundary config (playbook §2 priority 1) and extended
with the repo's documented backend convention and its structural frontend mirror
(priorities 2-3). Grafana declares module identity through three explicit,
machine-readable artifacts, none of which covers the historic core, so a
lower-tier extension is required to map the majority of application files:

1. **Per-module `go.mod` workspace units** (`go.work` at the root lists them):
   `apps/<name>` domain app modules and a small set of `pkg/<path>` library
   modules. These are compiler-enforced boundaries: each unit can only import
   what its own `go.mod` requires, and `.golangci.yml` depguard rules
   additionally deny them from importing grafana core.
2. **`plugin.json` manifests** for in-tree core plugins under
   `public/app/plugins/{datasource,panel}/<name>/` (the repos.json ground-truth
   claim). 44 manifests at the pinned SHA.
3. **npm workspace `package.json`** for `packages/grafana-*` frontend libraries.

The documented tier: `contribute/backend/package-hierarchy.md` ("packages should
be ... packaged by feature, keeping ... a clear sole ownership of a single
domain") and `contribute/backend/services.md` establish `pkg/services/<domain>`
as the backend service-module convention. The structural tier:
`public/app/features/<domain>` is the frontend mirror of the same
one-directory-per-domain convention (alerting, dashboard, explore, datasources,
teams, ...).

The map is derived MECHANICALLY by `scripts/grafana_module_map.py` (stdlib
only); command sequence in `data/raw/grafana/commands.sh`. Machine-readable
result: `data/module-maps/grafana.json`.

## Module list (counts per tier; full name -> glob list in grafana.json)

| Tier | Source artifact | Named modules | Prefix |
|---|---|---|---|
| 1a | `apps/*/go.mod` (excl. `apps/example`) | 21 | `app-` |
| 1b | production `pkg/**/go.mod` (excl. tooling) | 7 | `lib-` |
| 1c | `plugin.json` core plugins (14 datasource + 30 panel) | 44 | `plugin-` |
| 1d | production `packages/grafana-*` npm workspaces | 11 | `fe-` |
| 2a | `pkg/services/<domain>` (documented convention) | 75 | `svc-` |
| 2b | `public/app/features/<domain>` (structural mirror) | 56 | `fe-feature-` |
| | **Total named** | **214** | |

Tier details and per-tier exclusions:

- 1a: all 22 `apps/*/go.mod` units minus `apps/example` (sample scaffold, not a
  product module). The three `apps/alerting/*` submodules are separate go.mod
  units and are kept as separate modules (`app-alerting-alertenrichment`,
  `app-alerting-notifications`, `app-alerting-rules`).
- 1b: `pkg/apimachinery`, `pkg/apiserver`, `pkg/infra/features`, `pkg/plugins`,
  `pkg/storage/unified/resource/kv`, `pkg/storage/unified/resourcepb`,
  `pkg/util/sqlite`. Excluded go.mod units: `pkg/build/wire` (vendored copy of
  the wire tool), `pkg/codegen`, `pkg/plugins/codegen` (codegen tooling), and
  the `testdata` fixture module under `pkg/plugins/manager`.
- 1c: one module per `plugin.json` directory. **Backend-half merge decision**:
  core datasource backends live in `pkg/tsdb/<name>` by convention; where the
  directory name matches the plugin (azuremonitor, cloudwatch,
  grafana-postgresql-datasource, grafana-testdata-datasource, graphite,
  influxdb, jaeger, loki, mysql, prometheus) the backend directory is merged
  into the SAME module as the frontend plugin, and `pkg/tsdb/grafanads` is
  merged into `plugin-datasource-grafana`. Rationale: plugin.json declares the
  plugin identity including `backend: true`; frontend and backend halves are one
  logical unit. `pkg/tsdb/sqlmacro` (shared SQL util) and `pkg/tsdb/Magefile.go`
  fall to the residual. `grafana-testdata-datasource` is kept: it ships in the
  product.
- 1d: excluded as non-product: `grafana-eslint-rules`, `grafana-plugin-configs`
  (build config), `grafana-test-utils`, `grafana-e2e-selectors` (test support),
  `get-document`, `mapbox-jsonlint-lines-primitives` (vendored forks).
- 2a: all 75 directories under `pkg/services/` at the pinned SHA. These are
  domain-oriented (accesscontrol, dashboards, ngalert, folder, live,
  publicdashboards, ...), each owning a single domain per the contribute docs.
- 2b: all 56 directories under `public/app/features/`.

## Residual module

`grafana-core-residual` (marked `residual` in grafana.json): every mapped
source file under `pkg/`, `apps/`, `public/app/`, `public/sass/`, `packages/`
not owned by a named module. Content: the undeclared grafana core: `pkg/api`,
`pkg/apis` (k8s-style API types), `pkg/server`, `pkg/registry`, `pkg/expr`,
`pkg/login`, `pkg/middleware`, `pkg/infra/*` (except `features`),
`pkg/storage/*` (except the two named units), `pkg/setting`, `pkg/components`,
`pkg/models`, `pkg/events`, `pkg/bus`, `pkg/web`, `pkg/util`, `pkg/cmd`,
`pkg/modules`, `pkg/operators`, `pkg/tsdb/sqlmacro`, and the frontend shell
`public/app/core`, `public/app/routes`, `public/app/store`, `public/app/types`,
`public/app/api`, `public/app/extensions`, plus `public/sass`.

**Coverage**: 7,679 named-module files / 9,336 mapped files = **0.823**
(mapped scope: `.go .ts .tsx .js .jsx .scss .css .html` files under `pkg`,
`apps`, `public/app`, `public/sass`, `packages` after the canonical exclusions).
The residual is legal per protocol and does not count toward the 3-named
minimum; metrics touching it describe the remainder, not a designed module.

## Canonical exclusion list

Stored once in `data/module-maps/grafana.json` (`exclude` key) and reused by
LOC, graph, and CCI. Categories: VCS/vendored (`public/vendor`, node_modules),
generated (`pkg/generated`, `*_gen.go`, `*.gen.go`, `*.pb.go`,
`zz_generated*.go`, `*_generated.go`), test code (`pkg/tests`, `pkg/mocks`,
`e2e-playwright`, `public/test`, `**/testdata`, `**/mocks`, `**/fixtures`,
`**/__mocks__`, `**/__snapshots__`, `*_test.go`, `*.test.*`, `*.spec.ts(x)`),
i18n/data assets (`public/locales`, `public/dashboards`, `public/gazetteer`,
`public/maps`, `public/img`, `public/fonts`), non-application trees (docs,
devenv, emails, hack, scripts, packaging, grafana-mixin, kinds, cue.mod,
contribute), sample/tooling units (apps/example, pkg/build/wire, pkg/codegen,
pkg/plugins/codegen, six non-product `packages/*`). Tests policy: test dirs and
test files excluded from the map scope at screening; the CCI stage will re-admit
module-owned test files per the protocol's CCI rule (test co-change is
co-change) via the same module globs.

## Declared-edge sources for Study B (recorded, NOT extracted: blind rule)

- Per-module `go.mod` `require` lists among workspace modules (tiers 1a/1b).
- `.golangci.yml` depguard `allow`/`deny` lists per unit (note: `list-mode:
  lax`; allow-lists are the guarded-edge idiom to annotate).
- `plugin.json` declares plugin identity, not inter-plugin edges; for the
  plugin tier `edges_declared` will likely be n/c `no-declared-graph` except
  where a `dependencies` field appears.
- Tiers 2a/2b declare units only, no edges (Django-app-style situation).

## Mixed-language scope decision

Both languages are inside the single deployable and both are mapped:
TypeScript 654,038 vs Go 467,707 application LOC (near parity, TS slightly
dominant). The server is a single Go binary that embeds/serves the compiled
frontend bundle; the module mechanisms claimed by the project exist on both
sides (go.work/go.mod + depguard on the backend, plugin.json + eslint
`import/no-restricted-paths` on the frontend). Ecosystem recorded as `go` for
the deployable platform; Study B graph extraction will need two extractors
(`go list -deps` for backend, a TS import resolver for frontend) and
cross-language edges exist only through HTTP/plugin protocols, not imports
(log as a caveat there).

## Known invisible channels (named at screening, to be COUNTED at Study B)

- Wire dependency injection (`pkg/server/wire.go` et al.): compile-time codegen
  DI; service wiring not visible as plain package imports at call sites.
- `pkg/bus` in-process event bus (publish/subscribe by Go type).
- Plugin runtime loading by string plugin ID (frontend and backend plugin
  registries).
- Frontend app events / RxJS-based services in `public/app/core`.

## Notes

- Module count 214 > 200: Study B falls under the giant-repo sampling rule
  (protocol step 10) even though loc_application is ~1.13M.
- The 3-named-domain-modules gate is satisfied overwhelmingly (214 named; the
  21 `apps/*` go.mod units alone qualify).
