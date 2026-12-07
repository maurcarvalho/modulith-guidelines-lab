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

# ============================================================================
# Phase: FULL EVALUATION (Phase 3), 2026-07-18
# Repo: outline/outline @ 452961ee6b48e42a79c88307683276e74169dbfe (group C)
# Execute from the lab root. Tools: git 2.50.1, cloc 2.10, python3.13 3.13.0.
# ============================================================================

# 0. Verify pinned SHA
git -C workdir/outline rev-parse HEAD    # 452961ee6b48e42a79c88307683276e74169dbfe

# 1. LOC (canonical invocations, JSON saved)
cloc --json --quiet --fullpath --not-match-d '(^|/)(node_modules|build|\.git)(/|$)' \
  workdir/outline > data/raw/outline/cloc_total.json
# -> SUM code 307825 (loc_total)
cd workdir/outline && cloc --json --quiet --fullpath \
  --not-match-d '(^|/)(test|__tests__|__mocks__|i18n/locales|migrations|fixtures)(/|$)' \
  --not-match-f '\.(test|spec|stories)\.(ts|tsx|js|jsx)$' \
  app server shared plugins > ../../data/raw/outline/cloc_app.json && cd ../..
# -> TypeScript 180224 + JavaScript 663 = 180887 (loc_application)

# 2. Actual graph: import scan resolved via tsconfig aliases, collapsed through
#    the frozen map (23 plugins + residual core; app/ out of scope)
python3.13 scripts/outline_graph.py --repo workdir/outline \
  --map data/module-maps/outline.json \
  --out data/raw/outline/graph.json --sites data/raw/outline/sites.jsonl
# -> 1006 files, 4484 file edges, 25 module edges, 524 cross-module sites
#    (72 type-only), 0 unresolved specifiers, newman_q 0.0773,
#    instability_mean 0.8709, SCC {core,azure,google,oidc,notion}
# Spot-verification of the 4 core->plugin edges:
grep '"from": "core"' data/raw/outline/sites.jsonl
sed -n '29,33p' workdir/outline/server/models/AuthenticationProvider.ts  # TODO hardcoding comment
sed -n '11,12p' workdir/outline/shared/schema.ts

# 3. CCI (Amendment 2 standard pattern + per-repo service accounts from screening:
#    outline-translations, Copilot, noreply@anthropic.com)
python3.13 scripts/git_cci.py --repo workdir/outline --map data/module-maps/outline.json \
  --pin-date 2026-07-17 \
  --exclude-authors '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|outline-translations|copilot|noreply@anthropic\.com' \
  > data/raw/outline/cci.json
# -> n50 0.14, n200 0.08, months12 0.084 (964 commits), 1271 bot commits excluded
python3.13 data/raw/outline/cci_perpr.py > data/raw/outline/cci-perpr.json
# -> per-PR n50 0.14, n200 0.08, months12 0.0832 (squash history, 98% PR linkage)

# 4. Contract stability: two latest repo-global minor tags (v1.9.1 patch and
#    v1.9.2-0 prerelease skipped), exported-symbol proxy
git -C workdir/outline tag | sort -V | tail -12
git -C workdir/outline worktree add ../outline-v1.8.0 v1.8.0
git -C workdir/outline worktree add ../outline-v1.9.0 v1.9.0
python3.13 scripts/outline_contract_stability.py --prev workdir/outline-v1.8.0 \
  --new workdir/outline-v1.9.0 --map data/module-maps/outline.json \
  > data/raw/outline/contract-stability.json
# -> prev 2134, new 2186, retained 2127, stability 0.9967
git -C workdir/outline worktree remove ../outline-v1.8.0
git -C workdir/outline worktree remove ../outline-v1.9.0

# 5. ISI two-stage draw (seed 20260718) + classification log
python3.13 data/raw/outline/isi_draw.py
# -> 20 sites (all plugin->core; frame is 520/524 plugin->core), classified in
#    data/raw/outline/isi-sample.md: 0 contract, 6 model, 14 functional, 0 intrusive

