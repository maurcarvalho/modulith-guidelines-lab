# Module map: plausible/analytics

- Repo: plausible/analytics
- Clone URL: https://github.com/plausible/analytics.git
- Pinned SHA: 53c831a8416d3db221416cd5504b74edc609356b
- Clone date: 2026-07-17
- Evaluator agent: generic-modularity evaluator (Elixir/Phoenix long-tail notes)
- Phase: SCREENING (Phase 2), map frozen at screening. Blind rule honored: no
  dependency graph, no CCI values, no ISI computed.
- Group: B. Claimed mechanism: "Phoenix contexts as module boundaries".
  Ground-truth artifact claimed: `lib/plausible/*` context modules.

## Chosen method

**structural** (playbook §2 priority: no explicit boundary config exists, no
repo-authored module documentation found; `tracker/ARCHITECTURE.md` documents only
the embedded tracker script, not the Elixir application). The map follows the
Phoenix context convention, which is exactly the mechanism claimed in repos.json:
a named module is a domain-oriented context namespace under `lib/plausible/` or
`extra/lib/plausible/` that has its own directory, together with its context entry
file(s) at the parent level (Phoenix's `<context>s.ex` + `<context>/` schema-dir
idiom, e.g. `sites.ex` + `site/` + `sites/`).

Mechanical selection rule (defensible, re-derivable):

1. Census all first-level directories of `lib/plausible/` and
   `extra/lib/plausible/`.
2. Keep domain-oriented and integration contexts as named modules; merge
   singular/plural pairs (`site`+`sites`, `goal.ex`+`goals/`, `funnel`+`funnels.ex`,
   `shield`+`shields.ex`) into one module each.
3. Merge `extra/lib` (Enterprise-Edition overlay, compiled via
   `elixirc_paths(_) = ["lib", "extra/lib"]` in mix.exs) into the same-named
   module; EE-only contexts (consolidated_view, customer_support, help_scout,
   installation_support) become their own named modules. One system, one map.
4. Pure infrastructure/glue namespaces are NOT named modules and fall to the
   residual: `ecto` (custom types), `helpers`, `open_telemetry`, `prom_ex`,
   `sentry`, `telemetry` (observability/framework glue). Borderline infra kept as
   named modules because they are cohesive service namespaces with domain meaning:
   `cache`, `data_migration`, `s3` (tagged infra below).
5. `lib/plausible_web/` + `extra/lib/plausible_web/` is the Phoenix delivery LAYER
   (controllers/live/views/templates/plugs); per protocol layer directories are not
   modules; it falls to the residual.
6. Loose top-level files in `lib/plausible/` (users.ex, props.ex, exports.ex,
   geo.ex, purge.ex, clickhouse_event_v2.ex, clickhouse_session_v2.ex, repos,
   application.ex, ...), `lib/workers/` + `extra/lib/plausible/workers/` (Oban
   jobs, a layer), and `lib/mix/tasks/` fall to the residual. Logged judgments:
   `users.ex` (Plausible.Users) arguably belongs to auth, and
   `clickhouse_event_v2.ex`/`clickhouse_session_v2.ex` arguably belong to
   event/session; kept in residual because the mechanical rule (entry file must
   match the context name) beats per-file judgment calls for reproducibility.

## Module list (name -> path globs)

See `data/module-maps/plausible.json` (canonical, consumed by all downstream
computation). 24 named modules + `core` residual. File census at the pinned SHA
(.ex/.exs/.eex/.heex under lib/ + extra/lib/):

| Module | Files | Tag |
|---|---|---|
| stats | 56 | domain |
| teams | 27 | domain |
| auth | 24 | domain |
| imported | 19 | domain |
| ingestion | 18 | domain |
| site | 18 | domain |
| data_migration | 16 | infra |
| billing | 15 | domain |
| installation_support | 15 | domain (EE-only) |
| shield | 9 | domain |
| session | 8 | domain |
| plugins | 7 | domain (Plugins API) |
| customer_support | 7 | domain (EE-only) |
| google | 6 | integration |
| audit | 5 | domain |
| funnel | 4 | domain |
| cache | 3 | infra |
| goals | 3 | domain |
| segments | 3 | domain |
| annotations | 2 | domain |
| event | 2 | domain |
| s3 | 2 | infra |
| consolidated_view | 2 | domain (EE-only) |
| help_scout | 2 | integration (EE-only) |
| core (RESIDUAL) | 424 | plausible_web layer (345), workers, mix tasks, loose context files |

- Named modules: 24 (residual excluded from the count per protocol).
- Scope: 697 mapped files (lib/ + extra/lib/). Named-module files: 273.
- **module_map_coverage = 0.392** (273/697). The residual is dominated by the
  Phoenix web layer (`plausible_web`, 345 files, 49.5% of mapped files): the
  domain layer itself is well-partitioned into contexts (273 of 352 non-web files,
  0.776 if the delivery layer is set aside), but the delivery layer is a single
  undivided block. Both numbers are honest; the frozen metric is 0.392.

## Exclusions (canonical list, reused by LOC, graph, CCI)

- `deps/`, `_build/`, `node_modules/` — vendored/build output.
- `priv/` — static assets, generated tracker bundles, CLDR/locale YAML (60k
  lines), migrations-as-data; excluded from application scope.
- `test/`, `fixture/`, `extra/fixture/`, `e2e/` — tests policy: excluded from
  cross-module edges per playbook. NOTE for Phase 3 CCI: `test/plausible/<ctx>/`
  mirrors `lib/plausible/<ctx>/`; protocol step 7 counts module-owned tests as
  module files for CCI; that mapping extension is a Phase 3 decision to log there.
- `config/`, `rel/`, `.github/` — configuration/packaging.
- `assets/` (React/TS dashboard frontend, ~28.5k LOC TS/JS/CSS) and `tracker/`
  (embedded tracker script product: `tracker/src` + `tracker/installation_support`,
  ~8k LOC) — frontend application code inside the deployable: COUNTED in
  loc_application, SCOPED OUT of the Elixir module graph (scope decision logged
  here per protocol step 2).
- `mix.lock`, `package-lock.json` — lockfiles.

## Residual-module decision

`core` is the legal residual: plausible_web delivery layer + Oban workers + mix
tasks + unnamespaced top-level files. Any future metric involving `core` describes
the remainder, not a designed module.

## Guarded-edge annotations

None recorded at screening (graph work is Phase 3, blind rule). Known
Elixir-ecosystem invisible channels to quantify in Phase 3: Phoenix.PubSub topic
strings, Oban worker names/queues (string-referenced), `apply/3` dynamic dispatch,
`Application.get_env`-injected module names (CE/EE polymorphism via
`Plausible.ee?/ce?` compile-time macros: `extra/lib` overrides are a compile-env
channel), Ecto schema string sources shared with ClickHouse tables.

## Bot/service-account audit (Amendment 2)

Author audit over 24 months found only standard-pattern bots, no per-repo service
accounts: `dependabot[bot]`, `blacksmith-sh[bot]`. Both are already caught by the
standard pattern.

## Adapter deltas from the paper's metric definitions

None at screening.
