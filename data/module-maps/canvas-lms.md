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

## Phase 3 addendum (full evaluation, 2026-07-18)

Evaluator: ruby-modularity-evaluator (Phase 3). All decisions below are
measurement decisions on top of the frozen map; the map itself is unchanged.

### Canonical graph decision

The measured module graph has 59 nodes: the 58 named units plus the residual
`canvas-core` as a node. Metrics involving the residual describe the remainder,
not a designed module. Named-only variants of every graph metric are recorded in
metrics.json under `named_only_variants`.

### Actual-graph method (scan-verified)

scripts/canvas_graph.py: Zeitwerk path camelization + column-0 definition scan
build the defined-constant index (3,304 constants); comment/string-aware
reference scan with Ruby lexical-nesting resolution (details in the script
docstring). Spot-verified edges during development: canvas-core->workflow
(include Workflow x79), attachment_fu->canvas-core (Attachment model),
account_reports->canvas-core (Account/Canvas::Plugin), broadcast_policy/
dynamic_settings/canvas_security/live_events->canvas-core (Setting),
canvas-core->dr_diff (script/linter.rb DrDiff). Three false-positive classes
found and fixed during verification: relative-constant misresolution (fixed via
lexical chains + per-file local-def guard), string-literal leakage through
`#{}`-truncated comment stripping (fixed via escape-aware string stripping
before comment stripping), and residual camelization dropping the app/ lib/
prefix (fixed; had misattributed Canvas::Migration::* references).

### Namespace ownership corrections (logged by the script)

- Collision: `Canvas::Migration` defined at column 0 by
  gems/plugins/qti_exporter/lib/canvas/migration/worker/qti_worker.rb (namespace
  reopen) vs the host's canonical lib/canvas/migration/** tree. Majority-of-
  camelized-children reassignment (18 host children vs 1) returns ownership to
  canvas-core; recorded in graph.json `namespace_reassignments`.
- Plugin engines inject files directly into host namespaces
  (qti_exporter/lib/canvas/{migration,plugins}/**): counted as gem->host
  coupling evidence and left owned by the defining plugin at leaf level.

### One-directional enforcement split (the repo's own mechanism)

- host->gem: 49 edges, 48 declared (Gemfile.d), 1 undeclared (dr_diff, 1 site,
  script/linter.rb; dr_diff is declared only in gems' own Gemfiles, not the
  host's).
- gem->host: 13 edges, all undeclared and structurally UNDECLARABLE (a gemspec
  cannot declare the host app). This is the enforcement gap of the vendored-gem
  mechanism: per-gem bundle isolation checks gem->gem only, and plugin engines +
  6 utility gems reach host constants (Setting, Account, Canvas::*,
  Canvas::Plugin) anyway. 218 of 231 gem->host sites come from the 6 plugin
  engines + attachment_fu.
- gem->gem: 24 edges, 19 declared, 5 undeclared (html_text_helper->
  canvas_sanitize 3 sites, qti_exporter->canvas_sanitize 2,
  attachment_fu->canvas_text_helper 1, rubocop-canvas->bookmarked_collection 1,
  respondus_soap_endpoint->qti_exporter 1).
- Violations total 19 of 86 edges (rate 0.2209).

### Guarded-edge annotations (protocol step 8)

- bookmarked_collection->canvas-core: 2/2 sites guarded with
  `defined?(Canvas::ICU)` -> fully guarded violation edge (guarded_violations=1).
- broadcast_policy->canvas-core: 1/2 sites guarded (`if defined?(Setting)`).
- attachment_fu->canvas-core: 1/9 sites guarded (`elsif defined?(Canvas)`).

### Declared-unused edges (31)

8 host->gem: activesupport-suspend_callbacks, acts_as_list, attachment_fu,
canvas_ext, canvas_stringex, moodle_importer, respondus_soap_endpoint,
rubocop-canvas. ALL 8 have non-constant channel evidence (AR macro sites,
monkey patches, Canvas::Plugin registry, .rubocop.yml require: see
string_reference_channels); the constant graph alone under-reads macro-DSL gems.
23 gem->gem: Gemfile path: entries never referenced in code (bundler load-order
support, e.g. canvas_panda_pub->canvas_http, request_context->dynamic_settings).
Channel counts were NOT merged into graph edges (protocol rule); the annotation
lives here and in metrics.json.

### Adapter deltas from the paper's metric definitions

- complexity_concentration: no packwerk public/ convention exists; proxy =
  path-derived defined-constant surface per module (playbook §4 public-surface
  proxy split). Canonical value over the 58 named modules (6.815, largest
  rubocop-canvas); with-residual variant 51.86 recorded.
- api_boundary_ratio: requires a real public-surface convention -> n/c
  no-public-surface-convention (itself a Study A datum: the mechanism has no
  public-surface concept).
- contract_stability: tags are date-based deploy tags (release/YYYY-MM-DD.N,
  33,858 of 34,029) with no semver minor series -> n/c no-release-tags.
- newman_q: computed on the file-level resolved-reference graph (3,987 files,
  12,866 deduped undirected edges) under the 59-way partition.

### CCI decision

Canonical CCI includes the residual as a module (data/raw/canvas-lms/
cci-map.json generated from the frozen map; command in commands.sh): host<->gem
co-change is exactly the boundary signal here. Named-only variant recorded as
sensitivity (it conditions on the ~5.7% of commits that touch gems at all and
reads ~0.53: gem-touching commits usually touch several gems or gems+host).
gems/*/Gemfile.lock files match the gem globs and are not excluded by
git_cci.py (canonical exclude list covers only the root lockfiles); effect
bounded by lockfile-only commits, judged negligible.

### Known invisible channels (quantified in metrics.json)

constantize/const_get (100 sites backend-wide), AR macro DSLs from gems into
host models (acts_as_list 21, has_attachment 4, simply_versioned 12,
broadcast-policy macros 64, suspend_callbacks 36, acts_as_url 1, add_crumb 154,
set_policy 74, workflow blocks 83), Canvas::Plugin.register 4,
class_name: strings crossing modules 2, defined? guards 4, column-0 core-class
reopens 80. Out-of-tree plugin injection (Gemfile.d/plugins.rb glob) remains
unmeasurable in-tree.
