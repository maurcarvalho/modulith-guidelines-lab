#!/usr/bin/env bash
# Repo: calcom/cal.com
# Clone URL: https://github.com/calcom/cal.com.git
# Pinned SHA: f00434927386c9ecdcbd7e6c5f82d22044a245bc
# Clone date: 2026-07-17
# Phase: 2 SCREENING (blind rule: no dependency graph, CCI, or ISI computed)
# Tools: git 2.x, cloc 2.10, python3
# All commands assume execution from the lab root.

# Clone (full history, no old blobs; gates and merge convention need history)
git clone --filter=blob:none https://github.com/calcom/cal.com.git workdir/calcom

# Pin
git -C workdir/calcom rev-parse HEAD
# -> f00434927386c9ecdcbd7e6c5f82d22044a245bc (committed 2026-07-09T09:22:35Z)

cd workdir/calcom

# Gate (a) history depth: first commit 2021-03-10T10:02:39Z -> ~5.3 years
git log --reverse --format='%cI' | head -1
git log -1 --format='%cI'

# Gate (b) activity: non-merge commits in 24 months, then bot-excluded count
git log --no-merges --since=2024-07-17 --oneline | wc -l          # 6295
git log --merges --since=2024-07-17 --oneline | wc -l             # 0
# Amendment 2 standard pattern + per-repo service-account audit
git log --no-merges --since=2024-07-17 --format='%an <%ae>' | sort | uniq -c | sort -rn | head -30
# per-repo service accounts found: "Calcom Bot <109866826+calcom-bot@...>" (118),
# "GitHub Actions <github-actions@github.com>" (147, matched by standard pattern via email)
git log --no-merges --since=2024-07-17 --format='%an <%ae>' \
  | grep -Eiv '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|calcom-bot|Calcom Bot' | wc -l
# -> 5869 (commits24mo)

# Gate (c) monolith criterion evidence
head -30 Dockerfile            # root image builds the Next.js web app
cat docker-compose.yml         # one calcom service + postgres + redis
cat Procfile                   # web: npx turbo run @calcom/web#start
head -30 app.json              # Heroku single-app deploy
ls apps/api apps/api/v2        # apps/api/v2 = NestJS platform API (own Dockerfile), auxiliary deployable

# Gate (d) size: canonical cloc invocations
# loc_total (repo-wide minus vendored/generated)
cloc --json --quiet --fullpath \
  --not-match-d '(^|/)(node_modules|\.git|\.yarn|\.next|\.turbo|dist|build|coverage)(/|$)' . \
  > /tmp_scratch/total.json
# -> SUM code 725985 over 6617 files (TS 469494, JSON 196553, MD 15795, CSS 13889, ...)

# loc_application (apps/web + apps/api + packages; tests, locales, fixtures,
# stories, generated, .d.ts, config-only and testing workspaces excluded;
# code languages only: TS+JS+CSS+HTML+SQL+Prisma)
cloc --json --quiet --fullpath \
  --not-match-d '(^|/)(node_modules|\.git|\.yarn|\.next|\.turbo|dist|build|coverage|__tests__|__mocks__|__snapshots__|__checks__|playwright|e2e|tests?|testing|fixtures|locales|mocks|test-results)(/|$)' \
  --not-match-f '\.(test|spec|e2e-spec|integration-test|stories)\.[jt]sx?$|\.generated\.[jt]sx?$|\.d\.ts$' \
  apps/web apps/api packages > /tmp_scratch/app.json
# -> code languages sum = 333479 (TypeScript 306596, CSS 13866, SQL 6067,
#    HTML 3714, Prisma Schema 2257, JavaScript 979); SUM all langs 354091

# Gate (e) module map: enumerate named workspace manifests
find apps packages -maxdepth 4 -name package.json -not -path '*/node_modules/*' | wc -l   # 117
# name -> dir mapping extracted with python3 json.load per manifest; frozen map
# generated programmatically into data/module-maps/calcom.json (107 named modules
# after excluding docs/templates/examples/config-only/testing workspaces)

