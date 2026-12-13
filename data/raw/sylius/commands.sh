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

# ============================================================================
# Sylius/Sylius — PHASE 3 FULL EVALUATION commands, in execution order.
# Date: 2026-07-18. SHA re-verified: 9ab28ca4b5ad5797216fe14e72e4d6cfe29c3fdb
# Tools: git 2.50.1 (Apple Git-155), cloc 2.10, python3 3.9.4 (stdlib only).
# ============================================================================

# 0. SHA verification
git -C workdir/sylius rev-parse HEAD   # 9ab28ca4b5ad5797216fe14e72e4d6cfe29c3fdb

# 1. Artifact repair: cloc_total.json / cloc_app.json on disk held another repo's
#    output (contaminated at screening); regenerated with the canonical invocations,
#    values reproduce the frozen module-map numbers exactly (483488 / 114535).
cd workdir/sylius
cloc --json --quiet --fullpath --not-match-d '(^|/)(vendor|node_modules|\.git|var|\.github)(/|$)' . \
  > ../../data/raw/sylius/cloc_total.json      # loc_total = 483488
cloc --json --quiet --fullpath \
  --not-match-d '(^|/)(vendor|node_modules|\.git|var|\.github|tests|Tests|spec|features|Behat|translations)(/|$)' \
  --include-lang="PHP,Twig,SCSS,JavaScript" . \
  > ../../data/raw/sylius/cloc_app.json        # loc_application = 114535
cd ../..

# 2. Declared + actual graph, metrics, string channels, ISI frame
#    (declared = per-package composer.json require among the 41 packages;
#     actual = use-statement/FQCN scan resolved via PSR-4; scan-verified tier)
python3 scripts/sylius_graph.py                # -> data/raw/sylius/graph.json, sites.json

# 3. CCI (Amendment 2 pattern + per-repo service account bot@sylius\.)
#    git_cci.py amended: errors="replace" on the git-log stream (non-UTF8 author
#    bytes in 2011-era commits; text fields only, paths unaffected).
python3 scripts/git_cci.py --repo workdir/sylius --map data/module-maps/sylius.json \
  --pin-date 2026-07-17 \
  --exclude-authors '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|bot@sylius\.' \
  > data/raw/sylius/cci.json
# n50=0.60 n200=0.40 months12=0.2542; pr_linkage_share=0.0 -> per_pr n/c no-pr-linkage

# 4. Contract stability: v2.1.0 -> v2.2.0, PSR-4 path==FQCN surface proxy
#    (tree-only, git ls-tree; non-test .php under src/Sylius, Behat excluded)
#    inline python logged in data/raw/sylius/contract_stability.json ("method" field)
#    -> 2365/2365 retained = 1.0, 75 added

# 5. ISI sample: two-stage, seed 20260718 (pairs by site weight, uniform site in pair)
python3 scripts/sylius_isi_sample.py           # sites logged in data/raw/sylius/isi-sample.md

# 6. Study A adoption evidence (see adoption.json "evidence" pointers)
grep -n "phparkitect\|phpstan\|monorepo\|continue-on-error" .github/workflows/ci_static-checks.yaml
cat .github/CODEOWNERS                          # single global rule
ls src/Sylius/Bundle/CoreBundle/Migrations      # 22 centralized migrations
grep -riE 'outbox|saga|Compensat' src/Sylius --include='*.php' | grep -viE 'tests|spec'  # 0 hits
grep -iE 'open-telemetry|prometheus|statsd|datadog' composer.json src/Sylius/*/*/composer.json  # none

# --- smell study eligibility gate (2026-12-05) ---
# G-3 table ownership and G-4 application shell (analysis/SMELL-RULEBOOKS.md, Part 1).
# Run from the lab root; the clone is read only.
git -C workdir/sylius rev-parse HEAD                 # equals the sha in data/repos.csv
python3.13 scripts/smells_gate_php.py --selftest
python3.13 scripts/smells_gate_php.py sylius   # -> data/raw/sylius/smells/gate.json

# --- smell study gate G-6, prospective-test preconditions (2026-12-05) ---
python3.13 scripts/smells_gate.py history sylius
# rerun 2026-12-05 after Amendments 1 to 4 of analysis/SMELL-RULEBOOKS.md: same gate and history commands as above

# rerun 2026-12-06 after Amendments 5 and 6 (analysis/SMELL-RULEBOOKS.md): same gate commands as above; output unchanged unless the amendment text says otherwise

# rerun 2026-12-07 under Amendment 8 (ownership chain)
python3.13 scripts/smells_gate_php.py --selftest
python3.13 scripts/smells_gate_php.py sylius   # -> data/raw/sylius/smells/gate.json
# 2026-12-07 frozen-based smell values (SC1, SC4, BE1, SC2), all corpus repositories in one run
# python3.13 scripts/smells_frozen.py

# rerun 2026-12-07 under Amendment 9 (ownership chain readings)
python3.13 scripts/smells_gate_php.py --selftest
python3.13 scripts/smells_gate_php.py sylius   # -> data/raw/sylius/smells/gate.json

# 2026-12-07 data-family extractor (I5)
python3.13 scripts/smells_data_php_orm.py --selftest
# mutation check on a copy outside the lab tree ($SCRATCH is any empty directory); only the injected sites are compared
python3.13 scripts/smells_data_php_orm.py --mutate workdir/sylius $SCRATCH/sylius
python3.13 scripts/smells_data_php_orm.py sylius --root $SCRATCH/sylius
python3.13 scripts/smells_data_php_orm.py sylius   # -> data/raw/sylius/smells/data.json
python3.13 scripts/smells_data_php_orm.py sylius --root $SCRATCH/sylius   # repeated for the comparison with the unmutated run
# 2026-12-13 data-family rates from data.json and gate.json
# python3.13 scripts/smells_data.py data/raw/sylius/smells data/raw/sylius/graph.json
# 2026-12-13 symbol graph (I2): BE1 symbol reading and EV3
python3.13 scripts/smells_symbols_php.py sylius   # -> data/raw/sylius/smells/symbols.json, values_symbols.json
# 2026-12-13 uniform BE1 (symbol reading) and EV3 values, rulebook Amendment 11; all repositories in one run
# python3.13 scripts/smells_symbols.py
