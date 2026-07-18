# plausible/analytics — module map, independent second pass (reliability check)

Repo: https://github.com/plausible/analytics — SHA 53c831a8416d3db221416cd5504b74edc609356b — derived 2026-07-18, generic evaluator (Elixir/Phoenix notes), first-pass artifacts NOT consulted.
Method: structural convention (playbook §2 priority 3). No `boundary` dep in mix.exs/mix.lock, no architecture doc naming contexts; modules = Phoenix contexts `lib/plausible/<context>/` plus their EE mirrors `extra/lib/plausible/<context>/` (conditionally compiled Enterprise code mirrors the same namespaces).
18 named domain modules; singular/plural context pairs merged (site+sites, goal+goals), context entry files (`sites.ex`, `teams.ex`, `shields.ex`) mapped with their dirs.
Folds logged: `users.ex` -> auth (account management, single file); `consolidated_view` (EE, 1 file) -> sites; `help_scout` (EE, 1 file) -> customer_support (support-tooling integration).
Layers are NOT modules: `lib/plausible_web/**` + `extra/lib/plausible_web/**` (web layer, ~225 files) and `lib/workers/**` + `extra/lib/plausible/workers/**` (Oban job layer) go to the residual.
Technical partitions are NOT modules: cache, ecto, helpers, open_telemetry, prom_ex, s3, sentry, telemetry, data_migration -> residual; tiny/ambiguous `event/` (2-file write buffer), `exports.ex`, `props.ex` -> residual.
Residual `core` = all remaining `lib/**`, `extra/lib/**`, `extra/tasks/**` (glob order: named-module globs match first; residual catches the remainder). Does not count toward the 3-named minimum.
Excluded from map scope: `test/**`, `fixture/**`, `extra/fixture/**`, `e2e/**` (tests), `assets/**` (dashboard frontend, counts to loc_application only), `tracker/**` (separate JS deliverable with own package.json/ARCHITECTURE.md), `priv/**`, `config/**`, `rel/**`.
Caveats: context granularity is judgment where Plausible mixes schema files and context dirs at `lib/plausible/` top level; a mapper could defensibly split users from auth or name `event` a module. Time spent: ~20 min.
