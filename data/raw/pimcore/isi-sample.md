# ISI sample: pimcore/pimcore

- Clone URL: https://github.com/pimcore/pimcore.git
- Pinned SHA: 8c45ef1975025a63565cd4766ce259d0301581dd
- Clone date: 2026-07-17
- Sampling: two-stage per protocol step 9. 20 draws of a module pair with probability
  proportional to cross-module reference-site weight (with replacement), then one
  uniform-random site within the pair (deduped). Frame: 1,701 cross-module syntax-tree
  reference sites (data/raw/pimcore/sites.json; the mapped scope holds no test files).
  Seed 20261118, scripts/pimcore_isi_sample.py; drawn sites in
  data/raw/pimcore/isi_candidates.json.
- Classification: decision tree of analysis/ISI_Classification_Rulebook.md Section 2,
  with the Section 4 shared-utility convention. LLM first pass, no researcher
  verification (verified_share 0.0); provisional by construction.
- Repo-specific reading of Q1, logged: a target class carrying the repository's own
  class-level `@internal` docblock is an element not intended for integration, so the
  site is intrusive (first matching branch wins, before the utility convention). The
  column "Alt" gives the level the tree returns when the marker is ignored
  (sensitivity only, never the recorded value).
- Result: ISI = 9/20 = 0.45. Levels: contract 9, model 4, functional 0, intrusive 7.
  Utility-convention sites: 4 (#4, #11, #15, #16).
  Sensitivity with the `@internal` marker ignored: contract 14, model 6, ISI 0.70.
- Sampling texture: 17 of 20 draws are CoreBundle -> core and 19 of 20 end in the
  residual `core` (lib/ + models/), which holds 98.9% of the frame weight. The value
  describes how the bundles consume the unpartitioned remainder, not bundle-to-bundle
  integration.

| # | Edge | Site | Target | Surface | Level | Alt | Reasoning |
|---|------|------|--------|---------|-------|-----|-----------|
| 1 | SeoBundle -> core | bundles/SeoBundle/src/Sitemap/Element/AbstractElementGenerator.php:78 | `Pimcore\Model\Element\ElementInterface` | public | model | model | Q3: method signature typed on the core domain model (element hierarchy). |
| 2 | CoreBundle -> core | bundles/CoreBundle/src/Command/Definition/Import/ClassCommand.php:54 | `Pimcore\Model\ModelInterface` | public | model | model | Q3: return type is the core model base type; the command loads a ClassDefinition entity. |
| 3 | CoreBundle -> InstallBundle | bundles/CoreBundle/src/DependencyInjection/PimcoreCoreExtension.php:20 | `Pimcore\Bundle\InstallBundle\Installer` | @internal | intrusive | contract | Q1: `Installer` is `@internal`; the extension reads `Installer::NEEDS_INSTALL_MARKER` (line 350). Marker ignored: a named constant, contract. |
| 4 | CoreBundle -> core | bundles/CoreBundle/src/EventListener/Frontend/ElementListener.php:21 | `Pimcore\Http\RequestHelper` | public | contract | contract | Section 4: domain-free HTTP request helper injected as a service. |
| 5 | CoreBundle -> core | bundles/CoreBundle/src/EventListener/Traits/ResponseInjectionTrait.php:29 | `Pimcore\Http\ResponseHelper` | @internal | intrusive | contract | Q1: `ResponseHelper` is `@internal`. Marker ignored: domain-free helper (`isHtmlResponse`), contract. |
| 6 | CoreBundle -> core | bundles/CoreBundle/src/DependencyInjection/Compiler/ImageAdapterAliasPass.php:34 | `Pimcore\Image\AdapterInterface` | public | contract | contract | Q4: the adapter port's name used as a service id in a compiler pass; connascence of name. |
| 7 | CoreBundle -> core | bundles/CoreBundle/src/Command/Asset/AddToUpdateTaskQueueCommand.php:76 | `Pimcore\Model\Asset\Folder` | public | model | model | Q3: `instanceof` on a core domain entity, then its path feeds a query condition. |
| 8 | CoreBundle -> core | bundles/CoreBundle/src/Migrations/Version20231127124738.php:24 | `Pimcore\DataObject\ClassBuilder\PHPFieldCollectionClassDumperInterface` | public | contract | contract | Q4: published service port fetched from the container by interface name. |
| 9 | CoreBundle -> core | bundles/CoreBundle/src/Command/Asset/GenerateChecksumCommand.php:18 | `Pimcore\Console\AbstractCommand` | public | contract | contract | Q1-Q3 no: console base class designed for extension, carries io helpers and no business rule; Q4 plain public surface. |
| 10 | CoreBundle -> core | bundles/CoreBundle/src/EventListener/Frontend/FullPageCacheListener.php:125 | `Pimcore\Http\Request\Resolver\PimcoreContextResolver` | public | contract | contract | Q4: public constant `CONTEXT_DEFAULT` passed as a primitive; connascence of name. |
| 11 | CoreBundle -> core | bundles/CoreBundle/src/Migrations/Version20260623090000.php:52 | `Pimcore\Cache` | public | contract | contract | Section 4: cache helper called with primitive tag names. |
| 12 | SeoBundle -> core | bundles/SeoBundle/src/Redirect/Csv.php:130 | `Pimcore\Tool\Admin` | @internal | intrusive | contract | Q1: `Tool\Admin` is `@internal`. Marker ignored: domain-free CSV dialect helper, contract. |
| 13 | CoreBundle -> core | bundles/CoreBundle/src/Command/Migrate/ThumbnailsFolderStructureCommand.php:19 | `Pimcore\Tool\Storage` | @internal | intrusive | contract | Q1: `Tool\Storage` is `@internal`. Marker ignored: storage-locator helper keyed by a string, contract. |
| 14 | CoreBundle -> core | bundles/CoreBundle/src/DependencyInjection/Configuration.php:1749 | `Pimcore\Workflow\EventSubscriber\NotificationSubscriber` | @internal | intrusive | model | Q1: the config tree takes its allowed channel and mail-type values from an `@internal` subscriber's constants. Marker ignored: shared vocabulary, model (connascence of meaning). |
| 15 | CoreBundle -> core | bundles/CoreBundle/src/EventListener/TranslationDebugListener.php:30 | `Pimcore\Translation\Translator` | public | contract | contract | Section 4: i18n service; the listener calls `setDisableTranslations(true)` with a primitive. |
| 16 | CoreBundle -> core | bundles/CoreBundle/src/Migrations/Version20211103055110.php:48 | `Pimcore\Db` | public | contract | contract | Section 4: `Db::get()` connection accessor. The surrounding migration then runs raw SQL on core tables; the sampled reference is the accessor. |
| 17 | CoreBundle -> core | bundles/CoreBundle/src/Migrations/Version20240813085200.php:57 | `Pimcore\Model\Notification\Dao` | @internal | intrusive | model | Q1: table name read from an `@internal` DAO, then the table's columns are altered. Marker ignored: operational table reflecting the core model, model. |
| 18 | CoreBundle -> core | bundles/CoreBundle/src/Command/OptimizeImageThumbnailsCommand.php:41 | `Pimcore\Tool\Storage` | @internal | intrusive | contract | Q1: same `@internal` helper as #13, distinct site. |
| 19 | SeoBundle -> core | bundles/SeoBundle/src/Sitemap/Element/Filter/PublishedFilter.php:23 | `Pimcore\Model\Element\ElementInterface` | public | model | model | Q3: filter signature typed on the core domain model. |
| 20 | CoreBundle -> core | bundles/CoreBundle/src/EventListener/Frontend/FullPageCacheListener.php:385 | `Pimcore\Event\Cache\FullPage\CacheResponseEvent` | public | contract | contract | Q4/Q4a: dedicated event object (response + cache flag) dispatched for extension; an integration-specific model. |
