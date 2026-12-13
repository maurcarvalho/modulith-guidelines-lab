#!/usr/bin/env bash
# Repo: magento/magento2
# Clone URL: https://github.com/magento/magento2.git
# Pinned SHA: 515d3dd3f21d961885d965a4dbea36c818ef0779
# Clone date: 2026-07-17
# Phase: 2 SCREENING (blind rule: no Study B metrics computed)
# Evaluator: php-modularity-evaluator
# Tools: git 2.50.1 (Apple Git-155), cloc 2.10, python3 (stdlib only at screening)
# Execution root: lab root; repo checked out under workdir/magento2

# --- Clone + pin -------------------------------------------------------------
git clone --filter=blob:none https://github.com/magento/magento2.git workdir/magento2
cd workdir/magento2
git rev-parse HEAD                        # 515d3dd3f21d961885d965a4dbea36c818ef0779
git branch --show-current                 # 2.4-develop
git log -1 --format='%ci'                 # 2026-07-17 14:56:44 +0530
git log --reverse --format='%ci' | head -1  # 2011-11-30 -> history 14.6 years (gate a PASS)

# --- Gate b: activity (24 months, non-merge, bot-excluded) -------------------
git log --no-merges --since="2024-07-17" --oneline | wc -l   # 7564 (gate b PASS)
git log --merges    --since="2024-07-17" --oneline | wc -l   # 6319
# Amendment 2 standard bot pattern: 0 matches among non-merge authors
git log --no-merges --since="2024-07-17" --format='%an <%ae>' \
  | grep -Evi '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot' | wc -l   # 7564
# Service-account audit
git log --since="2024-07-17" --format='%an <%ae>' \
  | grep -Ei 'engcom|svc-|devops|m2-github|magento-cicd' | sort | uniq -c | sort -rn
# -> magento-devops-queue-mgr-svc: 452 commits, all MERGES (excluded by --no-merges anyway)
# -> engcom-* vendor-worker group accounts: human-operated, not excluded (see module map)

# --- Gate c: monolith criterion ---------------------------------------------
# Single deployable platform: root composer.json name magento/magento2ce type=project;
# vendor/ not committed; composer.json "replace" lists 222 magento/module-* packages
# (modules are in-repo at app/code/Magento/*, vendored only in downstream installs);
# single web entry pub/index.php + CLI bin/magento; setup/ installer in same tree.
python3 -c "import json; d=json.load(open('composer.json')); rep=d.get('replace',{}); print(len(rep), len([k for k in rep if k.startswith('magento/module-')]))"   # 241 222

# --- Gate d: LOC (cloc 2.10, --fullpath --not-match-d, canonical exclusions) --
# loc_total: repo minus vendored/generated
cloc --json --quiet --fullpath \
 --not-match-d '(^|/)(vendor|generated|var|node_modules|\.git)(/|$)' \
 --not-match-d '(^|/)lib/web/(jquery|prototype|requirejs|knockoutjs|fotorama|chartjs|hugerte|scriptaculous|js-cookie|js-storage|legacy-build|magnifier|matchMedia)' \
 . > cloc_total.json
# SUM code = 2,683,010 over 39,555 files

# loc_application: additionally minus tests, i18n, fixtures, CI plumbing
cloc --json --quiet --fullpath \
 --not-match-d '(^|/)(vendor|generated|var|node_modules|\.git|\.github)(/|$)' \
 --not-match-d '(^|/)lib/web/(jquery|prototype|requirejs|knockoutjs|fotorama|chartjs|hugerte|scriptaculous|js-cookie|js-storage|legacy-build|magnifier|matchMedia)' \
 --not-match-d '(^|/)dev(/|$)' \
 --not-match-d '(^|/)Test(/|$)' \
 --not-match-d '(^|/)i18n(/|$)' \
 --not-match-d '(^|/)setup/performance-toolkit(/|$)' \
 . > cloc_app.json
# loc_application = sum over source languages only
# (PHP 809326 + XML 94853 + JavaScript 87764 + LESS 60324 + HTML 28184 + XSD 12552
#  + CSS 10637 + GraphQL 3450 + XHTML 42) = 1,107,132  (gate d PASS)
# excluded-as-data languages in that run: CSV 47950, JSON 19399, Markdown 12672,
# Text 2675, SVG 106, INI 21

