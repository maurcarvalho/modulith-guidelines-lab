# keycloak/keycloak — screening (Phase 2, blind: no Study B metrics)
# Clone URL: https://github.com/keycloak/keycloak.git
# Pinned SHA: 33695405ea86a5741dbe07f406b10a02aacb5a4b
# Clone date: 2026-07-17
# Tools: git 2.x, cloc 2.10, python3 (stdlib only), ripgrep
# All commands executed from the lab root.

# 1. Clone (full history, no old blobs)
git clone --filter=blob:none https://github.com/keycloak/keycloak.git workdir/keycloak

# 2. Pin + history gate (first commit 2013-07-02, HEAD 2026-07-17 => 13.0 years)
git -C workdir/keycloak rev-parse HEAD
git -C workdir/keycloak log --reverse --format='%cI' | head -1
git -C workdir/keycloak log -1 --format='%cI'

# 3. Activity gate (Amendment 2): 6086 non-merge total in 24 months
git -C workdir/keycloak log --no-merges --since='24 months ago' --format='%an' | wc -l
# pattern hits: dependabot[bot] = 869
git -C workdir/keycloak log --no-merges --since='24 months ago' --format='%an' \
  | grep -Ei '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot' | wc -l
# service-account audit (top authors + bot-name scan): found "Weblate (bot)" (151)
# and "Hosted Weblate" (3), hosted-translation service accounts outside the pattern
git -C workdir/keycloak log --no-merges --since='24 months ago' --format='%an <%ae>' | sort | uniq -c | sort -rn | head -25
git -C workdir/keycloak log --no-merges --since='24 months ago' --format='%an' | grep -Ei 'bot|weblate|automation' | sort -u
# bot-excluded total = 5063
git -C workdir/keycloak log --no-merges --since='24 months ago' --format='%an' \
  | grep -Evi '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|weblate' | wc -l

# 4. Merge convention: 0 merge commits vs 1667 non-merge in last 6 months;
#    209/400 recent subjects end in (#NNNN) (squash), remainder rebase-landed => mixed
git -C workdir/keycloak log --since='6 months ago' --merges --oneline | wc -l
git -C workdir/keycloak log --since='6 months ago' --no-merges --oneline | wc -l
git -C workdir/keycloak log --no-merges -400 --format='%s' | grep -Ec '\(#[0-9]+\)$'

# 5. loc_total (repo-wide minus vendored/generated) -> data/raw/keycloak/cloc_total.json
#    SUM.code = 1252160 over 11582 files
cd workdir/keycloak && cloc --json --quiet --fullpath \
  --not-match-d '(^|/)(node_modules|\.git|target|themes-vendor)(/|$)' . \
  > ../../data/raw/keycloak/cloc_total.json

# 6. loc_application (canonical size-gate run; server-deployable scope = the 19
#    mapped Maven module trees + js workspace source; source languages only;
#    tests/e2e/spec files excluded) -> data/raw/keycloak/cloc_app.json
#    SUM.code = 488475 over 6101 files (Java 391163, TypeScript 89120,
#    Freemarker 5316, CSS 1553, JavaScript 1249, HTML 74)
cd workdir/keycloak && cloc --json --quiet --fullpath \
  --not-match-d '(^|/)(node_modules|\.git|target|themes-vendor|tests|test|__tests__|e2e|cypress)(/|$)|/src/test/' \
  --not-match-f '\.(spec|test)\.(ts|tsx|js|jsx)$' \
  --include-lang='Java,TypeScript,JavaScript,JSX,Freemarker Template,CSS,HTML' \
  core common crypto server-spi server-spi-private saml-core-api saml-core model services \
  federation authz rest integration themes util quarkus scim ssf authzen js \
  > ../../data/raw/keycloak/cloc_app.json

# 7. Monolith criterion evidence: single Quarkus server deployable
#    (quarkus/server keycloak-quarkus-server-app aggregates runtime+deployment;
#    quarkus/dist assembles the distribution); adapters/operator/docs/distribution
#    are profile-gated, not default reactor members
grep -n "<module>" workdir/keycloak/pom.xml
grep -n "<artifactId>" workdir/keycloak/quarkus/server/pom.xml | head -20

# 8. Module map freeze evidence (19 top-level Maven module trees; 57 leaf poms)
ls workdir/keycloak
find workdir/keycloak/{core,common,crypto,server-spi,server-spi-private,saml-core-api,saml-core,model,services,federation,authz,rest,integration,themes,util,quarkus,scim,ssf,authzen} \
  -name pom.xml -not -path '*/tests/*' | wc -l
# per-module source-file counts (java/ts/tsx/ftl, src/test pruned) logged in data/module-maps/keycloak.md
# SPI channel inventory (declared SPI edges, parsed at measurement, not here): 288 files
find workdir/keycloak -path '*/main/resources/META-INF/services/*' -type f | wc -l
# ArchUnit absence check (no hits)
rg -l "archunit|ArchUnit" -g '!node_modules' workdir/keycloak

# 9. Stratification facts: CI blocking evidence
#    ci.yml job 'build' ("Build Keycloak") runs the Maven build on PRs; final gate
#    aggregates all jobs via ./.github/actions/status-check
rg -n "mvnw|status-check|name:" workdir/keycloak/.github/workflows/ci.yml | head -40