# Coverage check: in-scope files vs module globs (python3 os.walk + glob prefixes)
# -> in-scope files 6169, mapped 6151, coverage 0.9971
# (unmapped: packages/sms 10 files, packages/embeds loose docs/config 8 files)

# Merge convention
git log --no-merges -30 --format='%s' | grep -cE '\(#[0-9]+\)$'    # 30/30 squash "(#NNNN)"
git log --merges --since=2024-07-17 --oneline | wc -l              # 0 merge commits

# Boundary declaration / enforcement / CI-blocking evidence
cat .yarnrc.yml                                    # nodeLinker: node-modules (hoisting -> no structural enforcement)
grep -c 'noRestrictedImports' biome.json           # 7 scoped boundary blocks
grep -n '"message"' biome.json | head -20          # directional forbidden-edge messages + api/v2 allowlist
cat .github/workflows/lint.yml                     # yarn lint (= turbo lint -> biome)
grep -n 'lint' .github/workflows/pr.yml            # lint job wired into PR CI (line 303)
grep -n 'needs:\|uses:' .github/workflows/all-checks.yml   # required aggregate fails on lint failure
grep -n '"lint"' package.json                      # "lint": "turbo lint"

# =====================================================================
# Phase 3 FULL EVALUATION, held-out replication (analysis/EXTENSION-PLAN.md E1)
# Repo: calcom/cal.com  https://github.com/calcom/cal.com.git
# Pinned SHA: f00434927386c9ecdcbd7e6c5f82d22044a245bc  (clone date 2026-07-17)
# Run date: 2026-11-18. Frozen map data/module-maps/calcom.json consumed unchanged.
# Tools: git 2.50.1, python3.13 (tree-sitter 0.26.1, tree-sitter-language-pack
# 1.25.2, networkx 3.6.1), python3 stdlib. All commands run from the lab root.
# (The screening section above used `cd workdir/calcom`; return to the lab root.)
# =====================================================================

# P3.1 Pin check
git -C workdir/calcom rev-parse HEAD   # f00434927386c9ecdcbd7e6c5f82d22044a245bc

# P3.2 LOC: screening cloc values reused (same SHA): loc_total 725985, loc_application 333479

# P3.3 Module graph, declared graph (workspace manifests), violations, graph health,
#      API boundary ratio. Syntax-tree discovery; relative + tsconfig-paths +
#      workspace-manifest resolution. Unresolved check: 0 workspace/alias specifiers,
#      14 relative (CSS ?inline, git-ignored Prisma codegen).
python3.13 scripts/calcom_graph.py
# -> data/raw/calcom/graph.json, data/raw/calcom/sites.jsonl
#    declared 254, actual 371, violations 249 (0.6712), unused 132, cycles 2 (largest 27),
#    Q 0.3918, attraction 0.8131, concentration 37.3732, api boundary 0.3453
# modules_declared: named workspace manifests at HEAD, root excluded (118)
git -C workdir/calcom ls-files '*package.json' | grep -vc '^package.json$'

# P3.4 String and DI channels (counted, never merged into edges)
python3.13 scripts/calcom_channels.py > data/raw/calcom/channels.json

# P3.5 CCI. Derived map: modules reordered most-specific glob first (the frozen
#      map's nested-glob precedence; git_cci.py takes the first matching glob) and
#      the map's excludes minus the test-policy globs (test files count for CCI).
python3 - <<'PY'
import json
mm = json.load(open('data/module-maps/calcom.json'))
mods = dict(sorted(mm['modules'].items(), key=lambda kv: -len(kv[1][0])))
TEST = ('__tests__', '__mocks__', '__snapshots__', '__checks__', 'playwright', 'e2e',
        '/test/', '/tests/', 'fixtures', '/mocks/', 'test-results', '.test.', '.spec.',
        '.e2e-spec.', '.integration-test.', '.stories.')
