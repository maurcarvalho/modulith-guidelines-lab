# ISI sample: opf/openproject

- URL: https://github.com/opf/openproject.git
- SHA: deefa5d02dcc079dd9f184e1560be3d8cee92788
- Clone date: 2026-07-17
- Design: fixed two-stage (protocol step 9). Stage 1: module pairs drawn with
  probability proportional to cross-module reference-site weight (draws with
  replacement from the 80-edge site inventory in data/raw/openproject/graph.json,
  4,874 sites). Stage 2: one uniform-random non-test site within the drawn pair
  (spec dirs already excluded from the scan). Seed 20260717 (`random.Random`,
  python3.13); duplicate site keys skipped.
- Draws 1-20 taken first; 3 draws audited INVALID (non-semantic scan artifacts,
  listed at bottom); replacements are the next deterministic draws from the same
  RNG stream (sites 21-23). Final sample: 20 valid sites.
- Classifier: LLM first pass (Claude evaluator agent), every site read in source
  context (sed -n around the site line). Researcher verification of a 10% sample
  pending (verified_share = 0.0 until done).

## Classification rubric (Khononov four levels, Rails adaptation, logged)

- **contract**: integration through a deliberate, conventional extension point:
  Rails platform base classes (ApplicationRecord/Controller/Component/Job),
  registry APIs (Queries::Register.register, OpenProject::Webhooks.register_hook).
- **model**: direct use of another module's domain model (AR models User,
  WorkPackage, Query, Setting, TimeEntry..., incl. class_name: string refs).
- **functional**: invoking/including another module's implementation (helper and
  mixin includes, rendering another module's components, inheriting internal
  non-conventional base classes).
- **intrusive**: reaching into private internals; monkey patches
  (lib/**/patches/*_patch.rb), reopening foreign classes to alter behavior.

## Sites

| # | src -> dst | site | snippet (abridged) | level |
|---|---|---|---|---|
| 1 | documents -> core | modules/documents/app/components/documents/admin/collaboration_settings/settings_form_component.html.erb:61 | `Setting.collaborative_editing_hocuspocus_secret.present?` | model |
| 2 | meeting -> core | modules/meeting/app/components/meeting_agenda_items/convert_to_work_package/create_dialog_component.rb:36 | `include OpPrimer::ComponentHelpers` | functional |
| 3 | costs -> core | modules/costs/lib/costs/engine.rb:166 | `User.current.allowed_in_any_project?(:log_own_time)` | model |
| 4 | reporting -> core | modules/reporting/app/workers/cost_query/pdf/timesheet_generator.rb:35 | `include Exports::PDF::Components::Cover` | functional |
| 5 | ldap_departments -> core | modules/ldap_departments/app/models/ldap_departments/synchronized_tree.rb:10 | `class SynchronizedTree < ApplicationRecord` | contract |
| 6 | backlogs -> core | modules/backlogs/app/workers/backlogs/migrate_version_sprint_journals_job.rb:35 | `class MigrateVersionSprintJournalsJob < ApplicationJob` | contract |
| 7 | costs -> core | modules/costs/app/views/hourly_rates/_list_default.html.erb:33 | `User.human_attribute_name(:default_rates)` | model |
| 8 | bim -> core | modules/bim/lib/open_project/bim/bcf_xml/issue_reader.rb:141 | `return User.system if author.nil?` | model |
| 9 | costs -> core | modules/costs/lib/api/v3/cost_entries/cost_entry_representer.rb:52 | `entity.is_a?(WorkPackage) && entity.visible?(current_user)` | model |
| 10 | reporting -> costs | modules/reporting/app/helpers/reporting_helper.rb:247 | `type = result.fields["type"] == "TimeEntry" ? TimeEntry : CostEntry` | model |
| 11 | team_planner -> core | modules/team_planner/app/controllers/team_planner/team_planner_controller.rb:139 | `Project.allowed_to(User.current, :view_team_planner)` | model |
| 12 | core -> storages | app/models/journal/storable_journal.rb:34 | `belongs_to :file_link, class_name: "Storages::FileLink"` | model |
| 13 | wikis -> core | modules/wikis/app/components/wikis/project_settings/project_internal_wiki_component.rb:33 | `class ProjectInternalWikiComponent < ApplicationComponent` | contract |
| 14 | documents -> core | modules/documents/app/views/documents/admin/settings/document_types/new.html.erb:47 | `render(Admin::Enumerations::ItemForm.new(f))` | functional |
| 15 | gantt -> core | modules/gantt/app/controllers/gantt/menus_controller.rb:29 | `class MenusController < ApplicationController` | contract |
| 16 | budgets -> core | modules/budgets/app/models/queries/projects/selects/budget_available.rb:31 | `class Queries::Projects::Selects::BudgetAvailable < Queries::Selects::Base` | functional |
| 17 | backlogs -> core | modules/backlogs/lib/open_project/backlogs/engine.rb:250 | `::Queries::Register.register(::Query) do ... filter ...` | contract |
| 18 | storages -> core | modules/storages/app/components/storages/admin/storage_list_component.rb:33 | `include OpPrimer::ComponentHelpers` | functional |
| 19 | meeting -> core | modules/meeting/app/components/meetings/exports/modal_dialog_component.rb:35 | `include OpPrimer::ComponentHelpers` | functional |
| 20 | auth_saml -> core | modules/auth_saml/app/services/saml/update_metadata_service.rb:63 | `.new(model: @provider, user: User.current, ...)` | model |

Note on original draw numbering: table rows 12-20 correspond to original draws
13, 16, 17, 18, 19, 20, 21, 22, 23 after removing the three invalid draws below.

## Invalid draws (audited, replaced by next deterministic draws)

- draw 12: app/services/grids/copy/widgets_dependent_service.rb:121 tok=`Query`
  resolved to Grids::Query. Compact-style `module Grids::Copy` nesting: Ruby
  would resolve to ::Query (core), i.e. a core self-reference. Path-derived
  lexical-nesting misresolution; not a genuine cross-module site.
- draw 14: modules/budgets/.../planned_material_budget_items_component.rb:31
  tok=`OpenProject` inside `# rubocop:disable OpenProject/...` trailing comment.
  RuboCop cop-namespace directive, not a code reference.
- draw 15: modules/xls_export/lib/open_project/xls_export.rb:1 `module
  OpenProject` namespace reopening (conventional nesting of the engine's own
  namespace under the shared root), not a semantic dependency site.

## Result

- contract: 5 (sites 5, 6, 13, 15, 17)
- model: 9 (sites 1, 3, 7, 8, 9, 10, 11, 12, 20)
- functional: 6 (sites 2, 4, 14, 16, 18, 19)
- intrusive: 0
- **ISI = 5/20 = 0.25** (paper default >= 0.8: fails)

Finding: the sample saturates at model + functional coupling against the
residual core (18 of 20 sites target core; core's shared AR models and helper
mixins are the integration medium). Intrusive coupling exists in the codebase
(64 monkey-patch files under modules/*/lib/**/patches/ spanning 16 modules,
counted in metrics.json string_reference_channels) but no patch site was drawn;
patches are one-time class reopenings whose reference-site weight is small
relative to model/helper references. Borderline call logged: base-class
inheritance of Rails-conventional application classes coded contract;
inheritance of OpenProject-internal machinery (Queries::Selects::Base) coded
functional.
