# strapi/strapi -- SCREENING (Phase 2) command log
# URL: https://github.com/strapi/strapi.git
# SHA: 878314aff3a80bfd0671ab10875193bf4def82ca
# Clone date: 2026-07-17
# Evaluator: ts-js modularity evaluator; protocol: agents/EVALUATION-PROTOCOL.md (screening mode)
# Tools: git 2.x, cloc 2.10, python3 (stdlib json)
# Execute from the lab root. Blind rule honored: no dependency graph, CCI, or ISI computed.

# 1. Clone (full history, no old blobs)
git clone --filter=blob:none https://github.com/strapi/strapi.git workdir/strapi

# 2. Pin + history gate (first commit 2015-10-01, HEAD 2026-07-17 => ~10.8 years)
cd workdir/strapi
git rev-parse HEAD
git log -1 --format='%ci'
git log --reverse --format='%ci' | head -1

# 3. Activity gate (24 months, non-merge): 2132 total
git log --no-merges --since=2024-07-17 --oneline | wc -l
# Bot exclusion (Amendment 2 standard pattern): 115 commits, all dependabot[bot]
git log --no-merges --since=2024-07-17 --format='%an' | grep -icE '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot'
# Service-account audit (author list + email frequency review): no per-repo service
# accounts found beyond dependabot[bot]
git log --no-merges --since=2024-07-17 --format='%an <%ae>' | sort | uniq -c | sort -rn | head -25
# => commits24mo = 2132 - 115 = 2017

# 4. Merge convention: 473 merge commits (237 'Merge pull request', rest branch-sync),
#    1600/2132 non-merge subjects end in '(#NNNN)' => squash-dominant
git log --merges --since=2024-07-17 --oneline | wc -l
git log --no-merges --since=2024-07-17 --format='%s' | grep -cE '\(#[0-9]+\)$'
git log --merges --since=2024-07-17 --format='%s' | sed -E 's/#[0-9]+/#N/;s/from .*/from X/' | sort | uniq -c | sort -rn | head -8

# 5. Monolith criterion (judgment logged in data/module-maps/strapi.md):
#    docker-compose.dev.yml ships databases only; the deployable is the single
#    Node process assembled by @strapi/strapi (content API + admin panel).
head -40 docker-compose.dev.yml
python3 -c "import json;p=json.load(open('package.json'));print(p.get('workspaces'));print(p.get('packageManager'))"

# 6. Size gate -- loc_total (repo minus vendored/generated): 610862
cloc --json --quiet --fullpath --not-match-d '(\.yarn|node_modules|/dist/|/build/|coverage)' .

# 7. Size gate -- loc_application (packages/ only; excludes tests/mocks/fixtures/e2e,
#    locale translations, test-utility and toolchain packages, .d.ts; code languages
#    only, i.e. JSON/YAML/Markdown/SVG data lines not counted): 237643
cloc --json --quiet --fullpath \
  --not-match-d '(\.yarn|node_modules|/dist/|/build/|coverage|__tests__|__mocks__|/tests/|/test/|/e2e/|translations|/fixtures/|admin-test-utils|api-tests|eslint-config-custom|packages/utils/tsconfig|vitest-config)' \
  --not-match-f '(\.test\.|\.spec\.|\.d\.ts$)' packages
# code languages summed: TypeScript 226447 + JavaScript 8381 + JSX 2256 +
# Handlebars 361 + HTML 198 = 237643 (Bourne Shell 0, SQL 0 in this scope)

# 8. Module-map viability: workspace package census (37 named modules)
ls packages packages/core packages/plugins packages/providers packages/cli packages/generators packages/utils
for p in packages/core/*/package.json; do python3 -c "import json;print(json.load(open('$p'))['name'])"; done

# 9. Boundary declaration / enforcement evidence
cat nx.json                      # task-runner config only; no project tags, no enforce-module-boundaries
grep -rl 'enforce-module-boundaries\|dependency-cruiser\|depcruise' . --include='*.json' --include='*.js' --include='*.mjs' --include='*.yml' --include='*.cjs' -s | grep -v node_modules
grep -rn 'no-extraneous-dependencies' packages/utils/eslint-config-custom
find packages -maxdepth 3 -name '.eslintrc*' | wc -l   # 37 package-level configs extend the shared config
sed -n '1,30p'  .github/workflows/tests.yml   # triggers: every PR + main/develop/v4
grep -n 'affected --target=lint' .github/workflows/tests.yml
sed -n '625,660p' .github/workflows/tests.yml # aggregate test_result exits 1 if lint fails
