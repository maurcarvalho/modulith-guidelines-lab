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

# ============================================================================
# PHASE 3 FULL EVALUATION (2026-07-18)
# Repo: backstage/backstage @ 79c1d5836203d1876c6fde9b9a19c517236331d6
# Clone URL: https://github.com/backstage/backstage.git (clone date 2026-07-17)
# Tools: git 2.50.1, python3 3.9.4 (stdlib; pin deviation in scripts/ENVIRONMENT.md)
# Execute from the lab root. LOC values reused from the screening cloc runs
# above (same SHA, same canonical exclusion list).
# ============================================================================

# 0. Verify pinned SHA
git -C workdir/backstage rev-parse HEAD   # 79c1d5836203d1876c6fde9b9a19c517236331d6

# 1. Actual + declared graph, file-level graph, surface counts
#    (custom resolver: bare workspace-package specifiers, longest-name match;
#    dependency-cruiser not used: would require full yarn install; edges
#    spot-verified -> graph_precision scan-verified)
python3 scripts/backstage_graph.py --repo workdir/backstage \
  --map data/module-maps/backstage.json --out data/raw/backstage/graph.json
# -> modules 229 | declared prod edges 1273 | actual edges 1580(raw) | sites 6081
#    | cross-relative 152 | file nodes 5435

# 2. Graph metrics (violation semantics, template/false-site drops, variants
#    documented in the script header and module-map Study B annotations)
python3 scripts/backstage_metrics.py --repo workdir/backstage \
  --graph data/raw/backstage/graph.json --out data/raw/backstage/metrics-graph.json
# -> edges_actual 1624, violations_headline 100 (all waived-relative),
#    mechanism-faithful value violations 0, cycles 2 (largest SCC 74, full graph),
#    prod value variant: 1164 edges, 5 two-cycles, attraction 0.5022,
#    newman_q 0.5898, complexity_concentration 23.2883, api_boundary_ratio 0.9751

# Verification greps behind the semantics decisions:
grep -n "eslint-disable-next-line @backstage/no-relative-monorepo-imports" \
  workdir/backstage/packages/backend-app-api/src/wiring/ServiceRegistry.ts
grep -rn "ignorePatterns" workdir/backstage/packages/create-app/.eslintrc.js
sed -n '356,366p;400,410p' workdir/backstage/packages/eslint-plugin/rules/no-undeclared-imports.js
sed -n '55,70p' "workdir/backstage/packages/repo-tools/src/commands/package/schema/openapi/generate/server.ts"
sed -n '20,26p' workdir/backstage/packages/cli-module-migrate/src/commands/packageLintConfigs.ts
grep -rn '"inline": *true\|inline: true' workdir/backstage/packages/*/package.json workdir/backstage/plugins/*/package.json

# 3. CCI (protocol windows, Amendment 2 default bot pattern covers all five
#    audited bots incl. renovate 1553 and copilot-swe-agent[bot])
python3 scripts/git_cci.py --repo workdir/backstage \
  --map data/module-maps/backstage.json --pin-date 2026-07-17 \
  > data/raw/backstage/cci.json
# -> n50 0.30, n200 0.22, months12 0.2112 (3741 commits), bots excluded 6524,
#    pr_linkage_share 0.035 << 0.5 -> per_pr n/c no-pr-linkage; merge-commit

# 4. Giant sampling (229 > 200): 10 most central + 10 stratified random,
#    seed 20260718 -> data/raw/backstage/sample20.json (inline python logged
#    in the evaluation session; selection reproducible from metrics-graph.json
#    fan_in/fan_out with random.seed(20260718), 7 plugins + 3 packages)

# 5. Contract stability: two latest repo-global minor tags v1.52.0 -> v1.53.0,
#    export identifiers parsed from report*.api.md at each tag (git show
#    on-demand blob fetch), 20 sampled modules
git -C workdir/backstage tag | grep -E '^v[0-9]+\.[0-9]+\.[0-9]+$' | sort -V | tail -2
# (inline python logged in session; result data/raw/backstage/contract-stability.json)
# -> aggregate 1.0 (715/715 symbols retained; 3 sampled modules n/c no report)

# 6. ISI two-stage draw (seed 20260718) over 601-site frame (importer in
#    sample20) -> data/raw/backstage/isi-draw.json; snippets + classifications
#    in data/raw/backstage/isi-sample.md  -> ISI 18/20 = 0.90

# 7. Study A adoption evidence
head -20 workdir/backstage/.github/CODEOWNERS && grep -c "^/plugins/\|^/packages/" workdir/backstage/.github/CODEOWNERS   # 56 module lines
find workdir/backstage/plugins workdir/backstage/packages -maxdepth 3 -name migrations -type d | wc -l                    # 11 per-plugin migration dirs
grep -rl "@opentelemetry" --include=package.json workdir/backstage/packages workdir/backstage/plugins | head              # otel
grep -n "since" workdir/backstage/.github/workflows/ci.yml | head                                                         # affected-only lint+test
grep -rn "apiVersion" workdir/backstage/packages/catalog-model/src/entity/Entity.ts | head -1                             # versioned entity envelope
grep -ril "outbox\|saga\|compensat" --include="*.ts" workdir/backstage/packages workdir/backstage/plugins | head          # no compensation logic
sed -n '50,58p' workdir/backstage/packages/backend-defaults/src/alpha/entrypoints/metrics/DefaultMetricsService.ts        # meter name = plugin scope

