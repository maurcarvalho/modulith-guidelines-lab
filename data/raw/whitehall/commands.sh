#!/usr/bin/env bash
# alphagov/whitehall -- SCREENING (Phase 2) command log
# URL: https://github.com/alphagov/whitehall.git
# SHA: de262c088dd6114f67b3e62065e07ccb1657235f
# Clone date: 2026-07-17
# Executed from the lab root. Blind screening: no Study B metrics computed.
# Tools: git 2.x, cloc 2.10, python3 (stdlib)

# 1. Clone (full history, no old blobs)
git clone --filter=blob:none https://github.com/alphagov/whitehall.git workdir/whitehall

# 2. Pin + history depth (gate a)
git -C workdir/whitehall rev-parse HEAD
# -> de262c088dd6114f67b3e62065e07ccb1657235f
git -C workdir/whitehall log --reverse --format='%ci' | head -1   # 2011-09-19 -> ~14.8 years

# 3. Activity gate (b): non-merge, bot-excluded commits in 24 months (Amendment 2 pattern)
git -C workdir/whitehall log --no-merges --since="24 months ago" --format='%an <%ae>' \
  | grep -vE '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot' | wc -l
# -> 2995
# Service-account audit (only dependabot[bot] found; GDS-suffixed accounts are humans):
git -C workdir/whitehall log --no-merges --since="24 months ago" --format='%an|%ae' | sort -u | grep -iE 'bot|\[|automation'

# 4. Monolith gate (c): single deployable (Dockerfile builds one image; Procfile = web unicorn + sidekiq worker from same tree)
head -30 workdir/whitehall/Dockerfile workdir/whitehall/Procfile

# 5. Size gate (d): canonical cloc
# loc_total (repo minus vendored):
cloc --json --quiet --fullpath --not-match-d '(^|/)(vendor|node_modules)($|/)' workdir/whitehall
# -> SUM code = 143636
# loc_application (canonical exclusion list; source languages Ruby+ERB+JS+SCSS only):
cloc --json --quiet --fullpath --not-match-d '(^|/)(vendor|node_modules|test|spec|features|tmp|log|public|db)($|/)|config/locales' workdir/whitehall
# -> Ruby 31561 + ERB 16468 + JavaScript 1791 + SCSS 1213 = 51033

# 6. Module-map gate (e): named-namespace file counts + coverage
# python3 glob count per data/module-maps/whitehall.json globs (recursive=True), universe =
# non-test .rb under app/ + lib/ minus app/assets:
# publishing-api-integration 83, asset-manager-integration 13, authority 18,
# taxonomy 6, configurable-documents 19; universe 672; coverage 139/672 = 0.2068

# 7. Merge convention (24 months)
git -C workdir/whitehall log --since="24 months ago" --oneline | wc -l            # 5650
git -C workdir/whitehall log --since="24 months ago" --merges --oneline | wc -l   # 1945
git -C workdir/whitehall log --since="24 months ago" --no-merges --format='%s' | grep -cE '\(#[0-9]+\)$'  # 1
# -> merge-commit convention (merge density 34%, no squash (#NNNN) suffixes)

# 8. Boundary stratification facts
find workdir/whitehall -name "packwerk.yml" -o -name "package.yml" -not -path "*/node_modules/*"   # none
find workdir/whitehall -name "*.gemspec" -not -path "*/vendor/*"                                    # none
grep -iE "packwerk|packs" workdir/whitehall/Gemfile workdir/whitehall/.github/workflows/ci.yml      # none
# -> boundary_decl=none, boundary_enforcement=none, boundary_ci_blocking=null
