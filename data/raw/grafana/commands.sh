#!/usr/bin/env bash
# Repo: grafana/grafana
# Clone URL: https://github.com/grafana/grafana.git
# Pinned SHA: 5342253d0a4b144ab825c8ce055c7cff22fb105e
# Clone date: 2026-07-17
# Stage: Phase 2 SCREENING (blind: no Study B metrics computed)
# Tools: git 2.50.1 (Apple Git-155), cloc 2.10, python3 (stdlib only)
# Execute from the lab root.

set -euo pipefail

# --- clone + pin -------------------------------------------------------------
git clone --filter=blob:none https://github.com/grafana/grafana.git workdir/grafana
cd workdir/grafana
git rev-parse HEAD                        # -> 5342253d0a4b144ab825c8ce055c7cff22fb105e
git log -1 --format='%ci'                 # -> 2026-07-17 23:40:25 +0100

# --- gate (a): history depth -------------------------------------------------
git log --reverse --format='%ad %H' --date=short | head -1   # -> 2013-01-25 (13.5 years)
git rev-list --count HEAD                                    # -> 71179 commits

# --- gate (b): activity, 24 months, non-merge, bot-excluded (Amendment 2) ----
git log --no-merges --since=2024-07-17 --format='%H' | wc -l   # -> 18725 raw
git log --merges   --since=2024-07-17 --format='%H' | wc -l    # -> 0 merges
# bot/service-account audit (top authors + pattern sweep):
git log --no-merges --since=2024-07-17 --format='%an <%ae>' | sort | uniq -c | sort -rn | head -25
git log --no-merges --since=2024-07-17 --format='%an <%ae>' \
  | grep -iE '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|automation|-bot|bot@|machine|crowdin|grafanabot' \
  | sort | uniq -c | sort -rn
# found (all matched by the standard [bot] pattern; no extra service accounts):
#   renovate[bot] 927, grafana-pr-automation[bot] 371, dependabot[bot] 196,
#   renovate-sh-app[bot] 91, grafana-delivery-bot[bot] 87, alerting-team[bot] 60,
#   github-actions[bot] 38, cursor[bot] 8
git log --no-merges --since=2024-07-17 --format='%an <%ae>' \
  | grep -icvE '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot'
# -> 16978 bot-excluded non-merge commits in 24 months (gate needs >= 200)

# --- merge convention ----------------------------------------------------------
git log --no-merges -30 --format='%s' | grep -cE '\(#[0-9]+\)$'   # -> 30 of 30
# 0 merge commits in the 24-month window => squash

# --- gate (c): monolith criterion (evidence inspected) -------------------------
# Dockerfile: single image, ENTRYPOINT ["/usr/share/grafana/bin/grafana","server",...]
grep -nE 'ENTRYPOINT|CMD' Dockerfile | tail -4
# Makefile: build = build-go build-js -> one tar.gz distribution
grep -nE '^build|^run' Makefile | head -8
# go.work: all apps/* and pkg/* module units compiled into the one server binary
cat go.work
ls pkg/cmd    # grafana, grafana-cli, grafana-server (aliases/admin CLI of one app)

# --- gate (d): LOC (canonical cloc invocations) --------------------------------
# loc_total: repo-wide minus VCS + vendored (node_modules is not committed)
cloc --json --quiet --fullpath \
  --not-match-d '(^|/)(\.git|node_modules|public/vendor)(/|$)' .
# -> SUM.code 3961893 (top: JSON 1372680, Go 1173497, TypeScript 1152959)

