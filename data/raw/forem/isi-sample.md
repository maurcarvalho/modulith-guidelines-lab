# ISI sample: forem/forem

- Repo: forem/forem
- Clone URL: https://github.com/forem/forem.git
- Pinned SHA: 37f7fa603dbf924ccdadc5862f4c46f4090ebf6e
- Clone date: 2026-07-17
- Group: C (control, no boundary claim)
- Design: protocol step 9 fixed two-stage sampling. Stage 1: module pairs drawn with
  probability proportional to reference-site weight (with replacement). Stage 2: one
  uniform-random non-test site within the drawn pair. Sites come from
  `data/raw/forem/ref-sites.tsv` (graph scope excludes spec/cypress, so every site is
  non-test by construction). Seed 42, n=20 (`scripts/forem_isi_sample.py`, command in
  commands.sh).
- Classification: Khononov four levels. Rules applied uniformly: **contract** =
  reference to a deliberately published integration surface (forem has none: no
  packwerk `public/`, no API namespace between internal modules); **model** = direct
  use of another module's data model, settings object, constants, or string-typed
  model name; **functional** = invocation of another module's business operation
  (service `.call`, worker `.perform_async`, shared behavioral facade); **intrusive**
  = reliance on implementation details beyond the object API (raw SQL over another
  module's columns, internal class constants combined with schema knowledge).
- First pass: LLM evaluator (this agent), per lab AI-use controls; researcher
  verification of a 10% subsample pending at FINDINGS stage (verified_share 0.0 at
  time of writing).

## Tally

| Level | Sites |
|---|---|
| contract | 0 |
| model | 17 |
| functional | 2 |
| intrusive | 1 |

ISI = contract / total = **0/20 = 0.0**. The sample saturates at model-level
coupling: the expected group C shared-AR-model channel (named service namespaces
reaching the flat ActiveRecord models in the residual, plus everyone reading
`Settings::*`). This saturation is a control finding, not a sampling artifact
(protocol step 9).

## Sites and classifications

### Site 1: core -> settings (app/mailers/devise_mailer.rb:171) — model
`Settings::General.app_domain` read directly inside a rescue fallback.
```ruby
@subforem_domain = Settings::General.app_domain rescue ApplicationConfig["APP_DOMAIN"]
```
Direct read of the settings module's AR-backed model. Model coupling.

### Site 2: core -> settings (app/views/podcast_episodes/show.html.erb:14) — model
```erb
<meta name="twitter:site" content="@<%= Settings::General.social_media_handles["twitter"] %>">
```
View reads the settings model AND indexes into its hash attribute's internal
structure (borderline intrusive; classified model because the hash is the attribute's
public type).

### Site 3: admin -> core (app/views/admin/badge_automations/index.html.erb:47) — model
```erb
<% org = Organization.find_by(id: automation.action_config["organization_id"]) %>
```
Admin view queries the flat `Organization` AR model directly. Model coupling.

### Site 4: admin -> core (app/views/admin/concepts/show.html.erb:99) — model
```erb
<% if membership.record_type == "Article" %>
```
String-typed polymorphic model name compared in a view: model knowledge carried in a
string literal (the string channel the scan merges by logged rule).

### Site 5: organizations -> core (app/workers/organizations/reverify_all_worker.rb:8-10) — intrusive
```ruby
Organization.where(verified: true)
  .where.not(verification_url: [nil, ""])
  .where("verification_status IS NULL OR verification_status != ?", Organization::VERIFICATION_STATUS_ADMIN)
```
Raw SQL fragment over another module's columns plus its internal class constant:
implementation-level knowledge of the residual model's schema. Intrusive.

### Site 6: core -> settings (app/mailers/verification_mailer.rb:18) — model
```ruby
community_name = Settings::Community.community_name(subforem_id: @subforem_id)
```
Settings model accessor read. Model coupling.

### Site 7: admin -> core (app/controllers/admin/request_redirects_controller.rb:44) — model
```ruby
@request_redirect = RequestRedirect.find(params[:id])
```
Direct AR find on a residual model. Model coupling.

### Site 8: admin -> core (app/views/admin/settings/forms/_community.html.erb:10) — model
```erb
<%= admin_config_description Constants::Settings::Community.details[:community_name][:description] %>
```
Reads core's constants registry and its nested hash layout. Model coupling
(constants-as-data).

### Site 9: admin -> core (app/controllers/admin/articles_controller.rb:52) — model
```ruby
article = Article.find(params[:id])
if article.update(article_params.merge(admin_update: true))
```
Direct AR find + update on the flat `Article` model. Model coupling.

### Site 10: core -> settings (app/services/ai/profile_moderation_labeler.rb:48) — model
```ruby
community_description = Settings::RateLimit.internal_content_description_spec(subforem_id: default_subforem_id) ||
  Settings::Community.community_description(subforem_id: default_subforem_id)
```
Two settings models read directly. Model coupling.

### Site 11: articles -> core (app/services/articles/page_view_updater.rb:32) — functional
```ruby
UpdateUserInterestEmbeddingWorker.perform_async(user_id, article_id, 0.05) if user_id
```
Named module enqueues a residual worker: asynchronous invocation of another module's
business behavior. Functional coupling.

### Site 12: core -> settings (app/mailers/digest_mailer.rb:105) — model
```ruby
community_name = Settings::Community.community_name(subforem_id: @subforem_id)
```
Settings model read. Model coupling.

### Site 13: core -> settings (app/controllers/subforems_controller.rb:380) — model
```ruby
Settings::General.set_logo_png(uploader.main_logo.url, subforem_id: @subforem.id)
```
Write access to the settings module's model from a core controller. Model coupling.

### Site 14: core -> settings (app/views/layouts/application.html.erb:44-48) — model
```erb
<link rel="apple-touch-icon" sizes="167x167" href="<%= optimized_image_url(Settings::General.logo_png, width: 167, fetch_format: "png") %>">
```
Layout reads settings model attributes. Model coupling.

### Site 15: admin -> core (app/controllers/admin/request_redirects_controller.rb:5) — model
```ruby
@request_redirects = RequestRedirect.order(created_at: :desc).page(params[:page]).per(50)
```
AR query chain over a residual model. Model coupling.

### Site 16: tags -> core (app/workers/tags/alias_retag_worker.rb:11) — model
```ruby
tag = Tag.find_by(id: tag_id)
...
tag.taggings.find_each do |tagging|
```
Named module queries the flat `Tag` model and walks its association graph. Model
coupling.

### Site 17: admin -> core (app/controllers/admin/mods_controller.rb:21) — model
```ruby
@user = User.find(params[:id])
TagModerators::AddTrustedRole.call(@user)
```
Direct AR find on `User` (sampled reference is the `User` constant). Model coupling.

### Site 18: admin -> core (app/helpers/admin/users_helper.rb:7) — functional
```ruby
if FeatureFlag.enabled?(:moderator_role)
```
Invocation of the shared feature-flag facade (narrow behavioral surface, not a
published inter-module contract). Functional coupling.

### Site 19: admin -> settings (app/views/admin/settings/forms/_smtp.html.erb:38) — model
```erb
value: Settings::SMTP.public_send(config_key),
```
Dynamic dispatch (`public_send`) against the settings model with keys enumerated from
core's constants registry. Model coupling (dynamic access noted).

### Site 20: homepage -> core (app/services/homepage/fetch_tag_flares.rb:20) — model
```ruby
flare_tag_names = ::Constants::Tags::FLARE_TAG_NAMES.to_set
```
Reads core's internal constants list. Model coupling (constants-as-data).
