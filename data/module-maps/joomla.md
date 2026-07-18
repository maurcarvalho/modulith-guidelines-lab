# Module map: joomla/joomla-cms

- Clone URL: https://github.com/joomla/joomla-cms.git
- Pinned SHA: 32122f5d747dcf485e6c4e944a426f18b44e1fc9
- Clone date: 2026-07-17
- Group: B (extension-based CMS; claimed mechanism: extensions = components / modules / plugins)
- Frozen at SCREENING (Phase 2, blind rule respected: no dependency graph, no CCI value, no ISI)

## Chosen method

`explicit-config` (playbook §2 top priority). Joomla's ground-truth boundary artifact
is the per-extension XML manifest (`<extension type="...">`): 242 manifest-declared
extensions found in-tree at HEAD (`grep -rl '<extension' --include='*.xml'` over the
extension directories). The manifest declares the extension's identity, type, owned
folders, media, and PSR-4 namespace (`<namespace path="src">Joomla\Component\Content</namespace>`).
Manifests declare UNITS, not dependency edges: `edges_declared` will be
`n/c no-declared-graph` in Phase 3 unless `<dependencies>`-like data emerges (Joomla
manifests have no cross-extension dependency field; nothing prevents an extension
from referencing another's classes).

## Module identity rules (recorded decisions)

1. **Component = one module across client applications.** A component `com_x` is ONE
   extension whose single manifest (in `administrator/components/com_x/x.xml`) owns
   its site (`components/com_x`), administrator (`administrator/components/com_x`),
   and web-services (`api/components/com_x`) folders, plus its frontend source in
   `build/media_source/com_x`. 36 components.
2. **Site and administrator display modules are distinct extensions** (Joomla installs
   them under different client IDs, each with its own manifest): named `site/mod_x`
   (25) and `admin/mod_x` (24). Name collisions (`mod_custom`, `mod_feed`,
   `mod_stats`, ...) are therefore disambiguated by prefix.
3. **Plugins** are one module each, named `plg_<group>_<name>`: 155 across 25 groups
   (`plugins/<group>/<name>/**` + `build/media_source/plg_<group>_<name>/**` where
   present).
4. **Templates**: only the two real themes count (`site/cassiopeia`, `admin/atum`);
   `templates/system` and `administrator/templates/system` are framework fallback
   scaffolding and stay in the residual.
5. Frontend source lives in `build/media_source/<extension>/**` (SCSS/ES modules
   compiled into `media/`, which is NOT committed); it is attached to the owning
   extension. `build/**` outside `media_source` is packaging tooling, excluded.

Total named modules: **242** (36 components + 25 site modules + 24 admin modules +
155 plugins + 2 templates). Full name -> glob list in `data/module-maps/joomla.json`.

## Residual

`joomla-framework-core` (residual, does not count toward the 3-named minimum):
`libraries/src/**` (the Joomla\CMS framework, 963 files: MVC, application, DI,
events, HTML services), `libraries/*.php` (loader, namespacemap), `layouts/**`
(shared JLayout render layouts, 158 files), `includes/**`, `administrator/includes`,
`api/includes`, `cli/**`, `installation/**` (the bundled installer app),
`administrator/manifests/**` (package/file/library manifests for core packaging),
`templates/system`, `administrator/templates/system`, root front controllers, and
`build/media_source/{system,legacy,vendor,templates,layouts,mailto,cache}`.

**module_map_coverage = 0.652** (2,850 of 4,374 application-scope files under named
module globs). The large residual is dominated by `libraries/src` (the shared
framework core every extension imports); metrics touching the residual describe the
framework remainder, not a designed module.

## Exclusions (canonical list, reused by LOC, graph, CCI)

`.git`, `.github`, `node_modules`, `tests/`, `images/` (site media samples),
`cache/`, `tmp/`, `administrator/cache`, `administrator/logs`, all locale dirs
(`language/`, `administrator/language/`, `installation/language/`, `api/language/`:
INI locale data, 30.6k lines), vendored third-party `libraries/php-encryption` and
`libraries/phpass` (composer `libraries/vendor` is NOT committed), `build/**` except
`build/media_source/**`.

## LOC scope decision

`loc_application = 340,135`: PHP 236,165 + XML 47,957 (manifests + form/field
definitions, functional artifacts in Joomla's architecture; logged as an inclusion
decision) + SQL 5,990 (install/update schemas) + Vue 3,064 + JS 1,639 + SCSS 439 +
HTML 118 inside the deployable, plus `build/media_source` frontend source
(JS 32,122 + SCSS 11,377 + CSS 1,248 + HTML 16). JSON (lockfiles/config), YAML,
Markdown, SVG, INI locales excluded as data/config assets.
`loc_total = 421,397` (repo-wide minus vendored, cloc 2.10 SUM).

## Bot / service accounts (Amendment 2 audit)

- `joomla-translation-bot <87496051+joomla-translation-bot@users.noreply.github.com>`
  (82 non-merge commits in 24 months). No dependabot/renovate-authored commits found
  in the window despite `renovate.json` being present (Renovate PRs land squashed but
  none authored by the bot identity appeared in the window).

## Merge convention

`squash`: 1,180 of 1,397 non-merge commits in 24 months carry a `(#NNNN)` squash
suffix; only 59 `Merge pull request` commits, and the other 147 merge commits are
release-branch upmerges (`5.3-dev` -> `5.4-dev`), not PR landings.

## Known invisible channels (to COUNT in Phase 3, not merged into graph edges)

- Plugin event dispatch (`$this->getDispatcher()->dispatch()` / `Event` subscribers):
  plugins couple to components exclusively through string-named events.
- DI container service providers (`services/provider.php` per extension) and
  `Factory::getApplication()->bootComponent('com_x')` string-based component boot.
- `JLoader`/namespace-map runtime autoloading; `HTMLHelper::_('...')` string service
  lookups; form XML `addfieldprefix`/`type` string class references.
- Database cross-extension table access (`#__content` etc. from other extensions).

## Notes for Phase 3

- Module count 242 > 200: the giant-repo sampling rule triggers (10 most central +
  10 random). Composition skew for stratification: 155/242 are plugins, many tiny
  (single PHP class); stratify the random draw by extension type.
- Boundary enforcement: none found at screening (phpstan level 0 with no boundary
  rules; ruleset.xml = PHPCS style; no deptrac; nothing prevents cross-extension
  class references). deptrac config would have to be written BY US from this map.
