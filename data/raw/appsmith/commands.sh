#!/bin/sh
# Repo: appsmithorg/appsmith
# Clone URL: https://github.com/appsmithorg/appsmith.git
# Pinned SHA: 098e53694ee104fa3d7e38f78898d6b69bf0145e
# Clone date: 2026-07-17
# Phase: SCREENING (Phase 2). Blind rule honored: no dependency graph, no co-change,
# no ISI. Commands run from the lab root. Tools: git 2.50.1 (Apple Git-155),
# cloc 2.10, python3 (json post-processing only).

# --- Clone (corpus subject: full history, no old blobs) ---
git clone --filter=blob:none https://github.com/appsmithorg/appsmith.git workdir/appsmith
cd workdir/appsmith
git rev-parse HEAD                       # 098e53694ee104fa3d7e38f78898d6b69bf0145e
git log -1 --format='%ci'                # 2026-07-17 15:51:23 +0530
git log --reverse --format='%ci' | head -1   # 2019-01-21 14:19:48 +0000 -> history 7.5 y

# --- Gate (b): activity, 24 months, non-merge, bot-excluded (Amendment 2) ---
git log --no-merges --since=2024-07-17 --oneline | wc -l          # 2306
git log --since=2024-07-17 --merges --oneline | wc -l             # 71
git log --no-merges --since=2024-07-17 --format='%an <%ae>' | \
  grep -icE '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot'   # 34
# Service-account audit (beyond the standard pattern): unique authors grepped for
# bot|auto|ci|deploy|release etc.; only dependabot[bot], appsmith-smithes[bot],
# devin-ai-integration[bot] found, all caught by the standard pattern.
git log --no-merges --since=2024-07-17 --format='%an <%ae>' | sort | uniq -c | sort -rn
# commits24mo = 2306 - 34 = 2272

# --- Gate (c): monolith criterion (evidence reads) ---
# Dockerfile: single image; COPY ./app/client/build editor/ ; COPY ./app/client/packages/rts/dist rts/ ;
#   requires server/mongo/server.jar (embedded MongoDB); deploy/docker/fs overlay.
# deploy/docker/docker-compose.yml: one service `appsmith` (image appsmith/appsmith-ce).
# app/server: Maven multi-module Spring Boot backend; app/client: React SPA + RTS in same container.

# --- Gate (d): size (cloc 2.10) ---
# loc_total: repo-wide minus vendored/generated
cloc --json --quiet --fullpath \
  --not-match-d '(node_modules|\.git|/build/|/dist/|/target/)' .
# -> SUM code = 1,643,208 (TS 709,138; JSON 602,264; Java 192,257; JS 96,664; ...)

# loc_application: app/ only, tests/fixtures/stories/mocks excluded, code languages only
cloc --json --quiet --fullpath \
  --not-match-d '(node_modules|/\.git/|/build/|/dist/|/target/|/cypress/|/playwright/|/__tests__/|/__mocks__/|src/test|/mockResponses/|/stories/|/storybook/|/mongo-seed/|/assets/|/fixtures/)' \
  --not-match-f '(\.test\.|\.spec\.|\.stories\.|\.d\.ts$)' \
  app
# code languages summed (TypeScript 502,898 + Java 113,828 + JavaScript 41,564 +
# CSS 10,462 + HTML 3,437 + SQL 2,344 + Handlebars 146) -> loc_application = 674,679
# (JSON/YAML/Markdown/SVG/Text excluded as data; Maven/Shell excluded as build config)

# --- Gate (e): module map (explicit-config: Maven multi-module) ---
grep -o '<module>[^<]*</module>' app/server/pom.xml                    # 5 top-level modules
grep -o '<module>[^<]*</module>' app/server/appsmith-plugins/pom.xml   # 25 plugin modules
for m in appsmith-server appsmith-interfaces appsmith-git reactive-caching; do
  find app/server/$m/src/main -name '*.java' | wc -l
done   # 1250 / 241 / 25 / 10 ; plugins total 223 ; total main .java = 1749
# Inter-module Maven dependencies (declared-graph existence check only, no graph built):
grep -o '<artifactId>[^<]*</artifactId>' app/server/appsmith-server/pom.xml | grep -iE 'interfaces|git|caching'
grep -o '<artifactId>[^<]*</artifactId>' app/server/appsmith-plugins/postgresPlugin/pom.xml
# PF4J plugin boundary:
grep -rn "pf4j" app/server/pom.xml   # org.pf4j.version 3.15.0
grep -l "Extension" app/server/appsmith-plugins/postgresPlugin/src/main/java -r

# --- Stratification facts (Study A-lite) ---
grep -ril "archunit\|spring-modulith" app/server --include=pom.xml     # (no matches)
# quality-checks.yml: on pull_request [release, master, pg]; dorny/paths-filter
#   server: app/server/** -> server-spotless + server-unit-tests (server-build.yml: mvn test,
#   fails on BUILD FAILURE); client: app/client/** -> client-build/lint/unit/cyclic-deps.
#   qc-result job `needs` all of them -> blocking.
# ci-client-cyclic-deps-check.yml: dpdm cycle-count ratchet on app/client/src (budget, not boundaries).
sed -n '100,135p' app/client/.eslintrc.base.json   # no-restricted-imports = bundle-size rules only

# --- Merge convention ---
git log --no-merges -200 --format='%s' | grep -cE '\(#[0-9]+\)$'       # 200/200 -> squash
git log --since=2024-07-17 --merges --format='%s' | sort | uniq -c | sort -rn | head -5
# top merges are feature-branch sync merges, not PR integration merges

