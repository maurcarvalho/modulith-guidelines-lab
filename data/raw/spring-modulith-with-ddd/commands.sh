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

# smell study eligibility gate on the calibration reference, 2026-12-06
# G-3 (table ownership) and G-4 (application shell) only, analysis/SMELL-RULEBOOKS.md Part 1
# with Amendments 1 to 4. Every file is read from the pinned SHA through git; the clone is not changed.
git -C workdir/spring-modulith-with-ddd rev-parse HEAD   # -> bbbabe06d3af9ddd78c5699ca7b4dab36792ee8c (the pinned SHA)
# source order of G-3 step 2: no schema dump, no DDL, no migration file in the pinned tree
git -C workdir/spring-modulith-with-ddd ls-tree -r --name-only bbbabe06d3af9ddd78c5699ca7b4dab36792ee8c | grep -i -E '\.sql$|changelog|migration|schema'
# -> src/test/resources/borrow.sql, src/test/resources/catalog_books.sql (INSERT-only test fixtures)
git -C workdir/spring-modulith-with-ddd grep -n -i -E 'create table|@Table|@Entity([^A-Za-z]|$)|static +void +main|@Configuration|@SpringBootApplication' bbbabe06d3af9ddd78c5699ca7b4dab36792ee8c -- . ':!keycloak-realm'
# -> 3 @Entity classes (Book, Hold, CatalogBook), 1 main method, 1 @Configuration class, no CREATE TABLE
python3.13 scripts/smells_gate_jvm.py --selftest
python3.13 scripts/smells_gate_jvm.py spring-modulith-with-ddd   # writes data/raw/spring-modulith-with-ddd/smells/gate.json
# -> tables_total 3, owned_named 3, owned_share 1.0, owning_modules 2; shell 2 files, 36 LOC
# regression on the three corpus adapters: no change in their gate.json
python3.13 scripts/smells_gate_jvm.py elasticsearch
python3.13 scripts/smells_gate_jvm.py keycloak
python3.13 scripts/smells_gate_jvm.py ofbiz-framework
git diff --stat data/raw/elasticsearch/smells data/raw/keycloak/smells data/raw/ofbiz-framework/smells   # -> empty
# module assignment check: the generic matcher (excludes, then first fnmatch glob in listed order),
# frozen_matcher, and the path-aware reading, file by file on the pinned tree
python3.13 - <<'PY'
import json, subprocess, sys
from collections import Counter
sys.path.insert(0, 'scripts')
from smells_gate import frozen_matcher, glob_re
stem = 'spring-modulith-with-ddd'
mm = json.load(open(f'data/module-maps/{stem}.json'))
tree = subprocess.run(['git', '-C', f'workdir/{stem}', 'ls-tree', '-r', '--name-only', mm['sha']],
                      check=True, capture_output=True, text=True).stdout.splitlines()
fm = frozen_matcher(stem, mm)
ex = [glob_re(g) for g in mm['exclude']]
def path_aware(p):
    if any(r.match(p) for r in ex):
        return None
    return next((n for n, gs in mm['modules'].items() if any(glob_re(g).match(p) for g in gs)), None)
got = {p: fm(p) for p in tree}
print('files', len(tree), Counter(got.values()))
print('differs from path-aware reading:', [p for p in tree if got[p] != path_aware(p)])
print('residual:', sorted(p for p, m in got.items() if m == mm['residual']))
named = sum(1 for m in got.values() if m and m != mm['residual'])
mapped = sum(1 for m in got.values() if m)
print('coverage', named, '/', mapped, '=', round(named / mapped, 4))
PY

# rerun 2026-12-06 after Amendments 5 and 6 (analysis/SMELL-RULEBOOKS.md): same gate commands as above; output unchanged unless the amendment text says otherwise

# rerun 2026-12-07 under Amendment 8 (ownership chain)
python3.13 scripts/smells_gate_jvm.py --selftest
python3.13 scripts/smells_gate_jvm.py spring-modulith-with-ddd   # writes data/raw/spring-modulith-with-ddd/smells/gate.json

# rerun 2026-12-07 under Amendment 9 (ownership chain readings)
python3.13 scripts/smells_gate_jvm.py --selftest
python3.13 scripts/smells_gate_jvm.py spring-modulith-with-ddd   # writes data/raw/spring-modulith-with-ddd/smells/gate.json

# 2026-12-07 data-family extractor (I5)
python3.13 scripts/smells_data_jvm.py --selftest
python3.13 scripts/smells_data_jvm.py spring-modulith-with-ddd   # writes data/raw/spring-modulith-with-ddd/smells/data.json
python3.13 scripts/smells_data.py data/raw/spring-modulith-with-ddd/smells data/raw/spring-modulith-with-ddd/graph.json   # writes values_data.json
# mutation check on a scratch copy outside the repository ($S = a scratch directory)
python3.13 scripts/smells_data_jvm.py --mutate workdir/spring-modulith-with-ddd $S/spring-mut
python3.13 scripts/smells_data_jvm.py spring-modulith-with-ddd --tree $S/spring-mut $S/spring-out

# 2026-12-13 symbol graph (I2): BE1 symbol reading and EV3
python3.13 scripts/smells_symbols_jvm.py --selftest
# mutation check on a scratch copy outside the repository ($S = a scratch directory)
python3.13 scripts/smells_symbols_jvm.py --mutate workdir/spring-modulith-with-ddd $S/symjvm-spring-mut
python3.13 scripts/smells_symbols_jvm.py spring-modulith-with-ddd --tree $S/symjvm-spring-mut $S/symjvm-spring-out
python3.13 scripts/smells_symbols_jvm.py spring-modulith-with-ddd   # writes data/raw/spring-modulith-with-ddd/smells/symbols.json and values_symbols.json
