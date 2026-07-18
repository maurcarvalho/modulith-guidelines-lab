#!/usr/bin/env bash
# Repo: ietf-tools/datatracker
# URL: https://github.com/ietf-tools/datatracker.git
# SHA: a828b395dd0c275ae2b1e9ab6ac4e0343f7708d0
# Clone date: 2026-07-17
# Phase: SCREENING (Phase 2, blind: no Study B metrics computed)
# Execute from the lab root. Tools: git 2.x, cloc 2.10, python3 3.x.

# 1. Clone (full history, no old blobs; gates and merge convention need history)
git clone --filter=blob:none https://github.com/ietf-tools/datatracker.git workdir/datatracker

# 2. Pin + history gate (first commit 2007-05-04, HEAD 2026-07-16 -> 19.2 years)
cd workdir/datatracker
git rev-parse HEAD
git log -1 --format='%ci'
git log --reverse --format='%ci' | head -1

# 3. Activity gate: non-merge, bot-excluded commits in 24 months -> 687
git log --no-merges --since="2024-07-17" --format='%an' \
  | grep -viE '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot' | wc -l
# service-account audit (only dependabot[bot] found, 47 commits)
git log --since="2024-07-17" --format='%an' | sort | uniq -c | sort -rn
git log --since="2024-07-17" --format='%ae' | grep -iE 'bot|svc|service|noreply@github' | sort | uniq -c

# 4. Monolith criterion: single application image in k8s manifests
grep -h "image:" k8s/*.yaml | sort -u
# -> one app image ghcr.io/ietf-tools/datatracker used by datatracker.yaml,
#    celery.yaml, beat.yaml, auth.yaml (web + worker roles of one codebase);
#    other images are infra (nginx, rabbitmq, memcached, exporters)

# 5. LOC total (repo-wide minus vendored)
cloc . --json --quiet --fullpath \
  --not-match-d='(^|/)(node_modules|\.git|svn-history|vzic|static/lib|vendor|dist|build)(/|$)' \
  > /tmp/cloc_total.json
# SUM code = 257003

# 6. LOC application (ietf/ + client/, excluding tests, migrations, fixtures)
cloc ietf client --json --quiet --fullpath \
  --not-match-d='(^|/)(migrations|fixtures|node_modules|static/lib|tests)(/|$)' \
  --not-match-f='(^|/)(tests?_[^/]*\.py|[^/]*_tests?\.py|tests\.py|test_[^/]*\.py|[^/]*\.spec\.(js|ts)|factories\.py)$' \
  > /tmp/cloc_app.json
# loc_application = Python 73445 + HTML 36084 + JavaScript 6964 + Vuejs 4811
#                 + SCSS 1930 + CSS 1909 = 125143
# (Text/SVG/JSON/CSV/Markdown/XML/TeX excluded as data assets)

# 7. Module map: INSTALLED_APPS declaration + unregistered app dirs
grep -n "INSTALLED_APPS" -A 60 ietf/settings.py       # 31 first-party apps (lines 452-513)
grep -rn "ietf.help\|ietf.cookies" ietf/urls.py       # 2 structural additions
# per-module non-test non-migration .py counts + coverage (inline python3 walk,
# apps list per module-map JSON): TOTAL 482, NAMED 457, coverage 0.9481

# 8. Boundary tooling check: none found
ls .importlinter 2>/dev/null
grep -rn "importlinter\|import-linter\|import_linter" pyproject.toml setup.cfg tox.ini requirements.txt dev 2>/dev/null
ls .github/workflows/   # test/build/codeql workflows only, no boundary job

# 9. Merge convention (24 months): total 897, merges 163 (release-branch sync
#    "ci: merge release to main"), 591/734 non-merge commits with (#NNNN) -> squash
git log --since="2024-07-17" --oneline | wc -l
git log --since="2024-07-17" --merges --oneline | wc -l
git log --no-merges --since="2024-07-17" --format='%s' | grep -cE '\(#[0-9]+\)$'
git log --merges --since="2024-07-17" --format='%s' | head