# --- Gate e: module map (mechanical derivation) -------------------------------
# 222 dirs under app/code/Magento/*; every one has registration.php + etc/module.xml
# + composer.json; declared names Magento_<Dir> parsed from module.xml, 1:1 with dirs.
ls app/code/Magento | wc -l   # 222
ls app/code/Magento | while read m; do [ -f "app/code/Magento/$m/etc/module.xml" ] || echo "NO module.xml: $m"; done   # (empty)
python3 - <<'PY'
import os, xml.etree.ElementTree as ET
base='app/code/Magento'
mods={}
for d in sorted(os.listdir(base)):
    if os.path.isdir(f'{base}/{d}'):
        name=ET.parse(f'{base}/{d}/etc/module.xml').getroot().find('module').get('name')
        assert name==f'Magento_{d}'
        mods[name]=[f'app/code/Magento/{d}/**']
print(len(mods))  # 222, written to data/module-maps/magento2.json
PY

# --- module_map_coverage ------------------------------------------------------
python3 - <<'PY'
import subprocess, re
files = subprocess.run(['git','ls-files'],capture_output=True,text=True).stdout.splitlines()
excl = re.compile(r'(^|/)(vendor|generated|var|node_modules|\.github)(/|$)|(^|/)dev/|(^|/)Test/|(^|/)i18n/|^setup/performance-toolkit/|^lib/web/(jquery|prototype|requirejs|knockoutjs|fotorama|chartjs|hugerte|scriptaculous|js-cookie|js-storage|legacy-build|magnifier|matchMedia)')
mapped=[f for f in files if not excl.search(f)]
named=[f for f in mapped if f.startswith('app/code/Magento/')]
print(len(files), len(mapped), len(named), round(len(named)/len(mapped),4))
# 41705 20424 16371 0.8016
PY

# --- Merge convention ----------------------------------------------------------
git log --since="2024-07-17" --no-merges --format='%s' | grep -Ec '\(#[0-9]+\)$'   # 16 (no squash signature)
git log --since="2024-07-17" --merges --format='%s' | grep -c 'Merge pull request' # 625
# 6319 merges vs 7564 non-merge in 24mo -> merge-commit convention

# --- Stratification facts (Study A pointers only; no graph extracted) ----------
# boundary_decl = manifest: app/code/Magento/*/etc/module.xml (<sequence>) +
#   per-module composer.json require (e.g. app/code/Magento/Catalog/composer.json: 29 requires)
# boundary_enforcement = dedicated-tool:
#   dev/tests/static/testsuite/Magento/Test/Integrity/DependencyTest.php
#     ("Scan source code for incorrect or undeclared modules dependencies",
#      declared-vs-found-vs-redundant maps, PhpRule/DiRule/DbRule/LayoutRule extractors)
#   + CircularDependencyTest.php, DeclarativeDependencyTest.php, GraphQlDependencyTest.php
#   wired into dev/tests/static/phpunit.xml.dist testsuite "Code Integrity Tests"
ls dev/tests/static/testsuite/Magento/Test/Integrity/ | head
grep -n "Integrity" dev/tests/static/phpunit.xml.dist
# boundary_ci_blocking = false (in visible CI): the only workflow,
#   .github/workflows/pr-quality-gates.yml, runs coding-standard checks
#   (php-lint/phpcs/phpmd/eslint...) gated behind repo vars, and does NOT run the
#   static Integrity suite; no Travis/Jenkins/GitLab CI files in-repo; Adobe's
#   internal pipeline is not observable from the repository.
ls .github/workflows/                       # pr-quality-gates.yml (only workflow)
ls .travis.yml Jenkinsfile .gitlab-ci.yml azure-pipelines.yml 2>&1   # none exist

# =============================================================================
# Phase: 3 FULL EVALUATION (2026-07-18)
# Evaluator: php-modularity-evaluator
# Tools: git 2.50.1 (Apple Git-155), python3 3.9.4 (stdlib only), cloc 2.10
#        (LOC values reused from the screening run above, same SHA)
# Execution root: lab root; repo at workdir/magento2 (SHA re-verified)
# =============================================================================

