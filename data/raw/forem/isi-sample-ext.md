# ISI sample extension: forem (sample-size sensitivity, 60 further sites)

**These are unverified LLM ratings produced for a sampling-sensitivity check only
(analysis/EXTENSION-PLAN.md, E3). No author verification was performed. They do not replace
the frozen 20-site value in data/raw/forem/metrics.json.**

- Pinned SHA: 37f7fa603dbf924ccdadc5862f4c46f4090ebf6e (workdir/forem HEAD verified against data/repos.csv)
- Design: same two-stage draw as the frozen sample (module pair with probability proportional
  to its reference-site count, then one uniform non-test site within the pair), seed 20261118,
  the 20 frozen sites excluded. Pair weights are the full-frame weights.
- Command: `python3 scripts/isi_ext_draw_forem.py` (writes data/raw/forem/isi-ext-drawn.json)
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
| contract | 4 | 1 | 5 |
| model | 45 | 17 | 62 |
| functional | 10 | 1 | 11 |
| intrusive | 1 | 1 | 2 |

ISI frozen 20 = 0.05; ISI new 60 = 4/60 = 0.0667; ISI combined 80 = 0.0625; absolute difference new vs frozen = 0.0167.

Reading sensitivity: 2 of the functional sites are public entry points invoked with primitives only
(worker enqueues, service calls with ids or URLs). A reader who applies the Q4 data-coupling leaf to them
instead of Q2 would get 6/60 = 0.1. The frozen sample logged this class as functional, so the same reading is kept here.

## Sites

