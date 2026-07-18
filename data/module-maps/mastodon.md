# Module map: mastodon/mastodon

- Repo: mastodon/mastodon
- Clone URL: https://github.com/mastodon/mastodon.git
- Pinned SHA: 9edbe4706a94daa2ad63ee3ec6f1241cc4dd0456
- Clone date: 2026-07-17
- Group: C (CONTROL: no modularity claim, organic growth)
- Evaluator agent: ruby-rails-modularity-evaluator (Phase 2 screening; frozen map)
- Note: this repo was a Phase 0 pilot subject whose outputs were discarded; this map
  was re-derived from scratch on a fresh clone per the screening instruction.

## Chosen method

**structural** (playbook §2 priority 3). Mastodon is a vanilla Rails monolith: no
packwerk, no engines, no gems-in-monorepo, no bounded-context config (verified: no
`packwerk.yml`, no `package.yml` anywhere outside node_modules, no engine gemspecs).
Rails layer directories (app/models, app/controllers, app/services, ...) are layers,
NOT modules, and are not mapped as such. What DOES exist is a set of recurring domain
namespaces that cut across the layer directories (e.g., `activitypub` appears under
controllers, services, serializers, workers, lib, and presenters). Those namespaces
are the named modules; everything unnamespaced is the labeled residual, per the
protocol's residual-module rule (created for exactly this repo class).

## Module list (name -> path globs)

7 named domain modules + 1 residual. Assignment is first-match in listed order;
nested namespaces resolve to the INNERMOST domain namespace (so
`app/controllers/admin/fasp/**` belongs to `fasp`, `app/views/admin/trends/**` to
`trends`, not to `admin`). File counts are app/ `.rb` + `.haml` sources excluding
`app/javascript`.

| Module | Globs | Files | Domain identity |
|---|---|---|---|
| activitypub | `app/**/activitypub/**` | 138 | federation protocol (inbox/outbox processing, activity serialization, delivery) |
| fasp | `app/**/fasp/**` | 34 | Fediverse Auxiliary Service Protocol (providers, debug callbacks, admin UI) |
| trends | `app/**/trends/**` | 40 | trending statuses/tags/links (models, admin + API surfaces, scheduler) |
| webhooks | `app/**/webhooks/**`, `app/models/webhook.rb` | 11 | outbound webhook delivery |
| annual_report | `app/**/annual_report/**`, `app/lib/annual_report.rb` | 7 | yearly account report generation |
| account_suggestions | `app/models/account_suggestions/**`, `app/models/account_suggestions.rb` | 8 | follow-recommendation sources |
| admin | `app/**/admin/**` (minus nested fasp/trends via precedence) | 286 | administration and moderation area |
| core (RESIDUAL) | `app/**/*.rb`, `app/views/**` remainder | 1033 | unnamespaced remainder: accounts, statuses, timelines, notifications, media, auth, settings, API controllers, mailers, etc. |

- `module_map_coverage` = 524 / 1557 = **0.3365**. The residual is not a designed
  module; metrics involving `core` describe the unnamespaced remainder of an
  organically grown monolith, which is the point of this control.
- The residual does not count toward the 3-named minimum; 7 named modules >= 3, so
  the map is viable.
- `admin` is an application AREA (moderation/administration UI + models) rather than
  a business domain in the DDD sense; it is kept as a named module because it is a
  real, consistently used namespace with cross-layer presence (models, controllers,
  policies, workers, lib, views). Logged as a judgment call.
- Smaller namespaces NOT promoted to modules (too small / infrastructure-flavored):
  `ostatus` (1 file), `rss` (5), `seo` (3), `node_info` (3), `importer` (6, Chewy/ES
  importers), `vacuum` (7, retention cleanup), `translation_service` (3),
  `connection_pool`, `user_settings` (4, model-internal), `terms_of_service`,
  `web` (8, Web::PushSubscription). They fall into `core`. Logged so the choice is
  auditable; promoting them would add sub-10-file modules with no cross-layer mass.

## Scope decisions (logged)

- **Frontend**: `app/javascript/**` (TypeScript/JSX SPA, ~82k LOC code) is inside
  the deployable and COUNTS toward `loc_application`, but is scoped OUT of the
  module map and the (future) module graph: it is a separate technology plane, not
  a domain partition of the Rails backend.
