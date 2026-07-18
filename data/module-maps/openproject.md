# Module map: opf/openproject

- URL: https://github.com/opf/openproject.git
- SHA: deefa5d02dcc079dd9f184e1560be3d8cee92788
- Clone date: 2026-07-17
- Group: B (claimed modular monolith: in-app modules + internal gems/engines)
- Evaluator: Ruby/Rails modularity evaluator (screening pass, Phase 2)
- Status: FROZEN at screening. Blind rule honored: no dependency graph, no CCI,
  no ISI computed in this pass.

## Chosen method

**explicit-config.** The module set is explicitly declared, and machine-consumed by
Bundler, in `Gemfile.modules` (group `:opf_plugins`): exactly 30 `gem ..., path:
'modules/<name>'` entries, one per directory under `modules/`. Each module is a full
Rails engine gem: a `<name>.gemspec` at `modules/<name>/` plus an `engine.rb`
(`modules/<name>/lib/open_project/<name>/engine.rb` or `modules/<name>/lib/<name>/
engine.rb`); all 30 verified present at the pinned SHA. This matches the seed
ground_truth ("modules/* each an engine with engine.rb") exactly.

Classification note: MEASUREMENT_PLAYBOOK §2 lists bare `engines/*` under structural
convention; here the map is read from the explicit Bundler declaration
(`Gemfile.modules`) plus per-module gemspecs, not inferred from a directory listing,
so it is recorded as explicit-config (Rails engines/gems-in-monorepo, the Ruby
evidence-order #2 mechanism). No packwerk anywhere in the repo (no `packwerk.yml`,
no `package.yml`, no `package_todo.yml`, nothing in `Gemfile.lock`).

## Module list (30 named modules)

Globs are `modules/<name>/**` for each of:

auth_plugins, auth_saml, avatars, backlogs, bim, boards, budgets, calendar, costs,
documents, gantt, github_integration, gitlab_integration, grids, job_status,
ldap_departments, ldap_groups, meeting, my_page, openid_connect, overviews,
recaptcha, reporting, resource_management, storages, team_planner,
two_factor_authentication, webhooks, wikis, xls_export

Module-owned frontend code (`modules/<name>/frontend/**`, present in at least 8
modules, e.g. costs, meeting, budgets) belongs to its module's globs.

## Residual module

`core` (residual): `app/**`, `lib/**`, `lib_static/**`, `db/**`. This is the
unnamespaced Rails core application (the historic ChiliProject/Redmine-descended
core). It is a real architectural entity but not a designed named module; metrics
involving it describe the remainder. It does NOT count toward the 3-named minimum.

`module_map_coverage` = non-test `.rb` files in named modules / all mapped non-test
`.rb` files = 2442 / (2442 + 3688) = **0.398**. Basis: `find modules -name '*.rb'
-not -path '*/spec/*'` vs the same over `app lib lib_static`.

## Scope decisions (logged)

- **Central Angular frontend** (`frontend/src/**`, ~84k LOC TypeScript): part of the
  single deployable and COUNTED in `loc_application`, but scoped OUT of the module
  graph (it is a single unpartitioned Angular workspace; module-owned frontend lives
  under `modules/<name>/frontend/**` and stays in scope via the module globs).
- `config/**` unmapped (framework wiring; `config/initializers` noted as a runtime
  wiring channel for Phase 3).
- `vendored-plugins/` is empty at the pinned SHA.
- `extensions/op-blocknote-hocuspocus` is a small Node.js sidecar (~423 lines of
  TypeScript source: the Hocuspocus collaborative-editing websocket server). It is
  bundled INTO the single all-in-one prod image (`docker/prod/Dockerfile` COPYs it
  to `/opt/hocuspocus`, run under supervisord in the same container), so it does not
  break the monolith criterion; it is excluded from the module map (not Ruby, not a
  declared module).

## Exclusions (canonical list, reused by LOC, graph, and CCI)

`vendor/**`, `vendored-plugins/**`, `extensions/**`, `node_modules/**`, `tmp/**`, `log/**`,
`docs/**`, `help/**`, `files/**`, `public/**`, `screenshots/**`, `packaging/**`,
`docker/**`, `nix/**`, `extra/**`, `lookbook/**`, `script/**`, `bin/**`,
`frontend/**` (central Angular workspace, see scope decision), `config/**`,
`**/locales/**` (850k lines of Crowdin-managed YAML translations dominate the raw
count), `**/fixtures/**`, `**/assets/**`, `spec/**`, `modules/*/spec/**`,
`*_spec.rb`, `*.spec.ts`, `Gemfile.lock`, `package-lock.json`.

