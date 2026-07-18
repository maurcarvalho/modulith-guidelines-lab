# Module map: shopware/shopware

- Clone URL: https://github.com/shopware/shopware.git
- Pinned SHA: c3c746c98dd61c81d43977866d6c3ed77521184c
- Clone date: 2026-07-17
- Group: B (claimed mechanism: modules/bundles, API-first)
- Frozen at screening (Phase 2, blind: no Study B metrics computed)

## Chosen method

Explicit boundary config (playbook §2 priority 1), two tiers, both grounded in
artifacts the project itself maintains:

1. **Bundle tier (4 packages)**: `src/{Core,Administration,Storefront,Elasticsearch}`
   each carry their own `composer.json` (the root `composer.json` `replace` block
   lists all four as `shopware/{core,administration,storefront,elasticsearch}`), and
   the satellite bundles declare `"shopware/core": "*"` in `require`. Inter-bundle
   dependency DIRECTION is additionally declared as forbidden-edge rules in
   `src/Core/DevOps/StaticAnalyze/PHPStan/Rules/RestrictNamespacesRule.php` (PHPat,
   archunit-style): Core must not depend on Administration/Storefront/Elasticsearch;
   Administration not on Elasticsearch/Storefront; Elasticsearch not on
   Administration/Storefront; Storefront not on Administration/Elasticsearch.
2. **Core domain tier**: each first-level Core domain is a REGISTERED SYMFONY BUNDLE
   in its own right: `config/bundles.php` registers `Shopware\Core\Framework\Framework`,
   `Core\System\System`, `Core\Content\Content`, `Core\Checkout\Checkout`,
   `Core\DevOps\DevOps`, `Core\Maintenance\Maintenance`, `Core\Service\Service`,
   `Core\Profiling\Profiling` as separate bundle classes in the single kernel,
   alongside Administration, Storefront, Elasticsearch. `Core\Installer` has its own
   kernel (`src/Core/Installer/InstallerKernel.php`) for the web installer shipped in
   the same repo.

The ground-truth artifact from repos.json ("src/Core/* (Checkout, Content, Framework,
System)") was found exactly as claimed, and is finer than the 4-package tier, so the
frozen map uses the two-tier union: 3 satellite bundles + 9 Core domain bundles = 12
named modules.

Note on a third declaration channel NOT used for the path map: every PHP class
carries a `#[Package('...')]` attribute (`src/Core/Framework/Log/Package.php`)
naming one of 13 team-ownership domains (inventory, checkout, after-sales,
framework, data-services, innovation, discovery, b2b, fundamentals@*,
saas-infrastructure); presence is enforced by the PHPStan `PackageAnnotationRule`.
These domains CROSS-CUT the directory structure (ownership labels, not path
partitions), so they cannot serve a path-glob map; logged here as a boundary-adjacent
practice and a candidate covariate for the measurement phase.

## Module list (name -> path globs)

12 named modules:

