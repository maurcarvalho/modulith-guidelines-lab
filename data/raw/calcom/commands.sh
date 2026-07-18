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
