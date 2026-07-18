# Module map: Sylius/Sylius

- Clone URL: https://github.com/Sylius/Sylius.git
- Pinned SHA: 9ab28ca4b5ad5797216fe14e72e4d6cfe29c3fdb
- Clone date: 2026-07-17
- Group: B (designed-modular counterpart to Magento; "decoupled components + bundles")
- Ecosystem: php (Symfony 6.4/7.x/8.x monorepo; single e-commerce platform application)
- Frozen at screening (Phase 2). Machine-readable twin: data/module-maps/sylius.json

## Chosen method

`explicit-config` (playbook §2 first priority). The boundary artifact is the
composer-per-module monorepo layout: 41 packages, each with its own `composer.json`
whose `require` section declares inter-package dependencies (the declared graph,
Study B input, NOT computed at screening):

- 17 Components under `src/Sylius/Component/*` (framework-agnostic domain logic;
  e.g. `src/Sylius/Component/Addressing/composer.json` requires `sylius/registry`,
  `sylius/resource`)
- 23 Bundles under `src/Sylius/Bundle/*` (Symfony integration layer per component,
  plus AdminBundle/ShopBundle/ApiBundle/UiBundle application-facing bundles)
- 1 Abstraction package `src/Sylius/Abstraction/StateMachine`

`monorepo-builder.php` validates cross-package version interdependencies
(`vendor/bin/monorepo-builder validate` in CI) and `packages_split.yaml` pushes each
package to a read-only split repository, so the package boundary is release-real,
not just directory convention.

On top of the manifests, `phparkitect.php` (PHPArkitect) declares explicit
layer/boundary rules over exactly this partition:

- `Sylius\Component` must not depend on `Sylius\Bundle`
- stand-alone Components must not depend on `Sylius\Component\Core`
- stand-alone Bundles (all except Admin/Api/Core/Payum/Shop) must not depend on
  `Sylius\Component\Core` or `Sylius\Bundle\CoreBundle`
- ShopBundle, AdminBundle, ApiBundle are mutually isolated (none may depend on the
  other two)

The `except(...)` lists in phparkitect.php are the project's own declared exemptions
(Core and the application-facing bundles are allowed to aggregate); treat them as
declared edges, not violations, when the Study B graph is built.

## Module list (name -> path glob, non-test .php file counts at the pinned SHA)

Names are path-derived (`Component/<X>`, `Bundle/<X>`, `Abstraction/StateMachine`);
they map 1:1 to composer package names (`sylius/<kebab-name>`, bundles suffixed
`-bundle`). Counts: `git ls-files '*.php'` minus test paths (see policy below).

| Module | Files | Module | Files |
|---|---|---|---|
| Bundle/CoreBundle | 629 | Component/Addressing | 31 |
| Bundle/ApiBundle | 393 | Bundle/UiBundle | 25 |
| Component/Core | 310 | Component/Attribute | 22 |
| Bundle/AdminBundle | 242 | Bundle/ChannelBundle | 18 |
| Bundle/ShopBundle | 108 | Bundle/CurrencyBundle | 18 |
| Bundle/PaymentBundle | 92 | Bundle/TaxonomyBundle | 18 |
| Bundle/PromotionBundle | 85 | Component/Channel | 18 |
| Bundle/PayumBundle | 84 | Bundle/LocaleBundle | 16 |
| Bundle/ProductBundle | 66 | Component/User | 16 |
| Component/Promotion | 63 | Component/Locale | 15 |
| Component/Product | 60 | Component/Currency | 14 |
| Bundle/ShippingBundle | 43 | Component/Taxation | 14 |
| Bundle/AttributeBundle | 40 | Abstraction/StateMachine | 13 |
| Bundle/UserBundle | 38 | Bundle/TaxationBundle | 13 |
| Bundle/AddressingBundle | 37 | Bundle/CustomerBundle | 12 |
| Component/Shipping | 37 | Component/Taxonomy | 12 |
| Component/Order | 36 | Bundle/MoneyBundle | 11 |
| Component/Payment | 36 | Bundle/ReviewBundle | 11 |
| Bundle/OrderBundle | 35 | Component/Review | 9 |
| Component/Addressing (above) | | Component/Customer | 7 |
| Bundle/UiBundle (above) | | Bundle/InventoryBundle | 7 |
| | | Component/Inventory | 5 |

41 named modules, 2,759 non-test PHP files inside module globs.

## Coverage and residual decision

`module_map_coverage = 0.996` (2759 / 2770 non-test PHP files). Residual: **null**.
The 11 PHP files outside the map are the application shell and repo tooling, not a
domain remainder: `src/Kernel.php`, `public/index.php`, `config/{bootstrap,bundles,preload}.php`,
`behat.dist.php`, `ecs.php`, `monorepo-builder.php`, `phparkitect.php`, `rector.php`,
`.github/scripts/generate-split-matrix.php`. They are left unmapped (no residual
module declared); any metric touching them is out of module scope.

Twig templates (`templates/` at root, 12.3k LOC) and frontend assets (SCSS/JS under
`assets/` in Admin/Shop/Ui bundles where present) belong to the deployable and count
toward loc_application; the module graph for Study B is PHP-namespace-based, so the
root `templates/` dir is outside the module graph (scope decision logged here).

