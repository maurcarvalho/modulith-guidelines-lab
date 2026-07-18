# Module map: discourse/discourse

- Clone URL: https://github.com/discourse/discourse.git
- Pinned SHA: 30d8364f0abba8599fc0b82df0d9017b54d85d21
- Clone date: 2026-07-17
- Group: B (claimed mechanism: plugins)
- Frozen at screening (Phase 2, blind: no Study B metrics computed)

## Chosen method

Explicit boundary config (playbook §2 priority 1): every directory under `plugins/`
carries a `plugin.rb` manifest (44/44 verified at HEAD), which is the artifact
Discourse itself uses to declare a plugin's identity, metadata, and load hooks. The
ground-truth artifact from repos.json ("plugins/* + plugin.rb") was found exactly as
claimed. plugin.rb declares module IDENTITY only, not inter-module dependencies:
expect `edges_declared = {"nc": "no-declared-graph"}` at measurement time.

## Core-vs-plugins scope decision (the key judgment for this repo)

Discourse is a single Rails deployable (`config.ru` runs `Discourse::Application`;
one `Gemfile`; plugins are loaded into the same process by `lib/plugin/instance.rb`).
The 44 bundled plugins are the claimed modularity mechanism; the core Rails app is
the monolith the mechanism is bolted onto. Decision: BOTH are in scope as one
system. Named modules = the 44 plugins; core = RESIDUAL module. Metrics involving
the residual describe the unnamespaced monolith remainder, not a designed module.

- module_map_coverage = 4390 / (4390 + 7275) mapped source files = **0.3763**.
  62.4% of mapped source files live in the residual core: the honest picture is a
  large monolith with a genuinely modular plugin periphery.

## Module list (name -> path globs)

44 named modules, one per bundled plugin: `plugins/<name>/**` for each of:
automation, chat, checklist, discourse-adplugin, discourse-affiliate, discourse-ai,
discourse-apple-auth, discourse-assign, discourse-cakeday, discourse-calendar,
discourse-chat-integration, discourse-data-explorer, discourse-details,
discourse-gamification, discourse-github, discourse-graphviz, discourse-hcaptcha,
discourse-lazy-videos, discourse-local-dates, discourse-login-with-amazon,
discourse-lti, discourse-math, discourse-microsoft-auth, discourse-narrative-bot,
discourse-oauth2-basic, discourse-openid-connect, discourse-patreon,
discourse-policy, discourse-post-voting, discourse-presence, discourse-reactions,
discourse-rewind, discourse-rss-polling, discourse-solved, discourse-subscriptions,
discourse-templates, discourse-topic-voting, discourse-user-notes,
discourse-workflows, discourse-zendesk-plugin, footnote, poll, spoiler-alert,
styleguide.

Residual module `core`: `app/**`, `lib/**`, `frontend/**`, `db/**`, `config/**`,
`script/**`, `themes/**`.

- `frontend/**` is the pnpm-workspace Ember application compiled into the same
  deployable; assigned to core. Plugin JS/GJS lives inside `plugins/<name>/**` and
  belongs to that plugin's module.
- `themes/**` (foundation, horizon) are bundled default themes shipped in the
  deployable; assigned to core, not named modules (themes are a distinct extension
  mechanism from the claimed one; logged, not mapped).

## Exclusions (canonical list, reused by LOC / graph / CCI)

See `data/module-maps/discourse.json` "exclude". Rationale: spec/test/tests/
test-support (tests policy: excluded from LOC and graph edges per the playbook;
for CCI, module-owned test files under `plugins/<name>/spec/**` count as module
files, per the protocol's fixed CCI rule: test co-change is co-change),
vendor/node_modules/public/dist (vendored/generated), locales (i18n data),
fixtures and image dirs (assets), docs/ and d/ (documentation, dev-container
tooling), migrations/ (standalone importer/converter toolkit, not the runtime
deployable), patches/ (pnpm vendored patches), stylelint-rules/ (dev tooling),
lockfiles.

## Bot / service-account audit (Amendment 2, logged for CCI)

Standard pattern catches: dependabot[bot], github-actions[bot],
discourse-patch-triage[bot]. Per-repo service accounts found and ALSO excluded:
`Discourse Translator Bot <discourse.translator.bot@gmail.com>` (automated locale
sync, 212 commits/24mo), `discoursebot <team@discourse.org>` (release automation,
12 commits/24mo). NOT a bot despite the name: `awesomerobot` is Kris Aubuchon
(kris.aubuchon@discourse.org), a human designer; do not exclude.

## Boundary-enforcement note (stratification evidence)

No reference/dependency boundary checker runs (no packwerk, no packs). However,
`.rubocop.yml` applies custom cops `Discourse/Plugins/NamespaceConstants`,
`Discourse/Plugins/NamespaceMethods`, `Discourse/Plugins/UsePluginInstanceOn`,
`Discourse/Plugins/CallRequiresPlugin`, `Discourse/Plugins/UseRequireRelative`
(from rubocop-discourse) to `plugins/**`: these enforce plugin namespace hygiene
(identity isolation), not inter-module reference rules, so
boundary_enforcement = none per the dictionary enum; the cops run in blocking CI
(`.github/workflows/linting.yml`, `bundle exec rubocop` on pull_request) and are
recorded here as a boundary-adjacent practice for Study A.

## Guarded-edge annotations

None yet (screening is blind; to be filled at measurement time; expect
`defined?`-guarded and `SiteSetting`-gated cross-plugin references, common in
Discourse plugins).

## Adapter deltas from the paper's metric definitions

None at screening. Known Ruby caveat to carry into measurement: no import
statements; the actual graph will be a Zeitwerk-resolved constant scan
(scripts/solidus_graph.py pattern); metaprogramming, `DiscoursePluginRegistry`
hooks, `SiteSetting`-based wiring, and Ember resolver string lookups are invisible
channels to be counted in `string_reference_channels`, never merged into edges.
