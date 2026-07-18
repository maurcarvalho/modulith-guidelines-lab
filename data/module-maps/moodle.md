# Module map: moodle/moodle

- Clone URL: https://github.com/moodle/moodle.git
- Pinned SHA: 23f47c2e4349231defd8cf56935558e41242ea8e
- Clone date: 2026-07-17
- Group: A (claimed mechanism: plugin architecture, ~30 plugin types)
- Evaluator: PHP modularity evaluator (screening mode, Phase 2)
- Frozen at screening (blind: no Study B metrics computed)

## Chosen method

Explicit boundary config (playbook §2 priority 1): `lib/components.json` is the
framework's own component registry, consumed at runtime by `\core\component` for
frankenstyle autoloading. At the pinned SHA it declares 45 plugin types
(name -> directory) and 80 core subsystems (58 with a directory, 22 with `null`).
This is more than the repos.json ground-truth claim ("~30 plugin types"): the claim
is confirmed and exceeded. Plugin identity is per-directory `version.php` (each sets
`$plugin->component` to the frankenstyle name); subplugin types are declared by the
owning plugin's `db/subplugins.json` (modern `subplugintypes` key, path relative to
the plugin; legacy `plugintypes` key, path relative to the webroot). `lib/plugins.json`
additionally registers the standard plugin set per type.

Note on tree layout: at this SHA (5.2dev) Moodle has completed the MDL webroot
restructure; all application code lives under `public/` and root `lib/` holds only
`components.json`, `plugins.json`, behat/bundles support. `composer.json` has
`"extra": {"haspublicdir": true}`.

## Module list (name -> path globs)

468 named modules, generated mechanically (script in data/raw/moodle/commands.sh),
frozen in `data/module-maps/moodle.json`:

- 326 top-level plugins: for each of the 45 plugin-type directories in
  `lib/components.json`, every child directory containing `version.php`.
  Component name = `<plugintype>_<dirname>` (frankenstyle). Largest types:
  block (40), mod (23), qbank (20), repository (21), qtype (18), tool (55 under
  `public/admin/tool`).
- 84 subplugins: enumerated via each plugin's `db/subplugins.json`
  (e.g. `assignsubmission_file` -> `public/mod/assign/submission/file`,
  `quizaccess_seb`, `tiny_*` editor plugins, `factor_*` MFA factors,
  `logstore_*`, `ltiservice_*`, `workshopform_*`, `datafield_*`).
- 58 core subsystems with a declared directory, named `core_<subsystem>`
  (e.g. `core_course` -> `public/course`, `core_grades` -> `public/grade`,
  `core_question` -> `public/question`, `core_ai` -> `public/ai`). The 22
  null-directory subsystems (access, countries, mimetypes, ...) are string/lang
  domains with no code directory and are not path-mappable: excluded from the
  module list, logged here.

Census cross-check: 440 `version.php` files under `public/` excluding
`public/version.php`; minus 22 test fixtures (`tests/fixtures/**` fake plugins)
minus 8 vendored false positives (`public/lib/google2-service/src/*/version.php`
etc., inside third-party locations) = 410 genuine plugin units; all 410 are in the
map (reconciliation script in commands.sh, zero missing).

### Overlap / precedence rule

Plugin-type directories nest inside subsystem directories (e.g. plugintype `tool` =
`public/admin/tool` inside subsystem `admin` = `public/admin`; subplugins nest inside
their owner plugin, `mod_assign` contains `assignsubmission_*`). File-to-module
assignment uses LONGEST-PREFIX-WINS: a file belongs to the most specific matching
module glob. This mirrors `\core\component`'s own resolution order.

## Residual module `core`

