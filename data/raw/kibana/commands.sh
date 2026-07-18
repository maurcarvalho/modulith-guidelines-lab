#!/usr/bin/env bash
# Repo: elastic/kibana
# Clone URL: https://github.com/elastic/kibana.git
# Pinned SHA: e637780dd067ba174b6223065da80671b96c6367
# Clone date: 2026-07-17
# Stage: Phase 2 SCREENING (blind: no Study B metrics computed)
# Tools: git 2.50.1 (Apple Git-155), cloc 2.10, python3 (stdlib only)
# Execute from the lab root.

set -euo pipefail

# --- clone + pin -------------------------------------------------------------
git clone --filter=blob:none https://github.com/elastic/kibana.git workdir/kibana
cd workdir/kibana
git rev-parse HEAD                        # -> e637780dd067ba174b6223065da80671b96c6367
git log -1 --format='%ci'                 # -> 2026-07-17 15:59:17 -0700

# --- gate (a): history depth -------------------------------------------------
git log --reverse --format='%ci' | head -1        # -> 2013-05-22 (13.2 years)
git rev-list --count HEAD                          # -> 106800 commits

# --- gate (b): activity, 24 months, non-merge, bot-excluded (Amendment 2) ----
git rev-list --count --no-merges --since=2024-07-17 HEAD   # -> 30310 raw
# bot/service-account audit:
git log --no-merges --since=2024-07-17 --format='%an <%ae>' \
  | grep -iE '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk|machine|-bot|bot@|automation' \
  | sort | uniq -c | sort -rn
# found: Kibana Machine (kibanamachine, backport bot, 1714), elastic-renovate-prod[bot] (692),
#        elastic-vault-github-plugin-prod[bot] (106), renovate[bot] (16),
#        github-actions[bot] (13), Elastic Machine (elasticmachine, 9)
git log --no-merges --since=2024-07-17 --format='%an <%ae>' \
  | grep -icvE '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|kibanamachine|elasticmachine'
# -> 27760 bot-excluded non-merge commits in 24 months (gate needs >= 200)

# --- merge convention --------------------------------------------------------
git log -30 --format='%s' --no-merges | grep -cE '\(#[0-9]+\)$'   # -> 30 of 30
git rev-list --count --merges --since=2024-07-17 HEAD              # -> 10
# => squash

# --- gate (d): LOC (canonical cloc invocations) ------------------------------
# loc_total (repo-wide; node_modules not committed, .git excluded):
cloc . --json --quiet --fullpath \
  --not-match-d='(^|/)(\.git|node_modules|build|target|\.es|\.chromium)(/|$)' \
  --report-file=cloc_total.json
# -> SUM code 13438235 (TypeScript 9548708; JSON 2722506; YAML 712974; JavaScript 204587; ...)

# loc_application (src x-pack packages; tests/examples/docs excluded; code languages summed):
cloc src x-pack packages --json --quiet --fullpath \
  --not-match-d='(^|/)(node_modules|test|tests|__tests__|__fixtures__|__mocks__|fixtures|mocks|e2e|cypress|test_suites|integration_tests|storybook|\.storybook|examples|test_serverless|ftr_e2e|plugin_functional|dev-tools|dev_docs|translations)(/|$)' \
  --not-match-f='\.(test|spec|stories|mock|mocks)\.(ts|tsx|js|jsx|mjs)$' \
  --report-file=cloc_app.json
# loc_application = sum of code languages (TS 4700207 + JS 119108 + CSS 8927 + SCSS 2201
#                   + peggy 674 + Handlebars 550 + HTML 391 + ANTLR 271) = 4832329

# --- gate (e): module map from kibana.jsonc manifests (mechanical) -----------
find . -name 'kibana.jsonc' -not -path './node_modules/*' | wc -l   # -> 1428
# Parse all manifests (JSONC-tolerant strip of comments/trailing commas), extract
# {path, id, type, group, visibility, plugin.id}, flag test/example paths with
# (^|/)(test|tests|__fixtures__|fixtures|examples|test_serverless|functional_test|
# plugin_functional|test_suites|dev-tools|dev_tools)(/|$)
# -> data/raw/kibana/manifests_all.json (1428 rows, 0 parse errors)
# Named modules = type in {plugin, shared-common, shared-browser, shared-server, core}
# AND not test/example path -> 1230 modules; frozen to data/module-maps/kibana.json
# Coverage: git ls-files src x-pack packages; keep \.(ts|tsx|js|jsx|mjs)$; drop test
# paths/suffixes and x-pack/{examples,performance}; longest-prefix match against
# module dirs -> 62472 / 64407 = 0.970
# (python snippets recorded in the screening session; stdlib json/re/subprocess only)

# --- stratification facts (Study A screening subset) -------------------------
# boundary_decl = manifest (kibana.jsonc per plugin/package; plugins declare
#   requiredPlugins/optionalPlugins; packages declare kbn_references in tsconfig.json)
ls packages/kbn-eslint-plugin-imports/src/rules/
grep -n "imports/" packages/kbn-eslint-config/.eslintrc.js
#   -> lines 439-447: no_unresolvable_imports, uniform_imports, no_unused_imports,
#      no_boundary_crossing, no_group_crossing_manifests, no_group_crossing_imports,
#      no_undeclared_plugin_target ... all 'error' in the base config
grep -n "quick_checks\|checks.sh\|lint.sh" .buildkite/pipelines/pull_request/base.yml
cat .buildkite/scripts/steps/lint.sh          # exits 1 on eslint failure; no soft_fail
cat .buildkite/scripts/steps/checks/quick_checks.txt   # includes checks/ts_projects.sh
