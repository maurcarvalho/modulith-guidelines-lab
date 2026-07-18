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