- **streaming/**: 1.4k-LOC Node.js websocket push-relay sidecar, same repo, shares
  Postgres/Redis with the Rails app, shipped as a second container image
  (`mastodon-streaming` in docker-compose.yml). Judged an auxiliary sidecar of the
  single platform, not a second product; scoped out of the module map, counts
  toward loc_application. See monolith-criterion judgment in the screening JSON.
- **Concerns**: `app/*/concerns/**` are shared by design; namespaced concern dirs
  (e.g., `app/models/concerns/fasp`) resolve to their domain namespace via the
  innermost-match rule; unnamespaced concerns fall into `core`. Logged choice.
- **Tests**: `spec/**` excluded from LOC-application and any future edge
  extraction per the playbook; module-owned spec files would still count for CCI
  under the protocol's test-co-change rule (spec paths mirror app paths and can be
  mapped by the same namespace rule if Study B runs).

## Exclusions (canonical list, shared by LOC scoping, graph, CCI)

`spec/**`, `vendor/**`, `node_modules/**`, `config/locales/**` (i18n data, ~217k
YAML LOC), `db/migrate/**`, `app/javascript/**` (module-scope exclusion; see scope
decision re loc_application), `streaming/**` (same), `public/**`, `dist/**`,
`chart/**`, `log/**`, `tmp/**`. Lockfiles (Gemfile.lock, yarn.lock) are not source
and are excluded from any file-set computation.

## Bot / service accounts (Amendment 2 audit, 24-month window)

- `renovate[bot]` (1228 commits/24mo)
- `github-actions[bot]` (451 commits/24mo)
- No repo-specific service accounts found beyond the standard pattern; top human
  authors are Matt Jankowski, Claire, diondiondion, Echo, David Roetzel, Eugen
  Rochko.

## Screening-stage caveats

- This is a screening-frozen map: no dependency graph, CCI, or ISI was computed
  (blind rule). Coverage and counts come from file-set operations only.
- Known Rails invisible channels to quantify at measurement time (NOT counted
  here): ActiveRecord `class_name:`/string FKs crossing namespaces, Sidekiq
  string-named worker dispatch, Rails event instrumentation, `constantize`/
  `const_get` metaprogramming.
- The Ruby constant graph, when built, must strip comments and use a Zeitwerk
  path-camelization index with longest-prefix resolution (pilot lesson).

## Phase 3 measurement addendum (2026-07-18; frozen map unchanged, adapter deltas only)

- **Graph**: constant-resolution scan (`scripts/mastodon_graph.py`) over app/ `.rb`
  files only; views (`.haml`) and `app/javascript` scoped out of the reference
  graph (template and frontend channels, per the screening scope decisions).
  Zeitwerk camelization uses the acronyms of `config/initializers/inflections.rb`;
  references resolved with Ruby-nesting-aware longest-prefix lookup. Edges
  spot-verified (sites logged in `data/raw/mastodon/graph.json`); grade
  scan-verified.
- **Adapter delta (public surface)**: vanilla Rails has no public-surface
  convention, so `api_boundary_ratio` is n/c `no-public-surface-convention` (a
  Study A datum), while `complexity_concentration` and `contract_stability` use
  the path-derived defined-symbol surface proxy allowed by the playbook (§4);
  named-only variants recorded in `data/raw/mastodon/metrics.json`.
- **Channel merging rule**: `class_name:`/`source_type:` string associations
  (98 total, 3 cross-module), `constantize`/`const_get` (2), and
  `ActiveSupport::Notifications` (1) are counted as channels and NOT merged into
  graph edges. Cross-module concern includes (147) are an annotated SUBSET of the
  constant-scan edges (an `include` is a constant reference), reported for
  texture, never double-counted.
- **Guarded/optional violation edges**: not applicable; no declared graph exists
  (group C), violations are n/c `no-declared-graph`.
- **CCI maps**: canonical run consumes the frozen map extended with mirrored
  `spec/` globs (`data/raw/mastodon/derive_cci_map.py` -> `cci-map.json`),
  implementing the protocol's test-co-change rule exactly as anticipated in the
  Scope decisions above; a frozen-map-only sensitivity run is kept in
  `data/raw/mastodon/cci-nospec.json` (deltas <= 0.04 per window).
