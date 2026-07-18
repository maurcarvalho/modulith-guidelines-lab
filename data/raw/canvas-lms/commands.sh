#!/bin/bash
# Screening commands: instructure/canvas-lms
# Clone URL: https://github.com/instructure/canvas-lms.git
# Pinned SHA: 1c9f0bb8013ed69c4f2efe11fd483025469b7e6c
# Clone date: 2026-07-17
# Phase 2 SCREENING only (blind rule: no Study B metrics computed).
# Execute from the lab root. Tools: git 2.x, cloc 2.10, python3.

# 1. Clone (full history, no old blobs)
git clone --filter=blob:none https://github.com/instructure/canvas-lms.git workdir/canvas-lms
cd workdir/canvas-lms

# 2. Pin SHA + history depth (gate a)
git rev-parse HEAD                              # 1c9f0bb8013ed69c4f2efe11fd483025469b7e6c
git log --reverse --format=%ci | head -1        # 2011-01-31 -> ~15.2 years
git log -1 --format=%ci                         # 2026-04-30

# 3. Activity gate (b): non-merge commits, 24 months, bot audit (Amendment 2)
git log --no-merges --since="24 months" --oneline | wc -l          # 15752
git log --no-merges --since="24 months" --format='%an|%ae' \
  | grep -icE '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk|svc\.|jenkins|service'
# -> only Jenkins|svc.cloudjenkins@instructure.com, 3566 commits (translation sync)
# commits24mo (bot-excluded) = 15752 - 3566 = 12186

# 4. Monolith gate (c): single Rails deployable
head config.ru                                   # run Rails.application
ls Gemfile.d/                                    # gems path-loaded into one process
ls docker-compose.yml Dockerfile.production      # one deployable image

# 5. LOC gates (d): canonical cloc invocations (cloc 2.10)
# loc_total: repo-wide minus vendored
cloc --json --quiet --fullpath \
  --not-match-d='(^|/)(vendor|node_modules|\.git|tmp|log)(/|$)' . \
  > cloc_total.json   # SUM code = 4486505 (YAML locales dominate: 1.71M)
# loc_application: source only, minus tests/locales/assets/docs/public
cloc --json --quiet --fullpath \
  --not-match-d='(^|/)(vendor|node_modules|\.git|tmp|log|public|doc|spec|__tests__|__mocks__|fixtures)(/|$)|config/locales|packages/translations' \
  --not-match-f='(_spec|\.test|\.spec)\.(rb|js|jsx|ts|tsx)$|Gemfile\.lock|yarn\.lock' . \
  > cloc_app.json
# loc_application = source languages only (Ruby 300509 + ERB 43136 +
# TypeScript 378547 + JavaScript 153541 + JSX 119028 + SCSS 39075 + CSS 1520 +
# Handlebars 9005 + GraphQL 6386) = 1050747
# NOTE: the two cloc runs must be sequential; concurrent runs interfered
# (empty/truncated JSON) on first attempt and were re-run.

# 6. Module-map gate (e): 52 gems with gemspecs + 6 plugin engines = 58 named
for d in gems/*/; do n=$(basename $d); [ "$n" = "plugins" ] && continue; \
  ls $d*.gemspec >/dev/null 2>&1 && echo "$n"; done | wc -l          # 52
for d in gems/plugins/*/; do ls $d*.gemspec >/dev/null 2>&1 && basename $d; done  # 6
find . -maxdepth 2 -name "packwerk.yml" -o -maxdepth 2 -name "package.yml"        # none

# 7. module_map_coverage (named / mapped, Ruby backend rb+erb, tests excluded)
find gems -type f \( -name '*.rb' -o -name '*.erb' \) \
  | grep -vE '(^|/)(spec|spec_canvas|test)(/|$)' | wc -l             # 420
find app lib config db script -type f \( -name '*.rb' -o -name '*.erb' \) \
  | grep -vE '(^|/)(spec|test)(/|$)' | wc -l                         # 3568
# coverage = 420 / (420+3568) = 0.105

# 8. Merge convention
git log --since="24 months" --oneline --merges | wc -l               # 0 -> rebase
git log -5 --format='%b' | grep -c Change-Id                         # 5 (Gerrit)

# 9. Enforcement evidence
grep -n "vendored" Jenkinsfile                    # line 603: /Canvas/test-suites/vendored-gems
cat build/new-jenkins/test-gems.sh                # errexit -> gems/test_all_gems.sh
cat gems/test_all_gems.sh                         # per-gem isolated test.sh, non-zero on failure
cat gems/bookmarked_collection/Gemfile            # path: deps between gems (declared edges)
ls .github/workflows                              # frontend.yml, claude*.yml, stale.yml only
