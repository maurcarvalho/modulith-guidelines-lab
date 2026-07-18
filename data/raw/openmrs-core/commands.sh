#!/usr/bin/env bash
# Repo: https://github.com/openmrs/openmrs-core.git
# Pinned SHA: c21a7cbfa2c9f67c1991372a343217e949e04f44
# Clone date: 2026-07-17
# Phase: SCREENING (blind: no Study B metrics computed)
# Execute from the lab root. Tools: git 2.x, cloc 2.10, python3 stdlib.
# Outcome: FAILED gate (e) module-map viability -> exclusion_reason no-defensible-module-map.

# 1. Clone (full history, no old blobs)
git clone --filter=blob:none https://github.com/openmrs/openmrs-core.git workdir/openmrs-core
cd workdir/openmrs-core

# 2. Pin + history gate (first commit 2006-05-02, HEAD 2026-07-17 => ~20.2y)
git rev-parse HEAD
git log -1 --format=%ci
git log --reverse --format=%ci | head -1

# 3. Activity gate (24 months, non-merge, bot-excluded per Amendment 2)
#    total 903; dependabot[bot] 384; Copilot agent 10 => 509 human commits
git log --no-merges --since="2024-07-17" --oneline | wc -l
git log --no-merges --since="2024-07-17" --format='%an <%ae>' \
  | grep -Eic '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot'
git log --no-merges --since="2024-07-17" --author="Copilot" --format='%an <%ae>' | sort -u
# Service-account audit: tx-pull.yml authors "OpenMRS Bot <infrastructure@openmrs.org>";
# zero commits by that author in the 24-month window:
git log --no-merges --since="2024-07-17" --format='%an <%ae>' \
  | grep -Ei 'transifex|openmrs-bot|actions' | sort | uniq -c

# 4. Merge convention: 6 merges vs 903 non-merges in 24mo; 87/100 recent
#    non-merge subjects end in "(#NNNN)" => squash
git rev-list --merges --since="2024-07-17" HEAD | wc -l
git rev-list --no-merges --since="2024-07-17" HEAD | wc -l
git log --no-merges -100 --format='%s' | grep -Ec '\(#[0-9]+\)$'

# 5. Monolith criterion: single deployable WAR (webapp/pom.xml packaging=war,
#    bundles openmrs-api + openmrs-web jars); docker-compose.yml runs one app service
grep -m2 'packaging' webapp/pom.xml api/pom.xml web/pom.xml

# 6. Size gate: cloc 2.10
# loc_total (repo-wide minus build output / node_modules): SUM 382136
cloc --json --quiet --fullpath --not-match-d='(/target/|node_modules)' .
# loc_application scope run (excludes tests, test-suite, doc, bamboo-specs):
cloc --json --quiet --fullpath \
  --not-match-d='(src/test|/test/|test-suite|bamboo-specs|/doc/|node_modules|target)' .
# loc_application = Java 82411 + JavaScript 4287 + Velocity 3530 + CSS 2048
#                 + Hibernate hbm 825 + HTML 334 = 93435
# Excluded from loc_application as data/config, verified by location:
#   XML 121949 (liquibase changelogs/snapshots under api/src/main/resources/org/openmrs/liquibase,
#               hibernate cfg; find . -name '*.xml' | sed 's|/[^/]*$||' | sort | uniq -c),
#   Properties 35044 (i18n bundles api/src/main/resources/messages_*.properties),
#   SQL 5463 (initial_test_db.sql fixture), Maven poms, YAML (CI), Markdown, DTD,
#   shell/batch launchers, JSON, Dockerfile.

# 7. Module-map gate (FAILED): structure inspection
cat pom.xml            # Maven <modules>: bom, tools, test, api, web, webapp, liquibase, test-suite
ls api/src/main/java/org/openmrs/                       # 136 flat domain classes at package root
for d in api/src/main/java/org/openmrs/*/; do echo "$(find $d -name '*.java' | wc -l) $d"; done | sort -rn
ls api/src/main/java/org/openmrs/api/                   # 245 files, single flat service package
find web/src/main/java/org/openmrs -maxdepth 3 -type d  # web = controller/filter layer only
find . -name 'config.xml'                               # only test-suite/module/omod/.../config.xml (fixture)
grep -ril 'archunit|modulith' --include='pom.xml' .     # no ArchUnit / Spring Modulith

# 8. Boundary facts (recorded for the row despite gate failure)
grep -B2 -A3 'openmrs-api' web/pom.xml                  # web -> api Maven dependency (structural)
grep -m5 -E 'mvn|maven' .github/workflows/build.yaml    # mvn clean install blocks CI on compile errors
