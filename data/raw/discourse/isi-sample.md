# ISI sample: discourse/discourse

- Clone URL: https://github.com/discourse/discourse.git
- Pinned SHA: 30d8364f0abba8599fc0b82df0d9017b54d85d21
- Clone date: 2026-07-17 (measured 2026-07-18)
- Sampling frame: `data/raw/discourse/sites.jsonl` (7,817 cross-module Ruby
  constant-reference sites from `scripts/discourse_graph.py`; test dirs excluded
  by the frozen module-map exclusions)
- Design: fixed two-stage (protocol step 9): 20 draws; each draw picks a module
  pair with probability proportional to its reference-site count, then one
  uniform-random site within the pair. Seed 20260718 (`random.Random(20260718)`,
  `rng.choices` for the pair, `rng.choice` for the site). Command in commands.sh.
- Population note: 7,522 of 7,817 sites (96.2%) are plugin->core, so the draw is
  dominated by plugin->core pairs. That is the mass, not a sampling artifact.
- Classification: Khononov four levels (contract / model / functional /
  intrusive), LLM first pass (this evaluation), every snippet inspected in
  context (verified_share 1.0). Rules used consistently:
  - **contract**: the site goes through a surface core purposely exposes to
    plugins (Plugin API / PluginStore / SiteSetting registry / documented base
    classes and error types: `Auth::ManagedAuthenticator`, `Service::Base`,
    `ApplicationSerializer`, `Discourse::InvalidAccess`, `Discourse.base_url`).
  - **model**: the site queries or manipulates another module's ActiveRecord
    domain model directly (`Topic`, `Post`, `User`, `Group`, `GroupUser`).
  - **functional**: the site invokes another module's business/utility logic
    that is not a plugin-facing contract (`DiscourseTagging`, `PrettyText`,
    `UrlHelper`, custom-fields machinery).
  - **intrusive**: reaching into internals not meant for outside use
    (monkey-patching, private state). None drawn in this sample; note that
    Discourse's idiomatic `*_extension.rb` prepends (S11's enclosing file) are
    core-sanctioned, so their interior references are classified by what they
    touch, not by the prepend mechanism.

## Result

- Valid sites: 19 of 20 (S19 is a false positive: constant token inside a
  heredoc report string; excluded from the denominator, logged as a
  graph-precision datum).
- contract 10 / model 5 / functional 4 / intrusive 0.
- **ISI = 10/19 = 0.5263** (paper default >= 0.8: below threshold; the plugin
  periphery talks to core through the Plugin API about half the time and
  through core's AR models and business helpers the other half).

## Sites

| # | Pair | Site | Token | Level |
|---|------|------|-------|-------|
| S01 | poll -> core | plugins/poll/plugin.rb:124 | UrlHelper | functional |
| S02 | discourse-workflows -> core | plugins/discourse-workflows/app/services/discourse_workflows/data_table_column/create.rb:5 | Service::Base | contract |
| S03 | discourse-ai -> core | plugins/discourse-ai/app/controllers/discourse_ai/summarization/summary_controller.rb:67 | Discourse::InvalidAccess | contract |
| S04 | discourse-patreon -> core | plugins/discourse-patreon/plugin.rb:159 | Auth::ManagedAuthenticator | contract |
| S05 | discourse-adplugin -> core | plugins/discourse-adplugin/app/models/ad_plugin/house_ad_setting.rb:42 | SiteSetting | contract |
| S06 | discourse-workflows -> core | plugins/discourse-workflows/lib/discourse_workflows/nodes/group/v1.rb:96 | Group | model |
| S07 | chat -> core | plugins/chat/app/views/user_notifications/chat_summary.html.erb:9 | SiteSetting | contract |
| S08 | discourse-narrative-bot -> core | plugins/discourse-narrative-bot/lib/discourse_narrative_bot/new_user_narrative.rb:635 | Topic | model |
| S09 | chat -> core | plugins/chat/app/serializers/chat/thread_list_serializer.rb:4 | ApplicationSerializer | contract |
| S10 | chat -> core | plugins/chat/lib/chat/channel_archive_service.rb:271 | Post | model |
| S11 | discourse-templates -> core | plugins/discourse-templates/lib/discourse_templates/user_extension.rb:37 | GroupUser | model |
| S12 | discourse-narrative-bot -> core | plugins/discourse-narrative-bot/lib/discourse_narrative_bot/store.rb:8 | PluginStore | contract |
| S13 | discourse-rewind -> core | plugins/discourse-rewind/app/services/discourse_rewind/action/favorite_gifs.rb:103 | Post | model |
| S14 | discourse-ai -> core | plugins/discourse-ai/app/models/ai_artifact.rb:43 | Discourse | contract |
| S15 | chat -> core | plugins/chat/app/services/chat/update_message.rb:151 | SiteSetting | contract |
| S16 | discourse-assign -> core | plugins/discourse-assign/app/controllers/discourse_assign/assign_controller.rb:130 | User | functional |
| S17 | discourse-ai -> core | plugins/discourse-ai/lib/utils/search.rb:156 | SiteSetting | contract |
| S18 | discourse-ai -> core | plugins/discourse-ai/lib/automation/llm_tagger.rb:127 | DiscourseTagging | functional |
| S19 | discourse-reactions -> core | plugins/discourse-reactions/lib/discourse_reactions/migration_report.rb:76 | Badge | FALSE POSITIVE (heredoc prose) |
| S20 | discourse-calendar -> core | plugins/discourse-calendar/lib/discourse_post_event/email_renderer.rb:96 | PrettyText | functional |

## Snippets and per-site rationale

### S01 — functional
```ruby
# plugins/poll/plugin.rb:124
replacement = "<a href='#{UrlHelper.normalized_encode(post.url)}'>#{I18n.t("poll.poll")}</a>"
```
`UrlHelper` is a core utility class, not part of the plugin-facing surface;
shared implementation logic.

### S02 — contract
```ruby
# plugins/discourse-workflows/app/services/discourse_workflows/data_table_column/create.rb:5
class DataTableColumn::Create
  include Service::Base
```
`Service::Base` is core's service-object framework, a deliberate shared
skeleton for services in core and plugins alike.

### S03 — contract
```ruby
# plugins/discourse-ai/app/controllers/discourse_ai/summarization/summary_controller.rb:67
on_failed_policy(:can_regenerate) { raise Discourse::InvalidAccess }
```
Raising core's public error type inside core's service-controller DSL: the
documented integration contract for controllers.

### S04 — contract
```ruby
# plugins/discourse-patreon/plugin.rb:159
class Auth::PatreonAuthenticator < Auth::ManagedAuthenticator
```
`ManagedAuthenticator` is the documented extension point for auth plugins.

### S05 — contract
```ruby
# plugins/discourse-adplugin/app/models/ad_plugin/house_ad_setting.rb:42
house_ads_frequency: SiteSetting.house_ads_frequency,
```
Reading the plugin's OWN settings through core's SiteSetting registry: the
sanctioned settings API (string-keyed; the registry itself is counted as a
runtime channel).

### S06 — model
```ruby
# plugins/discourse-workflows/lib/discourse_workflows/nodes/group/v1.rb:96
::Group.order(:name).pluck(:id, :name)
```
Direct AR query against core's `Group` model.

### S07 — contract
```erb
<%# plugins/chat/app/views/user_notifications/chat_summary.html.erb:7-9 %>
<%= SiteSetting.title %>
```
Core-owned setting read via the public SiteSetting API.

### S08 — model
```ruby
# plugins/discourse-narrative-bot/lib/discourse_narrative_bot/new_user_narrative.rb:634-635
Topic.find_by(slug: "welcome-to-discourse", archetype: Archetype.default) ||
  Topic.recent(1).first
```
Direct AR lookups on core's `Topic` model plus knowledge of core's slug
conventions.

### S09 — contract
```ruby
# plugins/chat/app/serializers/chat/thread_list_serializer.rb:4
class ThreadListSerializer < ApplicationSerializer
```
Subclassing the base serializer core provides for exactly this purpose.

### S10 — model
```ruby
# plugins/chat/lib/chat/channel_archive_service.rb:271
Post.transaction do
  pc = PostCreator.new(Discourse.system_user, ...
```
Opening a transaction on core's `Post` AR model (the enclosing block also uses
`PostCreator`, functional; site classified by its token).

