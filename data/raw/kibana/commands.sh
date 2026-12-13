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

# =============================================================================
# Stage: Phase 3 FULL EVALUATION (2026-07-18)
# Repo: elastic/kibana @ e637780dd067ba174b6223065da80671b96c6367 (verified below)
# Tools: git 2.50.1 (Apple Git-155), python3.13.0 (stdlib), BSD grep, cloc 2.10
# LOC values reused from the screening cloc runs above (identical SHA).
# Execute from the lab root.

# --- pin verification --------------------------------------------------------
git -C workdir/kibana rev-parse HEAD    # -> e637780dd067ba174b6223065da80671b96c6367

# --- actual + declared module graph (full, 1,230 modules) --------------------
# scripts/kibana_graph.py: regex import scan (import/export-from/require/import())
# over git ls-files src x-pack packages, tests excluded per frozen map; @kbn/<pkg>
# specs resolve to module ids directly (enforced uniform_imports convention);
# declared graph = per-module tsconfig kbn_references (string-aware JSONC parse)
# + plugin manifest requiredPlugins/requiredBundles/optionalPlugins.
python3.13 scripts/kibana_graph.py      # -> data/raw/kibana/graph.json
# edges_actual 11827; edges_declared 13534 (664 optional); violations_full 103
# (126 sites of 85,859); declared_unused_full 1810; SCCs [368,3,2]; newman_q 0.652

# --- spot verification of scanned edges (graph_precision: scan-verified) -----
grep -n "from '@kbn/es-query'" workdir/kibana/src/platform/plugins/shared/data/common/query/timefilter/get_time.ts
grep -rn "from '@kbn/synthtrace-client'" workdir/kibana/src/platform/packages/shared/kbn-synthtrace/index.ts
grep -rln "security-solution-serverless" workdir/kibana/x-pack/solutions/security/plugins/security_solution --include="*.ts" --include="*.tsx" | grep -vE "(^|/)(cypress|test|tests|__tests__|mocks|e2e)(/|$)|\.(test|spec|mock)\."
#   -> scripts/telemetry/build_ebt_data_view.ts (the one sampled violation: script
#      file outside tsconfig scope)

# --- giant-repo sampling (protocol step 10) + sampled-scope metrics ----------
python3.13 scripts/kibana_sampled.py    # seed 20260718
# -> data/raw/kibana/sampled.json (central 10 + stratified random 10, sampled
#    violations 1/640, declared_unused 93, complexity_concentration 7.4882)
# -> data/raw/kibana/isi_candidates.json (20 seeded sites; classified in
#    data/raw/kibana/isi-sample.md)

# --- api_boundary_ratio (full population, entrypoint convention) -------------
# inline python3.13 (recorded here): grep -rnoE "from '@kbn/[^']+'" over
# src x-pack packages, test paths excluded; sanctioned = bare root import OR
# subpath in {public,server,common} OR manifest extraPublicDirs (no package.json
# exports maps exist in-tree).
# -> total 86590, bare 52005, sanctioned 25378, leaks 9207 => ratio 0.8937

# --- contract stability (sampled 20 modules, v9.3.0 vs v9.4.0) ---------------
git -C workdir/kibana rev-parse v9.3.0 v9.4.0
# inline python3.13 (recorded here): export-name sets of each sampled module's
# entry files at both tags via `git show <tag>:<path>` (export decl + export{}
# names, export* followed one level); stability = kept/prev aggregated.
# -> data/raw/kibana/contract_stability.json (aggregate 0.9931, prev 1601 symbols)

# --- CCI (full history, frozen map, Amendment 2 bots + service accounts) -----
GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.commitGraph GIT_CONFIG_VALUE_0=false \
python3.13 scripts/git_cci.py --repo workdir/kibana --map data/module-maps/kibana.json \
  --pin-date 2026-07-17 \
  --exclude-authors '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|kibanamachine|elasticmachine' \
  > data/raw/kibana/cci.json
# -> n50 0.32, n200 0.335, months12 0.3687 (13,623 commits), bots excluded 4438
git -C workdir/kibana log --no-merges -n 1500 --format='%s' | grep -oE '\(#[0-9]+\)$' | sort | uniq -d | wc -l
#   -> 5 duplicate PR numbers in 1500 (squash: per-PR grouping = identity within rounding)

# --- cycles composition + declared-graph SCC (inline python3.13, recorded) ---
# largest actual SCC 368: 2754 internal edges, 48% pure type-only; removing pure
# type-only edges -> largest SCC 39; declared graph itself: 1 SCC of 127.

