# Module map: alphagov/whitehall

- URL: https://github.com/alphagov/whitehall.git
- SHA: de262c088dd6114f67b3e62065e07ccb1657235f
- Clone date: 2026-07-17
- Group: C (CONTROL: no strong modularity claim; GOV.UK publishing monolith)
- Frozen at screening (Phase 2, blind: no Study B metrics computed)

## Chosen method

**structural** (playbook §2, third priority). No explicit boundary config exists
(no packwerk.yml, no package.yml, no gemspecs, no engines at HEAD) and no
documentation declares modules. The app is a vanilla Rails layer layout
(app/models, app/controllers, app/presenters, ...): layers are NOT modules. The
named modules below are the domain/subdomain-oriented directory namespaces that do
exist inside the layer tree, resolved Zeitwerk-style (path camelization =
namespace). Everything else is the residual.

Historical note (history only, no co-change measured): a Rails engine
(`lib/engines/` content block manager, ADR `docs/adr/0004-content-object-store-added-with-a-rails-engine.md`)
existed in history but is absent at HEAD (extracted to a separate repo). The
control classification at HEAD stands.

## Module list (name -> path globs; non-test .rb file counts at the pinned SHA)

| Module | Globs | Files |
|---|---|---|
| publishing-api-integration | `app/presenters/publishing_api.rb`, `app/presenters/publishing_api/**/*.rb`, `lib/whitehall/publishing_api.rb`, `lib/whitehall/publishing_api/**/*.rb`, `app/sidekiq/publishing_api_*.rb`, `app/sidekiq/present_page_to_publishing_api_job.rb`, `app/sidekiq/patch_links_publishing_api_job.rb`, `lib/present_page_to_publishing_api.rb`, `lib/publishes_to_publishing_api.rb` | 83 |
| asset-manager-integration | `app/services/asset_manager.rb`, `app/services/asset_manager/**/*.rb`, `app/sidekiq/asset_manager_*.rb`, `app/sidekiq/publish_attachment_asset_job.rb`, `app/sidekiq/delete_attachment_asset_job.rb`, `lib/asset_manager_access_limitation.rb`, `lib/whitehall/asset_manager_storage.rb` | 13 |
| authority | `lib/whitehall/authority.rb`, `lib/whitehall/authority/**/*.rb` | 18 |
| taxonomy | `lib/taxonomy.rb`, `lib/taxonomy/**/*.rb`, `lib/tasks/taxonomy/**/*.rb` | 6 |
| configurable-documents | `app/models/configurable_content_blocks/**/*.rb`, `app/models/configurable_document_type.rb`, `app/models/standard_edition.rb`, `app/models/standard_edition/**/*.rb`, `app/services/standard_edition/**/*.rb`, `app/services/standard_edition_migrator.rb`, `app/services/standard_edition_migrator/**/*.rb`, `app/sidekiq/standard_edition_migrator_job.rb` | 19 |
| whitehall-core (residual) | all other `app/**/*.rb` and `lib/**/*.rb` (excluding `app/assets/`) | 533 |

5 named modules + 1 residual. Mapped universe = non-test Ruby under `app/` + `lib/`
excluding `app/assets/` and views: 672 files. `module_map_coverage` = 139/672 =
**0.2068**. The residual is the flat ActiveRecord/editions core (~150 unnamespaced
models plus its controllers/services/presenters/helpers): metrics involving it
describe the remainder of a control monolith, not a designed module.

## Exclusions (canonical list, reused by LOC, graph, and CCI)

`vendor/`, `node_modules/`, `test/`, `spec/`, `features/` (cucumber), `tmp/`,
`log/`, `public/`, `db/` (migrations + generated `db/schema.rb` + CSV data),
`config/locales/` (i18n data), `app/assets/javascripts/vendor/` (vendored JS,
caught by the `vendor` pattern). cloc `--fullpath --not-match-d` regex:
`(^|/)(vendor|node_modules|test|spec|features|tmp|log|public|db)($|/)|config/locales`

`loc_application` = Ruby + ERB + JavaScript + SCSS under that exclusion list
(data languages YAML/JSON/Markdown/PlantUML/CSV/SVG excluded): 31561 + 16468 +
1791 + 1213 = **51033**. Frontend assets (`app/assets/` JS/SCSS) count toward
loc_application but are OUT of the module-graph universe (Ruby constant graph
only); scope decision logged here per protocol.

Tests policy: excluded from loc_application and from any future reference graph.
For CCI, module-owned test files count as module files (test co-change is
co-change): mirrored test/spec paths for the named namespaces (e.g.
`test/**/publishing_api*`, `spec/**/publishing_api*`, same pattern per module
namespace) are assigned to the owning named module at CCI time; all other
test/spec files belong to the residual.

## Residual-module decision

`residual: whitehall-core`. Legal per the residual rule; does not count toward the
3-named minimum (5 named modules qualify on their own). Low coverage (0.21) is the
expected shape of a group C control: the project never drew a domain partition;
the named modules are peripheral subdomain/integration namespaces around an
unpartitioned core.

## Guarded-edge annotations

None recorded at screening (no dependency graph computed under the blind rule).
To be completed at full evaluation.

## Adapter deltas from the paper's metric definitions

None at screening. Known Rails caveats for the future graph stage: no import
statements (constant-scan precision limits), ActiveRecord `class_name:` string
couplings, Sidekiq job-name string dispatch, `document.type` STI strings; these
are invisible channels to be counted in `string_reference_channels` at evaluation
time, never merged into graph edges.

## Bot/service-account audit (Amendment 2)

24-month author audit found only `dependabot[bot]` (710 commits, excluded by the
standard pattern). GDS staff accounts (`AshGDS`, `GDSNewt`, `ryanb-gds`,
`TonyGDS`) are humans, not service accounts; no per-repo additions to the bot
pattern.
