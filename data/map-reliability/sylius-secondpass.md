# Sylius/Sylius — module-map reliability check, SECOND PASS (independent)
Repo: https://github.com/Sylius/Sylius.git | SHA: 9ab28ca4b5ad5797216fe14e72e4d6cfe29c3fdb | clone date: 2026-07-17 | evaluator: php-evaluator (second pass; first-pass artifacts NOT consulted)
Method: explicit boundary config (playbook §2 priority 1): composer-per-package monorepo. Each split package under `src/Sylius/{Component,Bundle,Abstraction}` carries its own `composer.json`; module names taken from root `composer.json` `replace` keys (41/41 exact match, verified programmatically).
Modules: 41 named = 17 Components + 23 Bundles + state-machine-abstraction. Component/X and Bundle/XBundle kept as SEPARATE modules: each is an independently published Composer package with its own declared dependency set (the per-package `require` is the declared graph).
Supporting evidence: `phparkitect.php` encodes cross-package layer rules (Component must not depend on Bundle; non-Core packages must not depend on Core/CoreBundle; Shop/Admin/Api mutually independent), confirming packages are the intended boundary unit; it declares rules, not module identity.
Residual: `app-shell` = repo-root application remainder (Kernel.php, config/, templates/, translations/, public/, bin/, webpack.config.js); dev/demo shell, not a designed module.
Excluded: vendor/, node_modules/, repo-level tests/ and features/ (Behat suites), etc/, adr/, `src/Sylius/Behat/**` (PSR-4-mapped but pure test support), per-package Tests/tests/test dirs (all three case variants exist, e.g. AddressingBundle has both `test/` and `Tests/`), phpunit.xml.dist files, lockfiles, phpstan-baseline.neon.
Tests policy: test dirs excluded from cross-module edges (per §2 log requirement); module-owned tests would still count as module files for CCI under the protocol's CCI rule.
JSON: data/map-reliability/sylius-secondpass.json ({"modules": 41 name→glob entries, "exclude": 13 globs, "residual": "app-shell"}). All paths repo-relative.
Time spent: ~12 min.