# =====================================================================
# Phase: HELD-OUT REPLICATION, full evaluation (analysis/EXTENSION-PLAN.md E1)
# Repo: appsmithorg/appsmith | https://github.com/appsmithorg/appsmith.git
# Pinned SHA: 098e53694ee104fa3d7e38f78898d6b69bf0145e | Clone date: 2026-07-17
# Run date: 2026-11-18. Commands run from the lab root. Module map consumed as
# frozen (data/module-maps/appsmith.json); no map file was edited.
# Tools: git 2.50.1, cloc 2.10, python3.13 3.13.0, tree-sitter 0.26.1 +
# tree-sitter-language-pack 1.25.2 (java grammar). No Maven build.
# =====================================================================

# --- 1. Clone check ---
git -C workdir/appsmith rev-parse HEAD     # 098e53694ee104fa3d7e38f78898d6b69bf0145e

# --- 2. LOC (loc_total recomputed, same command as screening; loc_application reused) ---
(cd workdir/appsmith && cloc --json --quiet --fullpath \
  --not-match-d '(node_modules|\.git|/build/|/dist/|/target/)' .)
# -> SUM code = 1,643,208 (identical to screening); loc_by_language from this run

# --- 3. Declared + actual graph, graph health, surfaces, channels ---
python3.13 scripts/appsmith_graph.py --repo workdir/appsmith \
  --map data/module-maps/appsmith.json --out data/raw/appsmith/graph.json
# -> files 1749, parse errors 0, declared 29, actual 29, violations 0, unused 0,
#    cycles 0, newman_q 0.2393, dependency_attraction 0.931,
#    complexity_concentration 20.7072, api_boundary_ratio 0.9778 (2250/2301)

# --- 4. Graph spot-verification (independent grep; graph_precision scan-verified) ---
S=workdir/appsmith/app/server
grep -rhE "^import (static )?com\.appsmith\.git\." $S/appsmith-server/src/main/java | wc -l               # 44
grep -rhE "^import (static )?com\.appsmith\.caching\." $S/appsmith-server/src/main/java | wc -l           # 7
grep -rhE "^import (static )?com\.appsmith\.(external|util)\." $S/appsmith-server/src/main/java | wc -l   # 1101 (+2 inline FQN = 1103)
grep -rn "com\.external\." $S/appsmith-server/src/main/java $S/appsmith-interfaces/src/main/java \
  $S/appsmith-git/src/main/java $S/reactive-caching/src/main/java | wc -l                                  # 0
grep -rln "com\.appsmith\.server\." $S/appsmith-interfaces/src/main/java $S/appsmith-git/src/main/java \
  $S/reactive-caching/src/main/java $S/appsmith-plugins/*/src/main/java | wc -l                            # 0
grep -rlE '"[a-z0-9]+-plugin"' $S/*/src/main/java $S/appsmith-plugins/*/src/main/java | cut -d/ -f5 | sort | uniq -c
# plugin-id string literals: host-side files only (channel count comes from step 3)

# --- 5. CCI (Amendment 2 standard bot pattern = the screening bot list) ---
python3.13 scripts/git_cci.py --repo workdir/appsmith --map data/module-maps/appsmith.json \
  --pin-date 2026-07-17 > data/raw/appsmith/cci.json
# -> n50 0.14, n200 0.255, months12 0.2131 (122 commits), bots excluded 256
python3.13 scripts/keycloak_cci_per_pr.py --repo workdir/appsmith --map data/module-maps/appsmith.json \
  --exclude-authors '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot' \
  > data/raw/appsmith/cci_per_pr.json
# (script is repo-agnostic; the pattern is passed explicitly) -> n50 0.14, n200 0.255

# --- 6. Contract stability (two latest repo-global minor tags) ---
git -C workdir/appsmith tag | grep -E '^v?[0-9]+\.[0-9]+(\.[0-9]+)?$' | sort -V | tail -3   # v2.0 v2.1 v2.2
python3 scripts/appsmith_contract_stability.py --repo workdir/appsmith \
  --map data/module-maps/appsmith.json --prev v2.1 --curr v2.2 > data/raw/appsmith/contract_stability.json
# -> 1751 retained of 1752 = 0.9994

# --- 7. ISI sample (two-stage weighted, seed 20261118, n=20) ---
python3 scripts/keycloak_isi_sample.py --repo workdir/appsmith --graph data/raw/appsmith/graph.json \
  --n 20 --seed 20261118 > data/raw/appsmith/isi_draw.json
# (script is repo-agnostic) classification logged in data/raw/appsmith/isi-sample.md
# -> contract 14, model 6: ISI 0.70, verified_share 0.0

# --- 8. Study A evidence reads (data/raw/appsmith/adoption.json) ---
cat workdir/appsmith/CODEOWNERS                                   # one blanket rule
grep -n "spotless\|enforcer" $S/pom.xml
find $S -path '*src/main*' \( -iname '*changelog*' -o -ipath '*migration*' \) | cut -d/ -f5 | sort | uniq -c   # 111, all appsmith-server
grep -rhoiE "saga|outbox|compensat\w*" $S/*/src/main/java | sort | uniq -c    # 1 comment hit
grep -n "micrometer\|opentelemetry\|prometheus" $S/*/pom.xml
grep -n "paths\|server\|filters" workdir/appsmith/.github/workflows/quality-checks.yml

# metrics.json, adoption.json, and isi-sample.md were assembled from the JSON
# outputs above (values copied, no new computation).
