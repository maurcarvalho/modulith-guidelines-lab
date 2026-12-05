# ISI sample: alphagov/whitehall

- Repo: alphagov/whitehall
- Clone URL: https://github.com/alphagov/whitehall.git
- Pinned SHA: de262c088dd6114f67b3e62065e07ccb1657235f
- Clone date: 2026-07-17
- Group: C (CONTROL), held-out replication (analysis/EXTENSION-PLAN.md E1)
- Design: fixed two-stage (protocol step 9). Stage 1: module pair drawn with probability
  proportional to its cross-module reference-site count (data/raw/whitehall/graph.json
  `sites`). Stage 2: one uniform-random site within the pair (the universe holds no test
  files). Seed 20261118 (`random.Random(20261118)` in scripts/whitehall_graph.py, command in
  data/raw/whitehall/commands.sh). 20 unique sites from 489 cross-module sites over the
  frozen 6-node partition (5 named modules + residual `whitehall-core`). Draw as emitted:
  data/raw/whitehall/isi-drawn.json.
- Classification: decision tree of analysis/ISI_Classification_Rulebook.md (Q1 to Q4a),
  including the Section 4 shared-utility convention. LLM first pass only, no researcher
  verification: verified_share 0.0, provisional by construction.
- Judgment rules logged: (a) a facade call that hands over a whole ActiveRecord record is
  MODEL (stamp signature), a call or job enqueue that passes only ids, strings, and flags is
  CONTRACT; (b) mixin inclusion and base-class inheritance are FUNCTIONAL (shared
  implementation), and the utility convention is not applied to them because it covers
  calls passing primitives; (c) direct ActiveRecord queries, writes, type checks, and
  model constants are MODEL.
- Result: contract 4, model 10, functional 6, intrusive 0. ISI = 4/20 = 0.20. Utility-convention sites: 2 (sites 2 and 7).

## Sites and classifications

| # | Pair | Site | Snippet | Level |
|---|---|---|---|---|
| 1 | whitehall-core->publishing-api-integration | app/models/edition.rb:465 | `Whitehall::PublishingApi.republish_async(topical_event_featuring.topical_event)` | model |
| 2 | publishing-api-integration->whitehall-core | app/presenters/publishing_api/contact_presenter.rb:30 | `publishing_app: Whitehall::PublishingApp::WHITEHALL,` | contract |
| 3 | whitehall-core->publishing-api-integration | app/models/featured_image_data.rb:40 | `Whitehall::PublishingApi.republish_document_async(featured_imageable.document) if featured_imageable.is_a?(Edition)` | model |
| 4 | publishing-api-integration->whitehall-core | app/sidekiq/publishing_api_document_republishing_job.rb:73 | `ServiceListeners::PublishingApiAssociatedDocuments.process(edition, "republish")` | model |
| 5 | whitehall-core->publishing-api-integration | app/models/consultation.rb:68 | `PublishingApiDocumentRepublishingJob` | contract |
| 6 | publishing-api-integration->whitehall-core | app/presenters/publishing_api/base_item_presenter.rb:3 | `include Presenters::PublishingApi::UpdateTypeHelper` | functional |
| 7 | publishing-api-integration->whitehall-core | app/sidekiq/publishing_api_links_job.rb:12 | `Services.publishing_api.patch_links(` | contract |
| 8 | configurable-documents->whitehall-core | app/models/configurable_content_blocks/ordered_select_with_search_tagging.rb:3 | `include Admin::TaggableContentHelper` | functional |
| 9 | publishing-api-integration->whitehall-core | app/presenters/publishing_api/standard_edition_presenter.rb:4 | `include Presenters::PublishingApi::PayloadHeadingsHelper` | functional |
| 10 | whitehall-core->publishing-api-integration | lib/data_hygiene/publishing_api_document_republisher.rb:24 | `Whitehall::PublishingApi.republish_document_async(document, bulk: true)` | model |
| 11 | whitehall-core->publishing-api-integration | app/services/service_listeners/publishing_api_associated_documents.rb:90 | `PublishingApiWithdrawalJob.new.perform(` | contract |
| 12 | publishing-api-integration->whitehall-core | app/presenters/publishing_api/how_government_works_presenter.rb:60 | `agencies_and_public_bodies: Organisation.listable.select { \|o\| o.type.agency_or_public_body? }.count,` | model |
| 13 | publishing-api-integration->whitehall-core | app/presenters/publishing_api/organisation_presenter.rb:6 | `include OrganisationHelper` | functional |
| 14 | configurable-documents->whitehall-core | app/services/standard_edition_migrator.rb:58 | `raise "Cannot pass a Document to create_new_document" if legacy_record.is_a?(Document)` | model |
| 15 | publishing-api-integration->whitehall-core | app/presenters/publishing_api/worldwide_organisation_presenter.rb:232 | `page.extend(UseSlugAsParam)` | functional |
| 16 | publishing-api-integration->whitehall-core | app/sidekiq/publishing_api_unpublishing_job.rb:1 | `class PublishingApiUnpublishingJob < JobBase` | functional |
| 17 | publishing-api-integration->whitehall-core | lib/whitehall/publishing_api.rb:31 | `presenter = PublishingApiPresenters.presenter_for(model_instance)` | model |
| 18 | publishing-api-integration->configurable-documents | app/presenters/publishing_api/payload_builder/features.rb:17 | `{ ordered_featured_documents: featured_documents(item, StandardEdition::FEATURED_DOCUMENTS_DISPLAY_LIMIT).map do \|doc\|` | model |
| 19 | whitehall-core->publishing-api-integration | app/models/role_appointment.rb:93 | `Whitehall::PublishingApi.republish_async(role)` | model |
| 20 | configurable-documents->whitehall-core | app/services/standard_edition_migrator/topical_event_recipe.rb:227 | `image = Image.create!(` | model |