# loc_application: application scope with the canonical exclusion list
# (same list as data/module-maps/grafana.json "exclude"); code languages only
cloc --json --quiet --fullpath \
  --not-match-d '(^|/)(\.git|node_modules|public/vendor|pkg/generated|pkg/mocks|pkg/tests|e2e-playwright|devenv|docs|emails|hack|scripts|packaging|grafana-mixin|kinds|cue\.mod|public/locales|public/test|contribute|testdata|test-data|fixtures|__fixtures__|__mocks__|mocks|__snapshots__|public/dashboards|public/gazetteer|public/maps|public/img|public/fonts|apps/example|pkg/build/wire|pkg/codegen|pkg/plugins/codegen|packages/grafana-eslint-rules|packages/grafana-plugin-configs|packages/grafana-test-utils|packages/grafana-e2e-selectors|packages/get-document|packages/mapbox-jsonlint-lines-primitives)(/|$)' \
  --not-match-f '(_test\.go$|\.test\.(ts|tsx|js|jsx)$|\.spec\.(ts|tsx)$|_gen\.go$|\.gen\.go$|\.pb\.go$|_generated\.go$|zz_generated[^/]*\.go$)' \
  pkg apps public/app public/sass packages embed.go
# -> loc_application = Go 467707 + TypeScript 654038 + JavaScript 1208
#    + SCSS 4661 + CSS 59 + HTML 241 = 1127914

# --- gate (e): module map (frozen) ---------------------------------------------
cd ../..   # back to lab root
# explicit units inventoried inside the repo first:
#   find public/app/plugins -name plugin.json | wc -l      -> 44
#   find apps pkg -name go.mod                              -> 22 apps + 10 pkg + 1 testdata
#   ls pkg/services | wc -l                                 -> 75 domain dirs
#   ls public/app/features | wc -l                          -> 56 domain dirs
python3 scripts/grafana_module_map.py
# -> {"modules_named": 214, "mapped_files": 9336, "named_files": 7679, "coverage": 0.823}
# writes data/module-maps/grafana.json

# --- stratification facts (evidence) --------------------------------------------
cd workdir/grafana
# boundary_decl (manifest): plugin.json per core plugin; per-app go.mod units in go.work
# boundary_enforcement (dedicated-tool):
grep -n 'depguard' .golangci.yml                 # depguard rules deny apps/* and pkg
                                                 # lib modules from importing grafana core
grep -n 'no-restricted-paths' eslint.config.js   # line 525: zone forbids core plugins
                                                 # from importing Grafana core packages
# boundary_ci_blocking (true):
grep -c 'continue-on-error' .github/workflows/go-lint.yml    # -> 0 (golangci-lint on PRs)
grep -n 'yarn run lint' .github/workflows/frontend-lint.yml  # lines 52-53/80-81, on PRs

# =============================================================================
# Stage: HELD-OUT REPLICATION, full evaluation (analysis/EXTENSION-PLAN.md E1)
# Repo: grafana/grafana   Clone URL: https://github.com/grafana/grafana.git
# Pinned SHA: 5342253d0a4b144ab825c8ce055c7cff22fb105e   Clone date: 2026-07-17
# Measured: 2026-11-18. Frozen map data/module-maps/grafana.json consumed as is.
# Tools: git 2.50.1, go 1.23.2 (go/parser only; GOTOOLCHAIN=local), python3.13
#        (stdlib only), cloc 2.10, ripgrep 14.1.1. Execute from the lab root.
# =============================================================================
git -C workdir/grafana rev-parse HEAD     # -> 5342253d0a4b144ab825c8ce055c7cff22fb105e

# --- LOC by language (same canonical cloc command as the screening block) -----
# rerun of the loc_application command above -> workdir/grafana-out/cloc_app.json
# -> TypeScript 654038, Go 467707, SCSS 4661, JavaScript 1208, HTML 241, CSS 59 = 1127914

# --- actual graph: Go half (syntax-tree import parse, all build configs) ------
mkdir -p workdir/grafana-out
GOTOOLCHAIN=local GOFLAGS=-mod=mod go run scripts/grafana_goimports.go workdir/grafana pkg apps \
  > workdir/grafana-out/go_imports.tsv 2> workdir/grafana-out/go_imports.err
