# Module map: solidusio/solidus

- Clone URL: https://github.com/solidusio/solidus.git
- Pinned SHA: d4463ad0109036caf507624ad521dd9879406bd9
- Clone date: 2026-07-17
- Group: B (claimed mechanism: gems in a monorepo)
- Screening decision: PASS (map frozen at screening; Phase 0 pilot outputs were
  discarded and this map was re-derived from scratch per protocol)
- Phase 3 evaluation: 2026-07-18 (this file extended with guarded-edge
  annotations and adapter deltas; module list and exclusions unchanged, frozen)

## Chosen method

`explicit-config` (playbook §2 priority 1): the repository is a monorepo of Rails
engine gems, each with its own `.gemspec` declaring its inter-gem dependencies. The
gemspec set is the ground-truth boundary artifact named in repos.json. Seven
component gemspecs exist at HEAD (`core/solidus_core.gemspec`,
`api/solidus_api.gemspec`, `backend/solidus_backend.gemspec`,
`admin/solidus_admin.gemspec`, `promotions/solidus_promotions.gemspec`,
`legacy_promotions/solidus_legacy_promotions.gemspec`,
`sample/solidus_sample.gemspec`), plus the umbrella meta-gem `solidus.gemspec` at
the root (dependency-only, no code of its own beyond `lib/solidus.rb`).

## Module list (name -> path globs) with application LOC at screening

| Module | Globs | loc_application |
|---|---|---|
| core | `core/**` | 18328 |
| api | `api/**` | 3126 |
| backend | `backend/**` | 17297 |
| admin | `admin/**` | 10168 |
| promotions | `promotions/**` | 6826 |
| legacy_promotions | `legacy_promotions/**` | 4670 |
| sample | `sample/**` | 1229 |

7 named modules; no residual module.

## Declared inter-gem dependencies (from gemspecs; DIRECT declared graph, 9 edges)

- api -> core
- backend -> api, core
- admin -> backend, core
- promotions -> core (+ external solidus_support)
- legacy_promotions -> api, core (+ external solidus_support)
- sample -> core
- (umbrella solidus.gemspec -> api, backend, core, legacy_promotions, sample;
  NOT a module, excluded from the declared graph. Note: admin and promotions are
  absent from the umbrella: they are opt-in gems.)

## Exclusions (one canonical list, reused by LOC, graph, and CCI)

- `**/spec/**` — test policy: specs excluded from loc_application and from graph
  edges per playbook; module-owned spec files DO count as module files for CCI
  (protocol step 7), the CCI runner applies the map globs without the spec
  exclusion for co-change only.
- `**/vendor/**`, `**/node_modules/**` — vendored.
- `**/fixtures/**` — test data.
- `**/docs/**` — per-gem documentation trees (e.g. `admin/docs`, `storefront/docs`).
- `**/config/locales/**` — i18n YAML data.
- `storefront/**` — SCOPE DECISION: `storefront/` has NO gemspec; it is a Rails
  application template (`template.rb` + `templates/**`) used by the installer to
  generate a starter storefront app. It is not a platform component gem, so it is
  outside the module map. Its 172 application files (mostly ERB/JS template
  sources) still count toward loc_application per protocol step 2 (frontend
  application code inside the deployable), and the scope-out is logged here.
- Root glue outside modules: `lib/` (umbrella require shims `solidus.rb`,
  `spree.rb`, `lib/demo`), `tasks/`, `bin/`, `eslint.config.mjs` — 6 files,
  meta-gem/release tooling, not a domain module.

## Residual-module decision and coverage

No residual module declared: the unmapped remainder (storefront template + root
glue) is release/scaffolding tooling, not domain code operating inside the
deployable. `module_map_coverage` = 1907 / 2085 application files = **0.915**.

## Guarded-edge annotations (Phase 3, 2026-07-18)

Actual graph: 19 edges (scripts/solidus_graph.py v2, constant-resolution scan of
app/ + lib/ .rb/.erb sources, comment lines stripped). 11 edges are violations
against the 9-edge DIRECT declared graph; the transitive-closure variant is
identical (the closure only adds admin->api, which is not among the violations).
10 of the 11 violation edges are guarded/optional integrations; 1 is unguarded:

| Violation edge | Sites | Guarded? | Idiom |
|---|---|---|---|
| backend -> admin | 1 | yes | `<% if defined? SolidusAdmin %>` (backend/app/views/spree/admin/shared/_navigation_solidus_admin.html.erb:26) |
| core -> api | 7 | yes | `defined?(Spree::Api::Config)` / `const_defined?` guards in core/lib/spree/core.rb:52, testing_support/preferences.rb:99-110, generators (update_generator.rb:107-109, custom_user_generator.rb:28) |
| core -> backend | 7 | yes | same defined? idiom (core.rb:51, preferences.rb:104, install/update generators) |
| core -> admin | 1 | yes | string-only: `say_status :installing, "SolidusAdmin"` installer display label (install_generator.rb:188); no code dependency |
| core -> legacy_promotions | 6 | yes | string-only registry keys: promotion-calculator config keyed by legacy class names "Spree::Promotion::Actions::*" (core/lib/spree/core/environment/calculators.rb) |
| legacy_promotions -> admin | 21 | yes | `Object.const_defined?("SolidusAdmin::...")` patch guard + `SolidusSupport.admin_available?` + lib/components/admin loaded conditionally via SolidusSupport::EngineExtensions |
| legacy_promotions -> backend | 13 | yes | `SolidusSupport.backend_available?` (engine.rb:12,69) + lib/controllers/backend conditional load path |
| promotions -> admin | 16 | yes | `SolidusSupport.admin_available?` (engine.rb:57,70) + `begin require "solidus_admin" rescue LoadError` (lib/solidus_promotions.rb:20-24) |
| promotions -> backend | 10 | yes | `SolidusSupport.backend_available?` (engine.rb:24,30,95) + `begin require "solidus_backend" rescue LoadError` (lib/solidus_promotions.rb:14-18) |
| promotions -> legacy_promotions | 40 | yes (lazy) | migration-compat tooling required on demand only (promotion_map.rb, promotion_migrator.rb, migrate_adjustments.rb; documented require-on-demand) + `belongs_to ..., class_name: "Spree::Promotion", optional: true` lazy string associations; no defined? guard, annotated optional by mechanism |
| backend -> legacy_promotions | 2 | NO | backend/app/views/spree/admin/shared/_promotion_sub_menu.html.erb references `Spree::Promotion` / `Spree::PromotionCategory` (owned by legacy_promotions since the extraction) with no guard; would NameError if rendered without the legacy gem |