**Tests policy**: all spec dirs are excluded from `loc_application` and from the
future reference graph; module-owned `modules/<name>/spec/**` (and core `spec/**`
for the residual) count as module files for CCI (test co-change is co-change), per
protocol step 7.

## Declared-graph note (NOT computed at screening; blind rule)

Gemspecs carry a sparse inter-module dependency declaration (`add_dependency` on
sibling gems: `grids` x2, `openproject-webhooks` x2, `costs` x1,
`openproject-auth_plugins` x1 observed by grep). The declared graph for Phase 3 is
the gemspec/Gemfile dependency set; expect it to be sparse relative to actual
constant references (all 30 engines load into one bundle with globally visible
constants; no boundary checker exists).

## Bot / service-account authors (Amendment 2 audit, logged for CCI)

- `dependabot[bot]` (standard pattern)
- `copilot-swe-agent[bot]` (standard pattern)
- `OpenProject Actions CI <operations+ci@openproject.com>` (per-repo service
  account; also appears as `OpenProject CI` with the same email; match on
  `operations+ci@openproject.com`)

## Merge convention

**merge-commit.** 24 months to 2026-07-17: 27,107 total commits of which 6,444
merges (~24% merge density); only 1,263 of 20,663 non-merge commits carry a
`(#NNNN)` squash suffix (~6%). Branch-merge workflow dominates.

## Phase 3 annotations (full evaluation, 2026-07-18; frozen map consumed unchanged)

- **Declared graph**: the 6 sibling-gem `add_dependency` edges
  (github_integration->webhooks, gitlab_integration->webhooks,
  openid_connect->auth_plugins, my_page->grids, reporting->costs,
  overviews->grids). All 6 observed in the actual graph (declared_unused = 0).
  Gemspecs cannot declare a dependency on the host app (core is not a gem), so
  the mechanism is structurally unable to express the dominant module->core
  edge class; recorded as violations per the DIRECT-declared-graph rule, with
  this asymmetry stated here and in metrics.json caveats.
- **Guarded/optional violation edges**: none found. All 30 engines load
  unconditionally via Gemfile.modules; no `defined?(Const)`-style guards at any
  audited cross-module site (core->module inversions in app/models/journal.rb,
  app/workers/principals/delete_job.rb, lib/redmine/menu_manager/
  wiki_menu_helper.rb are unguarded). guarded_violations = 0.
- **String-token merging rule**: string-embedded constant tokens
  (`class_name: "Storages::FileLink"`, polymorphic type strings like
  `linked_type: "Sprint"`) are counted as scan reference sites (they are real
  couplings); pub-sub (OpenProject::Notifications), Redmine-style hooks
  (call_hook), constantize/const_get, and ActsAsOpEngine registrations are
  counted ONLY in string_reference_channels, never merged into edges.
- **Scan precision audit**: every edge with <= 3 sites had all its sites
  source-verified; 2 false-positive edges removed (English prose inside string
  literals colliding with indexed constants: ldap_groups->costs "Entry",
  storages->documents "Document"); exclusions recorded in
  scripts/openproject_graph.py FALSE_POSITIVE_SITES. One indexed-constant
  collision (Entry: costs vs reporting, first-definer-wins). Known residual
  imprecision: compact-style namespacing (`module Grids::Copy`) can misresolve
  bare constants to path-derived nested candidates (one such site found in the
  ISI draw and documented in isi-sample.md); site counts on heavy edges may
  include residual prose-string tokens (edge existence audited, per-site counts
  not exhaustively).
- **Namespace interleaving note**: core owns files inside module namespaces
  (e.g., app/services/grids/copy/** in core under Grids::), so shared
  namespaces cross the module boundary in both directions.
- **Adapter deltas from paper definitions**: complexity_concentration and
  contract_stability use the path-derived defined-constant surface (no packwerk
  public/ convention in the repo); api_boundary_ratio n/c
  no-public-surface-convention (itself a Study A enforcement-gap datum).
