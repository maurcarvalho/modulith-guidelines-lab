#!/usr/bin/env bash
# Repo: vendure-ecommerce/vendure
# Clone URL: https://github.com/vendure-ecommerce/vendure.git
# Pinned SHA: 461da1a56a5cf701649fd74d324cec530cad4efb
# Clone date: 2026-07-17
# Phase: SCREENING (Phase 2). Blind rule: no Study B metrics computed.
# Tools: git 2.50.1 (Apple Git-155), cloc 2.10, python3 (stdlib only).
# Execute from the lab root.

# 1. Clone (full history, no old blobs; CCI-capable)
git clone --filter=blob:none https://github.com/vendure-ecommerce/vendure.git workdir/vendure
cd workdir/vendure
git rev-parse HEAD                                  # 461da1a56a5cf701649fd74d324cec530cad4efb

# 2. History gate: first and last commit dates
git log -1 --format='%ci'                           # 2026-07-17
git log --reverse --format='%ci' | head -1          # 2018-05-31  -> ~8.1 years

# 3. Activity gate: non-merge commits in 24 months, bot-excluded (Amendment 2)
git log --no-merges --since="24 months ago" --oneline | wc -l       # 2080
git log --no-merges --since="24 months ago" --format='%an <%ae>' | sort | uniq -c | sort -rn | head -25
#   -> bots in window: github-actions[bot] 123, vendure-ci-automation-bot[bot] 113
#      (vendure-ci-automation-bot[bot] is a per-repo service account; matched by the
#       standard \[bot\] pattern, no extra per-repo pattern needed)
git log --no-merges --since="24 months ago" --format='%an' \
  | grep -vE '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot' | wc -l   # 1844

# 4. Merge convention
git log --merges --since="24 months ago" --oneline | wc -l          # 279
git log --merges --since="24 months ago" --format='%s' | sort | uniq -c | sort -rn | head -5
#   -> merges are release-branch syncs ("Merge ... 'origin/master' into minor" x170, etc.),
#      not PR integration
git log --no-merges -100 --format='%s' | grep -cE '\(#[0-9]+\)$'    # 54 -> squash PRs + direct pushes
# -> mixed (squash-merged PRs + maintainer direct pushes + master<->minor back-merges)

# 5. Monolith criterion evidence
cat lerna.json                                       # packages/* fixed co-versioning at 3.7.1
head -60 package.json                                # single monorepo build/test pipeline (lerna run)
head -30 docker-compose.yml                          # "name: vendure-monorepo": single dev platform services
ls packages/dev-server                               # one dev harness boots the whole platform (index.ts + index-worker.ts)
ls .github/workflows/                                # one build_and_test.yml for the whole platform

# 6. LOC (canonical invocation)
# loc_total (repo-wide minus vendored/dist):
cloc --json --fullpath --not-match-d '(node_modules|/\.git|/dist/)' .
#   -> SUM code = 595922 (TypeScript 358911, Markdown 96136, PO 71788, JSON 35488, ...)
# loc_application: deployable-platform packages only, exclusions + code languages only
# (TypeScript, JavaScript, HTML, SCSS, CSS, Handlebars, GraphQL; JSON/YAML/MD/PO/SVG/Text dropped as data):
cloc --json --fullpath \
  --not-match-d '(node_modules|/\.git|/dist/|/e2e/|/fixtures/|/i18n/|/i18n-messages/|/locales/|/__tests__/|/test-plugins/|/mock-data/)' \
  --not-match-f '(\.spec\.tsx?$|\.test\.tsx?$|generated|\.d\.ts$)' \
  packages/core packages/common packages/admin-ui packages/admin-ui-plugin \
  packages/asset-server-plugin packages/email-plugin packages/graphiql-plugin \
  packages/harden-plugin packages/job-queue-plugin packages/telemetry-plugin \
  packages/dashboard
#   -> TypeScript 211782, HTML 13791, SCSS 7124, GraphQL 4292, JavaScript 1821,
#      Handlebars 236, CSS 145 => loc_application = 239191
# Per-package app LOC: same invocation per packages/<p> (core 103403, common 395,
# admin-ui 63530, dashboard 65593, admin-ui-plugin 872, asset-server-plugin 1313,
# email-plugin 1875, graphiql-plugin 484, harden-plugin 177, job-queue-plugin 1208,
# telemetry-plugin 341; scoped-out tooling: cli 9656, create 2239, dev-server 6301,
# testing 944, ui-devkit 998)

# 7. Module-map viability + coverage (11 named workspace packages; tooling scoped out)
ls packages                                          # 16 workspace packages
grep -rl "@VendurePlugin" packages/core/src --include="*.ts" | grep -v spec | head
#   -> decorator defined in packages/core/src/plugin/vendure-plugin.ts; five internal
#      core plugins under packages/core/src/plugin/*-plugin/
# Declared @vendure/* edges per package (transcribed to module-map log, later phases only):
for p in core common admin-ui dashboard admin-ui-plugin asset-server-plugin email-plugin \
         graphiql-plugin harden-plugin job-queue-plugin telemetry-plugin cli create \
         dev-server testing ui-devkit; do
  python3 -c "import json; d=json.load(open('packages/$p/package.json')); print('$p', sorted({k for s in ('dependencies','devDependencies','peerDependencies') for k in d.get(s,{}) if k.startswith('@vendure/')}))"
done
# Coverage: application-code files in named modules / all such files under packages/
find packages/core packages/common packages/admin-ui packages/dashboard packages/admin-ui-plugin \
     packages/asset-server-plugin packages/email-plugin packages/graphiql-plugin packages/harden-plugin \
     packages/job-queue-plugin packages/telemetry-plugin -type f \
     \( -name '*.ts' -o -name '*.tsx' -o -name '*.js' -o -name '*.html' -o -name '*.scss' -o -name '*.css' -o -name '*.graphql' -o -name '*.hbs' \) \
  | grep -vE '/node_modules/|/dist/|/e2e/|/fixtures/|/i18n/|/i18n-messages/|/locales/|/__tests__/|/test-plugins/|/mock-data/|\.spec\.tsx?$|\.test\.tsx?$|generated|\.d\.ts$' | wc -l   # 2700
find packages -type f \( same predicates \) | grep -vE '(same exclusions)' | wc -l               # 2927
#   -> module_map_coverage = 2700/2927 = 0.922

# 8. Stratification facts (boundary_decl / enforcement / ci_blocking)
cat lerna.json                                       # packages/* (manifest boundary declaration)
head -30 packages/core/package.json                  # per-package @vendure/* dependency manifests
head -80 scripts/check-imports.ts                    # deep-import guard (@vendure/{common,core,admin-ui}/src)
grep -n "check-imports" package.json                 # runs in "version" (release) script, not PR CI
sed -n 1,200p .github/workflows/build_and_test.yml   # build + unit-tests + 4x e2e jobs on pull_request
#   -> boundary_decl=manifest; boundary_enforcement=structural (lerna topological
#      per-package tsc builds against declared manifests); ci_blocking=true (build
#      job runs `bun run build` = lerna run build on every PR to master/minor/major)
