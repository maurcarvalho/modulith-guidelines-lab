#!/usr/bin/env bash
# Repo: home-assistant/core
# Clone URL: https://github.com/home-assistant/core.git
# Pinned SHA: 57c3b9fc31a609ae1d4028f412b127fd492d6e49
# Clone date: 2026-07-17
# Stage: Phase 2 SCREENING only (blind rule: no dependency graph, no co-change, no ISI)
# Tools: git 2.50.1 (Apple Git-155), cloc 2.10, python3.13 (Homebrew 3.13.0)
# Execute from the lab root.

# --- Clone and pin ---------------------------------------------------------
git clone --filter=blob:none https://github.com/home-assistant/core.git workdir/home-assistant
cd workdir/home-assistant
git rev-parse HEAD                          # 57c3b9fc31a609ae1d4028f412b127fd492d6e49
git log -1 --format='%ci'                   # 2026-07-17 18:45:33 -0400
git log --reverse --format='%ci' | head -1  # 2013-09-17 00:32:51 -0700 -> 12.8 years history

# --- Gate (b): activity, 24 months, non-merge, bot-excluded ----------------
git log --no-merges --since=2024-07-17 --format='%an <%ae>' | wc -l   # 32774
git log --merges   --since=2024-07-17 --oneline | wc -l               # 164
# bot/service-account audit (Amendment 2 pattern + manual scan of top authors):
git log --no-merges --since=2024-07-17 --format='%an <%ae>' \
  | grep -Ei '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|bot@|-bot' \
  | sort | uniq -c | sort -rn
# -> dependabot[bot] 316, renovate[bot] 117; no repo-specific service accounts found
#    (translation/bump commits are human-authored; verified by author breakdown of
#     commits whose subject matches 'translation|auto.?update|bump')
# bot-excluded 24mo commits: 32774 - 433 = 32341

# --- Gate (c): monolith criterion ------------------------------------------
grep -n -A3 '^\[project\]' pyproject.toml   # name = "homeassistant", version 2026.8.0.dev0
grep -rn 'homeassistant' Dockerfile | tail -3  # single image installs ./homeassistant
# frontend is a separate repo consumed as a pip dependency; judgment logged in module map

# --- Gate (d): LOC (canonical cloc invocations) ----------------------------
# loc_total (repo-wide, nothing vendored in-tree):
cloc --json --quiet --fullpath --not-match-d '(^|/)\.git(/|$)' .
# -> SUM code 3608435 (Python 2661041, JSON 876869, YAML 56338, ...)
# loc_application (source only: homeassistant/ minus generated + translations;
# Python is the application language, JSON/YAML in-tree are data assets):
cloc --json --quiet --fullpath --not-match-d '(^|/)(generated|translations)(/|$)' homeassistant
# -> Python code 1100324 over 9785 files  => loc_application = 1100324

# --- Gate (e): module map (mechanical manifest enumeration) ----------------
ls homeassistant/components | wc -l                                   # 1481 (1480 dirs + __init__.py)
find homeassistant/components -maxdepth 2 -name manifest.json | wc -l # 1480
# parse all manifests; type/quality distributions; dependency-key prevalence:
python3.13 - <<'EOF'
import json, glob, collections
types=collections.Counter(); qual=collections.Counter(); dep=adep=0
for p in sorted(glob.glob('homeassistant/components/*/manifest.json')):
    m=json.load(open(p))
    types[m.get('integration_type','(unset)')]+=1
    qual[m.get('quality_scale','(unset)')]+=1
    if m.get('dependencies'): dep+=1
    if m.get('after_dependencies'): adep+=1
print(dict(types)); print(dict(qual)); print('deps',dep,'after_deps',adep)
EOF
# -> 1480 parsed, 0 failures; virtual 125; dependencies 352, after_dependencies 95
# virtual integrations carry no functional code (24 manifest-only, 101 docstring-only __init__.py):
python3.13 - <<'EOF'
import json, glob, os
v=vp=0
for p in sorted(glob.glob('homeassistant/components/*/manifest.json')):
    d=os.path.dirname(p); m=json.load(open(p))
    if m.get('integration_type')=='virtual':
        v+=1
        if any(f.endswith('.py') for _,_,fs in os.walk(d) for f in fs): vp+=1
print('virtual',v,'with py',vp)
EOF
# module map JSON generation + coverage (named py files / mapped py files):
# named modules = 1480 - 125 virtual = 1355 (name -> homeassistant/components/<domain>/**)
# residual 'core' = homeassistant/** remainder; coverage 9485/9683 = 0.980
# (script inline in screening session; output frozen at data/module-maps/home-assistant.json)

# --- Merge convention -------------------------------------------------------
git log --no-merges -200 --format='%s' | grep -cE '\(#[0-9]+\)$'      # 200 of 200
# merge density 164 merges / 32938 commits in 24mo (~0.5%) -> squash

# --- Stratification facts ---------------------------------------------------
# boundary_decl = manifest (homeassistant/components/*/manifest.json)
# boundary_enforcement = structural (hassfest; DICTIONARY.md enum lists hassfest here);
#   note script/hassfest/dependencies.py does AST import validation vs manifest deps
sed -n '381,417p' .github/workflows/ci.yaml   # 'hassfest' job: python -m script.hassfest --requirements --action validate
grep -n 'continue-on-error' .github/workflows/ci.yaml  # none on hassfest job
grep -n -- '- hassfest' .github/workflows/ci.yaml      # lines 759, 895, 1038, 1207: core test jobs need hassfest
# -> boundary_ci_blocking = true