| # | Pair | Site | Snippet | Level | Deciding question |
|---|---|---|---|---|---|
| 1 | organizations->core | app/workers/organizations/verify_custom_domain_worker.rb:11 | `organization = Organization.find_by(id: organization_id)` | model | Q3 (upstream internal domain model): AR query, instantiation, or attribute access on the upstream persisted model |
| 2 | admin->settings | app/controllers/admin/org_features_controller.rb:78 | `::Settings::General.org_features_cta_url = params[:cta_url]` | model | Q3 (upstream internal domain model): read or write of the settings module's AR-backed settings entity |
| 3 | core->settings | app/controllers/incoming_webhooks/mailchimp_unsubscribes_controller.rb:31 | `key = LIST_MAPPINGS.keys.detect { \|k\| Settings::General.public_send(k) == list_id }` | model | Q3 (upstream internal domain model): read or write of the settings module's AR-backed settings entity via public_send over attribute names |
| 4 | admin->settings | app/views/admin/settings/forms/_user_experience.html.erb:1 | `<%= form_for(Settings::UserExperience.new,` | model | Q3 (upstream internal domain model): read or write of the settings module's AR-backed settings entity |
| 5 | core->settings | app/controllers/video_states_controller.rb:33 | `params[:key] == Settings::General.video_encoder_key` | model | Q3 (upstream internal domain model): read or write of the settings module's AR-backed settings entity |
| 6 | admin->core | app/queries/admin/users_query.rb:104 | `def self.filter_roles(relation:, roles:, role_map: Constants::Role::ALL_ROLES_LABELS_TO_WHERE_CLAUSE)` | model | Q3 (upstream internal domain model): read of an upstream constant or enum (constants as data); map encodes role vocabulary and column keys |
| 7 | admin->core | app/queries/admin/users_query.rb:120 | `condition += " AND #{Role.table_name}.resource_type IS NULL"` | intrusive | Q1 (not intended for integration): hand-built SQL addressed to the upstream table by name, bypassing its query interface |
| 8 | admin->core | app/controllers/admin/user_queries_controller.rb:67 | `executor = UserQueryExecutor.new(@user_query, limit: limit)` | functional | Q2 (shared business logic or ordering): constructs and runs the upstream query-execution service |
| 9 | core->settings | app/services/slack/messengers/article_published.rb:21 | `"channel" => Settings::General.article_published_slack_channel,` | model | Q3 (upstream internal domain model): read or write of the settings module's AR-backed settings entity |
| 10 | spam->core | app/services/spam/handler.rb:209 | `other_comments = Comment.where("created_at > ?", 48.hours.ago)` | model | Q3 (upstream internal domain model): AR query, instantiation, or attribute access on the upstream persisted model (attribute-level SQL predicate) |
| 11 | admin->core | app/controllers/admin/pages_controller.rb:23 | `@page_template = PageTemplate.find_by(id: page_template_id)` | model | Q3 (upstream internal domain model): AR query, instantiation, or attribute access on the upstream persisted model |
| 12 | admin->core | app/controllers/admin/badge_automations_controller.rb:11 | `@automations = ScheduledAutomation` | model | Q3 (upstream internal domain model): AR query, instantiation, or attribute access on the upstream persisted model; chained JSON-path predicate is borderline intrusive |
| 13 | admin->core | app/controllers/admin/community_bots_controller.rb:38 | `@bot = User.new(bot_params)` | model | Q3 (upstream internal domain model): AR query, instantiation, or attribute access on the upstream persisted model |
| 14 | admin->core | app/services/admin/charts_data.rb:12 | `grouped_comments = Comment.where(created_at: period).group("DATE(created_at)").size` | model | Q3 (upstream internal domain model): AR query, instantiation, or attribute access on the upstream persisted model |
| 15 | organizations->core | app/workers/organizations/recompile_pages_worker.rb:10 | `return unless FeatureFlag.enabled?(:org_readme, FeatureFlag::Actor[organization])` | contract | Q4 + Section 4 utility convention: feature-flag facade called with a symbol and its own actor wrapper |
| 16 | users->core | app/services/users/delete_comments.rb:14 | `EdgeCache::BustUser.call(user)` | functional | Q2 (shared business logic or ordering): must invoke upstream cache invalidation after its own write (sequential) |
| 17 | admin->core | app/views/admin/settings/forms/_emails.html.erb:17 | `placeholder: Constants::Settings::General.details[:contact_email][:placeholder] %>` | model | Q3 (upstream internal domain model): read of an upstream constant or enum (constants as data), nested layout |
| 18 | admin->core | app/controllers/admin/organization_memberships_controller.rb:80 | `organization_membership = OrganizationMembership.find(params[:id])` | model | Q3 (upstream internal domain model): AR query, instantiation, or attribute access on the upstream persisted model |
| 19 | organizations->core | app/workers/organizations/delete_worker.rb:11 | `org = Organization.find_by(id: organization_id)` | model | Q3 (upstream internal domain model): AR query, instantiation, or attribute access on the upstream persisted model |
| 20 | core->settings | app/views/community/index.html.erb:16 | `<meta name="twitter:site" content="@<%= Settings::General.social_media_handles["twitter"] %>">` | model | Q3 (upstream internal domain model): read or write of the settings module's AR-backed settings entity, hash attribute indexed |
| 21 | core->settings | app/controllers/subforems_controller.rb:357 | `Settings::UserExperience.set_feed_style(params[:feed_style], subforem_id: @subforem.id)` | model | Q3 (upstream internal domain model): read or write of the settings module's AR-backed settings entity through a class-level setter |
| 22 | articles->core | app/workers/articles/detect_code_block_languages_worker.rb:16 | `EdgeCache::BustArticle.call(article)` | functional | Q2 (shared business logic or ordering): must invoke upstream cache invalidation after its own write (sequential) |
| 23 | core->settings | app/views/layouts/application.html.erb:41 | `<link rel="apple-touch-icon" href="<%= optimized_image_url(Settings::General.logo_png, width: 180, fetch_forma` | model | Q3 (upstream internal domain model): read or write of the settings module's AR-backed settings entity |
| 24 | feeds->core | app/models/feeds/import_log.rb:2 | `class ImportLog < ApplicationRecord` | functional | Q2 (shared business logic or ordering): mixin or base-class inheritance merges upstream behavior into the consumer |
| 25 | core->settings | app/services/tag_moderators/add_trusted_role.rb:15 | `Settings::General.mailchimp_api_key.present? &&` | model | Q3 (upstream internal domain model): read or write of the settings module's AR-backed settings entity |
| 26 | admin->core | app/controllers/admin/community_bots_controller.rb:84 | `User` | model | Q3 (upstream internal domain model): upstream model class used as the authorization resource |
| 27 | broadcasts->core | app/services/broadcasts/welcome_notification/generator.rb:169 | `Broadcast.active.find_by!(title: I18n.t("services.broadcasts.welcome_notification.generator.welcome",` | model | Q3 (upstream internal domain model): AR query, instantiation, or attribute access on the upstream persisted model |
| 28 | admin->core | app/controllers/admin/pages_controller.rb:48 | `@page_templates = PageTemplate.order(:name)` | model | Q3 (upstream internal domain model): AR query, instantiation, or attribute access on the upstream persisted model |
| 29 | admin->core | app/views/admin/concepts/show.html.erb:101 | `<% elsif membership.record_type == "Comment" %>` | model | Q3 (upstream internal domain model): string-typed upstream model name |
| 30 | core->settings | app/views/community/index.html.erb:66 | `<% if Settings::Community.community_description.present? %>` | model | Q3 (upstream internal domain model): read or write of the settings module's AR-backed settings entity |
| 31 | broadcasts->core | app/services/broadcasts/welcome_notification/generator.rb:141 | `@customize_feed_broadcast \|\|= Broadcast.active.find_by!(title: I18n.t(` | model | Q3 (upstream internal domain model): AR query, instantiation, or attribute access on the upstream persisted model |
| 32 | admin->core | app/services/admin/charts_data.rb:13 | `grouped_reactions = Reaction.where(created_at: period).group("DATE(created_at)").size` | model | Q3 (upstream internal domain model): AR query, instantiation, or attribute access on the upstream persisted model |
| 33 | tags->core | app/queries/tags/suggested_for_onboarding.rb:23 | `@suggested_tags \|\|= Tag.suggested_for_onboarding.order("hotness_score DESC")` | model | Q3 (upstream internal domain model): AR query, instantiation, or attribute access on the upstream persisted model (scope plus column name) |
| 34 | core->articles | app/models/article.rb:1062 | `Articles::GenerateSummaryWorker.perform_async(id)` | functional | Q2 (shared business logic or ordering): domain worker enqueued after the caller's own state change or condition (sequential) |
| 35 | admin->settings | app/views/admin/settings/forms/_api_tokens.html.erb:1 | `<%= form_for(Settings::General.new,` | model | Q3 (upstream internal domain model): read or write of the settings module's AR-backed settings entity |
| 36 | broadcasts->settings | app/workers/broadcasts/send_welcome_notifications_worker.rb:22 | `[Settings::General.welcome_notifications_live_at, 8.days.ago].max` | model | Q3 (upstream internal domain model): read or write of the settings module's AR-backed settings entity |
| 37 | admin->users | app/controllers/admin/users_controller.rb:243 | `response = ::Users::RemoveRole.call(` | functional | Q2 (shared business logic or ordering): invokes the upstream module's business operation (role removal command) |
| 38 | users->core | app/workers/users/bust_profile_details_cache_worker.rb:7 | `EdgeCache::PurgeByKey.call(user.profile_details_record_key, fallback_paths: user.profile_cache_bust_paths)` | contract | Q4 + Section 4 utility convention: generic CDN purge helper called with a string key and path strings |
| 39 | admin->core | app/views/admin/profile_fields/_profile_field_form.html.erb:30 | `<%= form.select :display_area, options_for_select(ProfileField.display_areas.keys, form.object.display_area), ` | model | Q3 (upstream internal domain model): read of an upstream constant or enum (constants as data) |
| 40 | articles->settings | app/queries/articles/api_search_query.rb:49 | `.where("score >= ?", Settings::UserExperience.index_minimum_score)` | model | Q3 (upstream internal domain model): read or write of the settings module's AR-backed settings entity |
| 41 | mentions->core | app/workers/mentions/create_all_worker.rb:8 | `return if ["Comment"].none?(notifiable_type)` | model | Q3 (upstream internal domain model): string-typed upstream model name plus constantize |
| 42 | spam->core | app/workers/spam/reaction_ring_detection_worker.rb:13 | `user = User.find_by(id: user_id)` | model | Q3 (upstream internal domain model): AR query, instantiation, or attribute access on the upstream persisted model |
| 43 | admin->core | app/views/admin/settings/forms/_smtp.html.erb:27 | `As a Forem Cloud client, we provide an email server managed by the Forem team. All settings are managed by us ` | contract | Q4 + Section 4 utility convention: instance config helper returning a plain string, no arguments |
| 44 | core->settings | app/views/mailers/organization_membership_notification_mailer/member_added_email.html.erb:8 | `<%= t("mailers.organization_membership_notification_mailer.added_by_html",` | model | Q3 (upstream internal domain model): read or write of the settings module's AR-backed settings entity |
| 45 | moderator->core | app/workers/moderator/banish_user_worker.rb:9 | `admin = User.find(admin_id)` | model | Q3 (upstream internal domain model): AR query, instantiation, or attribute access on the upstream persisted model |
| 46 | notifications->core | app/services/notifications/subforem_change_notification/send.rb:41 | `old_subforem = Subforem.find_by(id: old_subforem_id)` | model | Q3 (upstream internal domain model): AR query, instantiation, or attribute access on the upstream persisted model |
| 47 | core->settings | app/views/onboardings/_task_card.html.erb:27 | `<img alt="onboarding task card image" class="task-card-image" src="<%= Settings::General.logo_png %>" />` | model | Q3 (upstream internal domain model): read or write of the settings module's AR-backed settings entity |
| 48 | podcasts->core | app/services/podcasts/get_episode.rb:32 | `PodcastEpisodes::UpdateMediaUrlWorker.perform_async(episode.id, item_data.enclosure_url) if need_url_update` | functional | Q2 (shared business logic or ordering): domain worker enqueued after the caller's own state change or condition (sequential) |
| 49 | admin->core | app/controllers/admin/pages_controller.rb:14 | `@terms = Page.find_by(slug: Page::TERMS_SLUG)` | model | Q3 (upstream internal domain model): read of an upstream constant or enum (constants as data) |
| 50 | admin->core | app/controllers/admin/users_controller.rb:316 | `user = User.find(params[:id])` | model | Q3 (upstream internal domain model): AR query, instantiation, or attribute access on the upstream persisted model |
| 51 | core->settings | app/services/mailchimp/bot.rb:140 | `permanent_delete_from_mailchimp(Settings::General.mailchimp_newsletter_id)` | model | Q3 (upstream internal domain model): read or write of the settings module's AR-backed settings entity |
| 52 | core->settings | app/helpers/authentication_helper.rb:94 | `state == "new-user" && !Settings::Authentication.allow_email_password_registration && !display_social_login?(:` | model | Q3 (upstream internal domain model): read or write of the settings module's AR-backed settings entity |
| 53 | admin->articles | app/controllers/admin/tools_controller.rb:30 | `config = Articles::Feeds::VariantAssembler` | functional | Q2 (shared business logic or ordering): drives the upstream feed-variant assembly algorithm with its catalog |
| 54 | organizations->core | app/workers/organizations/delete_worker.rb:21 | `EdgeCache::BustUser.call(user)` | functional | Q2 (shared business logic or ordering): must invoke upstream cache invalidation after its own write (sequential) |
| 55 | core->settings | app/controllers/page_views_controller.rb:62 | `Settings::General.algolia_api_key.present?` | model | Q3 (upstream internal domain model): read or write of the settings module's AR-backed settings entity |
| 56 | organizations->core | app/workers/organizations/verify_custom_domain_worker.rb:30 | `organization.update_columns(tls_status: Organization.tls_statuses[:issued])` | model | Q3 (upstream internal domain model): read of an upstream constant or enum (constants as data) |
| 57 | admin->core | app/views/admin/settings/forms/_monetization.html.erb:11 | `<%= admin_config_description Constants::Settings::General.details[:stripe_api_key][:description] %>` | model | Q3 (upstream internal domain model): read of an upstream constant or enum (constants as data), nested layout |
| 58 | admin->core | app/views/admin/overview/index.html.erb:18 | `<%= ForemInstance.deployed_at %>` | contract | Q4 + Section 4 utility convention: instance build-info helper returning a plain string, no arguments |
| 59 | admin->settings | app/views/admin/settings/forms/_user_experience.html.erb:45 | `options_for_select(Settings::UserExperience::COVER_IMAGE_FITS, Settings::UserExperience.cover_image_fit),` | model | Q3 (upstream internal domain model): read of an upstream constant or enum (constants as data) |
| 60 | users->core | app/services/users/update.rb:75 | `Profile.transaction do` | functional | Q2 (shared business logic or ordering): opens a transaction on the upstream model spanning several records (transactional) |

