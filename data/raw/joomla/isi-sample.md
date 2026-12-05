# ISI sample: joomla/joomla-cms

- Repo: joomla/joomla-cms
- Clone URL: https://github.com/joomla/joomla-cms.git
- Pinned SHA: 32122f5d747dcf485e6c4e944a426f18b44e1fc9
- Clone date: 2026-07-17
- Sampling: fixed two-stage design (protocol step 9), seed 20261118,
  `scripts/joomla_graph.py` (output `data/raw/joomla/isi_candidates.json`).
  Frame = all 133 named-to-named module pairs of the full graph
  (595 reference sites; tests are outside the application scope,
  so every site is a non-test site). 20 pairs drawn without replacement with
  probability proportional to reference-site weight; one uniform site per pair.
  When the drawn site is a `use` import, the classification follows how the
  imported symbol is used in that file (usage lines quoted).
- Classifier: LLM first pass (evaluator agent) applying the decision tree of
  `analysis/ISI_Classification_Rulebook.md` Section 2, including the Section 4
  utility convention. No researcher verification: verified_share 0.0 (held-out
  replication, provisional by construction).

## Logged rules for this repository

- Joomla has no public-surface convention, so "intended for integration" (Q1) is
  judged from the code: every sampled target is a public class reachable through
  the generated namespace map; none is reached by reflection or private access,
  so no site is intrusive.
- Inheritance/trait rule: extending another extension's base class or mixing in
  its trait binds the consumer to the upstream implementation model and is
  classified **model** (same rule as the corpus PHP samples: inheritance
  scaffolding = model). These five sites sit on the model/functional border
  (behavior is inherited); none of them changes ISI, which counts contract only.
- Utility convention (Section 4): no sampled site is a domain-free helper; the
  route and context helpers are domain helpers called with primitives and reach
  contract through Q4 directly. utility_sites = 0.

## Sites and classifications

