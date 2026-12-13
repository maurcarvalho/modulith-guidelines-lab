# shopware/shopware — screening (Phase 2, blind: no Study B metrics)
# Clone URL: https://github.com/shopware/shopware.git
# Pinned SHA: c3c746c98dd61c81d43977866d6c3ed77521184c
# Clone date: 2026-07-17
# Tools: git 2.x, cloc 2.10, python3 (stdlib only)
# All commands executed from the lab root.

# 1. Clone (full history, no old blobs)
git clone --filter=blob:none https://github.com/shopware/shopware.git workdir/shopware

# 2. Pin + history gate (first commit 2018-04-19, HEAD 2026-07-17 => 8.2 years)
git -C workdir/shopware rev-parse HEAD
git -C workdir/shopware log --reverse --format=%ci | head -1
git -C workdir/shopware log -1 --format=%ci

# 3. Activity gate (Amendment 2): 5402 non-merge total, 5346 bot-excluded in 24 months
git -C workdir/shopware log --no-merges --since="24 months ago" --oneline | wc -l
git -C workdir/shopware log --no-merges --since="24 months ago" --format='%an <%ae>' \
  | grep -Evi '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot' | wc -l
# bot inventory (pattern hits)
git -C workdir/shopware log --no-merges --since="24 months ago" --format='%an <%ae>' \
  | grep -Ei '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|bot@' | sort | uniq -c | sort -rn
# service-account audit (no non-pattern service accounts found; 'Sayakci' is human)
git -C workdir/shopware log --no-merges --since="24 months ago" --format='%an <%ae>' \
  | grep -Evi '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot' | sort -u \
  | grep -iE 'bot|auto|ci |service|release'

# 4. loc_total (repo-wide minus vendored/generated) -> data/raw/shopware/cloc_total.json
#    SUM.code = 1867244 over 24150 files
cd workdir/shopware && cloc --json --quiet --fullpath \
  --not-match-d '(^|/)(vendor|node_modules|\.git|dist|public/bundles|var)(/|$)' . \
  > ../../data/raw/shopware/cloc_total.json

# 5. loc_application (canonical size-gate run; source languages only, tests/locales/
#    fixtures/demodata/spec-files excluded; scope = src/, the deployable's code)
#    SUM.code = 741464 over 10837 files -> data/raw/shopware/cloc_app.json
cd workdir/shopware && cloc --json --quiet --fullpath \
  --not-match-d '(^|/)(vendor|node_modules|\.git|dist|var|public|tests|Test|test|__tests__|__snapshots__|e2e|snippet|fixtures|_fixtures|Demodata)(/|$)' \
  --not-match-f '\.(spec|test)\.(js|ts|mjs)$' \
  --include-lang='PHP,JavaScript,TypeScript,Twig,SCSS,Sass,CSS,HTML,Vue.js Component' \
  src > ../../data/raw/shopware/cloc_app.json

# 6. Monolith criterion evidence (single Symfony kernel; all modules = registered bundles)
head -30 workdir/shopware/config/bundles.php
# root composer.json 'replace' block subsumes shopware/{core,storefront,administration,elasticsearch}

# 7. Module map freeze evidence
ls workdir/shopware/src workdir/shopware/src/Core
grep -n "shopware/core" workdir/shopware/src/Storefront/composer.json \
  workdir/shopware/src/Administration/composer.json workdir/shopware/src/Elasticsearch/composer.json
# PHPat forbidden-edge rules (bundle tier):
sed -n '1,110p' workdir/shopware/src/Core/DevOps/StaticAnalyze/PHPStan/Rules/RestrictNamespacesRule.php
# #[Package] ownership-domain attribute (boundary-adjacent, cross-cuts paths):
cat workdir/shopware/src/Core/Framework/Log/Package.php

# 8. Module map coverage (python3 walk mirroring data/module-maps/shopware.json)
#    total mapped 10873, named 9841, residual 1032 (src/Core/Migration 1025 + 7 Core root files)
#    coverage = 0.9051; per-module file counts logged in data/module-maps/shopware.md
# (inline python3 script: os.walk over src/, exclude dirs {node_modules,dist,public,var,
#  vendor,__snapshots__,__tests__,snippet,fixtures,_fixtures,Demodata,Test,Tests,test,tests},
#  source extensions {.php,.js,.ts,.mjs,.twig,.scss,.css,.html,.vue}, spec/test files skipped,
#  prefix-match against the 12 named module globs)

# 9. Merge convention: squash at HEAD
git -C workdir/shopware log --merges --since="24 months ago" --oneline | wc -l   # 934 (all older GitLab-era/backport merges)
git -C workdir/shopware log --merges --since="6 months ago" --oneline | wc -l    # 0
git -C workdir/shopware log --no-merges --since="6 months ago" --oneline | wc -l # 1521
git -C workdir/shopware log --no-merges -400 --format=%s | grep -cE '\(#[0-9]+\)$' # 400/400

