# ISI sample: moodle/moodle

- Repo: moodle/moodle
- Clone URL: https://github.com/moodle/moodle.git
- Pinned SHA: 23f47c2e4349231defd8cf56935558e41242ea8e
- Clone date: 2026-07-17
- Held-out replication (analysis/EXTENSION-PLAN.md E1). LLM first pass only:
  **verified_share 0.0**, provisional by construction.
- Sample design: protocol step 9, two-stage. Stage 1: module pair drawn without
  replacement with probability proportional to its cross-module reference-site
  count (named -> named edges of data/raw/moodle/graph.json). Stage 2: one
  uniform-random site within the drawn pair. Seed 20261118. Sites are non-test
  by construction (the graph scope excludes tests, fixtures, lang, vendored code).
- Frame: 1,884 named -> named module edges carrying 21,646 PHP reference sites;
  20 pairs drawn (data/raw/moodle/isi_candidates.json, emitted by
  scripts/moodle_graph.py).
- Classification: decision tree of analysis/ISI_Classification_Rulebook.md
  Section 2 (Q1 intrusive, Q2 functional, Q3 model, Q4 contract), including the
  Section 4 shared-utility convention. Each site was read in source context
  (the drawn line plus about 12 surrounding lines).

## Result

ISI = contract / total = **14/20 = 0.70** (contract 14, model 5, functional 1,
intrusive 0). Utility-convention sites: 1 (site 14).

## Sites

1. **search_solr -> core_admin**: `public/search/engine/solr/settings.php:92`
   `$settings->add(new admin_setting_configtext('search_solr/alternatessl_key', new lang_string(...), ..., '', PARAM_RAW));`
   Q1 no, Q2 no, Q3 no: the plugin instantiates a settings-declaration class of the
   admin settings API with primitive arguments; no upstream domain model crosses.
   Q4: integration-specific declaration type. **contract** (name/type)
2. **core_course -> core_external**: `public/course/externallib.php:486`
   `'uservisible' => new external_value(PARAM_BOOL, 'Is the module visible for the user?', VALUE_OPTIONAL),`
   Web-service schema description type: a dedicated integration model. **contract** (type)
3. **block_html -> core_privacy**: `public/blocks/html/classes/privacy/provider.php:45`
   `class provider implements \core_privacy\local\metadata\provider, ...`
   Implements the published privacy provider interface. **contract** (type)
4. **core_customfield -> core_external**: `public/customfield/externallib.php:127`
   `'movetitle' => new external_value(PARAM_TEXT, 'movetitle'),`
   Web-service schema description type. **contract** (type)
5. **media_html5video -> core_media**: `public/media/player/html5video/classes/plugin.php:41`
   `return $options[core_media_manager::OPTION_ORIGINAL_TEXT];`
   Option-key constant of the media player plugin API, read from the options array the
   API passes in. **contract** (name)
6. **mod_quiz -> core_availability**: `public/mod/quiz/classes/notification_helper.php:88`
   `$info = new \core_availability\info_module($coursemodule); $users = $info->filter_user_list($users);`
   Q2 no (the rule lives only upstream). Q3 yes: the consumer constructs the availability
   subsystem's own domain class from a course-module object and drives it; no
   integration-specific model sits between them. **model** (type)
7. **mod_lesson -> core_external**: `public/mod/lesson/classes/external.php:103`
   `return new external_function_parameters (array('courseids' => new external_multiple_structure(...)));`
   Web-service schema description type. **contract** (type)
8. **core_enrol -> core_completion**: `public/enrol/externallib.php:500`
   `$progress = \core_completion\progress::get_course_progress_percentage($course, $userid);`
   Public static call returning a primitive percentage; the arguments are a core course
   record and an id, not a completion-owned model. Q4 plain call. **contract** (name/type)
9. **core_tag -> core_external**: `public/tag/classes/external.php:246`
   `'flag' => new external_value(PARAM_INT, 'flag', VALUE_OPTIONAL),` **contract** (type)
10. **core_group -> core_external**: `public/group/externallib.php:1509`
    `'warnings' => new external_warnings(),` **contract** (type)
11. **core_availability -> core_course**: `public/availability/classes/info.php:742`
    `\course_modinfo::is_mod_type_visible_on_course($cm->modname) && $cm->has_view() && $cm->get_user_visible()`
    The consumer works directly on the course subsystem's modinfo/cm_info domain model
    (fields and methods of the upstream's own model). Q3 yes. **model** (type)
12. **core_course -> core_reportbuilder**: `public/course/classes/reportbuilder/local/entities/completion.php:175`
    `$columns[] = (new column('timestarted', new lang_string('timestarted', 'enrol'), $this->get_entity_name()))`
    Report-entity definition API: a builder type that exists for components to declare
    columns. **contract** (type)
13. **core_courseformat -> core_course**: `public/course/format/classes/local/overview/overviewfactory.php:36`
    `public static function create(cm_info $cm): activityoverviewbase {`
    Parameter typed as the course subsystem's cm_info domain model; `$cm->modname` is
    read on the next line. Q3 yes. **model** (type)
14. **core_badges -> core_reportbuilder**: `public/badges/classes/reportbuilder/local/entities/badge_issued.php:84`
    `->add_callback([format::class, 'userdate']);`
    Domain-free date-formatting helper referenced as a callback. Section 4 utility
    convention. **contract** (name) [utility]
15. **core_enrol -> core_external**: `public/enrol/externallib.php:839`
    `public static function search_users_returns(): external_multiple_structure {` **contract** (type)
16. **core_completion -> core_external**: `public/completion/classes/external.php:324`
    `'hascompletion' => new external_value(PARAM_BOOL, 'Whether this activity module has completion enabled', VALUE_OPTIONAL),` **contract** (type)
17. **tool_dataprivacy -> core_external**: `public/admin/tool/dataprivacy/classes/external.php:538`
    `$params = external_api::validate_parameters(self::deny_data_request_parameters(), ['requestid' => $requestid]);`
    Validation entry point of the external API with a schema description and plain
    values. **contract** (name/type)
18. **qtype_gapselect -> core_question**: `public/question/type/gapselect/rendererbase.php:117`
    `protected function box_id(question_attempt $qa, $place) { return str_replace(':', '_', $qa->get_qt_field_name($place)); }`
    The question engine exposes its own attempt model to question types as the public
    interface (rulebook evidence row "upstream exposes its internal domain model").
    **model** (type)
19. **core_webservice -> core_external**: `public/webservice/lib.php:375`
    `$newtoken->name = \core_external\util::generate_token_name(); ... $DB->insert_record('external_tokens', $newtoken);`
    The consumer hand-builds and inserts an `external_tokens` row and borrows the
    upstream's naming rule; core_external creates rows in the same table under the same
    rules. Q2 yes: a change in token rules hits both. **functional** (transactional,
    connascence of identity)
20. **block_social_activities -> core_course**: `public/blocks/social_activities/classes/output/blocksection.php:43`
    `protected section_info $section,`
    Constructor property typed as the course subsystem's section_info domain model.
    Q3 yes. **model** (type)

## Reading notes

- 9 of the 20 draws land on `core_external` schema-description types, which is the
  mass of that hub in the frame (weighted draw), not a sampling fault.
- Borderline calls a second rater may flip: site 8 (contract vs model, turns on
  whether the course record counts as an upstream model), site 12 (contract vs model,
  turns on whether the report-builder column type is an integration model), site 19
  (functional vs contract, turns on whether the shared token table is read as shared
  business rules).