# --- SHA verification ---------------------------------------------------------
git -C workdir/magento2 rev-parse HEAD   # 515d3dd3f21d961885d965a4dbea36c818ef0779

# --- CCI (protocol step 7 + Amendment 2) --------------------------------------
# CCI map variant: frozen map with ONLY **/Test/** removed from excludes
# (module-owned tests count for CCI); generation logged here:
python3 - <<'PY'
import json
mm=json.load(open('data/module-maps/magento2.json'))
mm2=dict(mm); mm2['exclude']=[g for g in mm['exclude'] if g!='**/Test/**']
mm2['notes']='CCI-consumer variant: relaxes ONLY **/Test/** per protocol step 7.'
json.dump(mm2,open('data/raw/magento2/cci-map.json','w'),indent=1)
PY
python3 scripts/git_cci.py --repo workdir/magento2 --map data/raw/magento2/cci-map.json \
  --pin-date 2026-07-17 --apply-excludes > data/raw/magento2/cci.json
# -> n50 0.18 (9/50), n200 0.14 (28/200), months12 0.1912 (546/2856),
#    per_pr n/c no-pr-linkage (linkage share 0.25%), bots excluded: 1

# --- Declared + actual graph, health, ABR, channels (step 6, 8) ----------------
python3 scripts/magento2_graph.py workdir/magento2 data/raw/magento2/graph.json
# -> edges_declared_hard 1121, edges_declared_soft 443, edges_actual 933,
#    violations 20 (all guarded), declared_unused 208, cycles 2 (SCC 48 + 2),
#    median fan-in 0 / fan-out 3, fan-in max 115 (Magento_Store),
#    instability_mean 0.7326, dependency_attraction 0.518, newman_q 0.1463,
#    api_boundary_ratio 0.2194 (1683/7672 use-sites hit Api\), channels counted
# Also writes data/raw/magento2/sites.json (per-pair reference sites for ISI)

# --- Violation sensitivity variants (logged, not merged) -----------------------
python3 scripts/magento2_variants.py workdir/magento2
# -> data/raw/magento2/graph-variants.json:
#    use+FQCN: 1107 edges, 46 violations (4.16%);
#    +di.xml refs: 1188 edges, 116 violations (9.76%);
#    declared-unused 208: 166 have FQCN/XML evidence, 42 dead

# --- Contract stability (2.4.8 -> 2.4.9; Magento minor nomenclature, logged) ---
git -C workdir/magento2 ls-tree -r --name-only 2.4.8 -- app/code/Magento \
  | grep -E '^app/code/Magento/[A-Za-z0-9]+/Api/.*\.php$' | grep -v '/Test/' | sort > /tmp/api_248_strict.txt
git -C workdir/magento2 ls-tree -r --name-only 2.4.9 -- app/code/Magento \
  | grep -E '^app/code/Magento/[A-Za-z0-9]+/Api/.*\.php$' | grep -v '/Test/' | sort > /tmp/api_249_strict.txt
wc -l /tmp/api_248_strict.txt /tmp/api_249_strict.txt          # 517, 518
comm -23 /tmp/api_248_strict.txt /tmp/api_249_strict.txt | wc -l  # 0 removed
comm -13 /tmp/api_248_strict.txt /tmp/api_249_strict.txt          # 1 added
# -> contract_stability = 517/517 = 1.0

# --- Complexity concentration (Api/ surface at HEAD) ---------------------------
# (inline python over app/code/Magento/*/Api/**/*.php, Test excluded)
# -> largest Magento_Sales 82 symbols; avg over all 222 = 2.333 -> CC 35.143;
#    variant over 49 Api-bearing modules: avg 10.571 -> 7.757

# --- Giant-repo sample + ISI two-stage draw (steps 9-10, seed 20260718) --------
python3 scripts/magento2_isi_sample.py
# -> data/raw/magento2/sample.json (10 central + 10 random modules, 610-pair
#    frame, 20 sites); classifications in data/raw/magento2/isi-sample.md
#    (contract 9 / model 5 / functional 3 / intrusive 3 -> ISI 0.45)