# 10. CI blocking evidence
grep -nE 'phpstan|analyse|dependency' workdir/shopware/.github/workflows/php.yml
# job 'phpstan' runs 'composer run phpstan' (PHPat rules load as PHPStan extension);
# line ~413: gate job requires 'phpstan' (allowed-skips only when docs_only == true)

# ============================================================================
# shopware/shopware — Phase 3 FULL EVALUATION (2026-07-18)
# Clone URL: https://github.com/shopware/shopware.git
# Pinned SHA: c3c746c98dd61c81d43977866d6c3ed77521184c (verified before measuring)
# Tools: git 2.50.1, cloc 2.10 (screening runs reused), python3 3.9.4 (stdlib)
# All commands executed from the lab root.

# 0. SHA verification
git -C workdir/shopware rev-parse HEAD   # c3c746c98dd61c81d43977866d6c3ed77521184c

# 1. LOC: screening cloc runs reused unchanged (steps 4-5 of the screening
#    section above; data/raw/shopware/cloc_total.json, cloc_app.json)

# 2. Declared graph evidence (bundle tier: 3 edges; Core domains units-only)
sed -n '1,90p' workdir/shopware/src/Core/DevOps/StaticAnalyze/PHPStan/Rules/RestrictNamespacesRule.php
grep -n "shopware/core" workdir/shopware/src/{Administration,Storefront,Elasticsearch}/composer.json
grep -n -A3 "RestrictNamespacesRule" workdir/shopware/src/Core/DevOps/StaticAnalyze/PHPStan/core-rules.neon
# escape-hatch inventory (13 inline suppressions, all phpat.restrictNamespacesInCore)
grep -rn "phpstan-ignore phpat\." workdir/shopware/src/ | grep -v "/Test/" | wc -l
grep -rno "phpstan-ignore phpat\.[a-zA-Z]*" workdir/shopware/src/ | grep -v "/Test/" | awk -F'phpat.' '{print $2}' | sort | uniq -c

# 3. Actual graph + ABR + newman_q + module metrics + cross-site frame
#    -> data/raw/shopware/graph.json, data/raw/shopware/cross_sites.csv
python3 scripts/shopware_graph.py --repo workdir/shopware \
  --map data/module-maps/shopware.json --out data/raw/shopware
# spot-verification of all 20 bundle-tier forbidden sites:
sed -n '10,30p'  workdir/shopware/src/Core/Content/Cookie/Service/CookieProvider.php
sed -n '145,160p' workdir/shopware/src/Core/Framework/Store/Helper/PermissionCategorization.php
sed -n '1,30p'   workdir/shopware/src/Core/Framework/DependencyInjection/script.php
grep -n "phpstan-ignore phpat\." workdir/shopware/src/Core/Content/Cookie/Service/CookieProvider.php \
  workdir/shopware/src/Core/System/Snippet/SnippetFileHandler.php \
  workdir/shopware/src/Core/Framework/Notification/NotificationCollection.php \
  workdir/shopware/src/Core/Framework/Script/Api/ScriptResponseFactoryFacade.php

# 4. CCI (Amendment 2 standard pattern; the 6 audited bot accounts all match it)
python3 scripts/git_cci.py --repo workdir/shopware --map data/module-maps/shopware.json \
  --pin-date 2026-07-17 > data/raw/shopware/cci.json

# 5. Contract stability: two latest minor releases (v6.7.11.0 vs v6.7.12.0,
#    Shopware 6.MAJOR.MINOR.PATCH tag scheme; prereleases and patches skipped)
git -C workdir/shopware tag | grep -E '^v6\.' | sort -V | tail -15
# release trees fetched as tarballs into a temp dir (blob:none clone cannot
# checkout old trees cheaply), then:
#   curl -sL https://codeload.github.com/shopware/shopware/tar.gz/refs/tags/v6.7.11.0 -o v6.7.11.0.tar.gz
#   curl -sL https://codeload.github.com/shopware/shopware/tar.gz/refs/tags/v6.7.12.0 -o v6.7.12.0.tar.gz
#   tar xzf v6.7.11.0.tar.gz && tar xzf v6.7.12.0.tar.gz
python3 scripts/shopware_contract_stability.py <tmp>/shopware-6.7.11.0 <tmp>/shopware-6.7.12.0 \
  > data/raw/shopware/contract_stability.json

# 6. ISI sample (two-stage, seed 42) -> data/raw/shopware/isi-candidates.json
python3 scripts/shopware_isi_sample.py > data/raw/shopware/isi-candidates.json
# classification logged in data/raw/shopware/isi-sample.md