| # | Pair (src -> dst) | Pair sites | Site | Kind | Symbol | Level (degree) | Tree path and evidence |
|---|---|---|---|---|---|---|---|
| 1 | plg_user_terms -> com_content | 3 | plugins/user/terms/src/Field/TermsField.php:17 | import | `joomla\component\content\site\helper\routehelper` | contract (name/type) | Q4-no: public static route builder called with primitive ids/slugs, returns a URL string |
| 2 | plg_fields_usergrouplist -> com_users | 2 | plugins/fields/usergrouplist/tmpl/usergrouplist.php:13 | import | `joomla\component\users\administrator\helper\usershelper` | contract (name) | Q4-no: public static helper, no arguments, returns a generic option list |
| 3 | plg_task_checkfiles -> com_scheduler | 9 | plugins/task/checkfiles/src/Extension/Checkfiles.php:34 | trait | `joomla\component\scheduler\administrator\traits\taskplugintrait` | model (algorithm) | Q3: trait of the scheduler component mixed into the plugin class; the plugin is bound to the upstream implementation model by composition (inheritance/trait rule below); model/functional border |
| 4 | plg_finder_categories -> com_finder | 13 | plugins/finder/categories/src/Extension/Categories.php:315 | static | `joomla\component\finder\administrator\indexer\indexer` | contract (name) | Q4-no: public constant passed as a primitive instruction key into the indexer adapter API |
| 5 | plg_system_guidedtours -> com_guidedtours | 11 | plugins/system/guidedtours/src/Extension/GuidedTours.php:47 | static | `joomla\component\guidedtours\administrator\extension\guidedtourscomponent` | model (meaning) | Q3: plugin maps the component's internal step-type codes (STEP_NEXT, STEP_REDIRECT, STEP_INTERACTIVE) to its own labels: knowledge of the upstream domain model values |
| 6 | plg_content_confirmconsent -> com_content | 3 | plugins/content/confirmconsent/src/Field/ConsentBoxField.php:19 | import | `joomla\component\content\site\helper\routehelper` | contract (name/type) | Q4-no: public static route builder called with primitives |
| 7 | plg_content_joomla -> com_workflow | 5 | plugins/content/joomla/src/Extension/Joomla.php:832 | new | `joomla\component\workflow\administrator\table\workflowtable` | model (type) | Q3: instantiates the workflow component's Table (active record over its operational table) and loads a row: reads the upstream internal model; Table classes are publicly instantiable, so not intrusive |
| 8 | com_categories -> com_content | 5 | administrator/components/com_categories/tmpl/categories/modal.php:20 | import | `joomla\component\content\site\helper\routehelper` | contract (name/type) | Q4-no: public static route builder called with primitives |
| 9 | plg_actionlog_joomla -> com_actionlogs | 6 | plugins/actionlog/joomla/src/Extension/Joomla.php:40 | inherit | `joomla\component\actionlogs\administrator\plugin\actionlogplugin` | model (algorithm) | Q3: extends the actionlogs component's base plugin class (inheritance/trait rule below); model/functional border |
| 10 | plg_task_deleteactionlogs -> com_scheduler | 7 | plugins/task/deleteactionlogs/src/Extension/DeleteActionLogs.php:78 | type | `joomla\component\scheduler\administrator\event\executetaskevent` | contract (type) | Q4-yes, Q4a encapsulates: ExecuteTaskEvent is a dedicated integration event object between the scheduler and task plugins |
| 11 | site/mod_articles_popular -> com_content | 5 | modules/mod_articles_popular/src/Helper/ArticlesPopularHelper.php:157 | static | `joomla\component\content\site\helper\routehelper` | contract (name/type) | Q4-no: public static route builder called with primitives |
| 12 | plg_content_contact -> com_contact | 2 | plugins/content/contact/src/Extension/Contact.php:17 | import | `joomla\component\contact\site\helper\routehelper` | contract (name/type) | Q4-no: public static route builder called with primitives |
| 13 | plg_content_fields -> com_fields | 5 | plugins/content/fields/src/Extension/Fields.php:113 | static | `joomla\component\fields\administrator\helper\fieldshelper` | contract (name/type) | Q4-no: public static helper parsing a context string, primitives in, array out |
| 14 | com_content -> com_categories | 4 | components/com_content/src/Helper/AssociationHelper.php:28 | inherit | `joomla\component\categories\administrator\helper\categoryassociationhelper` | model (algorithm) | Q3: extends the categories component's association helper class (inheritance/trait rule below); model/functional border |
| 15 | plg_content_pagenavigation -> com_content | 3 | plugins/content/pagenavigation/src/Extension/PageNavigation.php:233 | static | `joomla\component\content\site\helper\routehelper` | contract (name/type) | Q4-no: public static route builder called with primitives |
| 16 | com_privacy -> com_fields | 3 | administrator/components/com_privacy/src/Plugin/PrivacyPlugin.php:152 | static | `joomla\component\fields\administrator\helper\fieldshelper` | model (type) | Q3: receives the fields component's field records and reads $field->value / other properties: upstream internal model objects cross the boundary (stamp coupling) |
| 17 | plg_fields_calendar -> com_fields | 2 | plugins/fields/calendar/src/Extension/Calendar.php:14 | import | `joomla\component\fields\administrator\plugin\fieldsplugin` | model (algorithm) | Q3: the import is used only to extend the fields component's base plugin class (inheritance/trait rule below); model/functional border |
| 18 | plg_task_sessiongc -> com_scheduler | 6 | plugins/task/sessiongc/src/Extension/SessionGC.php:32 | trait | `joomla\component\scheduler\administrator\traits\taskplugintrait` | model (algorithm) | Q3: trait of the scheduler component mixed into the plugin class (inheritance/trait rule below); model/functional border |
| 19 | plg_task_privacyconsent -> com_messages | 1 | plugins/task/privacyconsent/src/Extension/PrivacyConsent.php:23 | import | `joomla\component\messages\administrator\model\messagemodel` | contract (name/type) | Q4-no: the imported model type is used to call notifySuperUsers(subject, body) with primitives on a component booted through the container; no upstream data model crosses the boundary |
| 20 | com_categories -> com_fields | 4 | api/components/com_categories/src/View/Categories/JsonapiView.php:126 | static | `joomla\component\fields\administrator\helper\fieldshelper` | model (type) | Q3: receives the fields component's field records and reads $field->name: upstream internal model objects cross the boundary |

## Snippets

### 1. plg_user_terms -> com_content: contract

`plugins/user/terms/src/Field/TermsField.php`

```php
17: use Joomla\Component\Content\Site\Helper\RouteHelper;
101:                 $article->link = RouteHelper::getArticleRoute(
108:                 $article->link = RouteHelper::getArticleRoute($slug, $article->catid, $article->language);
```

### 2. plg_fields_usergrouplist -> com_users: contract

`plugins/fields/usergrouplist/tmpl/usergrouplist.php`

```php
13: use Joomla\Component\Users\Administrator\Helper\UsersHelper;
23: $groups = UsersHelper::getGroups();
```

### 3. plg_task_checkfiles -> com_scheduler: model

`plugins/task/checkfiles/src/Extension/Checkfiles.php`

```php
33: {
34:     use TaskPluginTrait;
35: 
36:     /**
```

### 4. plg_finder_categories -> com_finder: contract

`plugins/finder/categories/src/Extension/Categories.php`

```php
314:         $item->addInstruction(Indexer::META_CONTEXT, 'link');
315:         $item->addInstruction(Indexer::META_CONTEXT, 'metakey');
316:         $item->addInstruction(Indexer::META_CONTEXT, 'metadesc');
317:         $item->addInstruction(Indexer::META_CONTEXT, 'metaauthor');
```

### 5. plg_system_guidedtours -> com_guidedtours: model

`plugins/system/guidedtours/src/Extension/GuidedTours.php`

```php
46:     protected $stepType = [
47:         GuidedtoursComponent::STEP_NEXT        => 'next',
48:         GuidedtoursComponent::STEP_REDIRECT    => 'redirect',
49:         GuidedtoursComponent::STEP_INTERACTIVE => 'interactive',
```

### 6. plg_content_confirmconsent -> com_content: contract

