#!/usr/bin/env bash
# twentyhq/twenty — screening (Phase 2) command log
# Clone URL: https://github.com/twentyhq/twenty.git
# Pinned SHA: dcd6683cac80aa3d0c9ec199372cacc8020b5e64
# Clone date: 2026-07-17
# Tools: git 2.50.1, cloc 2.10, python 3.x (stdlib)
# Execute from the lab root. Blind screening: no dependency graph, no CCI, no ISI.

# 1. Clone (full history, no old blobs; gates + merge convention need history)
git clone --filter=blob:none https://github.com/twentyhq/twenty.git workdir/twenty

# 2. Pin SHA, history depth (gate a), raw commit total
git -C workdir/twenty rev-parse HEAD                                   # dcd6683cac80aa3d0c9ec199372cacc8020b5e64
git -C workdir/twenty log --reverse --format='%ad' --date=short | head -1   # 2022-12-01 -> 3.6 years
git -C workdir/twenty log -1 --format='%ad' --date=short               # 2026-07-17
git -C workdir/twenty rev-list --count HEAD                            # 13699

# 3. Activity gate (b): non-merge, bot-excluded commits in 24 months (Amendment 2)
git -C workdir/twenty log --no-merges --since=2024-07-17 --format='%an <%ae>' | sort | uniq -c | sort -rn | head -30   # bot audit
git -C workdir/twenty log --no-merges --since=2024-07-17 --format='%an <%ae>' \
  | grep -viE '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot' | wc -l   # 8612 (>= 200: PASS)

# 4. Monolith criterion (c): single deployable platform
grep -E "image:|services:|^  [a-z-]+:" workdir/twenty/packages/twenty-docker/docker-compose.yml | head -20
# server + worker both run image twentycrm/twenty:${TAG}; db/redis are infra. PASS.

# 5. Boundary mechanism facts (stratification)
grep -n -i "boundar" workdir/twenty/packages/twenty-server/.oxlintrc.json workdir/twenty/packages/twenty-front/.oxlintrc.json
sed -n '80,140p' workdir/twenty/packages/twenty-server/.oxlintrc.json   # twenty/enforce-module-boundaries "error", scope:backend -> shared|backend
sed -n '125,175p' workdir/twenty/packages/twenty-front/.oxlintrc.json   # scope:frontend -> shared|frontend
ls workdir/twenty/packages/twenty-oxlint-rules/rules                    # enforce-module-boundaries.ts (custom oxlint port of the Nx rule)
head -30 workdir/twenty/packages/twenty-server/project.json             # tags: ["scope:backend"]
grep -nE "lint|affected|changed" workdir/twenty/.github/workflows/ci-server.yaml | head -20  # server-lint-typecheck job, nx-affected, tasks lint,typecheck
grep -nE "lint|affected|changed" workdir/twenty/.github/workflows/ci-front.yaml | head -20   # matrix task lint via nx-affected
grep -c continue-on-error workdir/twenty/.github/workflows/ci-server.yaml   # 0 -> lint job blocks

# 6. Size gate (d): cloc 2.10
# loc_total: repo-wide minus vendored dirs
cloc --json --quiet --fullpath --not-match-d '(node_modules|\.git|dist|build|coverage|vendor)' workdir/twenty
# SUM code = 2223885
# loc_application: deployable closure packages, canonical exclusions, code languages
# (TypeScript, JavaScript, SCSS, CSS, HTML, GraphQL, SQL) summed from the JSON output
cloc --json --quiet --fullpath \
  --not-match-d '(node_modules|dist|build|coverage|generated|generated-metadata|generated-admin|locales|__tests__|__mocks__|__stories__|__fixtures__|testing|test/|\.storybook)' \
  --not-match-f '(\.spec\.|\.test\.|\.integration-spec\.|\.stories\.|\.mock\.)' \
  workdir/twenty/packages/twenty-server workdir/twenty/packages/twenty-front \
  workdir/twenty/packages/twenty-shared workdir/twenty/packages/twenty-ui \
  workdir/twenty/packages/twenty-emails workdir/twenty/packages/twenty-front-component-renderer \
  workdir/twenty/packages/twenty-client-sdk workdir/twenty/packages/twenty-sdk
# code-language sum = 834964 (TypeScript 826913) -> >= 50k: PASS

# 7. Module-map viability (e): named-module enumeration + coverage
# Rule: family dir with >= 1 NestJS *.module.ts, family-qualified name; + 3 backend lib packages.
# Programmatic enumeration and coverage (script inline, stdlib only): walks
# packages/twenty-server/src/{modules,engine/core-modules,engine/metadata-modules},
# names dirs containing *.module.ts, counts non-test .ts files.
# Output: named=146 (17+70+56+3); coverage = 4504/6638 = 0.679
# Frozen map written to data/module-maps/twenty.json + twenty.md

# 8. Merge convention
git -C workdir/twenty log --since=2024-07-17 --oneline | wc -l          # 10288
git -C workdir/twenty log --since=2024-07-17 --merges --oneline | wc -l # 0
git -C workdir/twenty log --no-merges --since=2024-07-17 --format='%s' | grep -cE '\(#[0-9]+\)$'  # 10193 -> squash
