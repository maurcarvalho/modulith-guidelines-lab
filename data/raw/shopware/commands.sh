# shopware/shopware — screening (Phase 2, blind: no Study B metrics)
# Clone URL: https://github.com/shopware/shopware.git
# Pinned SHA: c3c746c98dd61c81d43977866d6c3ed77521184c
# Clone date: 2026-07-17
# Tools: git 2.x, cloc 2.10, python3 (stdlib only)
# All commands executed from the lab root.

# 1. Clone (full history, no old blobs)
git clone --filter=blob:none https://github.com/shopware/shopware.git workdir/shopware

# 2. Pin + history gate (first commit 2018-04-19, HEAD 2026-07-17 => 8.2 years)
git -C workdir/shopware rev-parse HEAD
git -C workdir/shopware log --reverse --format=%ci | head -1
git -C workdir/shopware log -1 --format=%ci

# 3. Activity gate (Amendment 2): 5402 non-merge total, 5346 bot-excluded in 24 months
git -C workdir/shopware log --no-merges --since="24 months ago" --oneline | wc -l
git -C workdir/shopware log --no-merges --since="24 months ago" --format='%an <%ae>' \
  | grep -Evi '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot' | wc -l
# bot inventory (pattern hits)
git -C workdir/shopware log --no-merges --since="24 months ago" --format='%an <%ae>' \
  | grep -Ei '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|bot@' | sort | uniq -c | sort -rn
# service-account audit (no non-pattern service accounts found; 'Sayakci' is human)
git -C workdir/shopware log --no-merges --since="24 months ago" --format='%an <%ae>' \
  | grep -Evi '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot' | sort -u \
  | grep -iE 'bot|auto|ci |service|release'

# 4. loc_total (repo-wide minus vendored/generated) -> data/raw/shopware/cloc_total.json
#    SUM.code = 1867244 over 24150 files
cd workdir/shopware && cloc --json --quiet --fullpath \
  --not-match-d '(^|/)(vendor|node_modules|\.git|dist|public/bundles|var)(/|$)' . \
  > ../../data/raw/shopware/cloc_total.json

# 5. loc_application (canonical size-gate run; source languages only, tests/locales/
#    fixtures/demodata/spec-files excluded; scope = src/, the deployable's code)
#    SUM.code = 741464 over 10837 files -> data/raw/shopware/cloc_app.json
cd workdir/shopware && cloc --json --quiet --fullpath \
  --not-match-d '(^|/)(vendor|node_modules|\.git|dist|var|public|tests|Test|test|__tests__|__snapshots__|e2e|snippet|fixtures|_fixtures|Demodata)(/|$)' \
  --not-match-f '\.(spec|test)\.(js|ts|mjs)$' \
  --include-lang='PHP,JavaScript,TypeScript,Twig,SCSS,Sass,CSS,HTML,Vue.js Component' \
  src > ../../data/raw/shopware/cloc_app.json

# 6. Monolith criterion evidence (single Symfony kernel; all modules = registered bundles)
head -30 workdir/shopware/config/bundles.php
# root composer.json 'replace' block subsumes shopware/{core,storefront,administration,elasticsearch}

# 7. Module map freeze evidence
ls workdir/shopware/src workdir/shopware/src/Core
grep -n "shopware/core" workdir/shopware/src/Storefront/composer.json \
  workdir/shopware/src/Administration/composer.json workdir/shopware/src/Elasticsearch/composer.json
# PHPat forbidden-edge rules (bundle tier):
sed -n '1,110p' workdir/shopware/src/Core/DevOps/StaticAnalyze/PHPStan/Rules/RestrictNamespacesRule.php
# #[Package] ownership-domain attribute (boundary-adjacent, cross-cuts paths):
cat workdir/shopware/src/Core/Framework/Log/Package.php

# 8. Module map coverage (python3 walk mirroring data/module-maps/shopware.json)
#    total mapped 10873, named 9841, residual 1032 (src/Core/Migration 1025 + 7 Core root files)
#    coverage = 0.9051; per-module file counts logged in data/module-maps/shopware.md
# (inline python3 script: os.walk over src/, exclude dirs {node_modules,dist,public,var,
#  vendor,__snapshots__,__tests__,snippet,fixtures,_fixtures,Demodata,Test,Tests,test,tests},
#  source extensions {.php,.js,.ts,.mjs,.twig,.scss,.css,.html,.vue}, spec/test files skipped,
#  prefix-match against the 12 named module globs)

# 9. Merge convention: squash at HEAD
git -C workdir/shopware log --merges --since="24 months ago" --oneline | wc -l   # 934 (all older GitLab-era/backport merges)
git -C workdir/shopware log --merges --since="6 months ago" --oneline | wc -l    # 0
git -C workdir/shopware log --no-merges --since="6 months ago" --oneline | wc -l # 1521
git -C workdir/shopware log --no-merges -400 --format=%s | grep -cE '\(#[0-9]+\)$' # 400/400

# 10. CI blocking evidence
grep -nE 'phpstan|analyse|dependency' workdir/shopware/.github/workflows/php.yml
# job 'phpstan' runs 'composer run phpstan' (PHPat rules load as PHPStan extension);
# line ~413: gate job requires 'phpstan' (allowed-skips only when docs_only == true)
