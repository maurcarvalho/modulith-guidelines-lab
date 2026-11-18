# ISI sample extension: mastodon (sample-size sensitivity, 60 further sites)

**These are unverified LLM ratings produced for a sampling-sensitivity check only
(analysis/EXTENSION-PLAN.md, E3). No author verification was performed. They do not replace
the frozen 20-site value in data/raw/mastodon/metrics.json.**

- Pinned SHA: 9edbe4706a94daa2ad63ee3ec6f1241cc4dd0456 (workdir/mastodon HEAD verified against data/repos.csv)
- Design: same two-stage draw as the frozen sample (module pair with probability proportional
  to its reference-site count, then one uniform non-test site within the pair), seed 20261118,
  the 20 frozen sites excluded. Pair weights are the full-frame weights.
- Command: `python3 scripts/isi_ext_draw_mastodon.py` (writes data/raw/mastodon/isi-ext-drawn.json)
- Every site was opened in the source at the pinned SHA; the file:line column gives the line in
  the real file (the frame stores line numbers of comment-stripped text).
- Classifier: analysis/ISI_Classification_Rulebook.md decision tree, including the Section 4
  utility-function convention.

Judgment rules applied uniformly (the rulebook decision tree, read with the conventions
already logged for the frozen sample so that the two samples are comparable):
- Q1 intrusive: storage-level access that bypasses the upstream model's query or attribute
  interface (hand-built SQL addressed to the table, bitmask predicates over a column encoding).
  Attribute-level predicates passed to the AR query interface stay at model.
- Q2 functional: invoking another module's business behavior (service call, domain worker
  enqueue tied to the caller's state change, protocol URI rule), mixin inclusion, base-class
  inheritance, shared transactions, duplicated rules.
- Q3 model: AR queries, instantiation, type checks, settings entity reads and writes,
  constants and enums, string-typed model names.
- Q4 contract: only domain-free helpers called with primitives or plain values (rulebook
  Section 4 utility convention). Neither repository has a dedicated integration model.
- When one line holds several references to the same target module, the strongest level is logged.
- The model/functional/intrusive borders do not move ISI; only contract vs non-contract does.

## Tally

| Level | New 60 | Frozen 20 | Combined 80 |
|---|---|---|---|
| contract | 2 | 2 | 4 |
| model | 28 | 9 | 37 |
| functional | 29 | 9 | 38 |
| intrusive | 1 | 0 | 1 |

ISI frozen 20 = 0.1; ISI new 60 = 2/60 = 0.0333; ISI combined 80 = 0.05; absolute difference new vs frozen = 0.0667.

Reading sensitivity: 13 of the functional sites are public entry points invoked with primitives only
(worker enqueues, service calls with ids or URLs). A reader who applies the Q4 data-coupling leaf to them
instead of Q2 would get 15/60 = 0.25. The frozen sample logged this class as functional, so the same reading is kept here.

## Sites

