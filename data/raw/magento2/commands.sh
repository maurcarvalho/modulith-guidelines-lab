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