| Module | Globs | Source files (screening count) |
|---|---|---|
| Administration | src/Administration/** | 3617 |
| Storefront | src/Storefront/** | 1116 |
| Elasticsearch | src/Elasticsearch/** | 124 |
| Core.Framework | src/Core/Framework/** | 1974 |
| Core.Content | src/Core/Content/** | 1218 |
| Core.Checkout | src/Core/Checkout/** | 919 |
| Core.System | src/Core/System/** | 600 |
| Core.DevOps | src/Core/DevOps/** | 113 |
| Core.Service | src/Core/Service/** | 58 |
| Core.Installer | src/Core/Installer/** | 42 |
| Core.Maintenance | src/Core/Maintenance/** | 34 |
| Core.Profiling | src/Core/Profiling/** | 26 |

Residual module `core-shared`: `src/Core/Migration/**` (1025 versioned DB migration
files, inherently cross-domain) plus the 7 Core root files (`src/Core/*.php`:
Kernel.php, Defaults.php, PlatformRequest.php, SalesChannelRequest.php, locales.php,
TestBootstrap.php, TestBootstrapper.php). The residual is a remainder, not a
designed module; metrics involving it describe the remainder.

- module_map_coverage = 9841 / 10873 mapped source files = **0.9051**.
- Frontend scope: the Administration Vue/JS application
  (`src/Administration/Resources/app/administration`) and the Storefront JS/Twig
  app live INSIDE their bundle globs and count toward those modules and toward
  loc_application (compiled into the same deployable).
- `src/Core/Framework/Demodata` excluded (demo-data generator, fixture-generation
  tooling; logged, small).

## Exclusions (canonical list, reused by LOC / graph / CCI)

See `data/module-maps/shopware.json` "exclude": vendor, node_modules, dist, public,
var, tests/ (root), any `Test`/`Tests`/`test`/`tests` directory, `__tests__`,
`__snapshots__`, `*.spec.{js,ts,mjs}` / `*.test.{js,ts,mjs}` files, `snippet`
directories (locale JSON), `fixtures`/`_fixtures`, `Demodata`, plus non-source
repo-root content (changelog/, adr/, coding-guidelines/, delivery-process/) which
falls outside `src/` anyway. Tests policy: excluded from LOC and static graph;
module-owned test files re-enter for CCI per protocol step 7 (co-change is
co-change).

## Boundary enforcement facts (stratification)

- boundary_decl: PHPat forbidden-edge rules + per-bundle composer.json + Symfony
  bundle registration (recorded as `other` in the closed enum; PHPat is the PHP
  analogue of archunit).
- boundary_enforcement: dedicated-tool (PHPat runs as a PHPStan extension;
  `composer run phpstan` in `.github/workflows/php.yml` job `phpstan`).
- boundary_ci_blocking: true (`php.yml` gate job lists `phpstan` among required
  checks; skips allowed only for markdown-only changes). Additional boundary-adjacent
  blocking checks: `PackageAnnotationRule` (every class must carry `#[Package]`),
  `InternalClassRule`/`InternalMethodRule` (`@internal` public-surface convention),
  ShipMonk composer-dependency-analyser (`composer dependency-analyzer` CI step,
  root-level manifest hygiene).

Scope caveat: the PHPat rules declare edges only among the 4 bundle-tier packages;
Core's 9 internal domain bundles have no declared inter-domain edge rules (expect
partial declared graph at measurement time).

## Bot / service accounts (Amendment 2 audit)

Pattern-matched in 24-month window: shopware-octo-sts-app[bot],
shopware-octo-sts-app-2[bot], octo-sts[bot], dependabot[bot],
devin-ai-integration[bot], github-actions[bot]. No non-pattern service accounts
found (author-list audit; "Sayakci" is a human surname, not a CI account).

## Known invisible channels (for the measurement phase, named not measured here)

Symfony DI container wiring via per-module `DependencyInjection/` XML/PHP config;
Symfony event dispatcher (cross-module subscribers); Shopware Flow/Webhook/App
system hooks; DAL entity definitions referenced by string entity names; Twig
template inheritance across bundles (Storefront overrides); Administration module
registration via string identifiers in the Vue app.

## Measurement-phase annotations (Phase 3, 2026-07-18; frozen map unchanged)

- Graph scope: the static graph is PHP-only (6,401 files under the frozen globs);
  the Administration Vue app and Storefront JS/Twig inside the bundle globs count
  toward loc_application but exchange no PHP namespace references (Admin<->Core
  coupling is HTTP-API, invisible to the static scan; logged as caveat).
- Two-tier violation annotation: the declared graph has 3 direct edges (satellite
  -> Core, from per-bundle composer requires = complement of the 4 PHPat rules).
  Actual graph: 84 edges. 21 covered by the declared satellite->Core edges;
  8 edges violate the EXPLICIT bundle-tier prohibition (20 sites, all inspected:
  Core.Framework->Storefront/Administration/Elasticsearch, Core.DevOps->
  Storefront/Elasticsearch, Core.System->Administration/Storefront,
  Core.Content->Storefront); 55 edges are core-tier UNDECLARED (no edge
  declaration mechanism exists among the 9 Core domain bundles: units declared
  in config/bundles.php, edges nowhere).
- Escape hatch (Enforcement Gap datum): all bundle-tier violation sites in
  non-tooling code are suppressed by 13 inline
  `@phpstan-ignore phpat.restrictNamespacesInCore` annotations, several
  self-flagellating ("Don't do that! This will be fixed with the next major
  version"). The blocking CI gate is real AND bypassed in place.
- Guarded/optional violation edges: Core.Content->Storefront (CookieProvider,
  sole site, DI-nullable Storefront dependency) counted as the one guarded
  violation. Core.Framework->Storefront is partially optional
  (ScriptResponseFactoryFacade nullable ScriptController) but carries
  non-optional sites too (script.php DI config, StoreAppLifecycleService),
  so not counted as guarded. No class_exists-style guards at violation sites.
- Two sites in Core.DevOps (tagged-service-contracts.php, InternalClassRule.php)
  reference satellite classes from static-analysis tooling config: real parsed
  references, kept, annotated as tooling-context.
- Residual (core-shared) edges: 16 of 84 (3 satellite->core-shared declared-tier,
  13 core-tier); metrics involving core-shared describe the migration/kernel
  remainder, not a designed module; named-only variants in metrics.json.
- Adapter delta: none needed for public surface; @internal is the repo's own
  convention (InternalClassRule/InternalMethodRule), read from the docblock
  preceding the first class-like per file (one class per file enforced by
  ShopwareNamespaceStyleRule).
