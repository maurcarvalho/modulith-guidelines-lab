#!/usr/bin/env bash
# nextcloud/server — SCREENING (Phase 2) commands, in execution order.
# Clone URL: https://github.com/nextcloud/server.git
# Pinned SHA: 89adeb73423b48d82bca13830b4eca567f75cf3d
# Clone date: 2026-07-17
# Run from the lab root. Blind screening: no Study B metrics computed.
# Tools: git 2.50.1 (Apple Git-155), cloc 2.10, python3 (json summarization only).

# 1. Clone (full history, no old blobs: gates + merge convention need history)
git clone --filter=blob:none https://github.com/nextcloud/server.git workdir/nextcloud

cd workdir/nextcloud

# 2. Pin + history-depth gate (>= 2 years)
git rev-parse HEAD                              # 89adeb73423b48d82bca13830b4eca567f75cf3d
git log --reverse --format=%ci | head -1        # 2010-03-10 -> ~16.4 years
git log -1 --format=%ci                         # 2026-07-18 00:23 UTC

# 3. Bot / service-account audit (Amendment 2) then activity gate (>= 200)
git log --no-merges --since="2024-07-17" --format='%an <%ae>' | sort | uniq -c | sort -rn | head -25
git log --no-merges --since="2024-07-17" --format='%an <%ae>' | sort -u \
  | grep -iE 'bot|command|transifex|automat|action|ci@|noreply@nextcloud'
# per-repo service accounts found: nextcloud-command@users.noreply.github.com (CI compile),
# bot@nextcloud.com (translation sync); copilot-swe-agent[bot] caught by standard pattern
git log --no-merges --since="2024-07-17" --format='%an <%ae>' \
  | grep -vE '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|nextcloud-command|Nextcloud bot' \
  | wc -l                                       # 6735

# 4. Merge convention
git log --merges --since="2024-07-17" --oneline | wc -l          # 4545
git log --no-merges --since="2024-07-17" --oneline | wc -l       # 8989
git log --no-merges --since="2026-01-17" --format='%s' | grep -cE '\(#[0-9]+\)$'  # 0
git log --merges --since="2026-01-17" --format='%s' | head -5    # "Merge pull request #NNNNN ..."
# -> merge-commit convention

# 5. Monolith criterion evidence
ls                                # single deployable: index.php/remote.php/public.php/occ/cron.php,
                                  # one root composer.json; apps loaded in-process (lib/, OC\App)

# 6. Ground truth: apps/*/appinfo/info.xml (module identity) + dependency completeness
for a in apps/*/; do [ -f "$a/appinfo/info.xml" ] || echo "MISSING: $a"; done   # none missing
ls apps/*/appinfo/info.xml | wc -l                                             # 32
grep -l "<dependencies>" apps/*/appinfo/info.xml | wc -l                       # 32
grep -h "<dependencies>" -A15 apps/*/appinfo/info.xml \
  | grep -oE '<(php|nextcloud|lib|owncloud|database|command|backend)[^>]*' | sort | uniq -c
# -> 32x <nextcloud min/max-version>, 2x <lib>, 34x <command>; platform constraints only
grep -rE '<(app|depends)' apps/*/appinfo/info.xml                              # empty: no app-to-app edges

# 7. LOC (canonical exclusion list; cloc --fullpath --not-match-d)
# loc_total: repo-wide minus vendored/generated
cloc --json --quiet --fullpath \
  --not-match-d='(^|/)(3rdparty|dist|vendor-bin|node_modules|\.git)(/|$)|apps/[^/]+/composer' \
  . > ../../data/raw/nextcloud/cloc_total.json
# SUM code = 1284927
# loc_application: additionally exclude tests/l10n/fixtures/build/contribute/apps/testing;
# source languages only (PHP, JavaScript, TypeScript, Vuejs Component, SCSS, CSS, HTML, Bourne Shell)
cloc --json --quiet --fullpath \
  --not-match-d='(^|/)(3rdparty|dist|vendor-bin|node_modules|\.git|tests|__tests__|__mocks__|cypress|l10n|fixtures|vendor|build|contribute)(/|$)|apps/[^/]+/composer|apps/testing' \
  . > ../../data/raw/nextcloud/cloc_app.json
# source-language sum = 352663 (PHP 269680, Vue 48232, TS 23880, JS 5080, SCSS 4694, sh 600, CSS 472, HTML 25)
# apps/testing alone (excluded as test scaffolding): 1649

# 8. Module map viability + coverage (mapped source files, same exclusions)
find apps -type f \( -name '*.php' -o -name '*.js' -o -name '*.ts' -o -name '*.vue' -o -name '*.scss' -o -name '*.css' \) \
  | grep -vE '(^|/)(tests|__tests__|__mocks__|cypress|l10n|fixtures)(/|$)' \
  | grep -v 'apps/[^/]*/composer' | wc -l        # 2378 (incl. apps/testing: 31 -> named modules 2347)
find lib core ocs themes -type f \( -name '*.php' -o -name '*.js' -o -name '*.ts' -o -name '*.vue' -o -name '*.scss' -o -name '*.css' \) \
  | grep -vE '(^|/)(tests|__tests__|__mocks__|cypress|l10n|fixtures|vendor)(/|$)' | wc -l   # 2539
find . -maxdepth 1 -type f -name '*.php' | wc -l # 8 (root entry points)
# coverage = 2347 / (2347 + 2547) = 0.4796

# 9. Boundary enforcement evidence
ls .github/workflows                             # no deptrac/boundary job
grep -l psalm .github/workflows/*.yml            # autocheckers.yml, static-code-analysis.yml
head -40 psalm-ocp.xml                           # OCP public-surface annotation checker (not reference enforcement)
cat autotest-checkers.sh                         # autoloader/translation/htaccess/files checkers only
