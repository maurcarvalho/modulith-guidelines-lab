#!/usr/bin/env bash
# Sylius/Sylius — SCREENING (Phase 2) commands, in execution order.
# Clone URL: https://github.com/Sylius/Sylius.git
# Pinned SHA: 9ab28ca4b5ad5797216fe14e72e4d6cfe29c3fdb
# Clone date: 2026-07-17
# Run from the lab root. Blind screening: no Study B metrics computed.
# Tools: git 2.x (Apple Git), cloc 2.10, python3 (json/file-count summarization only).

# 1. Clone (full history, no old blobs: gates + merge convention need history)
git clone --filter=blob:none https://github.com/Sylius/Sylius.git workdir/sylius

cd workdir/sylius

# 2. Pin + history-depth gate (>= 2 years)
git rev-parse HEAD                              # 9ab28ca4b5ad5797216fe14e72e4d6cfe29c3fdb
git log --reverse --format=%ci | head -1        # 2011-09-09 -> ~14.9 years
git log -1 --format=%ci                         # 2026-07-17

# 3. Activity gate + bot/service-account audit (Amendment 2)
git log --no-merges --since="2024-07-17" --oneline | wc -l          # 4469
git log --no-merges --since="2024-07-17" --format='%an <%ae>' | sort | uniq -c | sort -rn | head -25
git log --no-merges --since="2024-07-17" --format='%an <%ae>' \
  | grep -iE '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|bot@' \
  | sort | uniq -c
# bots found: Sylius Bot <bot@sylius.org> 109, Sylius Bot/SyliusBot <bot@sylius.com> 2, dependabot[bot] 3
# per-repo service-account pattern to add: bot@sylius\.
# non-merge bot-excluded commits 24mo: 4469 - 114 = 4355  (PASS >= 200)

# 4. Merge convention
git log --merges --since="2024-07-17" --oneline | wc -l             # 2081
git log --no-merges --since="2025-01-17" --oneline | head -400 | grep -cE '\(#[0-9]+\)$'   # 0/400
git log --merges --since="2024-07-17" --format='%an' | sort | uniq -c | sort -rn | head -5 # human maintainers merge
# -> merge-commit convention (PR-titled merge commits with (#NNNN) suffix)

# 5. Monolith criterion evidence
ls                                              # composer.json (sylius/sylius), bin/console, public/index.php,
                                                # config/, src/Kernel.php, docker-compose.yml: one Symfony app
ls src/Sylius                                   # Abstraction Behat Bundle Component
head -25 .github/workflows/packages_split.yaml  # read-only package splits from this monorepo (workflow_dispatch)

# 6. LOC gates (cloc 2.10)
cloc --json --quiet --fullpath --not-match-d '(^|/)(vendor|node_modules|\.git|var|\.github)(/|$)' . \
  > ../../data/raw/sylius/cloc_total.json       # loc_total = 483488
cloc --json --quiet --fullpath \
  --not-match-d '(^|/)(vendor|node_modules|\.git|var|\.github|tests|Tests|spec|features|Behat|translations)(/|$)' \
  --include-lang="PHP,Twig,SCSS,JavaScript" . \
  > ../../data/raw/sylius/cloc_app.json         # loc_application = 114535  (PASS >= 50k)

# 7. Module-map viability: 41 per-package composer.json manifests
find src/Sylius -maxdepth 3 -name composer.json | wc -l             # 41
ls src/Sylius/Component                          # 17 components
ls src/Sylius/Bundle                             # 23 bundles
ls src/Sylius/Abstraction                        # StateMachine (1 package)
# per-module non-test PHP file counts + coverage: python3 over `git ls-files '*.php'`,
# test paths (tests/, Tests/, spec/, src/Sylius/Behat/, root tests/) excluded
# -> 2759 files in 41 modules, 11 outside (app shell/tooling), coverage 0.996
# map frozen: data/module-maps/sylius.md + data/module-maps/sylius.json

# 8. Stratification facts (boundary declaration / enforcement / CI blocking)
head -130 phparkitect.php                        # PHPArkitect boundary rules over Component/Bundle partition
grep -n "phparkitect\|PHPArkitect" .github/workflows/ci_static-checks.yaml
grep -n "continue-on-error" .github/workflows/ci_static-checks.yaml # only the security-check step is advisory
head -22 .github/workflows/ci__minimal.yaml      # pull_request trigger -> static-checks job (blocking)
grep -n "static" .github/workflows/ci__full.yaml .github/workflows/ci__minimal.yaml
