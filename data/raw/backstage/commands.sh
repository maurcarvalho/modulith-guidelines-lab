#!/bin/bash
# Screening commands: backstage/backstage
# Clone URL: https://github.com/backstage/backstage.git
# Pinned SHA: 79c1d5836203d1876c6fde9b9a19c517236331d6
# Clone date: 2026-07-17
# Phase 2 SCREENING only (blind rule: no Study B metrics computed).
# Execute from the lab root. Tools: git 2.x, cloc 2.10, python3.

# 1. Clone (full history, no old blobs)
git clone --filter=blob:none https://github.com/backstage/backstage.git workdir/backstage
cd workdir/backstage

# 2. Pin SHA + history depth (gate a)
git rev-parse HEAD                              # 79c1d5836203d1876c6fde9b9a19c517236331d6
git log --reverse --format=%ci | head -1        # 2020-01-25 -> ~6.5 years
git log -1 --format=%ci                         # 2026-07-17

# 3. Activity gate (b): non-merge commits, 24 months, bot audit (Amendment 2)
git log --no-merges --since="24 months" --oneline | wc -l          # 13332
git log --no-merges --since="24 months" --format='%an|%ae' \
  | grep -icE '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot'
# -> 1810 (renovate[bot] 1553, dependabot[bot] 134, github-actions[bot] 105,
#          copilot-swe-agent[bot] 17, imgbot[bot] 1)
# service-account audit: top-25 author list reviewed; no non-[bot] service
# accounts found (high-volume 'milliehartnt123' verified human: docs commits)
git log --no-merges --since="24 months" --format='%an|%ae' | sort | uniq -c | sort -rn | head -25
git log --no-merges --author="milliehartnt123" --oneline | head -5
# commits24mo (bot-excluded) = 13332 - 1810 = 11522

# 4. Monolith gate (c): single deployable platform composed of in-repo plugins
grep -c "backend.add" packages/backend/src/index.ts   # 27 backend plugin features
grep -n "app-backend" packages/backend/src/index.ts   # :46 backend serves the frontend
grep -c '"@backstage/plugin-' packages/app/package.json  # 31 frontend plugin deps
head -25 packages/backend/Dockerfile                  # one image for the platform
ls docs/deployment/                                   # docker.md k8s.md scaling.md
grep -n '"docker-build"' package.json                 # root builds ONE backend image
# judgment PASS with counter-evidence logged in data/module-maps/backstage.md

# 5. LOC gates (d): canonical cloc invocations (cloc 2.10)
# loc_total: repo-wide minus vendored/generated
cloc --json --quiet --fullpath \
  --not-match-d='(^|/)(\.git|\.yarn|node_modules|dist|dist-types|dist-storybook)(/|$)' \
  --not-match-f='yarn\.lock' . > cloc_total.json
# SUM code = 1674577 (Markdown docs dominate: 833625; TypeScript 687281)
# loc_application: packages/ + plugins/ source, minus tests/stories/fixtures
cloc --json --quiet --fullpath \
  --not-match-d='(^|/)(\.git|node_modules|dist|dist-types|__mocks__|__fixtures__|__testUtils__|__snapshots__|fixtures|e2e-tests|e2e-test|e2e-test-utils)(/|$)' \
  --not-match-f='(\.test|\.spec|\.stories)\.(ts|tsx|js|jsx|cjs|mjs)$|yarn\.lock' \
  packages plugins > cloc_app.json
# loc_application = code languages only (TypeScript 303461 + JavaScript 7087 +
# CSS 13077 + Handlebars 2413 + Mustache 465 + HTML 280) = 326783
# (Markdown api-reports/CHANGELOGs, JSON, YAML, Text, SVG excluded as data/docs)
# scope cross-check: TS outside packages+plugins is docs-ui 17333, microsite
# 2949, scripts 155, workspaces/ui 0 (97 total LOC: nested workspace scaffold)

# 6. Module-map gate (e): yarn workspaces, explicit config
python3 -c "import json; print(json.load(open('package.json'))['workspaces'])"
# -> ['packages/*', 'plugins/*']
ls -d packages/*/ | wc -l                             # 71
ls -d plugins/*/ | wc -l                              # 158
# every matched dir has package.json (enumeration script) -> 229 named modules
# coverage: files inside named module dirs / files in map scope
find packages plugins -maxdepth 1 -type f | wc -l     # 1 stray file
find packages plugins -type f | wc -l                 # 9567 -> coverage 9566/9567

# 7. Boundary enforcement facts (Study A stratification)
cat packages/eslint-plugin/index.js
# plugin:@backstage/recommended: no-undeclared-imports=error,
# no-forbidden-package-imports=error, no-relative-monorepo-imports=error,
# no-self-package-imports=error, no-mixed-plugin-imports=warn
grep -n "plugin:@backstage/recommended" packages/cli/config/eslint-factory.js
grep -n "repo lint" .github/workflows/ci.yml          # "lint changed packages"
grep -n "continue-on-error" .github/workflows/ci.yml  # no matches -> blocking
sed -n 1,10p .github/workflows/ci.yml                 # on: pull_request

# 8. Merge convention
git log --since="24 months" --merges --oneline | wc -l   # 5618 'Merge pull request #N'
git log --no-merges --since="24 months" --format='%s' | grep -cE '\(#[0-9]+\)$'  # 254
# -> merge-commit convention (merge density ~30%, squash-suffix share tiny)