## Per-site notes

1. Core model calls the integration facade `Whitehall::PublishingApi.republish_async` and hands it a whole ActiveRecord record. Q1 no, Q2 no; the exchanged record carries far more than the callee contract needs (stamp signature, catalog p. 133/143). Model, connascence of type.
2. Reads the frozen string constant `Whitehall::PublishingApp::WHITEHALL` ("whitehall"), a domain-free configuration value. Section 4 utility convention: contract, connascence of name.
3. Core model calls `Whitehall::PublishingApi.republish_document_async(document)` passing a Document record. Same reading as site 1. Model, connascence of type.
4. Publishing-API job calls core's `ServiceListeners::PublishingApiAssociatedDocuments.process(edition, "republish")`, passing an Edition record into a core service. Q2 not met on the visible evidence (the rule lives in the listener only). Model, connascence of type.
5. Core model enqueues `PublishingApiDocumentRepublishingJob.perform_at(time, document.id)`: public job entry point, primitive arguments only. Q4 no-branch (plain public call with primitives). Contract, connascence of name/position.
6. Publishing-API presenter base mixes in core's `Presenters::PublishingApi::UpdateTypeHelper`, which encodes the minor/major update-type rule. Shared behavior through a mixin (Q2). Functional.
7. Calls `Services.publishing_api.patch_links(content_id, links:, bulk_publishing:)`: `Services` is a domain-free API-client locator (lib/services.rb), primitive and plain-hash arguments. Section 4 utility convention: contract, connascence of name.
8. Configurable-documents block mixes in core's `Admin::TaggableContentHelper`, whose methods query core models to build select options. Shared behavior through a mixin (Q2). Functional.
9. Presenter mixes in core's `Presenters::PublishingApi::PayloadHeadingsHelper`. The helper is close to domain-free, but the site is a mixin inclusion (shared implementation), not a call passing primitives, so the Section 4 convention does not apply; same reading as the corpus Ruby samples. Functional.
10. Core republisher calls `Whitehall::PublishingApi.republish_document_async(document, bulk: true)` with a Document record. Same reading as site 1. Model, connascence of type.
11. Core listener calls `PublishingApiWithdrawalJob.new.perform(content_id, explanation, locale, false, timestamp)`: public method, primitive arguments. Q4 no-branch. Contract, connascence of position.
12. Publishing-API presenter queries core's `Organisation` ActiveRecord model directly (`listable`, `type.agency_or_public_body?`). Q3. Model, connascence of name.
13. Presenter mixes in core's `OrganisationHelper` (a view helper, with an in-code note that further includes exist to make it work in this context). Shared behavior through a mixin. Functional.
14. Migrator type-checks against core's `Document` ActiveRecord model (`is_a?(Document)`). Q3. Model, connascence of type.
15. Presenter extends a core record at runtime with core's `UseSlugAsParam` module to change its URL behavior. Shared behavior through a mixin. Functional.
16. Publishing-API job subclasses core's `JobBase` (Sidekiq base with a queue helper). Inheritance from a base class is shared implementation, not a call passing primitives, so the Section 4 convention does not apply; same reading as the corpus Ruby samples. Functional.
17. Facade calls core's `PublishingApiPresenters.presenter_for(model_instance)`, which dispatches on the record's own `publishing_api_presenter`; a whole record crosses the boundary. Model, connascence of type.
18. Reads `StandardEdition::FEATURED_DOCUMENTS_DISPLAY_LIMIT`, a constant on the configurable-documents domain model. Q3 (internal model surface). Model, connascence of name.
19. Core model calls `Whitehall::PublishingApi.republish_async(role)` with a Role record. Same reading as site 1. Model, connascence of type.
20. Migrator creates a core `Image` record directly (`Image.create!(usage:, image_data:)`). Direct write through another module's persisted model. Q3. Model, connascence of name.