# 6. String reference channels (counted, never merged into edges)
grep -rc "type: Hook\." workdir/outline/plugins --include="*.ts" | grep -v ":0"
# -> 39 registrations across 17 plugin server indexes
grep -l "if (enabled)" workdir/outline/plugins/*/server/index.ts | wc -l   # 12 env-gated
grep -n 'plugins/\*/server/index' workdir/outline/server/utils/PluginManager.ts  # 1 glob discovery site
grep -rEn '\.scope\((["'"'"'`])' workdir/outline/server workdir/outline/plugins \
  --include="*.ts" | grep -v test | wc -l                                  # 53
grep -rEoh '"[a-z]+\.[a-z_]+"' workdir/outline/server/types.ts | sort -u | wc -l  # 84 event names
grep -rn "applicableEvents" workdir/outline/server/queues/processors \
  workdir/outline/plugins --include="*.ts" | grep -v test | grep -v Base | wc -l  # 26

# 7. Study A adoption evidence (see data/raw/outline/adoption.json)
ls workdir/outline/.github/CODEOWNERS workdir/outline/CODEOWNERS            # none
ls workdir/outline/server/migrations | wc -l                                # 296 global migrations
find workdir/outline/plugins -iname "*migration*"                           # empty
grep -rniE "saga|compensat(e|ion)|outbox" workdir/outline/server \
  workdir/outline/plugins workdir/outline/shared --include="*.ts" | grep -vi test
# -> 2 prose comments only
grep -n "paths-filter\|filters:" workdir/outline/.github/workflows/ci.yml   # path-filtered CI planes
grep -rn "plugins" workdir/outline/.github/workflows/ci.yml                 # plugins/** in no filter
grep -nE '"(dd-trace|hot-shots|@sentry[^"]*)"' workdir/outline/package.json
head -40 workdir/outline/server/logging/Metrics.ts                          # StatsD prefix "outline."
grep -rhoE 'Metrics\.(increment|gauge(PerInstance)?)\("[^"]+"' \
  workdir/outline/server workdir/outline/plugins --include="*.ts" | sort -u # technical keys only
grep -rn "version" workdir/outline/plugins/webhooks/server/presenters/webhook.ts | wc -l  # 0

# --- smell study eligibility gate (2026-12-05) ---
# Gates G-3 (table ownership) and G-4 (application shell) of analysis/SMELL-RULEBOOKS.md.
# Read-only on the clone; files are read from the pinned tree with git show / git grep.
git -C workdir/outline rev-parse HEAD   # equals the sha of data/repos.csv
python3.13 scripts/smells_gate_tsjs_b.py --self-check
python3.13 scripts/smells_gate_tsjs_b.py outline   # writes data/raw/outline/smells/gate.json

# --- smell study gate G-6, prospective-test preconditions (2026-12-05) ---
python3.13 scripts/smells_gate.py history outline
# rerun 2026-12-05 after Amendments 1 to 4 of analysis/SMELL-RULEBOOKS.md: same gate and history commands as above

# rerun 2026-12-06 after Amendments 5 and 6 (analysis/SMELL-RULEBOOKS.md): same gate commands as above; output unchanged unless the amendment text says otherwise

# rerun 2026-12-07 under Amendment 8 (ownership chain)
python3.13 scripts/smells_gate_tsjs_b.py --self-check
python3.13 scripts/smells_gate_tsjs_b.py outline   # writes data/raw/outline/smells/gate.json
# 2026-12-07 frozen-based smell values (SC1, SC4, BE1, SC2), all corpus repositories in one run
# python3.13 scripts/smells_frozen.py

# rerun 2026-12-07 under Amendment 9 (ownership chain readings)
python3.13 scripts/smells_gate_tsjs_b.py --self-check
python3.13 scripts/smells_gate_tsjs_b.py outline   # writes data/raw/outline/smells/gate.json