# -> 48678 rows, 6113 files; 1 parse failure (pkg/build/wire testdata, excluded tree)

# --- graph, declared graph, violations, health, sample, ISI draw (seed 20261118)
python3.13 scripts/grafana_graph.py > workdir/grafana-out/graph_run.json
# self-check inside: mapped files 9336, named 7679 (= screening numbers)
# -> graph.json declared.json violations.json metrics_graph.json sampled.json
#    isi_candidates.json spotcheck.json (all under data/raw/grafana/)
# -> 40620 reference sites, 20355 cross-module (Go 6321, TS 14034), 1810 edges on
#    215 nodes (214 named + residual); 1 SCC of 190; fan-in/out median 3/6;
#    instability 0.5764; attraction 0.7395 (residual, fan-in 159; named-only
#    0.4907 fe-grafana-data); Newman Q 0.4385 (named-only 0.5021, Go 0.1715, TS 0.4621)
# -> declared: 55 direct go.mod require pairs (28 units + root); unused 0
# -> violations 2 of 79 checked edges (sources: tiers 1a, 1b, and the 9 core
#    plugins under depguard coreplugins + the ESLint zone); both are depguard
#    deny breaches: app-secret -> lib-apimachinery, lib-storage-unified-resource-kv
#    -> lib-util-sqlite. ESLint zone: 2095 import sites checked, 0 breaches.
#    Residual-sourced depguard breaches (apistore/resource subtrees): 8 edges,
#    reported separately. depguard allow-listed edges: 4, all go.mod-declared.
# -> api boundary 15806/15826 = 0.9987 (Go internal/ rule + tier 1d exports maps)
# -> spot check: 15/15 seeded TS sites in spotcheck.json resolve to the right file

# --- exported-surface proxy: complexity concentration (full graph, HEAD) ------
python3.13 scripts/grafana_surface.py --root workdir/grafana > data/raw/grafana/surface.json
# -> largest fe-grafana-api-clients 2916 / average 139.82 = 20.8554

# --- contract stability: two latest repo-global minor tags, 20 sampled modules -
git -C workdir/grafana tag | grep -E '^v[0-9]+\.[0-9]+\.[0-9]+$' | sort -V | tail -12   # -> v13.0.0, v13.1.0
for t in v13.0.0 v13.1.0; do
  git -C workdir/grafana worktree add --no-checkout ../grafana-tag-$t $t
  (cd workdir/grafana-tag-$t && git sparse-checkout set --no-cone '/pkg/' '/apps/' '/public/app/' '/packages/' && git checkout -q $t)
done
python3.13 scripts/grafana_surface.py --old workdir/grafana-tag-v13.0.0 --new workdir/grafana-tag-v13.1.0 \
  --modules "$(python3.13 -c "import json;print(','.join(json.load(open('data/raw/grafana/sampled.json'))['sampled']))")" \
  > data/raw/grafana/contract_stability.json
# -> kept 9316 / prev 10351 = 0.9000 (fe-feature-panel-screenshot absent at v13.0.0: n/c)
for t in v13.0.0 v13.1.0; do git -C workdir/grafana worktree remove --force ../grafana-tag-$t; done

# --- CCI (Amendment 2: standard pattern + the 8 screening [bot] accounts) -----
# data/raw/grafana/cci_map.json = frozen named modules in order + residual LAST
# (generated inline from data/module-maps/grafana.json; git_cci.py is first-match)
B='\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|grafana-pr-automation|renovate-sh-app|grafana-delivery-bot|alerting-team|cursor'
GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.commitGraph GIT_CONFIG_VALUE_0=false \
python3.13 scripts/git_cci.py --repo workdir/grafana --map data/raw/grafana/cci_map.json \
  --pin-date 2026-07-17 --exclude-authors "$B" > data/raw/grafana/cci.json