# 8. String-reference channel counts (non-test .ts/.tsx under packages+plugins)
grep -rE "createApiRef(<|\()" --include="*.ts" --include="*.tsx" workdir/backstage/packages workdir/backstage/plugins | grep -v -E '\.test\.|\.stories\.|__mocks__|__fixtures__' | wc -l   # 72
grep -rE "createExtensionPoint(<|\()" --include="*.ts" --include="*.tsx" workdir/backstage/packages workdir/backstage/plugins | grep -v -E '\.test\.|\.stories\.' | wc -l                  # 43
grep -rE "createServiceRef(<|\()" --include="*.ts" workdir/backstage/packages workdir/backstage/plugins | grep -v -E '\.test\.' | wc -l                                                    # 49
grep -rE "createRouteRef\(" --include="*.ts" --include="*.tsx" workdir/backstage/packages workdir/backstage/plugins | grep -v -E '\.test\.|\.stories\.' | wc -l                            # 37 (+10 createExternalRouteRef)
grep -rE "createExternalRouteRef\(" --include="*.ts" --include="*.tsx" workdir/backstage/packages workdir/backstage/plugins | grep -v -E '\.test\.|\.stories\.' | wc -l                     # 10
grep -r "eventsServiceRef" --include="*.ts" workdir/backstage/packages workdir/backstage/plugins -l | grep -v -E '\.test\.' | xargs grep -o "eventsServiceRef" | wc -l                      # 67
grep -r "signalsServiceRef" --include="*.ts" workdir/backstage/packages workdir/backstage/plugins -l | grep -v -E '\.test\.' | xargs grep -o "signalsServiceRef" | wc -l                    # 7
grep -c "config.has(" workdir/backstage/packages/backend/src/index.ts                                                     # 1 config-guarded dynamic load
# computed dynamic imports: 27 (from scripts/backstage_graph.py output)

# 9. Consolidated outputs
# data/raw/backstage/metrics.json (superset of record), adoption.json,
# isi-sample.md, sample20.json, contract-stability.json, cci.json, graph.json

# --- smell study eligibility gate (2026-12-05) ---
# Gates G-3 (table ownership) and G-4 (application shell) of analysis/SMELL-RULEBOOKS.md Part 1.
# Structure only; files are read from the pinned tree, the clone is not modified.
# git -C workdir/backstage rev-parse HEAD                                   # equals the sha in data/repos.csv
# python3.13 scripts/smells_gate_tsjs_a.py --self-check                    # self-check ok
# python3.13 scripts/smells_gate_tsjs_a.py backstage                        # writes data/raw/backstage/smells/gate.json
# git -C workdir/backstage ls-files | grep -E "(^|/)migrations/" | sed -E 's#/migrations/.*#/migrations#' | sort | uniq -c     # migration directories listed in the script adapter

# --- smell study gate G-6, prospective-test preconditions (2026-12-05) ---
python3.13 scripts/smells_gate.py history backstage
# rerun 2026-12-05 after Amendments 1 to 4 of analysis/SMELL-RULEBOOKS.md: same gate and history commands as above

# rerun 2026-12-06 after Amendments 5 and 6 (analysis/SMELL-RULEBOOKS.md): same gate commands as above; output unchanged unless the amendment text says otherwise
# rerun 2026-12-07 under Amendment 8 (ownership chain)
python3.13 scripts/smells_gate_tsjs_a.py backstage
# 2026-12-07 frozen-based smell values (SC1, SC4, BE1, SC2), all corpus repositories in one run
# python3.13 scripts/smells_frozen.py
# rerun 2026-12-07 under Amendment 9 (ownership chain readings)
python3.13 scripts/smells_gate_tsjs_a.py --self-check
python3.13 scripts/smells_gate_tsjs_a.py backstage

# 2026-12-07 data-family extractor (I5)
python3.13 scripts/smells_data_strapi_knex.py --selftest
# mutation check on a copy outside workdir/ (<scratch> is a temporary directory)
# python3.13 scripts/smells_data_strapi_knex.py --mutate workdir/backstage <scratch>/mut_sk_backstage
# python3.13 scripts/smells_data_strapi_knex.py backstage --tree <scratch>/mut_sk_backstage
python3.13 scripts/smells_data_strapi_knex.py backstage   # writes data/raw/backstage/smells/data.json
# 2026-12-13 data-family rates from data.json and gate.json
# python3.13 scripts/smells_data.py data/raw/backstage/smells data/raw/backstage/graph.json

# 2026-12-13 symbol graph (I2): BE1 symbol reading and EV3
python3.13 scripts/smells_symbols_tsjs_a.py backstage
# 2026-12-13 uniform BE1 (symbol reading) and EV3 values, rulebook Amendment 11; all repositories in one run
# python3.13 scripts/smells_symbols.py
