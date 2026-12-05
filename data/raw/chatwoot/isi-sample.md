# ISI sample: chatwoot/chatwoot

- Repo: chatwoot/chatwoot
- Clone URL: https://github.com/chatwoot/chatwoot.git
- Pinned SHA: a61a8bfbc63bbfee1c981b8e80748a1bae87fde6
- Clone date: 2026-07-17
- Group: C (control, no boundary claim); held-out replication set (extension E1)
- Design: protocol step 9 fixed two-stage sampling. Stage 1: module pairs drawn with
  probability proportional to reference-site weight (with replacement). Stage 2: one
  uniform-random site within the drawn pair. Frame: `data/raw/chatwoot/ref-sites.tsv`
  (931 syntax-tree reference sites over 53 directed pairs; spec/ is outside graph
  scope, so every site is non-test). Seed 20261118, n=20
  (`scripts/chatwoot_isi_sample.py`; draw persisted in `data/raw/chatwoot/isi-drawn.json`).
- Classification: decision tree of `analysis/ISI_Classification_Rulebook.md` Section 2
  (first matching question wins), including the Section 4 shared-utility convention.
  Leaf rules reused from the corpus rulebook pass so the held-out sample is rated the
  same way: mixin or base-class inheritance = functional (Q2); domain job enqueued or
  business service invoked = functional (Q2); query, type check, or constant read on
  the upstream model = model (Q3); domain-free helper call passing plain values =
  contract (Q4, Section 4).
- First pass: LLM evaluator, per the lab AI-use controls. No researcher verification:
  verified_share 0.0; the value is provisional by construction (extension E1).

## Tally

| Level | Sites |
|---|---|
| contract | 2 |
| model | 7 |
| functional | 11 |
| intrusive | 0 |

ISI = contract / total = **2/20 = 0.10**. Both contract sites are Section 4 utility
sites (utility_sites = 2); without the convention the value is 0/20 = 0.0.

## Sites and classifications

| # | Pair | Site | Snippet | Level | Deciding question |
|---|---|---|---|---|---|
| 1 | twilio->core | app/services/twilio/incoming_message_service.rb:2 | `include ::FileTypeHelper` | functional | Q2: mixin merges upstream behavior (the previewable file-type rule) into the consumer. Border: the helper is close to domain-free; rated by the mixin rule, not Section 4, because it is included rather than called |
| 2 | conversations->core | app/jobs/conversations/reopen_snoozed_conversations_job.rb:1 | `class Conversations::ReopenSnoozedConversationsJob < ApplicationJob` | functional | Q2: base-class inheritance merges upstream behavior into the consumer |
| 3 | integrations->core | app/controllers/api/v1/accounts/integrations/linear_controller.rb:113 | `Integrations::Linear::ProcessorService.new(account: Current.account)` | model | Q3: reads the upstream Account entity through the request-context object and passes the whole entity on |
| 4 | core->captain | enterprise/app/services/enterprise/message_templates/hook_execution_service.rb:39 | `Captain::Conversation::ResponseBuilderJob.set(wait: wait_time).perform_later(*job_args)` | functional | Q2: domain job enqueued with a caller-computed delay and whole entities (sequential, timing) |
| 5 | integrations->conversations | lib/integrations/facebook/delivery_status.rb:18 | `::Conversations::UpdateMessageStatusJob.perform_later(conversation.id, timestamp, :delivered)` | functional | Q2: domain job enqueued after the caller's own condition; the status vocabulary (:delivered, :read) is a shared business rule (the job's VALID_STATUSES) |
| 6 | captain->messages | enterprise/app/services/captain/open_ai_message_builder_service.rb:65 | `result = Messages::AudioTranscriptionService.new(attachment).perform` | functional | Q2: invokes the upstream business operation with a whole entity and interprets its result hash |
| 7 | channel->core | app/models/channel/facebook_page.rb:20 | `class Channel::FacebookPage < ApplicationRecord` | functional | Q2: base-class inheritance merges upstream behavior into the consumer |
| 8 | captain->core | app/controllers/api/v1/accounts/captain/tasks_controller.rb:1 | `class Api::V1::Accounts::Captain::TasksController < Api::V1::Accounts::BaseController` | functional | Q2: base-class inheritance (account scoping and authorization filters) |
| 9 | captain->integrations | enterprise/app/services/captain/llm/conversation_faq_service.rb:2 | `include Integrations::LlmInstrumentation` | functional | Q2: mixin merges upstream behavior (span and session instrumentation) into the consumer |
| 10 | integrations->core | lib/integrations/llm_instrumentation_helpers.rb:13 | `LlmConstants::PROVIDER_PREFIXES.each do \|provider, prefixes\|` | model | Q3: read of an upstream constant table (constants as data) |
| 11 | whatsapp->core | enterprise/app/services/whatsapp/incoming_call_service.rb:142 | `call = Call.whatsapp.find_by(provider_call_id: payload[:id])` | model | Q3: AR scope and query on the upstream persisted model |
| 12 | captain->integrations | enterprise/app/services/captain/assistant/instrumentation_attribute_provider.rb:4 | `include Integrations::LlmInstrumentationConstants` | model | Q3: the included module holds attribute-name constants only (data, no behavior), so Q2 does not fire |
| 13 | captain->integrations | enterprise/app/services/captain/llm/pdf_processing_service.rb:2 | `include Integrations::LlmInstrumentation` | functional | Q2: mixin merges upstream behavior into the consumer |
| 14 | captain->core | enterprise/app/controllers/api/v1/accounts/captain/copilot_threads_controller.rb:33 | `if Current.account.usage_limits[:captain][:responses][:current_available].positive?` | model | Q3: reads the upstream Account entity and indexes into the structure of its usage-limits hash (border toward intrusive; the hash is returned by a public method) |
| 15 | captain->integrations | enterprise/app/services/captain/llm/contact_attributes_service.rb:2 | `include Integrations::LlmInstrumentation` | functional | Q2: mixin merges upstream behavior into the consumer |
| 16 | captain->core | enterprise/app/services/captain/llm/assistant_false_promise_service.rb:31 | `ChatwootExceptionTracker.new(e, account: @conversation.account).capture_exception` | contract | Q4 + Section 4: domain-free error-reporting helper. Border: the optional context argument is an Account entity, not a plain value (the helper reads id and name only) |
| 17 | conversations->core | app/services/conversations/unread_counts/filtered_count_store.rb:156 | `Redis::Alfred.get(key).to_i` | contract | Q4 + Section 4: domain-free Redis wrapper called with a primitive key |
| 18 | captain->core | enterprise/app/controllers/api/v1/accounts/captain/bulk_actions_controller.rb:65 | `documents = Current.account.captain_documents.where(id: params[:ids])` | model | Q3: association query through the upstream Account entity |
| 19 | notification->core | app/services/notification/mark_conversation_read_service.rb:5 | `return unless user.is_a?(User)` | model | Q3: upstream model class used as a type check |
| 20 | captain->core | enterprise/app/controllers/api/v1/accounts/captain/inboxes_controller.rb:1 | `class Api::V1::Accounts::Captain::InboxesController < Api::V1::Accounts::BaseController` | functional | Q2: base-class inheritance (account scoping and authorization filters) |

## Notes for adjudication

- Sites 1 and 16 are the two border calls; flipping site 16 to model gives 1/20 = 0.05,
  flipping site 1 to contract gives 3/20 = 0.15.
- 13 of 20 sites target the residual `core`, which describes the unnamespaced
  remainder (shared ActiveRecord models, base classes, request context), not a
  designed module.