## Rejected draws (scan artifacts, replaced by the next draw of the same seeded stream)

| Pair | Site (frame line) | Frame text | Reason |
|---|---|---|---|
| admin->core | app/views/admin/settings/forms/_authentication.html.erb:22 | `<%= crayons_icon_tag(:checkmark, class: "admin-config-checkmark", title: "Email enabled") ` | constant matched inside a UI title string |
| notifications->core | app/services/notifications/welcome_notification/send.rb:2 | `module WelcomeNotification` | namespace declaration matched as a reference to an unrelated constant |
| admin->core | app/views/admin/response_templates/_form.html.erb:3 | `<% type_of_options = [["Trusted User Comment", "mod_comment"], ["Personal Comment", "perso` | constant matched inside a UI option label |
| notifications->core | app/workers/notifications/mention_worker.rb:1 | `module Notifications` | namespace declaration, not a reference |
| admin->core | app/views/admin/privileged_reactions/index.html.erb:2 | `<%= f.search_field :user_username_cont, aria: { label: "Search" }, placeholder: "User", cl` | constant matched inside a UI placeholder string |
| spam->core | app/services/spam/reaction_ring_detector.rb:178 | `content: "User detected as part of reaction ring. Reputation modifier halved to #{new_modi` | constant matched inside a prose string |
| admin->core | app/views/admin/welcome/index.html.erb:2 | `<%= link_to "Create A New Welcome Thread", admin_welcome_index_path, method: :post, class:` | constant matched inside a link label |