# --- Study A adoption evidence ----------------------------------------------
wc -l workdir/kibana/.github/CODEOWNERS                                   # 3835, auto-generated from kibana.jsonc owners
grep -E '"(elastic-apm-node|@opentelemetry/api)"' workdir/kibana/package.json
grep -rl "router.versioned" workdir/kibana/src workdir/kibana/x-pack --include="*.ts" | wc -l   # 767
grep -rE "\.versioned\.(get|post|put|delete|patch)\(" workdir/kibana/src workdir/kibana/x-pack --include="*.ts" | wc -l  # 32
grep -rE "modelVersions\s*:" workdir/kibana/src workdir/kibana/x-pack --include="*.ts" | wc -l  # 222
grep -rE "\.registerType\(" workdir/kibana/src workdir/kibana/x-pack --include="*.ts" | wc -l   # 656
grep -rE "\.(registerTrigger|registerAction|attachAction)\(" workdir/kibana/src workdir/kibana/x-pack --include="*.ts" --include="*.tsx" | wc -l  # 35
grep -rE "expressions\.(registerFunction|registerType|registerRenderer)\(" workdir/kibana/src workdir/kibana/x-pack --include="*.ts" | wc -l  # 174
grep -rE "registerReactEmbeddableFactory\(|registerEmbeddableFactory\(" workdir/kibana/src workdir/kibana/x-pack --include="*.ts" --include="*.tsx" | wc -l  # 5
grep -rniE "saga|outbox" workdir/kibana/x-pack/platform/plugins/shared/task_manager/server --include="*.ts" | head -3   # no hits
grep -n "skip_ci_on_only_changed\|always_require_ci" workdir/kibana/.buildkite/pull_requests.json
grep -rn "logger.get('plugins'" workdir/kibana/src/core/packages/plugins/server-internal/src   # plugin_context.ts:99
# plugin DI wiring counts (inline python3.13 over mapped kibana.jsonc manifests):
#   requiredPlugins 1463, optionalPlugins 667, requiredBundles 391 across 248 plugin manifests

# --- smell study eligibility gate (2026-12-05) ---
# Gates G-3 (table ownership) and G-4 (application shell) of analysis/SMELL-RULEBOOKS.md Part 1.
# Structure only; files are read from the pinned tree, the clone is not modified.
# git -C workdir/kibana rev-parse HEAD                                   # equals the sha in data/repos.csv
# python3.13 scripts/smells_gate_tsjs_a.py --self-check                    # self-check ok
# python3.13 scripts/smells_gate_tsjs_a.py kibana                        # writes data/raw/kibana/smells/gate.json
# (cd workdir/kibana && cloc --quiet --json src/cli/kibana/dist.js src/cli/kibana/dev.js src/cli/kibana/cli.js src/cli/serve/serve.js)   # code 505, cross-check of loc
# git -C workdir/kibana ls-files | grep -E "\.(sql|prisma)$"                    # none

# --- smell study gate G-6, prospective-test preconditions (2026-12-05) ---
python3.13 scripts/smells_gate.py history kibana
# rerun 2026-12-05 after Amendments 1 to 4 of analysis/SMELL-RULEBOOKS.md: same gate and history commands as above

# rerun 2026-12-06 after Amendments 5 and 6 (analysis/SMELL-RULEBOOKS.md): same gate commands as above; output unchanged unless the amendment text says otherwise
# rerun 2026-12-07 under Amendment 8 (ownership chain)
python3.13 scripts/smells_gate_tsjs_a.py kibana
# 2026-12-07 frozen-based smell values (SC1, SC4, BE1, SC2), all corpus repositories in one run
# python3.13 scripts/smells_frozen.py
# rerun 2026-12-07 under Amendment 9 (ownership chain readings)
python3.13 scripts/smells_gate_tsjs_a.py --self-check
python3.13 scripts/smells_gate_tsjs_a.py kibana

# 2026-12-13 symbol graph (I2): BE1 symbol reading and EV3
# sampled frame of data/raw/kibana/sampled.json; whole-population and listed-order-matcher readings are variants in symbols.json
python3.13 scripts/smells_symbols_tsjs_a.py kibana
# 2026-12-13 uniform BE1 (symbol reading) and EV3 values, rulebook Amendment 11; all repositories in one run
# python3.13 scripts/smells_symbols.py