# --- Adoption evidence (step 4) -------------------------------------------------
ls workdir/magento2/CODEOWNERS workdir/magento2/.github/CODEOWNERS  # none
ls workdir/magento2/app/code/Magento/*/etc/db_schema.xml | wc -l    # 67
ls -d workdir/magento2/app/code/Magento/NewRelicReporting           # exists
grep -iE 'opentelemetry|prometheus|statsd' workdir/magento2/composer.json  # none
grep -rliE 'saga|outbox|compensat' workdir/magento2/app/code --include='*.php' | head
#   -> only domain vocabulary (Weee tax compensation, credit-memo refunds)
ls workdir/magento2/app/code/Magento/*/etc/queue_consumer.xml | wc -l  # 11
git -C workdir/magento2 show 2.4.9:app/code/Magento/Checkout/composer.json | head
#   -> version 100.4.9; requires magento/module-catalog "104.0.*" (semver
#      per-module inter-module contracts at release tags)
grep -c '@api' workdir/magento2/app/code/Magento/Catalog/Api/*.php | grep -vc ':0'  # 37/37
head workdir/magento2/dev/tests/static/testsuite/Magento/Test/Integrity/_files/dependency_test/whitelist/redundant_dependencies_ce.php
sed -n '1,30p' workdir/magento2/.github/workflows/pr-quality-gates.yml
# -> adoption.json written: data/raw/magento2/adoption.json

# --- smell study eligibility gate (2026-12-05) ---
# G-3 table ownership and G-4 application shell (analysis/SMELL-RULEBOOKS.md, Part 1).
# Run from the lab root; the clone is read only.
git -C workdir/magento2 rev-parse HEAD                 # equals the sha in data/repos.csv
python3.13 scripts/smells_gate_php.py --selftest
python3.13 scripts/smells_gate_php.py magento2   # -> data/raw/magento2/smells/gate.json

# --- smell study gate G-6, prospective-test preconditions (2026-12-05) ---
python3.13 scripts/smells_gate.py history magento2
# rerun 2026-12-05 after Amendments 1 to 4 of analysis/SMELL-RULEBOOKS.md: same gate and history commands as above

# rerun 2026-12-06 after Amendments 5 and 6 (analysis/SMELL-RULEBOOKS.md): same gate commands as above; output unchanged unless the amendment text says otherwise

# rerun 2026-12-07 under Amendment 8 (ownership chain)
python3.13 scripts/smells_gate_php.py --selftest
python3.13 scripts/smells_gate_php.py magento2   # -> data/raw/magento2/smells/gate.json
# 2026-12-07 frozen-based smell values (SC1, SC4, BE1, SC2), all corpus repositories in one run
# python3.13 scripts/smells_frozen.py

# rerun 2026-12-07 under Amendment 9 (ownership chain readings)
python3.13 scripts/smells_gate_php.py --selftest
python3.13 scripts/smells_gate_php.py magento2   # -> data/raw/magento2/smells/gate.json

# 2026-12-07 data-family extractor (I5)
python3.13 scripts/smells_data_magento.py --selftest
# mutation check on a copy outside the repository (<scratch> is any directory outside workdir/)
python3.13 scripts/smells_data_magento.py --mutate workdir/magento2 <scratch>/mutated/magento2
python3.13 scripts/smells_data_magento.py magento2   # -> data/raw/magento2/smells/data.json
# 2026-12-13 data-family rates from data.json and gate.json
# python3.13 scripts/smells_data.py data/raw/magento2/smells data/raw/magento2/graph.json
# 2026-12-13 symbol graph (I2): BE1 symbol reading and EV3
python3.13 scripts/smells_symbols_php.py magento2   # -> data/raw/magento2/smells/symbols.json, values_symbols.json
python3.13 scripts/smells_symbols_php.py magento2   # re-run after the unresolved-reference rule was narrowed; BE1 and EV3 rows identical
# 2026-12-13 uniform BE1 (symbol reading) and EV3 values, rulebook Amendment 11; all repositories in one run
# python3.13 scripts/smells_symbols.py
