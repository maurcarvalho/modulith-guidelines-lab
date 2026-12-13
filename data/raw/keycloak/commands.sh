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

# ============================================================================
# keycloak/keycloak — Phase 3 FULL EVALUATION (2026-07-18)
# Clone URL: https://github.com/keycloak/keycloak.git
# Pinned SHA: 33695405ea86a5741dbe07f406b10a02aacb5a4b (verified below)
# Tools: git 2.50.1 (Apple Git-155), cloc 2.10, python3 3.9.4 (stdlib only),
#        ripgrep 14.1.1. All commands executed from the lab root.
# ============================================================================

# 0. SHA verification (clone reused from screening)
git -C workdir/keycloak rev-parse HEAD   # 33695405ea86a5741dbe07f406b10a02aacb5a4b

# 1. LOC: reused from screening (identical tree): data/raw/keycloak/cloc_total.json
#    SUM.code=1252160; data/raw/keycloak/cloc_app.json SUM.code=488475

# 2. Declared + actual module graphs, SPI channel, public surface, graph health
#    -> data/raw/keycloak/graph.json
#    (v1 bug fixed during development: same-package scan produced a false
#    server-spi-private->services edge via javax.net.ssl.SSLSocketFactory name
#    shadowing; JLS 7.5.1 import-shadowing guard added. ${keycloak.crypto.artifactId}
#    aliased to the crypto tree.)
python3 scripts/keycloak_graph.py --repo workdir/keycloak \
  --map data/module-maps/keycloak.json --out data/raw/keycloak/graph.json
# declared: 74  actual: 74  violations: 14 (transitive-variant: 0)  unused: 14
# cycles: 1 {federation,model,quarkus,services}

# 3. CCI (Amendment 2 pattern + weblate service accounts) -> data/raw/keycloak/cci.json
python3 scripts/git_cci.py --repo workdir/keycloak --map data/module-maps/keycloak.json \
  --pin-date 2026-07-17 \
  --exclude-authors '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|weblate' \
  > data/raw/keycloak/cci.json
# n50 0.36, n200 0.385, months12 0.3486 (1681 commits), all-history 0.3338 (10977)

# 4. Per-PR CCI sensitivity variant -> data/raw/keycloak/cci_per_pr.json
python3 scripts/keycloak_cci_per_pr.py --repo workdir/keycloak \
  --map data/module-maps/keycloak.json > data/raw/keycloak/cci_per_pr.json
# n50-window per-PR 0.36 (linkage 0.64 >= 0.5); n200-window 0.385 (linkage 0.47, below bar)

# 5. Contract stability: two latest minor tags 26.6.0 vs 26.7.0, path-derived
#    FQCN surface over the 19 mapped trees (blob:none clone: trees are local)
cd workdir/keycloak
git tag | grep -E '^[0-9]+\.[0-9]+\.[0-9]+$' | sort -V | tail -6   # ... 26.6.4 26.7.0
for t in 26.6.0 26.7.0; do
  git ls-tree -r --name-only $t | grep '/src/main/java/.*\.java$' \
    | grep -E '^(core|common|crypto|server-spi|server-spi-private|saml-core-api|saml-core|model|services|federation|authz|rest|integration|themes|util|quarkus|scim|ssf|authzen)/' \
    | grep -v -E '^quarkus/tests/' > /tmp/kc_surface_$t.txt
done
cd ../..
python3 - <<'PY'
prev=set(l.split('/src/main/java/',1)[1].rsplit('.java',1)[0].replace('/','.') for l in open('/tmp/kc_surface_26.6.0.txt'))
new=set(l.split('/src/main/java/',1)[1].rsplit('.java',1)[0].replace('/','.') for l in open('/tmp/kc_surface_26.7.0.txt'))
print(len(prev),len(new),len(prev&new),round(len(prev&new)/len(prev),4))  # 4865 5068 4692 0.9644
PY

# 6. ISI two-stage sample (seed 20260718, n=20) -> data/raw/keycloak/isi-sample.md
python3 scripts/keycloak_isi_sample.py --repo workdir/keycloak \
  --graph data/raw/keycloak/graph.json --n 20 --seed 20260718
# classification logged in data/raw/keycloak/isi-sample.md: contract 9 / model 11 -> ISI 0.45

# 7. Study A adoption evidence -> data/raw/keycloak/adoption.json
grep -vE '^\s*(#|$)' workdir/keycloak/.github/CODEOWNERS | head -40
grep -n 'conditional' workdir/keycloak/.github/workflows/ci.yml | head -15
find workdir/keycloak -iname '*changelog*' -not -path '*/target/*' | grep -E 'model/jpa'
find workdir/keycloak/scim workdir/keycloak/ssf workdir/keycloak/authzen -iname '*changelog*'  # empty
rg -liE 'saga|outbox|compensat' --type java workdir/keycloak/model workdir/keycloak/services  # outbox in model/jpa
grep -n 'micrometer\|opentelemetry' workdir/keycloak/quarkus/runtime/pom.xml | head -8
grep -rn 'isInternal' workdir/keycloak/server-spi/src/main/java/org/keycloak/provider/Spi.java
grep -rln 'checkstyle' workdir/keycloak --include='*.xml' | grep -v target | grep -v node_modules  # none

