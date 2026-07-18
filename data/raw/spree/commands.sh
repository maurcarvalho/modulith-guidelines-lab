#!/usr/bin/env bash
# Repo: spree/spree
# Clone URL: https://github.com/spree/spree.git
# Pinned SHA: 3b2a8625f1009f9ff9d12468c039702bf2697baf
# Clone date: 2026-07-17
# Phase: SCREENING (Phase 2). Blind rule: no Study B metrics computed.
# Execute from the lab root. Tools: git 2.x, cloc 2.10, python3.

# 1. Clone (full history, no old blobs; corpus subject needs history for gates)
git clone --filter=blob:none https://github.com/spree/spree.git workdir/spree

# 2. Pin + history gate (first commit 2008-02-25 -> ~18.4 years)
git -C workdir/spree rev-parse HEAD
git -C workdir/spree log -1 --format='%ci'
git -C workdir/spree log --reverse --format='%ci' | head -1

# 3. Activity gate: non-merge, bot-excluded commits in 24 months -> 3268
git -C workdir/spree log --no-merges --since=2024-07-17 --format='%an' \
  | grep -Evi '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot' | wc -l
# Bot audit (Amendment 2): mintlify[bot] 147, github-actions[bot] 42, dependabot[bot] 12
git -C workdir/spree log --no-merges --since=2024-07-17 --format='%an <%ae>' \
  | grep -Ei '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|mintlify' | sort | uniq -c

# 4. Merge convention: 99 merges vs 3469 non-merge in 24mo; 86/200 subjects end (#NNNN) -> mixed
git -C workdir/spree log --since=2024-07-17 --merges --oneline | wc -l
git -C workdir/spree log --no-merges -200 --format='%s' | grep -cE '\(#[0-9]+\)$'

# 5. loc_total: repo-wide minus vendored/installed -> SUM code 436388
(cd workdir/spree && cloc . --json --quiet --fullpath \
  --not-match-d='(vendor|node_modules|\.git)')

# 6. loc_application: excludes tests, locales, sample data, fixtures, docs,
#    and non-deployable TS packages (npm SDKs, cli, scaffolder, docs bundle,
#    starter/example). packages/dashboard{,-core,-ui} KEPT: frontend application
#    code served by the deployable (spree_dashboard gem). Sum over source
#    languages only (Ruby, ERB, TypeScript, JavaScript, CSS, HTML; JSON/YAML/
#    Markdown/SVG treated as data assets) -> 136998 (Ruby 62813, TS 51620,
#    ERB 13422, JS 5679, CSS 3437, HTML 27)
(cd workdir/spree && cloc . --json --quiet --fullpath \
  --not-match-d='(vendor|node_modules|\.git|/spec|__tests__|/locales|sample_data|fixtures|^\./docs|packages/(sdk|sdk-core|admin-sdk|cli|create-spree-app|docs|dashboard-starter|dashboard-plugin-example))')

# 7. Module-map coverage: named-module files / mapped files -> 3362/3372 = 0.997
(cd workdir/spree && git ls-files 'spree/**' \
  | grep -vE '/vendor/|/node_modules/|/config/locales/|/db/sample_data/' | wc -l)
(cd workdir/spree && git ls-files 'spree/core/**' 'spree/api/**' 'spree/admin/**' 'spree/dashboard/**' 'spree/emails/**' \
  | grep -vE '/vendor/|/node_modules/|/config/locales/|/db/sample_data/' | wc -l)

# 8. Stratification facts evidence
#    boundary_decl = gemspec: spree/{core,api,admin,dashboard,emails}/*.gemspec
grep -E "add_dependency 'spree" workdir/spree/spree/*/*.gemspec workdir/spree/spree/spree.gemspec
#    boundary_enforcement = structural: per-gem isolated bundle + per-gem test-app
#    matrix in CI (each gem's suite runs from its own dir with its own Gemfile)
#    boundary_ci_blocking = true: tests.yml triggers on pull_request for spree/**
grep -nE 'name:|working-directory|matrix|project|bundle' workdir/spree/.github/workflows/tests.yml | head -60
# Packwerk check: none found
grep -ril packwerk workdir/spree/spree --include='Gemfile*' ; ls workdir/spree/packwerk.yml 2>/dev/null
