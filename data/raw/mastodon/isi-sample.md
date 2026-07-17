# ISI sample: mastodon/mastodon (pilot, 10 cross-module sites)

Sampled from the constant-scan cross-module reference sites (`graph.json`
`sample_sites`), one to two per module pair, diverse pairs. Classification on
Khononov's four integration levels (contract / model / functional / intrusive).
First pass: LLM (this agent), each snippet read in context. Researcher-verified
share: 0.0 (pending; pilot outputs will be discarded).

Rubric applied: contract = integration-specific payload/message (primitives, IDs,
DTOs); model = the consumer works directly against the producer's domain model
(ActiveRecord classes, scopes, AR objects passed); functional = invoking the
producer's business logic (services, mailers, mixed-in behavior); intrusive =
reaching into internals not intended for consumption.

| # | Site | Snippet | Level | Justification |
|---|---|---|---|---|
| 1 | admin -> core `app/controllers/admin/account_actions_controller.rb:11` | `@warning_presets = AccountWarningPreset.all` | model | direct AR model access across the boundary |
| 2 | search -> core `app/chewy/accounts_index.rb:74` | `index_scope ::Account.searchable.includes(:account_stat)` | model | index built directly on core AR scopes |
| 3 | core -> activitypub `app/controllers/accounts_controller.rb:35` | `serializer: ActivityPub::ActorSerializer, adapter: ActivityPub::Adapter` | model | consumer renders its domain object through producer's serializer over the shared model |
| 4 | activitypub -> core `app/controllers/activitypub/base_controller.rb:4` | `include SignatureVerification` | functional | mixes in core-owned behavior (concern designed for sharing) |
| 5 | settings -> activitypub `app/controllers/settings/aliases_controller.rb:18` | `ActivityPub::UpdateDistributionWorker.perform_async(current_account.id)` | contract | async job triggered with primitive ID payload; worker signature is the contract |
| 6 | auth -> web_push `app/controllers/oauth/authorized_applications_controller.rb:19` | `Web::PushSubscription.unsubscribe_for(params[:id], current_resource_owner)` | model | class method on producer's AR model, AR object passed |
| 7 | activitypub -> trends `app/lib/activitypub/activity/create.rb:182` | `Trends.tags.register(status)` | model | facade entry point but shares the AR domain object |
| 8 | fasp -> activitypub `app/workers/fasp/account_search_worker.rb:15` | `ActivityPub::FetchRemoteActorService.new` | functional | direct invocation of producer's service object |
| 9 | trends -> admin `app/models/trends.rb:38` | `AdminMailer.with(recipient: user.account).new_trends(...)` | model | invokes producer mailer passing AR objects/relations |
| 10 | cli -> core `lib/mastodon/cli/accounts.rb:21` | `scope = Account.local.without_suspended` | model | direct AR scope chaining on core model |

## Result

- contract: 1 / 10, model: 7 / 10, functional: 2 / 10, intrusive: 0 / 10
- **ISI = 1/10 = 0.10** (paper default threshold >= 0.8)
- sample_size = 10 (pilot cap; real run uses up to 20, stratified by module pair)
- verified_share = 0.0 (no second-rater verification in the pilot)

Reading: integration is overwhelmingly model-coupled, exactly what the absence of
any public-surface convention predicts; the shared ActiveRecord domain model IS the
integration surface of this control repo.
