# magento2 module map, independent second pass (reliability check)

Repo: magento/magento2 | URL: https://github.com/magento/magento2 | SHA: 515d3dd3f21d961885d965a4dbea36c818ef0779 | Second pass: 2026-07-18 | Evaluator: php-evaluator (blind to first pass)
Method: priority 1, explicit boundary config. Each `app/code/Magento/<Name>/etc/module.xml` declares one module; 222 module.xml files map 1:1 to the 222 directories under `app/code/Magento/`, each module also carrying its own composer.json (declared dependency graph).
Modules: 222 named, glob `app/code/Magento/<Name>/**` each.
Residual `_framework_shell_residual`: `lib/internal/Magento/**` (magento/framework library, composer package but no module.xml, hence not a declared module), `setup/src/**` + `setup/config/**` (setup application), `pub/**`, `app/design/**` (themes), `app/etc/**`, `app/*.php`, `bin/**`, `phpserver/**`.
Excluded: `vendor/**` (empty in clone, excluded on principle), `generated/**`, `var/**` (both empty; generated/cache targets), `node_modules/**`, `dev/**` (test suites and build tooling, not the deployable), `lib/web/**` (vendored/third-party frontend libs: jquery, knockoutjs, chartjs, fotorama, plus css/font/image assets), `lib/internal/GnuFreeFont/**` + `lib/internal/LinLibertineFont/**` (font assets), `app/i18n/**` (locales).
Tests policy: module-owned `app/code/Magento/*/Test/**` stays IN the map (CCI counts test co-change); graph extraction skips Test/ dirs per the playbook tests rule. Logged here, not in the global exclude list.
Trigger note: 222 modules > 200, so the giant-repo sampling rule applies downstream.
Artifacts: this file + `data/map-reliability/magento2-secondpass.json` (repo-relative globs only).