# 8. String-reference channel counts (mapped trees, src/test excluded where stated)
KCMODS="core common crypto server-spi server-spi-private saml-core-api saml-core model services federation authz rest integration themes util quarkus scim ssf authzen"
cd workdir/keycloak
rg -c 'getProvider\(' --type java --glob '!**/src/test/**' $KCMODS | awk -F: '{s+=$2} END{print s}'          # 973
rg -c 'getProvider\([A-Za-z<>., ]+\.class,' --type java --glob '!**/src/test/**' $KCMODS | awk -F: '{s+=$2} END{print s}'  # 169
rg -c 'getProvider\([A-Za-z]+\.class,\s*"' --type java $KCMODS | awk -F: '{s+=$2} END{print s}'             # 9
rg -c 'Class\.forName' --type java $KCMODS | grep -v '/src/test/' | awk -F: '{s+=$2} END{print s}'          # 13
rg -c 'ServiceLoader\.load' --type java $KCMODS | awk -F: '{s+=$2} END{print s}'                            # 9
find themes -name '*.ftl' -not -path '*/target/*' | wc -l                                                   # 123
rg -c '@BuildStep' --type java quarkus/deployment | awk -F: '{s+=$2} END{print s}'                          # 30
rg -c '^@Entity|^\s*@Entity\b' --type java model/jpa services authz | awk -F: '{s+=$2} END{print s}'        # 74
rg -c '@ProtoTypeId' --type java model/infinispan | awk -F: '{s+=$2} END{print s}'                          # 79
cd ../..
# META-INF/services counts come from graph.json spi_channel (219 files, 832 lines, 25 edges)

# --- smell study eligibility gate (2026-12-05) ---
# G-3 table ownership and G-4 application shell (analysis/SMELL-RULEBOOKS.md Part 1); clone read only
git -C workdir/keycloak rev-parse HEAD   # 33695405ea86a5741dbe07f406b10a02aacb5a4b = data/repos.csv
python3.13 scripts/smells_gate_jvm.py --selftest
python3.13 scripts/smells_gate_jvm.py keycloak   # writes data/raw/keycloak/smells/gate.json
# name-level cross-check of the table list against the Liquibase changelogs (not an input of the gate)
python3.13 - <<'PY'
import glob, json, re
cr, dr, rn = set(), set(), {}
for f in sorted(glob.glob('workdir/keycloak/model/jpa/src/main/resources/META-INF/jpa-changelog-*.xml')):
    if '-db2' in f: continue
    s = re.sub(r'<!--.*?-->', '', open(f).read(), flags=re.S)
    cr |= set(re.findall(r'<createTable[^>]*tableName="(\w+)"', s))
    dr |= set(re.findall(r'<dropTable[^>]*tableName="(\w+)"', s))
    rn.update(re.findall(r'<renameTable[^>]*oldTableName="(\w+)"[^>]*newTableName="(\w+)"', s))
    rn.update((a, b) for b, a in re.findall(r'<renameTable[^>]*newTableName="(\w+)"[^>]*oldTableName="(\w+)"', s))
gate = {t['table'] for t in json.load(open('data/raw/keycloak/smells/gate.json'))['table_ownership']['tables']}
live = (cr | set(rn.values())) - dr - set(rn)
print(sorted(gate - (cr | set(rn.values()))), sorted(live - gate))   # [] ['JGROUPS_PING'] (names only; a name freed by one rename and reused by another stays in the first set)
PY

# --- smell study gate G-6, prospective-test preconditions (2026-12-05) ---
python3.13 scripts/smells_gate.py history keycloak
# rerun 2026-12-05 after Amendments 1 to 4 of analysis/SMELL-RULEBOOKS.md: same gate and history commands as above

# rerun 2026-12-06 after Amendments 5 and 6 (analysis/SMELL-RULEBOOKS.md): same gate commands as above; output unchanged unless the amendment text says otherwise

# rerun 2026-12-07 under Amendment 8 (ownership chain)
python3.13 scripts/smells_gate_jvm.py --selftest
python3.13 scripts/smells_gate_jvm.py keycloak   # writes data/raw/keycloak/smells/gate.json
# 2026-12-07 frozen-based smell values (SC1, SC4, BE1, SC2), all corpus repositories in one run
# python3.13 scripts/smells_frozen.py

# rerun 2026-12-07 under Amendment 9 (ownership chain readings)
python3.13 scripts/smells_gate_jvm.py --selftest
python3.13 scripts/smells_gate_jvm.py keycloak   # writes data/raw/keycloak/smells/gate.json

# 2026-12-13 symbol graph (I2): BE1 symbol reading and EV3
python3.13 scripts/smells_symbols_jvm.py --selftest
python3.13 scripts/smells_symbols_jvm.py keycloak   # writes data/raw/keycloak/smells/symbols.json and values_symbols.json
# 2026-12-13 uniform BE1 (symbol reading) and EV3 values, rulebook Amendment 11; all repositories in one run
# python3.13 scripts/smells_symbols.py
