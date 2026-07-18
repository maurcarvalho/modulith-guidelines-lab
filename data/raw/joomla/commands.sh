#!/usr/bin/env bash
# Screening evidence: joomla/joomla-cms
# Clone URL: https://github.com/joomla/joomla-cms.git
# Pinned SHA: 32122f5d747dcf485e6c4e944a426f18b44e1fc9
# Clone date: 2026-07-17
# Phase: SCREENING only (blind rule: no dependency graph, no CCI, no ISI)
# Tools: git 2.x, cloc 2.10, python3 (stdlib)
# Run from the lab root.

# 1. Clone (full history, no old blobs)
git clone --filter=blob:none https://github.com/joomla/joomla-cms.git workdir/joomla

cd workdir/joomla

# 2. Pin + history gate
git rev-parse HEAD                                   # 32122f5d747dcf485e6c4e944a426f18b44e1fc9
git log --reverse --format='%ad' --date=short | head -1   # 2005-09-15 (~20.8 years)
git log -1 --format='%ad' --date=short               # 2026-07-17
git rev-list --count HEAD                            # 52923

# 3. Activity gate (24 months, non-merge, bot-excluded)
git log --no-merges --since="2024-07-17" --oneline | wc -l    # 1397
git log --merges   --since="2024-07-17" --oneline | wc -l     # 206
git log --no-merges --since="2024-07-17" --format='%an <%ae>' | sort | uniq -c | sort -rn | head -25
# bot audit (Amendment 2 pattern + repo-specific):
git log --no-merges --since="2024-07-17" --format='%an' \
  | grep -ciE '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|joomla-translation-bot'   # 82
# => commits24mo = 1397 - 82 = 1315

# 4. Merge convention
git log --no-merges --since="2024-07-17" --format='%s' | grep -cE '\(#[0-9]+\)$'   # 1180 squash-suffixed
git log --merges --since="2024-07-17" --format='%s' | grep -c '^Merge pull request' # 59
git log --merges --since="2024-07-17" --format='%s' | grep -vc '^Merge pull request' # 147 (branch upmerges)
# => squash-dominant

# 5. LOC (cloc 2.10)
# loc_total: repo-wide minus vendored
cloc --json --quiet --fullpath \
  --not-match-d '(^|/)(libraries/php-encryption|libraries/phpass|node_modules|\.git)(/|$)' .
# SUM code = 421397

# loc_application: minus tests, locales, images, cache/tmp/logs, build tooling
cloc --json --quiet --fullpath \
  --not-match-d '(^|/)(\.git|node_modules|libraries/php-encryption|libraries/phpass|tests|images|cache|tmp|logs|language|build)(/|$)' .
# PHP 236165 + XML 47957 + SQL 5990 + Vuejs 3064 + JS 1639 + SCSS 439 + HTML 118 = 295372
cloc --json --quiet build/media_source
# JS 32122 + SCSS 11377 + CSS 1248 + HTML 16 = 44763
# => loc_application = 340135 (JSON/YAML/Markdown/SVG/INI-locales/Text excluded as data assets)

# 6. Module inventory (manifest ground truth)
grep -rl '<extension' --include='*.xml' \
  administrator/components components api/components modules administrator/modules \
  plugins templates administrator/templates | wc -l          # 242 extension manifests
ls -d components/com_* | wc -l                               # 16
ls -d administrator/components/com_* | wc -l                 # 36
ls -d api/components/com_* | wc -l                           # 21
ls -d modules/mod_* | wc -l                                  # 25
ls -d administrator/modules/mod_* | wc -l                    # 24
ls -d plugins/*/* | wc -l                                    # 156 entries (155 dirs + index.html)

# 7. Module map build + coverage (inline python; frozen output in
#    data/module-maps/joomla.{md,json})
#    Union of com_* across {components,administrator/components,api/components} = 36
#    + 25 site mod_* + 24 admin mod_* + 155 plugins/<group>/<name> + 2 templates
#    (cassiopeia, atum) = 242 named modules; residual joomla-framework-core.
#    Coverage: files under named globs / application-scope files (canonical
#    exclusion list of the map) = 2850 / 4374 = 0.652

# 8. Boundary enforcement evidence
head -40 phpstan.neon        # level: 0, no boundary rules
ls .github/workflows         # ci.yml (phpunit/system tests), no boundary job
head -30 .drone.yml          # packager pipeline (single-zip deployable evidence)