`residual: "core"` = everything in scope not under a named module directory:
chiefly `public/lib/**` outside subsystem/plugin dirs (core APIs: accesslib,
datalib, ddl, dml, classes/, ~1,605 app-scope files), `public/pix/**` (icons; the
`pix` subsystem has a null dir), `public/backup/**` outside `backup/util/ui` (the
`backup` subsystem directory in components.json is only `public/backup/util/ui`;
the backup engine itself is residual core by the registry's own definition),
root `admin/cli`, `scripts/`, top-level entry scripts. It is NOT a designed module;
metrics touching it describe the remainder.

- module_map_coverage = 10,625 / 13,383 app-scope files = **0.7939**.

## Exclusions (canonical list, one list for LOC, graph, and CCI)

Frozen in `data/module-maps/moodle.json` `exclude` (133 globs):

1. **Vendored (124 locations)**: extracted mechanically from the 18
   `thirdpartylibs.xml` manifests in the tree (Moodle's own vendored-code registry;
   92 directories + 32 single files, 41,039 files total; largest:
   `public/lib/google2-service` 31,631 files, `public/lib/aws-sdk` 2,876,
   `public/lib/yuilib` 2,028, `lib/bundles/*` frontend bundles).
2. **Tests/fixtures**: `**/tests/**`, `**/test/**`, `**/fixtures/**` (Behat
   `.feature` files live in `tests/behat` and fall under this rule).
3. **Locales**: `**/lang/**` (en strings ship in-tree; other languages via AMOS).
4. **Generated**: `**/amd/build/**` (1,614 compiled JS files), `**/yui/build/**`
   (144), `public/theme/boost/style/*.css` + `public/theme/classic/style/*.css`
   (compiled from SCSS, 50,812 + 48,708 lines, committed build artifacts).
5. `node_modules/**` (not committed; listed defensively).

Tests policy: excluded from LOC and cross-module edges; module-owned test files
still count as module files for CCI per protocol §7 (the CCI consumer applies the
map's module globs without the tests exclusion, per the fixed denominator rule).

## LOC (cloc 2.10, list-file method, commands in data/raw/moodle/commands.sh)

- `loc_total` (repo minus vendored) = **1,942,598** (PHP 1,409,363; JS 139,328;
  Cucumber 128,725; CSS 97,260; XML 39,481; Mustache 33,384; ...).
- `loc_application` (minus tests, fixtures, lang, generated; code languages only:
  PHP, JS, CSS, Mustache, SCSS, TS, HTML, XSLT, sh, Perl; JSON/XML/XSD/SVG/MD/Text
  counted as data assets) = **1,047,305** (PHP 860,509; JS 121,747; Mustache
  33,380; SCSS 16,922; CSS 11,755; TS 1,654).

## Declared graph notes (for Phase 3, not computed here)

- `lib/components.json` + `version.php` census declare module IDENTITY (468 units).
- A PARTIAL declared edge graph exists: 33 plugins set `$plugin->dependencies` in
  `version.php` (enforced by the plugin manager at install/upgrade, not at the
  reference level); subplugin ownership (`db/subplugins.json`) implies
  subplugin -> owner edges. Core subsystems declare no edges. Expect most actual
  edges to be undeclared: high violation counts against the direct declared graph
  are the datum, not an error.
- Known invisible channels to quantify in Phase 3: hook callbacks (`db/hooks.php`),
  legacy lib.php `component_callback`/plugin_functions, events (`db/events.php`
  observers), `get_string` cross-component lang refs, DB install.xml cross-module
  table reads, external functions (`db/services.php`), capability strings. Count
  per protocol; never merge into edges silently.
- Giant-sampling WILL trigger in Phase 3: 468 modules > 200 (protocol step 10),
  even though loc_application (1.05M) is under 3M. Composition skew for the
  stratified draw: 40 block_*, 23 mod_*, 21 repository_*, 20 qbank_*, 18 qtype_*;
  many are small leaf plugins, while core_* subsystems and mod_* carry the mass.

## Boundary enforcement facts (Study A stratification)

- boundary_decl: manifest (`lib/components.json`, per-plugin `version.php`,
  `db/subplugins.json`, `lib/plugins.json`).
- boundary_enforcement: none. No deptrac/phpstan-boundary/psalm config in the tree
  (only vendored PHPStan helper classes inside `public/lib/composer/pcre`).
  `\core\component` resolves components at runtime and the plugin manager checks
  `$plugin->dependencies` at install time, but nothing blocks an undeclared
  cross-component PHP reference at build or CI time.
- boundary_ci_blocking: null (no enforcement). CI (`.github/workflows/push.yml`,
  "Core") runs grunt build-freshness, Jest, and a PHPUnit matrix; no boundary job.

## Bot/service accounts (Amendment 2 audit)

- `AMOS bot <amos@moodle.org>`: 126 non-merge commits in 24 months (automated
  installer language-file sync). Excluded from activity count and from CCI windows.
- Standard Amendment-2 pattern: zero hits (the `users.noreply.github.com` addresses
  in the author list are human GitHub-noreply accounts, not bots; audited).

## Merge convention

merge-commit: 2,726 merge commits among 7,421 total commits in 24 months (36.7%);
integration workflow is upstream integrator merges of `MDL-*` topic branches; zero
`(#NNNN)` squash suffixes in 4,695 recent non-merge subjects. Expect
`per_pr = {"nc": "no-pr-linkage"}` at measurement time (MDL tracker IDs, not PR
numbers, are the linkage; noted for Phase 3).

## Adapter deltas from the paper's metric definitions

None at screening. Phase 3 note: api_boundary_ratio has no repo-wide public-surface
convention (no `@internal` discipline, no Api/ dirs); candidate proxy is the
declared plugin-API surface (`lib.php` callbacks + classes under
`classes/` namespaced `\<component>\...` vs everything else); decide and log at
measurement time or record n/c `no-public-surface-convention`.