## Exclusions (canonical list, shared by LOC, graph, CCI)

- `vendor/**`, `node_modules/**` (vendored; not present at the pinned tree, listed
  for reproducibility), `var/**` (runtime cache), `.git/**`
- `tests/**` (root: cross-module functional/integration suites)
- `features/**` (Gherkin scenarios, 28k lines of Cucumber)
- `src/Sylius/Behat/**` (Behat contexts/pages: system-wide test infrastructure
  spanning all modules; not a domain module)
- `translations/**` (i18n data)
- `public/media/**` (image assets)

Tests policy: per-module `tests/` and `spec/` subdirectories inside module globs are
EXCLUDED from loc_application (protocol step 2) but remain inside the module globs,
so module-owned test co-change counts for CCI (protocol step 7). Root-level
`tests/`, `features/`, and `src/Sylius/Behat/` are excluded from everything
including CCI (they span modules by design; logged as a CCI denominator decision).

## LOC record (cloc 2.10, --fullpath --not-match-d)

- loc_total = 483,488 (all languages, vendored/generated/.git/.github/var excluded;
  data/raw/sylius/cloc_total.json)
- loc_application = 114,535 (PHP 99,529 + Twig 12,251 + SCSS 1,755 + JS 1,000;
  tests/Tests/spec/Behat/features/translations additionally excluded;
  data/raw/sylius/cloc_app.json)

## Bot / service-account audit (Amendment 2)

Found in the 24-month window: `Sylius Bot <bot@sylius.org>` (109 commits),
`Sylius Bot <bot@sylius.com>` (1), `SyliusBot <bot@sylius.com>` (1),
`dependabot[bot]` (3). Per-repo service-account pattern to add: `bot@sylius\.`.
`Rafikooo`, `TheMilek`, `mamazu`, `kulczy` are humans despite the handles.

## Merge convention

merge-commit. 2,081 merge commits vs 4,469 non-merge commits in 24 months; merges
are performed by maintainers (top merger: 1,166 merges) and carry the PR title with
`(#NNNN)` suffix; non-merge subjects do not carry `(#NNNN)` (0/400 sampled).

## Known invisible channels (for the measurement phase, quantify then)

Symfony DI container wiring (services XML/YAML per bundle referencing other
packages' classes), Twig template cross-bundle references (string template paths),
event dispatcher listeners/subscribers, doctrine mapping XML cross-package targets,
winzou/symfony state-machine callback config, API Platform resource config
referencing Component classes. `bin/console lint:container` runs blocking in CI,
which partially validates the DI channel.

## Guarded-edge annotations

None found at screening (no `class_exists()`-style conditional cross-module wiring
observed in the sampled configs); revisit during graph extraction.

## Phase 3 addendum (measurement, 2026-07-18; map itself unchanged)

- **Guarded-edge annotations (revisit closed):** one `class_exists()`-guarded
  cross-module edge found: `Bundle/ShopBundle -> Bundle/AdminBundle` via
  `src/Sylius/Bundle/ShopBundle/Resources/config/app/integration/twig_hooks.php`
  (imports Admin twig-hook config only when SyliusAdminBundle is present). Counted
  as a violation vs the composer graph, annotated guarded.
- **Guarded-violation rule (logged per protocol):** guarded_violations = violation
  edges whose SOURCE module is one of the six aggregators that phparkitect.php's
  own `except(...)` lists sanction for aggregation (AdminBundle, ApiBundle,
  CoreBundle, PayumBundle, ShopBundle, Component/Core), per the evaluator
  instruction "PHPArkitect exemptions = guarded". 85 of 94 direct-graph violations
  fall under this rule; the class_exists-guarded Shop->Admin edge is inside the set.
- **Observed contradictions of the repo's own phparkitect rules (5 edges, all
  spot-verified real imports, none baselined; CI passes nonetheless, so either the
  tool's namespace matching or its class-set construction misses them):**
  ChannelBundle/InventoryBundle/UserBundle -> Component/Core (standalone-bundle rule),
  Component/Promotion -> Bundle/PromotionBundle (component-depends-on-bundle rule,
  `CatalogPromotionRepositoryInterface` uses `Criteria\CriteriaInterface`),
  ShopBundle -> AdminBundle (isolation rule; guarded as above).
- **String channels counted, never merged into edges:** DI/config FQCN refs in
  non-ORM .xml/.yaml under module dirs resolving cross-module = 564;
  doctrine mapping (*.orm.xml) cross-module target refs = 214; `@Sylius<Bundle>/`
  twig template-path strings resolving cross-bundle = 46. Unquantified residual:
  event-dispatcher string listeners and winzou state-machine callback service ids.
- **Adapter deltas (public surface):** api_boundary_ratio uses the Sylius resource
  convention (interfaces are the published surface); complexity_concentration and
  contract_stability use the PSR-4 path==FQCN defined-type surface proxy.
- **Artifact repair:** data/raw/sylius/cloc_total.json and cloc_app.json on disk
  were found contaminated with another repo's cloc output; regenerated 2026-07-18
  with the canonical screening invocations, reproducing the frozen values exactly
  (483,488 / 114,535).
