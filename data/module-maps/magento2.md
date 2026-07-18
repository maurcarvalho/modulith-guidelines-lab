# Module map: magento/magento2

- Repo: magento/magento2
- Clone URL: https://github.com/magento/magento2.git
- Pinned SHA: 515d3dd3f21d961885d965a4dbea36c818ef0779
- Clone date: 2026-07-17
- Evaluator agent: php-modularity-evaluator (Phase 2 screening, group B)
- Protocol state: lab tree at screening time (EVALUATION-PROTOCOL.md + MEASUREMENT_PLAYBOOK.md as of 2026-07-17)
- Frozen at screening (blind rule respected: no Study B metric computed; no
  dependency graph, no co-change, no ISI; module.xml `<sequence>` and per-module
  composer.json `require` fields NOT extracted at screening, only module identity)

## Chosen method

Explicit boundary config (playbook §2 priority 1). Magento's own boundary
mechanism is the module: every directory under `app/code/Magento/` carries
`registration.php` (registers the component with `ComponentRegistrar`),
`etc/module.xml` (declares the module identity `Magento_<Name>` plus a load-order
`<sequence>`), and a per-module `composer.json` whose `require` lists the
`magento/module-*` packages it depends on. This matches the repos.json
ground-truth claim ("app/code and vendor: etc/module.xml + composer.json per
module"). The map is derived MECHANICALLY, not hand-enumerated: list
`app/code/Magento/*` directories, parse each `etc/module.xml` for the declared
name (Python `xml.etree`), key the map by that name. All 222 declared names are
1:1 with their directory names; all 222 directories carry `registration.php`,
`etc/module.xml`, and `composer.json`. Command sequence in
`data/raw/magento2/commands.sh`.

## Where the modules live at HEAD (repo vs vendored distribution)

At the pinned SHA the modules live IN-REPO at `app/code/Magento/*` (222
directories). The repo's `vendor/` is not committed (only `composer.json` +
lock). The root `composer.json` (`magento/magento2ce`, type `project`) carries a
`replace` map with 241 entries, 222 of them `magento/module-*`: the repo IS the
canonical source of every module, and the familiar composer-vendored layout
(`vendor/magento/module-*`) exists only in downstream installs built from the
split package mirrors. Measurement therefore targets `app/code/Magento/*`
directly; nothing module-shaped is hidden in `vendor/`.

## Module list

- Named modules: **222**, keyed by the `etc/module.xml` identity
  (`Magento_Catalog`, `Magento_Sales`, ...), one glob each:
  `app/code/Magento/<Dir>/**`. Machine-readable full list:
  `data/module-maps/magento2.json`.
- Zero exclusions among the 222: no test-only modules and no
  uninstallable modules under `app/code` at this SHA (contrast with Odoo).
  GraphQl companion modules (`*GraphQl`, 40 dirs) and ImportExport/Admin
  companions are real installable modules and stay named; Phase 3 sampling
  should stratify them (composition skew).
- The >= 3 named DOMAIN modules gate is satisfied overwhelmingly (Catalog,
  Sales, Checkout, Customer, Cms, Inventory(CatalogInventory), Payment,
  Shipping, Quote, ...).
- Module count 222 > 200: the giant-repo sampling rule (protocol step 10)
  TRIGGERS at measurement phase (10 most central + 10 random, stratified).

## Residual module

`magento-platform` (marked `residual`, does not count toward the 3-named
minimum): everything mapped that is not a named module, dominated by
`lib/internal/**` (2,948 files: the `magento/framework` package, i.e. the
Magento Framework: DI/ObjectManager, App, ORM-ish resource layer), plus
`app/design/**` (472 files, bundled themes), `setup/**` (327 files, installer
app in the same deployable), `lib/web/**` remainder (237 files, first-party
`mage` JS + css/fonts after vendored-lib exclusion), `pub/**`, `app/etc/**`,
`bin/**`, `phpserver/**`, root files. It is shared framework/platform
infrastructure, not a designed domain module.

- module_map_coverage = files in named modules / all mapped files
  = 16,371 / 20,424 = **0.8016** (git-tracked files after exclusions)

## Exclusions (canonical list, one consumer JSON)

- `vendor/**`, `generated/**`, `var/**`, `node_modules/**` (vendored/generated;
  vendor and generated are effectively empty stubs in-repo)
- `.github/**` (CI plumbing)
- `dev/**` (test frameworks, static/integration/functional test suites, tools)
- `**/Test/**` (per-module unit/integration test trees; tests policy: excluded
  from LOC and from cross-module edge extraction. Per protocol step 7,
  module-owned test files DO count as module files for CCI; the CCI consumer
  relaxes only the `**/Test/**` glob. Logged deviation, single point.)
- `**/i18n/**` and `app/i18n/**` (locale CSV packs)
- `setup/performance-toolkit/**` (benchmark fixtures)
- `lib/web/{jquery,prototype,requirejs,knockoutjs,fotorama,chartjs,hugerte,
  scriptaculous,js-cookie,js-storage,magnifier}/**`, `lib/web/legacy-build.min.js`,
  `lib/web/matchMedia.js` (vendored third-party frontend libraries committed
  in-tree)

## LOC (canonical cloc 2.10 invocations, --fullpath --not-match-d)

- loc_total (repo minus vendored/generated only): **2,683,010** code lines
  across 39,555 files (PHP 1,960,173; XML 353,913; JS 113,762; CSV 62,519;
  LESS 60,459; ...)
- loc_application (also minus dev/, Test/, i18n/, performance-toolkit,
  .github; summing source languages only: PHP, XML, JavaScript, LESS, HTML,
  XSD, CSS, GraphQL, XHTML; CSV/JSON/Markdown/Text/SVG/INI excluded as data):
  **1,107,132** (PHP 809,326; XML 94,853; JS 87,764; LESS 60,324; HTML 28,184;
  XSD 12,552; CSS 10,637; GraphQL 3,450; XHTML 42). XML is included as source
  because in Magento the XML files ARE application wiring (di.xml, layout,
  webapi, events); PHP alone (809k) clears the 50k gate 16x over regardless.

## Bot / service-account audit (Amendment 2)

- Standard bot pattern over 24-month authors: **0 matches** among non-merge
  commits.
- `magento-devops-queue-mgr-svc <139211740+...@users.noreply.github.com>`:
  452 commits in 24 months, ALL merge commits (delivery-queue automation);
  excluded from every CCI window by the no-merges filter already, logged here
  as a service account.
- `engcom-*` accounts (engcom-Dash 140, engcom-Charlie 60, engcom-Hotel 16,
  grp-engcom-vendorworker-November 5): Adobe Community Engineering
  vendor-worker GROUP accounts operated by humans processing community PRs;
  judged human-authored change, NOT excluded. Even if excluded, the activity
  gate holds (7,564 - 226 >> 200).

## Merge convention

merge-commit. 24-month window: 6,319 merge commits vs 7,564 non-merge (45.5%
merge density); 625 `Merge pull request #...` subjects plus thousands of
internal delivery merges (`Merge branch '2.4-develop' ...`); only 16 non-merge
subjects end in `(#NNNN)` (squash signature absent).

## Guarded-edge / channel notes for Phase 3 (named, not counted: blind rule)

Known invisible channels to quantify at measurement: `etc/di.xml` type
preferences/plugins (interception) including cross-module plugin targets;
`etc/events.xml` observers; layout XML cross-module block references;
webapi.xml routes; GraphQL schema stitching; `::class` and string class refs in
XML config. Soft vs hard dependencies (module.xml `<sequence>` = load order
only, composer `require` = hard) map onto the guarded-violation annotation.
