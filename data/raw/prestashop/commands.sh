#!/usr/bin/env bash
# Repo: PrestaShop/PrestaShop
# Clone URL: https://github.com/PrestaShop/PrestaShop.git
# Pinned SHA: 8e637c529c3e2426ec11b9e1da93afa2155ce864
# Clone date: 2026-07-17
# Mode: SCREENING (Phase 2). Blind rule honored: no Study B metric computed.
# Result: FAIL at gate (e) module-map viability -> exclusion_reason no-defensible-module-map
# Tools: git 2.50.1, cloc 2.10, python3 (stdlib json only)
# Execute from the lab root.

# --- Clone (full history, no old blobs) ---
git clone --filter=blob:none https://github.com/PrestaShop/PrestaShop.git workdir/prestashop
cd workdir/prestashop

# --- Pin ---
git rev-parse HEAD
# 8e637c529c3e2426ec11b9e1da93afa2155ce864

# --- Gate (a) history depth ---
git log -1 --format='%ci'                       # 2026-07-15 16:33:53 +0200
git log --reverse --format='%ci' | head -1      # 2011-04-12 18:24:40 +0000  (~15.3 years) PASS

# --- Gate (b) activity, 24 months, non-merge, bot-excluded (Amendment 2) ---
git log --no-merges --since=2024-07-17 --oneline | wc -l    # 4165 non-merge
git log --merges   --since=2024-07-17 --oneline | wc -l     # 2037 merges
git log --no-merges --since=2024-07-17 --format='%an <%ae>' \
  | grep -Ei '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|bot@' \
  | sort | uniq -c
# dependabot[bot] 248, github-actions[bot] 6, prestonBot 15 (service account found by audit)
# 4165 - 254 (standard pattern) - 15 (prestonBot) = 3896 >= 200  PASS

# --- Gate (c) monolith criterion ---
# Single PHP application at HEAD: one composer.json (name prestashop/prestashop, type project),
# one vendor tree, multiple front controllers of the same deployable
# (index.php, admin-dev/, admin-api/, webservice/, install-dev/).
# docker-compose.yml runs one prestashop-git app container + mysql + maildev.  PASS

# --- Gate (d) size: canonical cloc invocations ---
# loc_total: repo-wide minus vendored/generated
cloc --json --quiet --fullpath \
  --not-match-d='(^|/)(vendor|node_modules|\.git)(/|$)' . \
  > ../../data/raw/prestashop/cloc_total.json
# SUM code = 2372898 (XML 1345402 is dominated by localization/ country packs)

# loc_application: source only; excludes tests/, localization/, translations/, mails/,
# img/, docs/, download/, upload/, cache/, var/, vendored js libs (js/jquery, js/tiny_mce,
# js/cropper); data formats (JSON/YAML/XML/SVG/Markdown/Text) excluded from the sum.
cloc --json --quiet --fullpath \
  --not-match-d='(^|/)(vendor|node_modules|\.git|tests|localization|translations|mails|img|docs|download|upload|cache|var)(/|$)|(^|/)js/(jquery|tiny_mce|cropper)(/|$)' . \
  > ../../data/raw/prestashop/cloc_app.json
# Source-language sum (PHP 370686, TS 28033, Twig 24464, JS 23614, SCSS 22468,
# Smarty 12851, Vue 9585, CSS 5812) = 502167 >= 50k  PASS

# --- Gate (e) module-map viability ---
git ls-files modules/ | wc -l          # 2 (.htaccess, index.php only)
git ls-files modules/                  # modules/.htaccess modules/index.php
grep -n 'modules' .gitignore | head    # line 157: modules/*  (gitignored at HEAD)
python3 - <<'EOF'
import json
d = json.load(open('composer.json'))
mods = [k for k in d['require'] if k.startswith('prestashop/')]
print(len(mods))   # 74 prestashop/* packages (modules + themes + libs)
EOF
grep -c '"type": "prestashop-module"' composer.lock   # external packages installed
                                                      # into modules/ by composer/installers
ls src/                                # Adapter Core PrestaShopBundle  (layers, not modules)
ls src/Core/Domain/ | wc -l            # 65 CQRS domain namespaces inside ONE layer
ls classes/ | wc -l                    # 126 flat legacy classes, no domain subdirs
find . -maxdepth 2 -name 'deptrac*' -not -path './vendor/*'   # (none)
head -30 phpstan.neon.dist             # phpstan level 5, general analysis; modules/ commented out
# FAIL: mechanism ships zero in-tree module instances; core is layered, not partitioned.

# --- Merge convention (6-month window) ---
git log --no-merges --since=2026-01-17 --oneline | wc -l                        # 1339
git log --merges   --since=2026-01-17 --oneline | wc -l                        # 582
git log --no-merges --since=2026-01-17 --format='%s' | grep -cE '\(#[0-9]+\)$' # 5
git log --merges -5 --format='%s'      # 'Merge pull request #NNNNN ...' -> merge-commit
