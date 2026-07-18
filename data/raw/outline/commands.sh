#!/usr/bin/env bash
# Repo: outline/outline
# Clone URL: https://github.com/outline/outline.git
# Pinned SHA: 452961ee6b48e42a79c88307683276e74169dbfe
# Clone date: 2026-07-17
# Phase: SCREENING (Phase 2). Blind rule: no Study B metrics computed.
# Execute from the lab root. Tools: git 2.x, cloc 2.10, python3.

# 1. Clone (full history, blobless)
git clone --filter=blob:none https://github.com/outline/outline.git workdir/outline

# 2. Pin + history depth (gate a)
git -C workdir/outline rev-parse HEAD                              # 452961ee6b48e42a79c88307683276e74169dbfe
git -C workdir/outline log -1 --format='%ad' --date=short          # 2026-07-17
git -C workdir/outline log --reverse --format='%ad' --date=short | head -1  # 2016-02-27 -> 10.4 years

# 3. Activity gate (b): non-merge, bot-excluded commits in 24 months
#    Standard Amendment 2 pattern; per-repo service-account audit found:
#    Translate-O-Tron (75237327+outline-translations@users.noreply.github.com),
#    Copilot (198982749+Copilot@users.noreply.github.com),
#    Claude (noreply@anthropic.com)
git -C workdir/outline log --no-merges --since=2024-07-17 --format='%an|%ae' \
  | grep -viE '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|outline-translations|Copilot|noreply@anthropic' \
  | wc -l                                                          # 2499

# Bot commits caught by the standard pattern (for the record)
git -C workdir/outline log --no-merges --since=2024-07-17 --format='%an|%ae' \
  | grep -iE '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot' \
  | sort | uniq -c | sort -rn
# 422 dependabot[bot], 93 codegen-sh[bot], 13 github-actions[bot], 1 charliecreates[bot]

# 4. Merge convention: 13 merge commits vs 2661 non-merge in 24 months;
#    2652 of 2661 non-merge subjects end in '(#NNNN)' -> squash
git -C workdir/outline log --merges --since=2024-07-17 --oneline | wc -l          # 13
git -C workdir/outline log --no-merges --since=2024-07-17 --oneline | grep -cE '\(#[0-9]+\)$'  # 2652

# 5. Monolith criterion (gate c): single deployable
#    Procfile: web + worker process types run the same build with --services flags
#    (web,websockets,collaboration / worker); one Dockerfile image; docker-compose
#    runs the same image. Plugins compiled into the deployable by build.js.
cat workdir/outline/Procfile
grep -n services workdir/outline/docker-compose.yml

# 6. Size gate (d): canonical cloc invocations
# loc_total: repo-wide minus vendored/build (no node_modules present in fresh clone)
cloc --json --quiet --fullpath --not-match-d '(^|/)(node_modules|build|\.git)(/|$)' workdir/outline
# -> SUM code 307825 (TypeScript 238324, JSON 58343 mostly shared/i18n/locales, JS 9510)

# loc_application: app+server+shared+plugins, excluding tests/mocks/locales/migrations/fixtures
# and test/spec/stories files; code languages only (TS + JS)
cd workdir/outline && cloc --json --quiet --fullpath \
  --not-match-d '(^|/)(test|__tests__|__mocks__|i18n/locales|migrations|fixtures)(/|$)' \
  --not-match-f '\.(test|spec|stories)\.(ts|tsx|js|jsx)$' \
  app server shared plugins
# -> TypeScript 180224 + JavaScript 663 = 180887 (JSON/HTML/Markdown excluded as data)
# per-tree TS: app 80576, server 56053, shared 30505, plugins 14251

# 7. Module-map viability (gate e): plugin manifests + directory census
ls workdir/outline/plugins | wc -l                                 # 23 plugin dirs
ls workdir/outline/plugins/*/plugin.json | wc -l                   # 20 manifests
for p in workdir/outline/plugins/*/; do [ -f "$p/plugin.json" ] || echo "no manifest: $p"; done
# -> enterprise, iframely, storage
grep -n 'plugins/\*/server/index' workdir/outline/server/utils/PluginManager.ts  # glob discovery

# Non-test TS/TSX file counts for coverage (named 169 / mapped 1003 = 0.169)
for t in plugins server shared; do
  echo "$t $(find workdir/outline/$t -type f \( -name '*.ts' -o -name '*.tsx' \) \
    ! -name '*.test.*' ! -path '*/test/*' ! -path '*/__mocks__/*' ! -path '*/migrations/*' | wc -l)"
done
# plugins 169, server 554, shared 280

# 8. Boundary artifacts (stratification facts)
ls -a workdir/outline | grep -iE 'dependency-cruiser|eslint|nx.json|turbo|lerna|pnpm-workspace'  # none
grep -n 'no-restricted-imports' workdir/outline/.oxlintrc.json
# -> only rule restricts 4 prosemirror-tables imports (library wrapper, not a boundary)
grep -nE 'run:' workdir/outline/.github/workflows/ci.yml
# -> lint (oxlint), tsc, audit, tests, vite build; no boundary job