| # | Pair | Site | Snippet | Level | Deciding question |
|---|---|---|---|---|---|
| 1 | fasp->core | app/models/fasp/follow_recommendation.rb:13 | `class Fasp::FollowRecommendation < ApplicationRecord` | functional | Q2 (shared business logic or ordering): mixin or base-class inheritance merges upstream behavior into the consumer |
| 2 | admin->core | app/controllers/admin/announcements/tests_controller.rb:15 | `@announcement = Announcement.find(params[:announcement_id])` | model | Q3 (upstream internal domain model): AR query, instantiation, or attribute access on the upstream persisted model |
| 3 | core->activitypub | app/controllers/settings/privacy_controller.rb:12 | `ActivityPub::UpdateDistributionWorker.perform_in(ActivityPub::UpdateDistributionWorker::DEBOUNCE_DELAY, @accou` | functional | Q2 (shared business logic or ordering): domain worker enqueued after the caller's own state change or condition (sequential), with the upstream debounce delay constant |
| 4 | admin->core | app/controllers/api/v1/admin/domain_blocks_controller.rb:36 | `DomainBlockWorker.perform_async(@domain_block.id)` | functional | Q2 (shared business logic or ordering): domain worker enqueued after the caller's own state change or condition (sequential) |
| 5 | core->activitypub | app/services/favourite_service.rb:36 | `ActivityPub::DeliveryWorker.perform_async(build_json(favourite), favourite.account_id, status.account.inbox_ur` | functional | Q2 (shared business logic or ordering): domain worker enqueued after the caller's own state change or condition (sequential) |
| 6 | activitypub->core | app/workers/activitypub/fetch_all_replies_worker.rb:90 | `FetchReplyWorker.perform_async(root_status_uri, { **options.deep_stringify_keys.except('batch_id'), 'prefetche` | functional | Q2 (shared business logic or ordering): domain worker enqueued after the caller's own state change or condition (sequential) |
| 7 | core->fasp | app/models/concerns/account/fasp_concern.rb:35 | `Fasp::AnnounceAccountLifecycleEventWorker.perform_async(uri, 'delete')` | functional | Q2 (shared business logic or ordering): domain worker enqueued after the caller's own state change or condition (sequential); event type passed as a string |
| 8 | trends->core | app/controllers/api/v1/admin/trends/links/preview_card_providers_controller.rb:32 | `provider = PreviewCardProvider.find(params[:id])` | model | Q3 (upstream internal domain model): AR query, instantiation, or attribute access on the upstream persisted model |
| 9 | admin->core | app/controllers/admin/export_domain_blocks_controller.rb:28 | `@form = Form::DomainBlockBatch.new` | model | Q3 (upstream internal domain model): instantiates the upstream form model |
| 10 | activitypub->core | app/lib/activitypub/activity/block.rb:14 | `UnfollowService.new.call(@account, target_account) if @account.following?(target_account)` | functional | Q2 (shared business logic or ordering): duplicates the upstream block rule (unfollow both ways, reject request): symmetric |
| 11 | admin->core | app/controllers/api/v1/admin/ip_blocks_controller.rb:3 | `class Api::V1::Admin::IpBlocksController < Api::BaseController` | functional | Q2 (shared business logic or ordering): mixin or base-class inheritance merges upstream behavior into the consumer |
| 12 | activitypub->core | app/lib/activitypub/activity/create.rb:420 | `Conversation.find_or_create_by!(uri: uri)` | model | Q3 (upstream internal domain model): AR query, instantiation, or attribute access on the upstream persisted model |
| 13 | activitypub->core | app/lib/activitypub/activity/undo.rb:97 | `FollowRequest.find_by(account: @account, target_account: target_account)&.destroy` | model | Q3 (upstream internal domain model): AR query, instantiation, or attribute access on the upstream persisted model |
| 14 | activitypub->core | app/services/activitypub/fetch_remote_status_service.rb:69 | `actor = ActivityPub::TagManager.instance.uri_to_resource(uri, Account)` | model | Q3 (upstream internal domain model): upstream model class passed as a type argument |
| 15 | activitypub->core | app/services/activitypub/process_featured_collection_service.rb:60 | `name: (@json['name'] \|\| '')[0, Collection::NAME_LENGTH_HARD_LIMIT],` | model | Q3 (upstream internal domain model): read of an upstream constant or enum (constants as data) (validation limit) |
| 16 | activitypub->core | app/services/activitypub/synchronize_followers_service.rb:42 | `UnfollowService.new.call(unexpected_follower, @account)` | functional | Q2 (shared business logic or ordering): invokes the upstream module's business operation (unfollow command) with whole entities |
| 17 | activitypub->core | app/services/activitypub/fetch_featured_collection_service.rb:77 | `FeaturedTag.create!(account: @account, name: name)` | model | Q3 (upstream internal domain model): AR query, instantiation, or attribute access on the upstream persisted model |
| 18 | core->admin | app/models/report.rb:138 | `Admin::ActionLog.where(` | model | Q3 (upstream internal domain model): AR query, instantiation, or attribute access on the upstream persisted model |
| 19 | activitypub->core | app/workers/activitypub/synchronize_featured_collection_worker.rb:11 | `ActivityPub::FetchFeaturedCollectionService.new.call(Account.find(account_id), **options)` | model | Q3 (upstream internal domain model): AR query, instantiation, or attribute access on the upstream persisted model |
| 20 | fasp->core | app/models/fasp/subscription.rb:24 | `validates :category, presence: true, inclusion: Fasp::DATA_CATEGORIES` | model | Q3 (upstream internal domain model): read of an upstream constant or enum (constants as data) |
| 21 | admin->core | app/lib/admin/system_check/media_privacy_check.rb:37 | `Request.new(:get, directory_url, allow_local: true).perform do \|res\|` | contract | Q4 + Section 4 utility convention: generic HTTP request wrapper constructed with a verb symbol and a URL |
| 22 | admin->core | app/lib/admin/metrics/measure/instance_statuses_measure.rb:23 | `Status.joins(:account).merge(Account.where(domain: domain)).count` | model | Q3 (upstream internal domain model): AR query, instantiation, or attribute access on the upstream persisted model |
| 23 | core->activitypub | app/models/relay.rb:33 | `activity_id = ActivityPub::TagManager.instance.generate_uri_for(nil)` | functional | Q2 (shared business logic or ordering): depends on the protocol module's URI and identity rule |
| 24 | core->activitypub | app/services/delete_collection_item_service.rb:23 | `ActiveModelSerializers::SerializableResource.new(@collection_item, serializer: ActivityPub::RemoveFeaturedItem` | functional | Q2 (shared business logic or ordering): selects the protocol module's serializer and adapter to emit an activity (sequential with distribution) |
| 25 | core->activitypub | app/services/report_service.rb:67 | `ActivityPub::DeliveryWorker.perform_async(payload, some_local_account.id, inbox_url)` | functional | Q2 (shared business logic or ordering): domain worker enqueued after the caller's own state change or condition (sequential) |
| 26 | admin->core | app/controllers/admin/dashboard_controller.rb:10 | `@pending_appeals_count = Appeal.pending.async_count` | model | Q3 (upstream internal domain model): AR query, instantiation, or attribute access on the upstream persisted model |
| 27 | core->activitypub | app/services/resolve_account_service.rb:109 | `@account = ActivityPub::FetchRemoteAccountService.new.call(actor_url, suppress_errors: @options[:suppress_erro` | functional | Q2 (shared business logic or ordering): invokes the upstream module's business operation (remote account fetch) under a lock |
| 28 | admin->core | app/controllers/api/v1/admin/account_actions_controller.rb:25 | `@account = Account.find(params[:account_id])` | model | Q3 (upstream internal domain model): AR query, instantiation, or attribute access on the upstream persisted model |
| 29 | admin->core | app/lib/admin/metrics/measure/instance_media_attachments_measure.rb:31 | `domain = Instance.by_domain_and_subdomains(params[:domain]).select(:domain) if params[:include_subdomains]` | model | Q3 (upstream internal domain model): AR query, instantiation, or attribute access on the upstream persisted model |
| 30 | activitypub->core | app/lib/activitypub/activity/delete.rb:15 | `DeleteAccountService.new.call(@account, reserve_username: false, skip_activitypub: true)` | functional | Q2 (shared business logic or ordering): invokes the upstream module's business operation with control flags, under a lock (transactional) |
| 31 | activitypub->core | app/services/activitypub/process_status_update_service.rb:432 | `HtmlAwareFormatter.new(old, false).to_s != HtmlAwareFormatter.new(new, false).to_s` | contract | Q4 + Section 4 utility convention: text formatter helper called with a string and a boolean |
| 32 | admin->core | app/controllers/admin/accounts_controller.rb:144 | `@account = Account.find(params[:id])` | model | Q3 (upstream internal domain model): AR query, instantiation, or attribute access on the upstream persisted model |
| 33 | activitypub->core | app/services/activitypub/fetch_featured_collection_service.rb:57 | `StatusPin.create!(account: @account, status_id: status_id)` | model | Q3 (upstream internal domain model): AR query, instantiation, or attribute access on the upstream persisted model |
| 34 | activitypub->core | app/lib/activitypub/activity/follow.rb:37 | `LocalNotificationWorker.perform_async(target_account.id, ::Follow.find_by(account: @account, target_account: t` | functional | Q2 (shared business logic or ordering): domain worker enqueued after the caller's own state change or condition (sequential); line also queries the upstream model |
| 35 | core->annual_report | app/serializers/initial_state_serializer.rb:99 | `current_campaign = AnnualReport.current_campaign` | functional | Q2 (shared business logic or ordering): invokes the upstream facade's campaign-window rule |
| 36 | activitypub->core | app/lib/activitypub/activity/create.rb:21 | `Status.uncached do` | model | Q3 (upstream internal domain model): class-level AR API on the upstream model |
| 37 | admin->core | app/lib/admin/metrics/measure/instance_reports_measure.rb:23 | `Report.where(target_account: Account.where(domain: domain)).count` | model | Q3 (upstream internal domain model): AR query, instantiation, or attribute access on the upstream persisted model |
| 38 | admin->core | app/controllers/admin/terms_of_service/generates_controller.rb:36 | `.expect(terms_of_service_generator: [*TermsOfService::Generator::VARIABLES])` | model | Q3 (upstream internal domain model): read of an upstream constant or enum (constants as data) |
| 39 | core->activitypub | app/workers/tagged_collection_resolve_worker.rb:15 | `collection \|\|= ActivityPub::FetchRemoteFeaturedCollectionService.new.call(uri, request_id: options['request_` | functional | Q2 (shared business logic or ordering): invokes the upstream module's business operation (remote collection fetch) |
| 40 | core->activitypub | app/controllers/concerns/account_controller_concern.rb:35 | `ActivityPub::TagManager.instance.uri_for(@account),` | functional | Q2 (shared business logic or ordering): depends on the protocol module's URI and identity rule |
| 41 | activitypub->core | app/services/activitypub/process_featured_collection_service.rb:5 | `include Lockable` | functional | Q2 (shared business logic or ordering): mixin or base-class inheritance merges upstream behavior into the consumer |
| 42 | activitypub->core | app/services/activitypub/prepare_followers_synchronization_service.rb:3 | `class ActivityPub::PrepareFollowersSynchronizationService < BaseService` | functional | Q2 (shared business logic or ordering): mixin or base-class inheritance merges upstream behavior into the consumer |
| 43 | activitypub->core | app/lib/activitypub/activity/delete.rb:58 | `@quote = Quote.find_by(approval_uri: object_uri, quoted_account: @account, state: [:pending, :accepted])` | model | Q3 (upstream internal domain model): AR query, instantiation, or attribute access on the upstream persisted model |
| 44 | activitypub->core | app/services/activitypub/fetch_remote_poll_service.rb:3 | `class ActivityPub::FetchRemotePollService < BaseService` | functional | Q2 (shared business logic or ordering): mixin or base-class inheritance merges upstream behavior into the consumer |
| 45 | trends->core | app/models/trends/links.rb:140 | `PreviewCardTrend.where(preview_card_id: to_delete.map { \|(_, preview_card)\| preview_card.id }).delete_all if` | model | Q3 (upstream internal domain model): AR query, instantiation, or attribute access on the upstream persisted model |
| 46 | activitypub->core | app/workers/activitypub/move_distribution_worker.rb:5 | `include Payloadable` | functional | Q2 (shared business logic or ordering): mixin or base-class inheritance merges upstream behavior into the consumer |
| 47 | core->activitypub | app/models/relay.rb:62 | `object: ActivityPub::TagManager::COLLECTIONS[:public],` | model | Q3 (upstream internal domain model): read of an upstream constant or enum (constants as data) (protocol vocabulary) |
| 48 | core->activitypub | app/controllers/api/v1/profile/avatars_controller.rb:10 | `ActivityPub::UpdateDistributionWorker.perform_in(ActivityPub::UpdateDistributionWorker::DEBOUNCE_DELAY, @accou` | functional | Q2 (shared business logic or ordering): domain worker enqueued after the caller's own state change or condition (sequential), with the upstream debounce delay constant |
| 49 | core->admin | app/services/webhook_service.rb:21 | `.new(@event, serializer: REST::Admin::WebhookEventSerializer, scope: nil, scope_name: :current_user)` | functional | Q2 (shared business logic or ordering): selects the upstream serializer to build the webhook payload |
| 50 | core->activitypub | app/workers/scheduler/self_destruct_scheduler.rb:74 | `serializer: ActivityPub::DeleteActorSerializer,` | functional | Q2 (shared business logic or ordering): selects the protocol module's serializer and adapter to emit an activity |
| 51 | admin->core | app/controllers/admin/email_subscriptions_controller.rb:10 | `@roles = UserRole.where('permissions & ? != 0', UserRole::FLAGS[:manage_email_subscriptions] \| UserRole::FLAG` | intrusive | Q1 (not intended for integration): raw SQL bitmask over the upstream column's storage encoding |
| 52 | core->activitypub | app/controllers/follower_accounts_controller.rb:76 | `id: ActivityPub::TagManager.instance.followers_uri_for(@account),` | functional | Q2 (shared business logic or ordering): depends on the protocol module's URI and identity rule |
| 53 | activitypub->core | app/lib/activitypub/activity/create.rb:443 | `mime_type.present? && !MediaAttachment.supported_mime_types.include?(mime_type)` | model | Q3 (upstream internal domain model): class method read on the upstream domain model |
| 54 | admin->core | app/models/admin/base_action.rb:6 | `include AccountableConcern` | functional | Q2 (shared business logic or ordering): mixin or base-class inheritance merges upstream behavior into the consumer |
| 55 | admin->core | app/lib/admin/system_check/media_privacy_check.rb:79 | `attachment = Account.representative.media_attachments.take` | model | Q3 (upstream internal domain model): AR query, instantiation, or attribute access on the upstream persisted model |
| 56 | core->trends | app/models/trends.rb:17 | `@statuses \|\|= Trends::Statuses.new` | functional | Q2 (shared business logic or ordering): instantiates the upstream trend-computation object behind a facade |
| 57 | admin->core | app/lib/admin/metrics/measure/instance_followers_measure.rb:23 | `Follow.joins(:account).merge(Account.where(domain: domain)).count` | model | Q3 (upstream internal domain model): AR query, instantiation, or attribute access on the upstream persisted model |
| 58 | admin->trends | app/helpers/admin/filter_helper.rb:8 | `Trends::TagFilter::KEYS,` | model | Q3 (upstream internal domain model): read of an upstream constant or enum (constants as data) |
| 59 | core->activitypub | app/workers/scheduler/self_destruct_scheduler.rb:63 | `ActivityPub::DeliveryWorker.push_bulk(inboxes, limit: 1_000) do \|inbox_url\|` | functional | Q2 (shared business logic or ordering): bulk enqueue of the delivery worker after signing the payload (sequential) |
| 60 | trends->core | app/models/trends/links.rb:73 | `score_at_threshold  = PreviewCardTrend.where(language: language).allowed.by_rank.ranked_below(options[:review_` | model | Q3 (upstream internal domain model): AR query, instantiation, or attribute access on the upstream persisted model |

## Rejected draws (scan artifacts, replaced by the next draw of the same seeded stream)

| Pair | Site (frame line) | Frame text | Reason |
|---|---|---|---|
| activitypub->core | app/services/activitypub/fetch_remote_account_service.rb:9 | `Rails.logger.debug { ''Expected Account, got` | constant matched inside a log-message string |
| admin->core | app/controllers/admin/rules_controller.rb:3 | `module Admin` | namespace declaration, not a reference |
