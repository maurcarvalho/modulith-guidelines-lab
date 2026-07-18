# Module map: instructure/canvas-lms

- Repo: instructure/canvas-lms
- Clone URL: https://github.com/instructure/canvas-lms.git
- Pinned SHA: 1c9f0bb8013ed69c4f2efe11fd483025469b7e6c
- Clone date: 2026-07-17
- Evaluator agent: ruby-modularity-evaluator (Phase 2 screening, group B)
- Protocol state: lab tree at screening time (EVALUATION-PROTOCOL.md + MEASUREMENT_PLAYBOOK.md as of 2026-07-17)
- Frozen at screening (blind rule respected: no Study B metric computed)

## Chosen method

Explicit boundary config (playbook §2 priority 1), Ruby evidence tier 2:
gems-in-monorepo. No packwerk configuration exists anywhere in the tree
(searched for `packwerk.yml` / `package.yml`, none found). The claimed
mechanism and the repos.json ground truth ("gems/ and internal engines")
resolve to the `gems/` tree: every directory under `gems/` with a `.gemspec`
is a named boundary unit with its own Gemfile, its own spec suite, and
declared dependencies (`spec.add_dependency` in the gemspec plus
`gem "x", path: "../x"` entries in the per-gem Gemfile, e.g.
`gems/bookmarked_collection/Gemfile` declares path deps on `json_token` and
`paginated_collection`). Directories under `gems/plugins/` are Rails engines
(app/ trees mounted into the host, e.g. `gems/plugins/account_reports`).

## Module list (name -> path glob)

58 named modules, one glob each; machine-readable list in
`data/module-maps/canvas-lms.json`.

- 52 gems: `gems/<name>/**` for activesupport-suspend_callbacks, acts_as_list,
  adheres_to_policy, attachment_fu, autoextend, bookmarked_collection,
  broadcast_policy, canvas_breach_mitigation, canvas_cache, canvas_color,
  canvas_crummy, canvas_dynamodb, canvas_errors, canvas_ext, canvas_http,
  canvas_kaltura, canvas_mimetype_fu, canvas_panda_pub, canvas_partman,
  canvas_quiz_statistics, canvas_sanitize, canvas_security, canvas_slug,
  canvas_sort, canvas_stringex, canvas_text_helper, canvas_time, canvas_unzip,
  config_file, csv_diff, diigo, dr_diff, dynamic_settings, event_stream,
  google_drive, html_text_helper, i18n_extraction, i18n_tasks,
  incoming_mail_processor, json_token, legacy_multipart, live_events,
  lti-advantage, lti_outbound, paginated_collection, request_context,
  rubocop-canvas, stringify_ids, tatl_tael, turnitin_api, utf8_cleaner,
  workflow
- 6 plugin engines: `gems/plugins/<name>/**` for academic_benchmark,
  account_reports, moodle_importer, qti_exporter, respondus_soap_endpoint,
  simply_versioned

Character note (logged for the analysis phase, not a map decision): the 6
plugin engines and roughly a dozen gems are domain-oriented
(account_reports, academic_benchmark, moodle_importer, qti_exporter,
respondus_soap_endpoint, live_events, incoming_mail_processor,
canvas_quiz_statistics, lti-advantage, lti_outbound, google_drive,
turnitin_api, event_stream, attachment_fu); the remainder are technical
utility gems (canvas_sort, canvas_color, json_token, ...). All 58 are kept
as named modules because each is an explicitly declared boundary unit under
the repo's own mechanism; the domain/utility split is recorded here so the
analysis can slice on it. The >= 3 named DOMAIN modules gate is satisfied by
the engines/domain gems alone.

## Residual module

`canvas-core` (residual): `app/**`, `lib/**`, `config/**`, `db/**`,
`script/**`. This is the host Rails application, the overwhelming bulk of
the backend. Coverage over the mapped Ruby backend scope (rb+erb files,
tests excluded): 420 files in named gems / 3,988 total mapped = 0.105.
89.5% of backend files live in the residual monolith; this is the expected
signature of the "worst case organic" specimen and is a finding, not a map
defect. The residual does not count toward the 3-named minimum.

