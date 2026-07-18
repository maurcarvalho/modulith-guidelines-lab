#!/usr/bin/env bash
# medusajs/medusa — SCREENING (Phase 2) command log
# Repo: https://github.com/medusajs/medusa.git
# Pinned SHA: b15b8522126f094eeb435a0c479d25837a63c260
# Clone date: 2026-07-17
# Evaluator: ts-modularity-evaluator; executed from the lab root.
# Tools: git 2.x, cloc 2.10, python3 (stdlib only)
# Blind rule respected: no dependency graph, no CCI, no ISI computed at screening.

# 1. Clone (full history, no old blobs)
git clone --filter=blob:none https://github.com/medusajs/medusa.git workdir/medusa

# 2. Pin + history bounds (gate a)
git -C workdir/medusa rev-parse HEAD
# -> b15b8522126f094eeb435a0c479d25837a63c260
git -C workdir/medusa log --reverse --format=%ci | head -1   # 2020-01-18 (first commit)
git -C workdir/medusa log -1 --format=%ci                    # 2026-07-17 (HEAD)

# 3. Activity gate (b): non-merge, bot-excluded commits in 24 months (Amendment 2)
git -C workdir/medusa log --no-merges --since="24 months ago" --format='%an|%ae' \
  | grep -Eiv '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot' | wc -l
# -> 4288
# service-account audit: only github-actions[bot] (321) and dependabot[bot] (1) found
git -C workdir/medusa log --no-merges --since="24 months ago" --format='%an <%ae>' \
  | grep -Ei '\[bot\]|bot@|noreply.*action|dependabot|renovate' | sort | uniq -c

# 4. Monolith criterion (c): deployment-model evidence at HEAD
sed -n '1,120p' workdir/medusa/www/apps/book/app/learn/introduction/architecture/page.mdx
sed -n '1,60p'  workdir/medusa/www/apps/book/app/learn/deployment/general/page.mdx
grep -n -i "single\|monolith\|server instance" \
  workdir/medusa/www/apps/book/app/learn/production/worker-mode/page.mdx
# -> single Express-based Medusa server, modules loaded in-process;
#    workerMode default "shared" = one process; production = same artifact in
#    server + worker roles (role-based scaling, not service decomposition)

# 5. Size gates (d): canonical cloc invocations
# loc_total (repo-wide minus vendored/build output)
cloc --json --quiet --fullpath --not-match-d '(node_modules|\.git|dist|\.next)' workdir/medusa
# -> SUM.code 4279168 (incl. 2.36M JSON + 669k YAML doc/reference data under www/)
# loc_application (source code of the deployable: packages/, tests and .d.ts excluded)
cloc --json --quiet --fullpath \
  --not-match-d '(node_modules|\.git|dist|__tests__|__mocks__|__fixtures__|__snapshots__|/www/|/integration-tests/|/thoughts/|/memory/|\.github)' \
  --not-match-f '(\.spec\.|\.test\.|\.d\.ts$)' \
  --include-lang=TypeScript,JavaScript,JSX,TSX \
  workdir/medusa/packages
# -> TypeScript 429228 + JavaScript 1356 = 430584

# 6. Module-map viability (e): named module packages + coverage
ls workdir/medusa/packages/modules | wc -l            # 35 entries = 34 modules + providers/
ls workdir/medusa/packages/modules/providers | wc -l  # 14 provider packages
# per-module source-file counts (ts, tests/dist excluded): see module map log
# coverage: named (824 module + 62 provider files) / 6995 source files in packages/ = 0.127
# find invocations (run from lab root):
#   named:  find workdir/medusa/packages/modules -path .../providers -prune -o -type f \( -name "*.ts" -o -name "*.tsx" -o -name "*.js" \) -print | grep -Ev '__tests__|__mocks__|__fixtures__|\.spec\.|\.test\.|\.d\.ts|/dist/' | wc -l
#   all:    find workdir/medusa/packages -type f \( -name "*.ts" -o -name "*.tsx" -o -name "*.js" \) | grep -Ev '__tests__|__mocks__|__fixtures__|\.spec\.|\.test\.|\.d\.ts|/dist/|/node_modules/' | wc -l

# 7. Merge convention
git -C workdir/medusa log --since="24 months ago" --oneline --merges | wc -l          # 19
git -C workdir/medusa log --no-merges --since="24 months ago" --oneline | wc -l       # 4610
git -C workdir/medusa log --no-merges --since="24 months ago" --pretty=%s \
  | grep -cE '\(#[0-9]+\)$'                                                           # 4441 (96%)
# -> squash

# 8. Stratification facts (boundary decl / enforcement / CI)
cat workdir/medusa/package.json            # workspaces list (yarn 3 workspace monorepo)
cat workdir/medusa/.yarnrc.yml             # nodeLinker: node-modules (hoisting caveat)
head -40 workdir/medusa/packages/modules/product/package.json   # per-module manifest
sed -n '40,120p' workdir/medusa/.github/workflows/action.yml    # build + lint-medusa + unit-test jobs
grep -rn "lint:medusa" workdir/medusa/package.json
ls workdir/medusa/packages/eslint-plugin/src/rules              # incl. link-no-cross-module-relationship
