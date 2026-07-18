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