ex = [g for g in mm['exclude'] if not any(t in g for t in TEST)]
json.dump({'derived_from': 'data/module-maps/calcom.json', 'modules': mods,
           'exclude': ex, 'residual': None},
          open('data/raw/calcom/cci_map.json', 'w'), indent=1)
json.dump({'derived_from': 'data/module-maps/calcom.json (modules reordered most-specific glob first; exclude list unchanged)',
           'modules': mods, 'exclude': mm['exclude'], 'residual': None},
          open('data/raw/calcom/surface_map.json', 'w'), indent=1)
PY
# Bot list = Amendment 2 standard pattern + screening per-repo service account.
# Pin date = HEAD commit date. git_cci.py header fix (paths starting with "@")
# applied 2026-11-18; documenso re-run is byte-identical.
python3 scripts/git_cci.py --repo workdir/calcom --map data/raw/calcom/cci_map.json \
  --pin-date 2026-07-09 --apply-excludes \
  --exclude-authors '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|calcom-bot|Calcom Bot' \
  > data/raw/calcom/cci.json
# -> n50 0.22, n200 0.315, months12 0.3992 (2430 commits); 784 bot commits excluded
PYTHONPATH=scripts python3 scripts/calcom_cci_per_pr.py > data/raw/calcom/cci_per_pr.json
# -> per-PR n50 0.22 (50 units), n200 0.315, months12 0.3975 (PR linkage 1.0 in n50)

# P3.6 Contract stability: two latest repo-global minor tags v6.1.0 -> v6.2.0
#      (prerelease and 4-part tags skipped), per-file exported-symbol proxy
for t in v6.1.0 v6.2.0; do
  mkdir -p workdir/calcom-tag-$t
  git -C workdir/calcom archive $t apps/web apps/api packages | tar -x -C workdir/calcom-tag-$t
done
python3 scripts/twenty_contract_stability.py --old workdir/calcom-tag-v6.1.0 \
  --new workdir/calcom-tag-v6.2.0 --map data/raw/calcom/surface_map.json \
  > data/raw/calcom/contract_stability.json
# -> 0.9663 (11368 of 11765 pairs retained)
rm -rf workdir/calcom-tag-v6.1.0 workdir/calcom-tag-v6.2.0

# P3.7 ISI sample: two-stage weighted, seed 20261118, 20 sites
python3 scripts/calcom_isi_sample.py > data/raw/calcom/isi-drawn.json
# classification (rulebook decision tree + Section 4 utility convention, LLM first
# pass, unverified) logged in data/raw/calcom/isi-sample.md: 17 contract, 3 model -> 0.85

# P3.8 Study A adoption evidence (-> data/raw/calcom/adoption.json)
wc -l workdir/calcom/.github/CODEOWNERS                                   # 1 (blank)
sed -n 186,225p workdir/calcom/.github/workflows/pr.yml                   # dorny/paths-filter area lists
find workdir/calcom -name '*.prisma' -not -path '*/node_modules/*'        # one application schema
ls workdir/calcom/packages/prisma/migrations | wc -l                      # 596
grep -c '^model ' workdir/calcom/packages/prisma/schema.prisma            # 100
(cd workdir/calcom && grep -h -o -E '"(@opentelemetry/[a-z-]+|prom-client|hot-shots|dd-trace|@sentry/[a-z-]+|@axiomhq/[a-z-]+)"' $(git ls-files '*package.json') | sort | uniq -c)
(cd workdir/calcom && git ls-files | grep -i -E 'saga|outbox|compensat')  # none
grep -n 'WebhookVersion' workdir/calcom/packages/features/webhooks/lib/interface/IWebhookRepository.ts
grep -n 'startSpan' workdir/calcom/packages/lib/sentryWrapper.ts
grep -c '"includes"' workdir/calcom/biome.json                            # 17 override scopes, no budgets

# P3.9 metrics.json, adoption.json, isi-sample.md assembled from the outputs above
