#!/usr/bin/env bash
# Repo: xsreality/spring-modulith-with-ddd
# URL:  https://github.com/xsreality/spring-modulith-with-ddd.git
# SHA:  bbbabe06d3af9ddd78c5699ca7b4dab36792ee8c
# Clone date: 2026-07-17
# Execute from the lab root. Tools: git 2.x, cloc 2.10, python3 3.x (stdlib only),
# Apache Maven 3.9.16 (downloaded from dlcdn.apache.org, extracted to a temp dir,
# referenced below as $MAVEN_HOME), OpenJDK 25.0.1 (Homebrew) as $JAVA_HOME.
set -euo pipefail

# 1. Clone (full history for CCI) and pin
git clone --filter=blob:none https://github.com/xsreality/spring-modulith-with-ddd.git workdir/spring-modulith-with-ddd
git -C workdir/spring-modulith-with-ddd rev-parse HEAD   # -> bbbabe06d3af9ddd78c5699ca7b4dab36792ee8c

# 2. LOC (canonical exclusions in data/module-maps/spring-modulith-with-ddd.json)
# loc_total (repo-wide minus vendored; .git excluded):
(cd workdir/spring-modulith-with-ddd && cloc --json --fullpath --not-match-d '(^|/)\.git/' src pom.xml docker-compose.yml keycloak-realm README.md)
# loc_application (main source only; tests, config resources, fixtures excluded):
(cd workdir/spring-modulith-with-ddd && cloc --json src/main/java)   # -> Java code = 641

# 3. Ground-truth verification: RUN the Spring Modulith verification test
(cd workdir/spring-modulith-with-ddd && JAVA_HOME="$JAVA_HOME" "$MAVEN_HOME/bin/mvn" -B -q test \
  -Dtest='SpringModulithTests#verifyPackageConformity' -Dsurefire.failIfNoSpecifiedTests=true)
# -> exit 0; target/surefire-reports: Tests run: 1, Failures: 0, Errors: 0, Skipped: 0
cat workdir/spring-modulith-with-ddd/target/surefire-reports/example.SpringModulithTests.txt

# 4. Framework-resolved module graph via the repo's own Documenter test
(cd workdir/spring-modulith-with-ddd && JAVA_HOME="$JAVA_HOME" "$MAVEN_HOME/bin/mvn" -B -q test \
  -Dtest='SpringModulithTests#createModulithsDocumentation')
cat workdir/spring-modulith-with-ddd/target/spring-modulith-docs/components.puml
# -> modules: Borrow, Catalog, User Account; edges: Borrow->Catalog (listens to), Borrow->UserAccount (depends on)

# 5. Actual graph, fan/instability/cycles/newman_q (source-level import scan, no build)
python3 scripts/jvm_import_graph.py --repo workdir/spring-modulith-with-ddd \
  --map data/module-maps/spring-modulith-with-ddd.json --base-pkg example \
  > data/raw/spring-modulith-with-ddd/graph.json

# 6. CCI windows (denominator rule of protocol section 7)
python3 scripts/git_cci.py --repo workdir/spring-modulith-with-ddd \
  --map data/module-maps/spring-modulith-with-ddd.json --pin-date 2026-07-17 \
  > data/raw/spring-modulith-with-ddd/cci.json

# 7. Adoption checklist evidence probes
ls workdir/spring-modulith-with-ddd/.github            # -> dependabot.yml only (no workflows/)
git -C workdir/spring-modulith-with-ddd tag | wc -l    # -> 0 (no release tags => contract_stability n/c)
grep -rn "spring-modulith-starter-jpa" workdir/spring-modulith-with-ddd/pom.xml   # outbox/event publication registry
grep -rn "actuator\|micrometer\|otel\|prometheus" workdir/spring-modulith-with-ddd/pom.xml || true  # -> none

# 8. String-reference / runtime-coupling channel counts
rg -n "@Bean|@Service|@Component|@Configuration|@RestController" workdir/spring-modulith-with-ddd/src/main/java -g '*.java' | wc -l  # -> 7
rg -c "@ApplicationModuleListener" workdir/spring-modulith-with-ddd/src/main/java -g '*.java'   # -> 3 (CirculationDesk)
rg "registerEvent" workdir/spring-modulith-with-ddd/src/main/java -g '*.java' | wc -l           # -> 3
rg -n "sharedModules" workdir/spring-modulith-with-ddd/src/main/java -g '*.java'                # -> 1 (@Modulithic)
rg -n "resolveArgument" workdir/spring-modulith-with-ddd/src/main/java -g '*.java' | wc -l      # -> 1 argument-resolver injection
find workdir/spring-modulith-with-ddd/src -path '*META-INF/services*' | wc -l                   # -> 0
rg -c '@Value|Class\.forName' workdir/spring-modulith-with-ddd/src -g '*.java' | wc -l          # -> 0

# 9. Public surface (Spring Modulith API convention: base package + named interfaces)
rg -n "^public" workdir/spring-modulith-with-ddd/src/main/java/example/catalog/*.java \
  workdir/spring-modulith-with-ddd/src/main/java/example/useraccount/*.java \
  workdir/spring-modulith-with-ddd/src/main/java/example/useraccount/web/*.java
# -> catalog: 1 (BookAddedToCatalog); useraccount: 3 (UserAccount, KeycloakJwtAuthenticationConverter, Authenticated);
#    borrow: 0 (no types in base package). complexity_concentration = 3 / ((1+3+0)/3) = 2.25

# 10. ISI: census of all 4 cross-module sites (see isi-sample.md); no seed needed (population <= budget)