### S11 — model
```ruby
# plugins/discourse-templates/lib/discourse_templates/user_extension.rb:37
GroupUser.exists?(group_id: group_id, user_id: id)
```
Direct AR query on core's `GroupUser` join model, inside a core-sanctioned
`prepend` extension of `User`.

### S12 — contract
```ruby
# plugins/discourse-narrative-bot/lib/discourse_narrative_bot/store.rb:8
::PluginStore.set(PLUGIN_NAME, key, value)
```
`PluginStore` is the purpose-built key-value persistence API for plugins.

### S13 — model
```ruby
# plugins/discourse-rewind/app/services/discourse_rewind/action/favorite_gifs.rb:103
Post.where(user_id: user.id).where(created_at: date).where(deleted_at: nil)
```
Direct AR query on core's `Post`, including knowledge of soft-delete columns.

### S14 — contract
```ruby
# plugins/discourse-ai/app/models/ai_artifact.rb:43
url = Discourse.base_url + "/discourse-ai/ai-bot/artifacts/#{id}"
```
`Discourse.base_url` is a stable, universally used configuration accessor.

### S15 — contract
```ruby
# plugins/chat/app/services/chat/update_message.rb:151
max_seconds = SiteSetting.chat_editing_grace_period
```
Plugin's own setting via the SiteSetting registry.

### S16 — functional
```ruby
# plugins/discourse-assign/app/controllers/discourse_assign/assign_controller.rb:130
User.preload_custom_fields(users, User.allowed_user_custom_fields(guardian))
```
Invokes core's custom-fields business machinery (behavioral knowledge beyond
the model's data shape).

### S17 — contract
```ruby
# plugins/discourse-ai/lib/utils/search.rb:156
if SiteSetting.tagging_enabled
```
Core-owned feature flag read through the public settings API (also counted in
the SiteSetting-gated channel tally).

### S18 — functional
```ruby
# plugins/discourse-ai/lib/automation/llm_tagger.rb:127-128
DiscourseTagging.visible_tags(Guardian.new)
```
Core tagging business logic invoked directly.

### S19 — FALSE POSITIVE
```ruby
# plugins/discourse-reactions/lib/discourse_reactions/migration_report.rb:76
Badge count:             #{report_data[:badge_count]}...
```
`Badge` here is prose inside a heredoc report template, not a constant
reference. Excluded from the ISI denominator; retained as evidence of the
scanner's string-token false-positive rate (1/20 sampled sites).

### S20 — functional
```ruby
# plugins/discourse-calendar/lib/discourse_post_event/email_renderer.rb:96
muted_row(PrettyText.cook(location))
```
Core's markdown-cooking engine: shared functionality, not an
integration-specific contract.
