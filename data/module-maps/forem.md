# Module map: forem/forem

- Repo: forem/forem
- Clone URL: https://github.com/forem/forem.git
- Pinned SHA: 37f7fa603dbf924ccdadc5862f4c46f4090ebf6e
- Clone date: 2026-07-17
- Evaluator agent: ruby-modularity-evaluator (Phase 2 screening, group C control)
- Protocol state: EVALUATION-PROTOCOL.md + MEASUREMENT_PLAYBOOK.md as of 2026-07-17

## Chosen method

Structural convention (playbook §2 priority 3): domain-namespace mapping. Forem is a
vanilla Rails monolith with NO explicit boundary mechanism: no packwerk (`grep -i
packwerk Gemfile` empty), no engines/gemspecs in-tree, no bounded-context config.
This is the expected condition for a group C control ("no strong claim"). Rails
layer directories (app/models, app/controllers, app/views, ...) are layers, NOT
modules, and are not mapped as such. The map is built from the domain namespaces
that the project itself created inside the layer directories.

## Mapping rule (mechanical, frozen)

A namespace qualifies as a NAMED domain module iff:
1. it exists as a subdirectory of the same name under >= 2 Rails layer directories
   in `app/` (layers scanned: models, services, controllers, workers, queries,
   serializers, policies, liquid_tags, decorators, forms, helpers, views, mailers)
   or under one layer plus `lib/<ns>/`; and
2. it is domain/feature-oriented, not an infrastructure or vendor-client wrapper.

Rule 2 exclusions applied (logged, stay in residual): slack, images, ahoy,
trackable, twitter_client, re_captcha, ga, giphy, github, edge_cache, html, color,
loggers, error_messages, delivery_methods, exporter, fastly_config, fastly_tls
(vendor clients / rendering / infra namespaces). `authentication` appears under only
one layer (app/services) and therefore fails rule 1; it stays in the residual.

## Module list (26 named modules)

Each module M owns globs: `app/*/M/**` and `lib/M/**` (applied after the exclusion
list below; `app/*` expands over layer dirs only because javascript/assets are
excluded). File counts (.rb + .erb) at screening:

articles (82), users (77), notifications (58), admin (304), comments (26),
organizations (24), search (16), credits (15), feeds (14), settings (11),
podcasts (11), moderator (9), agent_sessions (8), tags (7), events (7),
concepts (6), homepage (5), spam (5), scheduled_automations (5), billboards (4),
follows (4), notification_subscriptions (4), mentions (3), push_notifications (3),
broadcasts (2), discover (2).

Judgment logged: `admin` is a UI area rather than a business domain, but it is a
coherent project-made partition (controllers/views/policies under a shared
namespace), so it is kept as a named module; its 304 files make it the largest
named module and this will matter for any later concentration metrics.

## Residual module

`residual: core`. All remaining .rb/.erb files under `app/` and `lib/` (after
exclusions). This includes ALL flat top-level ActiveRecord models (article.rb,
comment.rb, user.rb, billboard.rb, ...): forem namespaces its service layer by
domain but keeps models flat, so the domain modules' own AR models live in the
residual. This is a control finding, not a mapping defect; metrics touching the
residual describe the unnamespaced remainder, not a designed module.

`module_map_coverage` = 712 / 1945 = 0.366 (files in named modules / all mapped
.rb + .erb files in graph scope).

## Exclusions (canonical list, reused by LOC, graph, CCI)

vendor/**, node_modules/**, spec/**, cypress/**, public/**, docs/**, swagger/**,
log/**, coverage/**, db/**, config/locales/**, lib/data_update_scripts/**
(one-off data migrations), .git.

Tests policy: spec/ and cypress/ excluded from LOC-application and graph per
playbook; module-owned tests would count for CCI co-change per protocol step 7
(noted for Phase 3; spec/ paths map to modules by mirrored path if CCI is run).

## Scope decisions (logged)

- `app/javascript/**` and `app/assets/**` (Preact frontend, ~66k LOC JS/JSX/SCSS):
  COUNTED in loc_application (frontend inside the deployable) but SCOPED OUT of the
  module graph (`graph_scope_exclude` in the JSON). The domain map is a Ruby-side
  partition; the frontend has its own component organization not aligned to it.
- `config/**` Ruby (initializers) remains in loc_application but is residual-scope
  config, outside app/lib mapping; not a module.
- Monolith criterion: single Rails deployable; Procfile runs `puma` (web) +
  `sidekiq` (worker) off one codebase; single Dockerfile/Containerfile. PASS.

## Known invisible channels (to quantify at full evaluation, not screening)

Zeitwerk constant resolution (no imports), metaprogramming (`constantize`,
`const_get`), ActiveRecord `class_name:`/string FKs crossing namespace lines,
Rails callbacks/concerns shared across modules, Sidekiq string-named worker
dispatch, liquid tag registry. Blind rule: none counted at screening.

## Bot / service accounts found (Amendment 2 audit)

Standard pattern hits: dependabot[bot], dependabot-preview[bot], depfu[bot],
exe-dev-github-integration[bot]. Per-repo service account found by audit:
`Copilot` (GitHub Copilot agent, 21 commits in 24 months) — excluded from
activity counts and from any future CCI window.

## Merge convention

squash: 0 merge commits in the last 24 months; 95 of the last 100 non-merge
subjects carry a `(#NNNN)` squash suffix.

## Phase 3 addendum (full evaluation, 2026-07-18; map itself unchanged/frozen)

- Graph extraction: `scripts/forem_graph.py` (constant-resolution scan over app/ +
  lib/ .rb and .erb in graph scope; Zeitwerk camelization index; Ruby-style lexical
  resolution with named-module namespace fallback for QUALIFIED constants only).
  graph_precision: scan-verified (all 29 edges with <= 2 sites verified by reading
  the sites; 12 additional random sites verified; one prose-string false-positive
  site found, on the already-real admin->core edge; two earlier false-positive EDGES
  from bare module-name words in prose strings were eliminated by restricting the
  namespace fallback to qualified constants).
- String-embedded constant merge rule (logged per protocol): constant literals inside
  strings (class_name: "Article", polymorphic record_type values, prose) match the
  scan regex and are merged into reference sites; the same channels are ALSO counted
  separately in metrics.json string_reference_channels and never add edges that
  qualified-code references do not already establish (thin-edge verification above).
- Namespace-root files (app/services/notifications.rb, search root, etc.) fall in the
  residual per the frozen globs; references resolving to those root constants count
  as ->core sites ('Notifications' 54, 'Search' 43 sites). Logged, not revised.
- CCI variant map: `data/raw/forem/cci-map.json` adds `spec/*/<module>/**` mirrors to
  each named module (protocol step 7: module-owned tests count for co-change).
  Mechanical derivation, not a map revision. Residual files stay unmapped for CCI, so
  commits touching only flat models are skipped from the denominator (caveat in
  metrics.json).
- Guarded/optional edges: no `defined?()`-guarded cross-module integration idioms
  observed in the verified samples; violations are n/c (no declared graph), so
  guarded_violations is n/c as well.
- Adapter delta (playbook §4 proxy split): complexity_concentration computed from the
  path-derived defined-constant surface (no public-surface convention exists);
  api_boundary_ratio and contract_stability n/c (no-public-surface-convention /
  no-release-tags).
