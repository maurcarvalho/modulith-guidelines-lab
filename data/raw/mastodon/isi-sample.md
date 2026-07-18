# ISI sample: mastodon/mastodon

- Repo: mastodon/mastodon
- Clone URL: https://github.com/mastodon/mastodon.git
- Pinned SHA: 9edbe4706a94daa2ad63ee3ec6f1241cc4dd0456
- Clone date: 2026-07-17
- Group: C (CONTROL)
- Design: fixed two-stage (protocol §9). Stage 1: module pair drawn with probability
  proportional to its cross-module reference-site count (weights = site counts in
  data/raw/mastodon/graph.json). Stage 2: uniform-random non-test site within the
  drawn pair. Seed 20260718 (`random.Random(20260718)`, command in commands.sh).
  20 unique sites drawn from 1,249 cross-module reference sites over the frozen
  8-node partition (7 named modules + residual `core`).
- Classification: Khononov four levels (contract / model / functional / intrusive),
  LLM first pass, all 20 snippets manually read (verified_share 1.0).
- Judgment rule logged: inheritance from an intended-for-subclassing base class and
  inclusion of a shared concern/helper mixin are classified FUNCTIONAL (shared
  implementation through an intended extension point), not intrusive; intrusive is
  reserved for bypassing a public surface into private internals. Direct
  ActiveRecord queries/type-checks against another module's persisted domain model
  are MODEL. No dedicated integration contracts (DTOs, versioned events) exist in
  this codebase, so no site can reach CONTRACT by construction; that saturation is
  itself the finding for this control.

## Sites and classifications

| # | Pair | Site | Snippet | Level |
|---|---|---|---|---|
| 1 | trends->core | app/controllers/api/v1/admin/trends/links/preview_card_providers_controller.rb:40 | `@providers = PreviewCardProvider.all.to_a_paginated_by_id(limit_param(LIMIT), ...)` | model |
| 2 | fasp->core | app/models/fasp/provider.rb:106 | `@delivery_failure_tracker ||= DeliveryFailureTracker.new(base_url, resolution: :minutes)` | functional |
| 3 | admin->core | app/helpers/admin/filter_helper.rb:12 | `InstanceFilter::KEYS,` | model |
| 4 | activitypub->core | app/serializers/activitypub/hashtag_serializer.rb:19 | `if object.instance_of?(FeaturedTag)` | model |
| 5 | activitypub->core | app/services/activitypub/fetch_remote_status_service.rb:6 | `include Redisable` | functional |
| 6 | trends->core | app/models/trends/status_filter.rb:32 | `Status.select(Status.arel_table[Arel.star])` | model |
| 7 | activitypub->core | app/services/activitypub/process_status_update_service.rb:400 | `mime_type.present? && !MediaAttachment.supported_mime_types.include?(mime_type)` | model |
| 8 | core->activitypub | app/models/remote_follow.rb:24 | `addressable_template.expand(uri: ActivityPub::TagManager.instance.uri_for(account))` | functional |
| 9 | activitypub->core | app/services/activitypub/fetch_featured_collections_collection_service.rb:3 | `class ActivityPub::FetchFeaturedCollectionsCollectionService < BaseService` | functional |
| 10 | activitypub->core | app/workers/activitypub/delivery_worker.rb:50 | `Request.new(:post, @inbox_url, body: @json, http_client: http_client)` | functional |
| 11 | core->annual_report | app/serializers/initial_state_serializer.rb:104 | `state: AnnualReport.new(object.current_account, current_campaign).state,` | functional |
| 12 | core->activitypub | app/models/status.rb:169 | `ActivityPub::TagManager.instance.uri_for(self)` | functional |
| 13 | core->activitypub | app/services/create_collection_service.rb:27 | `ActivityPub::FeatureRequestWorker.perform_async(collection_item.id)` | functional |
| 14 | activitypub->core | app/lib/activitypub/activity/delete.rb:47 | `@status ||= Status.find_by(uri: @object[''], account: @account) ...` | model |
| 15 | activitypub->core | app/lib/activitypub/activity/undo.rb:75 | `status = Status.find_by(uri: object_uri, account: @account)` | model |
| 16 | trends->core | app/models/trends/preview_card_provider_batch.rb:21 | `PreviewCardProvider.where(id: preview_card_provider_ids)` | model |
| 17 | activitypub->core | app/serializers/activitypub/add_featured_collection_serializer.rb:4 | `include RoutingHelper` | functional |
| 18 | activitypub->core | app/workers/activitypub/processing_worker.rb:11 | `actor = Account.find_by(id: actor_id)` | model |
| 19 | admin->core | app/workers/admin/distribute_announcement_notification_worker.rb:16 | `push_bulk_mailer(UserMailer, :announcement_published, ...)` | functional |
| 20 | admin->core | app/controllers/api/v1/admin/ip_blocks_controller.rb:5 | `include AccountableConcern` | functional |

## Per-site notes

1. Direct AR query on core's `PreviewCardProvider` model from the trends admin API
   controller; pagination scope chained on the model. Model coupling.
2. Instantiates core's `DeliveryFailureTracker` (app/lib) utility through its public
   constructor. Functional.
3. Reads `InstanceFilter::KEYS` constant from a core filter object to build admin
   filter params. Model (domain-model constant surface).
4. Runtime type check `instance_of?(FeaturedTag)` against a core AR model. Model.
5. Mixes core's `Redisable` concern (redis connection access) into an ActivityPub
   service. Functional per the logged mixin rule.
6. Builds an Arel query on core's `Status` model, including `Status.arel_table`
   (query-internals surface of another module's model). Model.
7. Reads `MediaAttachment.supported_mime_types` class method. Model.
8. Calls the ActivityPub module's `TagManager` URI-builder from a core model.
   Functional.
9. ActivityPub service subclasses core's `BaseService`. Functional per the logged
   inheritance rule.
10. Uses core's `Request` HTTP wrapper to deliver activities. Functional.
11. Core serializer invokes `AnnualReport.new(...).state`, the annual_report module's
    entry-point facade. Functional (no versioned contract object; plain class call).
12. Core `Status` model calls ActivityPub `TagManager.uri_for(self)`: the domain
    model depends on the protocol module at render time. Functional.
13. Core service dispatches `ActivityPub::FeatureRequestWorker.perform_async(id)`;
    async message with primitive payload, but addressed by the other module's class
    constant, so still a code-level dependency. Functional.
14. ActivityPub Delete activity queries core `Status` by URI. Model.
15. ActivityPub Undo activity queries core `Status` by URI. Model.
16. Trends batch object bulk-loads core `PreviewCardProvider` records. Model.
17. ActivityPub serializer mixes in core `RoutingHelper` for URL generation.
    Functional per the mixin rule.
18. ActivityPub worker loads core `Account` by id. Model.
19. Admin worker fans out core `UserMailer` deliveries. Functional.
20. Admin API controller mixes in core `AccountableConcern` (action logging).
    Functional per the mixin rule.

## Result

- contract: 0 / 20
- model: 9 / 20 (sites 1, 3, 4, 6, 7, 14, 15, 16, 18)
- functional: 11 / 20 (sites 2, 5, 8, 9, 10, 11, 12, 13, 17, 19, 20)
- intrusive: 0 / 20
- **ISI = contract / total = 0/20 = 0.0** (paper default >= 0.8)
- verified_share = 1.0 (all 20 read in context by the evaluator)

Finding (control semantics): the sample saturates at model/functional with zero
contract-level sites, the expected signature of a vanilla Rails monolith where every
namespace integrates through globally visible ActiveRecord models and shared
concerns. This is a control datum, not a sampling failure (protocol §9).