# -> n50 0.30, n200 0.32, months12 0.3659 (8314 commits); 3583 bot commits excluded
GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.commitGraph GIT_CONFIG_VALUE_0=false \
python3.13 scripts/git_cci.py --repo workdir/grafana --map data/module-maps/grafana.json \
  --pin-date 2026-07-17 --exclude-authors "$B" > data/raw/grafana/cci_named_only.json
# -> named-only variant: n50 0.30, n200 0.315, months12 0.351 (6347 commits)
python3.13 scripts/grafana_cci_per_pr.py > data/raw/grafana/cci_per_pr.json
# -> per-PR 0.3657 over 8292 units (squash: near identity)

# --- string-reference channels (run inside workdir/grafana; non-test files) ---
# G='--glob=!**/*_test.go --glob=!**/*.test.* --glob=!**/testdata/** --glob=!**/mocks/** --glob=!**/wire_gen.go --glob=!pkg/build/**'
# rg -c $G 'wire\.Build\('  pkg apps -tgo   -> 95     rg -c $G 'wire\.NewSet\(' -> 65
# rg -c $G 'wire\.Bind\('   pkg apps -tgo   -> 186
# rg -c '^\s+[\w.]+\.(Provide\w*|New\w*)\s*,\s*$' pkg/server/wire.go pkg/server/wireexts_oss.go -> 217 + 68 = 285
# rg -c $G '\.Publish\(ctx|bus\.Publish\(|Bus\.Publish\(|\.bus\.Publish\(' pkg -tgo -> 36
# rg -c $G 'AddEventListener\(' pkg -tgo                                    -> 25
# rg -c '^\s+case \w+' pkg/services/pluginsintegration/coreplugin/coreplugins.go -> 10
# rg -c "^\s+'core:plugin/" public/app/features/plugins/built_in_plugins.ts -> 37
# rg -c $G 'importPanelPlugin\(|importDataSourcePlugin\(|importAppPlugin\(|getPanelPluginMeta\(|getDataSourceSrv\(\)\.get\(' public/app packages -tts -> 87
# rg -c $G 'appEvents\.(publish|subscribe|emit|on)\(|getAppEvents\(\)\.(publish|subscribe)\(|\.publish\(new \w+Event' public/app packages -tts -> 244
# rg -c $G 'eventBus\.(subscribe|publish|getStream)\(' public/app packages -tts -> 47

# --- Study A adoption evidence (inside workdir/grafana) -----------------------
# wc -l .github/CODEOWNERS -> 1415; rg -c '^/?(pkg/services/|apps/|public/app/features/|public/app/plugins/|packages/)' -> 462
# eslint-suppressions.json: 581 files, per-file rule counts; 0 entries for import/no-restricted-paths
# rg -l 'AddMigration\(' pkg apps -tgo (non-test) by owner dir -> pkg/services/sqlstore 93, pkg/storage 6, authz 1, registry 1
# find apps -maxdepth 5 -type d -regex '.*/v[0-9][a-z0-9]*' | wc -l -> 45 versioned API-kind dirs
# rg -il 'outbox' / rg -ic '\bsaga\b|compensat' pkg apps -tgo (non-test) -> 1 unrelated hit (lease.go)
# ls .github/workflows | wc -l -> 93; rg -l 'paths:|dorny/paths-filter|detect-changes|changed-files' -> 36; .github/actions/change-detection
# rg -c 'go.opentelemetry.io/otel |prometheus/client_golang' go.mod -> 3
# pkg/services non-test: tracer sites 644, log.New("<name>") 231 (with apps), Subsystem: 125

# --- ISI: 20 sites, two-stage weighted, seed 20261118 (drawn by grafana_graph.py)
# frame: 780 pairs / 12226 sites incident to the 20 sampled modules; classified with
# analysis/ISI_Classification_Rulebook.md (Section 4 convention) -> data/raw/grafana/isi-sample.md
# -> contract 17, model 2, functional 1, intrusive 0: ISI 0.85; verified_share 0.0