`plugins/content/confirmconsent/src/Field/ConsentBoxField.php`

```php
19: use Joomla\Component\Content\Site\Helper\RouteHelper;
271:                 RouteHelper::getArticleRoute(
284:                 RouteHelper::getArticleRoute(
```

### 7. plg_content_joomla -> com_workflow: model

`plugins/content/joomla/src/Extension/Joomla.php`

```php
831: 
832:         $workflow = new WorkflowTable($this->getDatabase());
833: 
834:         $workflow->load($table->workflow_id);
```

### 8. com_categories -> com_content: contract

`administrator/components/com_categories/tmpl/categories/modal.php`

```php
20: use Joomla\Component\Content\Site\Helper\RouteHelper;
99:                         $link     = RouteHelper::getCategoryRoute($item->id, $item->language);
117:                                 <a href="javascript:void(0)" <?php echo $attribs; ?> onclick="if (window.parent && !window.parent.JoomlaExpectingPostMessage) window.parent.<?php echo $this->escape($fu
```

### 9. plg_actionlog_joomla -> com_actionlogs: model

`plugins/actionlog/joomla/src/Extension/Joomla.php`

```php
39:  */
40: final class Joomla extends ActionLogPlugin implements SubscriberInterface
41: {
42:     use DatabaseAwareTrait;
```

### 10. plg_task_deleteactionlogs -> com_scheduler: contract

`plugins/task/deleteactionlogs/src/Extension/DeleteActionLogs.php`

```php
77:      */
78:     private function deleteLogs(ExecuteTaskEvent $event): int
79:     {
80:         $daysToDeleteAfter = (int) $event->getArgument('params')->logDeletePeriod ?? 0;
```

### 11. site/mod_articles_popular -> com_content: contract

`modules/mod_articles_popular/src/Helper/ArticlesPopularHelper.php`

```php
156:             // We know that user has the privilege to view the article
157:             $item->link = Route::_(RouteHelper::getArticleRoute($item->slug, $item->catid, $item->language));
158:         } else {
159:             $item->link = Route::_('index.php?option=com_users&view=login');
```

### 12. plg_content_contact -> com_contact: contract

`plugins/content/contact/src/Extension/Contact.php`

```php
17: use Joomla\Component\Contact\Site\Helper\RouteHelper;
95:             $row->contact_link = Route::_(RouteHelper::getContactRoute($contact->contactid . ':' . $contact->alias, $contact->catid));
```

### 13. plg_content_fields -> com_fields: contract

`plugins/content/fields/src/Extension/Fields.php`

```php
112: 
113:         $parts = FieldsHelper::extract($context);
114: 
115:         if (!$parts || \count($parts) < 2) {
```

### 14. com_content -> com_categories: model

`components/com_content/src/Helper/AssociationHelper.php`

```php
27:  */
28: abstract class AssociationHelper extends CategoryAssociationHelper
29: {
30:     /**
```

### 15. plg_content_pagenavigation -> com_content: contract

`plugins/content/pagenavigation/src/Extension/PageNavigation.php`

```php
232:                 $row->prev_label = ($this->params->get('display', 0) == 0) ? $lang->_('JPREV') : $row->prev->title;
233:                 $row->prev       = RouteHelper::getArticleRoute($row->prev->slug, $row->prev->catid, $row->prev->language);
234:             } else {
235:                 $row->prev_label = '';
```

### 16. com_privacy -> com_fields: model

`administrator/components/com_privacy/src/Plugin/PrivacyPlugin.php`

```php
151:             // Get item's fields, also preparing their value property for manual display
152:             $fields = FieldsHelper::getFields($parts[0] . '.' . $parts[1], $item);
153: 
154:             foreach ($fields as $field) {
```

### 17. plg_fields_calendar -> com_fields: model

`plugins/fields/calendar/src/Extension/Calendar.php`

```php
14: use Joomla\Component\Fields\Administrator\Plugin\FieldsPlugin;
26: final class Calendar extends FieldsPlugin implements SubscriberInterface
```

### 18. plg_task_sessiongc -> com_scheduler: model

`plugins/task/sessiongc/src/Extension/SessionGC.php`

```php
31: {
32:     use TaskPluginTrait;
33: 
34:     /**
```

### 19. plg_task_privacyconsent -> com_messages: contract

`plugins/task/privacyconsent/src/Extension/PrivacyConsent.php`

```php
23: use Joomla\Component\Messages\Administrator\Model\MessageModel;
236:         $messageModel = $this->getApplication()->bootComponent('com_messages')->getMVCFactory()->createModel('Message', 'Administrator');
253:             $messageModel->notifySuperUsers(
```

### 20. com_categories -> com_fields: model

`api/components/com_categories/src/View/Categories/JsonapiView.php`

```php
125:     {
126:         foreach (FieldsHelper::getFields('com_content.categories') as $field) {
127:             $this->fieldsToRenderItem[] = $field->name;
128:         }
```

## Result

contract 11, model 9, functional 0, intrusive 0; ISI = 11/20 = 0.55; verified_share 0.0.
