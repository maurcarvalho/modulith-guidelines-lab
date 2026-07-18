#!/usr/bin/env bash
# repo: pimcore/pimcore
# url: https://github.com/pimcore/pimcore.git
# sha: 8c45ef1975025a63565cd4766ce259d0301581dd
# clone_date: 2026-07-17
# phase: SCREENING (Phase 2). Blind rule: no Study B metrics computed.
# tools: git 2.x, cloc 2.10, python3 (json pretty-printing only)
# Execute from the lab root.

# clone (full history, no old blobs: gates + merge convention need history)
git clone --filter=blob:none https://github.com/pimcore/pimcore.git workdir/pimcore

cd workdir/pimcore

# pin + history depth gate
git rev-parse HEAD                                   # 8c45ef1975025a63565cd4766ce259d0301581dd
git log -1 --format='%ci'                            # 2026-07-17 14:47:51 +0200
git log --reverse --format='%ci' | head -1           # 2011-03-24 -> 15.3 years of history

# activity gate: 24-month non-merge commits, bot-excluded (Amendment 2)
git log --no-merges --since="2024-07-17" --format='%an' | wc -l              # 997
git log --no-merges --since="2024-07-17" --format='%an' \
  | grep -Ei '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot' # (none)
# per-repo service-account audit
git log --format='%an' -500 | grep -i bot | sort | uniq -c                    # 2 "Pimcore Deployments Bot"
git log --no-merges --since="2024-07-17" --format='%an' \
  | grep -Evi '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|Pimcore Deployments Bot' \
  | wc -l                                                                     # 995

# LOC total (repo-wide minus vendored)
cloc --json --quiet . --fullpath --not-match-d='(^|/)(\.git|vendor|node_modules)(/|$)'
# SUM code=170403 ; PHP=142790

# LOC application (canonical exclusion list, mirrored in data/module-maps/pimcore.json)
cloc --json --quiet . --fullpath \
  --not-match-d='(^|/)(\.git|vendor|node_modules|tests|doc|bin|stubs)(/|$)|/translations(/|$)|/public(/|$)'
# PHP=117609 Twig=133 -> loc_application = 117742 (YAML/SQL/JSON/MD/SVG excluded as config/data)

# module map evidence
python3 -c "import json; print(json.dumps(json.load(open('composer.json'))['autoload'], indent=1))"
ls bundles/                                          # 7 bundles
find bundles -maxdepth 2 -name composer.json         # none -> units declared, edges not
for d in bundles/* lib models; do echo "$d $(find $d -name '*.php' | wc -l)"; done
# bundles total 414 PHP files; lib 558; models 517 -> coverage 414/1489 = 0.278

# boundary enforcement search
grep -l deptrac -r . --include='*.yaml' --include='*.yml' --include='*.neon' -s   # (none)
head -30 phpstan.neon                                # generic static analysis, no boundary layers
ls .github/workflows/                                # no deptrac/boundary job

# merge convention
git log --no-merges --format='%s' -200 | grep -cE '\(#[0-9]+\)$'   # 132 -> 66% squash-suffixed
git log --since="2024-07-17" --format='%p' | awk 'NF>1' | wc -l    # 218 merges
git log --since="2024-07-17" --oneline | wc -l                     # 1215 total -> mixed