guarded_violations = 10; unguarded violations = 1 (backend -> legacy_promotions).

Declared-unused edge: backend -> api (declared in solidus_backend.gemspec, zero
constant references observed; the dependency is exercised through jbuilder views
and route mounting, invisible to the constant scan).

Cycle note: the single SCC {core, api, backend, admin, legacy_promotions} (size
5) exists ONLY through guarded/optional back-edges (core->api, core->backend,
core->admin, backend->admin, backend->legacy_promotions,
legacy_promotions->admin/backend); restricted to unguarded edges the graph is
acyclic.

Graph edge/channel merging rule: string-embedded qualified constants (e.g.
`class_name: "Spree::X"`, registry keys) ARE resolved and included in graph
edges (47 of 1790 cross-module sites are in-string; per-edge string_sites
recorded in graph.json); they are additionally counted in
string_reference_channels. All other channels (bus pub/sub, constantize,
class_name_attribute DI, prepend patches, engine initializers) are counted only,
never merged into edges.

## Bot / service-account audit (Amendment 2)

- 24-month window (2024-07-17..2026-07-17): 0 commits matched
  `\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot`; no per-repo
  service accounts found in the author list (top authors are named humans).
- Full history: `dependabot[bot]` (21 commits, all older than the window; the CCI
  runner excluded 22 commits by author pattern over full history). Logged for the
  CCI exclusion pattern; no additional per-repo accounts needed.

## Merge convention

merge-commit: 375 merge commits vs 1419 non-merge commits in the 24-month window;
merge subjects are `Merge pull request #NNNN ...`; only 1 of 1419 non-merge
commits carries a squash-style `(#NNNN)` subject suffix.

## Adapter deltas from the paper's metric definitions

- Ruby has no import statements; the actual graph comes from constant-reference
  resolution (Zeitwerk camelization index over each gem's app/ + lib/, longest-
  prefix resolution, namespace-root fallbacks for the shared `Spree` /
  `SolidusAdmin` / `SolidusPromotions` / `SolidusLegacyPromotions` namespaces).
  Resolution at HEAD: 4700/4700 references resolved (3889 by index, 811 by
  namespace fallback), 0 collisions. Precision limits: metaprogramming
  (`const_get`/`constantize`, 21 sites counted as a channel), monkey patches
  (32 `.prepend` sites counted), relative (unqualified) constant references, and
  Rails string references are invisible except string-embedded qualified
  constants, which are resolved (see merging rule above). graph_precision:
  scan-verified (violation edges 100% site-inspected; heavy edges spot-checked).
- Comment stripping (pilot lesson): `.rb` lines starting with `#`, ERB `<%# %>`
  blocks, and HTML comment lines are skipped before the reference scan (6871
  comment lines skipped at HEAD).
- Public surface: no packwerk `public/` or equivalent convention; engines expose
  their entire app/ + lib/ surface to the host app. api_boundary_ratio is n/c
  `no-public-surface-convention` (itself a Study A datum).
  complexity_concentration and contract_stability use the path-derived
  defined-constant surface as the proxy allowed by playbook §4 (adapter delta):
  defined constants per module at HEAD: core 427, api 46, backend 71, admin 201,
  promotions 136, legacy_promotions 87, sample 3.
- contract_stability compares the two latest repo-global semver minor tags
  v4.6.0 -> v4.7.0 on that same constant surface (patch tags v4.6.1/v4.6.2 and
  prereleases skipped per protocol).
- per-PR CCI: non-merge commits carry no `(#NNNN)` linkage (share 0.0), so the
  canonical per_pr is n/c `no-pr-linkage`; a merge-diff sensitivity variant
  (first-parent diffs of the last 50 `Merge pull request` merges touching mapped
  files) is recorded in metrics.json as `per_pr_merge_diff_variant`.

## LOC notes

- Canonical cloc invocation (v2.10): `cloc --json --quiet --fullpath
  --not-match-d='(^|/)(spec|vendor|node_modules|fixtures|docs)(/|$)|config/locales' .`
  then summing code lines of code languages only (excluding SVG, YAML, JSON,
  Markdown, Text, INI as data/doc formats).
- loc_total (repo-wide code lines, vendored included in cloc's view minus nothing
  beyond cloc defaults): 189287. loc_application: 67218 (Ruby 42127, ERB 16355,
  JavaScript 4912, SCSS 2969, Handlebars 346, CSS 153, shell/Docker ~356).
  Re-verified identically at Phase 3 (2026-07-18).
- Delta vs priors: repos.json sized the repo in the ~200-500k tier (spec-inclusive
  raw line counting; repo has 238479 total lines, of which 69083 code lines are
  Ruby specs alone). The Phase 0 pilot's "~100k excluding specs" figure is NOT
  reproduced by the canonical definition; the canonical loc_application is 67218
  (the pilot figure likely retained YAML/Markdown/SVG or locale data). The size
  gate (>= 50k) passes either way.