# 7. Study A adoption evidence
ls workdir/shopware/.github/workflows/
grep -n "phpstan" workdir/shopware/.github/workflows/php.yml
grep -n -A6 "^on:" workdir/shopware/.github/workflows/admin.yml
cat workdir/shopware/.github/CODEOWNERS
grep -rniE "saga|outbox|compensat" workdir/shopware/src --include="*.php" -l | grep -v Test
grep -rn "webhookVersion\|SCHEMA_VERSION\|schemaVersion\|event_version\|EventVersion" workdir/shopware/src --include="*.php" | grep -v Test
ls workdir/shopware/src/Core/Profiling/Integration
python3 -c "import json,re; d=json.load(open('workdir/shopware/composer.json')); deps={**d.get('require',{}),**d.get('require-dev',{})}; print([k for k in deps if re.search('telemetry|prometheus|statsd|datadog|tideways|profil|monolog|sentry',k,re.I)])"

# 8. String-reference channels (counted, never merged into edges)
grep -rn "sw_extends" workdir/shopware/src --include="*.twig" | wc -l                                        # 73
grep -rln "getSubscribedEvents" workdir/shopware/src --include="*.php" | grep -viE "/Tests?/" | wc -l        # 204
grep -rEn "['\"][a-z0-9_]+\.repository['\"]" workdir/shopware/src --include="*.php" | grep -viE "/Tests?/" | wc -l  # 158
grep -rEn "id=\"[a-z0-9_.]+\.repository\"" workdir/shopware/src --include="*.xml" | wc -l                    # 421
grep -rn "Module.register(" workdir/shopware/src/Administration/Resources/app/administration/src \
  --include="*.js" --include="*.ts" | grep -v spec | wc -l                                                   # 69
# DI XML cross-module class refs (552 of 3036 Shopware class/id refs in 81 XML
# files): inline python3 walk over src/**/*.xml (excluding test dirs), regex
# (?:class|id)="(Shopware\\...)", XML file module vs referenced class module via
# data/module-maps/shopware.json (same resolver as scripts/shopware_graph.py)

# --- smell study eligibility gate (2026-12-05) ---
# G-3 table ownership and G-4 application shell (analysis/SMELL-RULEBOOKS.md, Part 1).
# Run from the lab root; the clone is read only.
git -C workdir/shopware rev-parse HEAD                 # equals the sha in data/repos.csv
python3.13 scripts/smells_gate_php.py --selftest
python3.13 scripts/smells_gate_php.py shopware   # -> data/raw/shopware/smells/gate.json

# --- smell study gate G-6, prospective-test preconditions (2026-12-05) ---
python3.13 scripts/smells_gate.py history shopware
# rerun 2026-12-05 after Amendments 1 to 4 of analysis/SMELL-RULEBOOKS.md: same gate and history commands as above

# rerun 2026-12-06 after Amendments 5 and 6 (analysis/SMELL-RULEBOOKS.md): same gate commands as above; output unchanged unless the amendment text says otherwise

# rerun 2026-12-07 under Amendment 8 (ownership chain)
python3.13 scripts/smells_gate_php.py --selftest
python3.13 scripts/smells_gate_php.py shopware   # -> data/raw/shopware/smells/gate.json
# 2026-12-07 frozen-based smell values (SC1, SC4, BE1, SC2), all corpus repositories in one run
# python3.13 scripts/smells_frozen.py

# rerun 2026-12-07 under Amendment 9 (ownership chain readings)
python3.13 scripts/smells_gate_php.py --selftest
python3.13 scripts/smells_gate_php.py shopware   # -> data/raw/shopware/smells/gate.json

# 2026-12-07 data-family extractor (I5)
python3.13 scripts/smells_data_shopware.py --selftest
# mutation check on a copy outside the repository (<scratch> is a temporary directory)
python3.13 scripts/smells_data_shopware.py --mutate workdir/shopware <scratch>/shopware-mutated
python3.13 scripts/smells_data_shopware.py shopware --tree <scratch>/shopware-mutated   # -> <scratch>/shopware-mutated/data.json
python3.13 scripts/smells_data_shopware.py --check-mutants <scratch>/shopware-mutated
python3.13 scripts/smells_data_shopware.py shopware   # -> data/raw/shopware/smells/data.json
# 2026-12-13 data-family rates from data.json and gate.json
# python3.13 scripts/smells_data.py data/raw/shopware/smells data/raw/shopware/graph.json
# 2026-12-13 symbol graph (I2): BE1 symbol reading and EV3
python3.13 scripts/smells_symbols_php.py shopware   # -> data/raw/shopware/smells/symbols.json, values_symbols.json
python3.13 scripts/smells_symbols_php.py shopware   # re-run after the unresolved-reference rule was narrowed; BE1 and EV3 rows identical
# 2026-12-13 uniform BE1 (symbol reading) and EV3 values, rulebook Amendment 11; all repositories in one run
# python3.13 scripts/smells_symbols.py