## Scope decisions

- The module system measured is the Ruby backend. Frontend workspaces
  (`ui/**` ~680k LOC of TS/JS/JSX, `packages/**` yarn workspaces such as
  canvas-rce) are scoped OUT of the module graph: the claimed mechanism and
  ground truth are Ruby gems/engines. Frontend application code still counts
  toward loc_application per protocol step 2 (scope decision logged here).
- `public/**` is compiled/static assets and legacy vendor JS: excluded from
  everything.
- `config/locales/**` and `packages/translations/**` are i18n data (the
  translations dominate the raw tree at ~1.7M YAML lines): excluded from
  loc_application.

## Exclusions (canonical list, one list for LOC, graph, and CCI)

vendor/, node_modules/, .git/, tmp/, log/, public/, doc/, spec/ (top-level
Rails spec tree), any `spec/`, `spec_canvas/`, `test/`, `__tests__/`,
`__mocks__/`, `fixtures/` directory at any depth, config/locales/,
packages/translations/, `*_spec.rb`, `*.test.*`, `*.spec.*`, Gemfile.lock,
yarn.lock. Tests policy: test dirs are excluded from cross-module edges;
module-owned test files count as module files for CCI (protocol step 7),
the CCI run must re-include `gems/*/spec` and `gems/plugins/*/spec_canvas`
for file-to-module attribution only.

## Enforcement evidence (stratification facts)

- boundary_decl = gemspec: 58 gemspecs; inter-gem deps declared via
  `spec.add_dependency` + per-gem Gemfile `path:` entries.
- boundary_enforcement = structural: each gem carries its own Gemfile and
  test suite executed in an isolated bundle (`gems/test_all_gems.sh` iterates
  every `gems/**/test.sh`); a gem referencing an undeclared sibling fails to
  load in its own bundle. Enforcement is one-directional: the host app
  (residual) loads all gems via `Gemfile.d/app.rb` path entries and may
  reference anything; gems cannot silently reference the host or undeclared
  siblings.
- boundary_ci_blocking = true: main `Jenkinsfile` stage 'Vendored Gems'
  (line ~595-610) dispatches `/Canvas/test-suites/vendored-gems`
  (`Jenkinsfile.vendored-gems` -> `build/new-jenkins/test-gems.sh`, bash
  `-o errexit`, -> `gems/test_all_gems.sh` which exits non-zero on any gem
  failure). Judgment logged: the gate runs on Instructure's internal
  Gerrit+Jenkins commit queue (commits carry Change-Id trailers; zero merge
  commits); it is not visible as a GitHub check (.github/workflows has only
  frontend.yml, claude*.yml, stale.yml), but it is the pipeline that gates
  what lands on master.

## Bot / service-account authors (Amendment 2 audit)

- `Jenkins <svc.cloudjenkins@instructure.com>`: 3,566 commits in the
  24-month window, all translation syncs ("update ko translation", "[i18n]
  Update RCE translations."). Excluded from activity counts and from every
  future CCI window. No match for the standard bot pattern
  (`[bot]|dependabot|renovate|github-actions|greenkeeper|snyk-bot`) among
  authors in the window; renovate.json exists but renovate commits do not
  appear as authors in the 24-month window.

## Guarded-edge annotations

None recorded at screening (graph extraction is deferred to Phase 3 per the
blind rule).

## Known caveats for later phases

- Zeitwerk constant resolution, not imports, defines the actual graph;
  metaprogramming (`constantize`, `const_get`), monkey patches, and
  string-based Rails references (`class_name:`, `foreign_key`) are invisible
  to a constant scan and must be counted as separate channels.
- The residual host app dwarfs the named modules; metrics involving the
  residual describe the remainder, not a designed module.
- Canvas plugins can also be injected from out-of-tree repos at deploy time
  (Gemfile.d/plugins mechanism); only in-tree units are mapped.
