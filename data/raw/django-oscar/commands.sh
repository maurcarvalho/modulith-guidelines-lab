# django-oscar/django-oscar -- SCREENING (Phase 2) evidence commands
# clone URL: https://github.com/django-oscar/django-oscar.git
# pinned SHA: d9a2375224d03fe5001a6d2d3e0a75423c441ec8
# clone date: 2026-07-17
# Result: EXCLUDED (fails-activity-gate; size gate also fails). Blind rule respected:
# no dependency graph, CCI, or ISI computed. All commands assume execution from the
# lab root. Tool versions: git 2.x, cloc 2.10, python3 stdlib.

# 1. Clone (full history, no old blobs -- gates and merge convention need history)
git clone --filter=blob:none https://github.com/django-oscar/django-oscar.git workdir/django-oscar

# 2. Pin + history depth gate (a)
git -C workdir/django-oscar rev-parse HEAD
# -> d9a2375224d03fe5001a6d2d3e0a75423c441ec8
git -C workdir/django-oscar log -1 --format='%ci'                    # 2026-07-16 10:31:05 +0100
git -C workdir/django-oscar log --reverse --format='%ci' | head -1   # 2010-12-07 11:28:33 +0000
# history ~15.6 years -> PASS

# 3. Activity gate (b): non-merge commits, 24 months, Amendment 2 bot exclusion
git -C workdir/django-oscar log --no-merges --oneline --since='2024-07-17' | wc -l
# -> 151 (all non-merge, bots included)
git -C workdir/django-oscar log --no-merges --since='2024-07-17' --format='%an' \
  | grep -viE '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot' | wc -l
# -> 105 bot-excluded -> FAIL (< 200)
# Service-account audit: full author|email list in window inspected; only
# dependabot[bot] (46 commits) matched or resembled a bot/service account.
git -C workdir/django-oscar log --no-merges --since='2024-07-17' --format='%an|%ae' \
  | grep -viE '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot' | sort -u
# 36-month context (not a gate): 202 bot-excluded non-merge commits since 2023-07-17
git -C workdir/django-oscar log --no-merges --since='2023-07-17' --format='%an' \
  | grep -viE '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot' | wc -l

# 4. Merge convention (for the record)
git -C workdir/django-oscar log --merges --oneline --since='2024-07-17' | wc -l   # 9
git -C workdir/django-oscar log --no-merges --since='2024-07-17' --format='%s' \
  | grep -cE '\(#[0-9]+\)$'                                                        # 122 of 151
# -> squash-dominant

# 5. Size gate (d), run for the record after the activity stop (cheap, documents that
#    the seed's ~100-200k tier is locale-PO-inflated)
# loc_total: repo-wide minus vendored/generated (compiled static assets, node_modules)
(cd workdir/django-oscar && cloc --json --fullpath \
  --not-match-d '(node_modules|\.git|src/oscar/static(/|$)|docs/_build)' .)
# -> SUM 501712 code lines; PO File alone 413249; Python 52836
# loc_application (canonical): src/ excluding tests, locale/, fixtures/, compiled
# static/, and data/doc formats
(cd workdir/django-oscar && cloc --json --fullpath \
  --not-match-d '(node_modules|/locale/|/fixtures/|/static(/|$)|/test(s)?(/|$))' \
  --exclude-ext=json,yaml,yml,svg,po,mo,txt,rst,md src)
# -> SUM 43207 (Python 28824, HTML 12382, SCSS 1013, JS 988) -> FAIL (< 50k)
# Generous variant incl. shipped test-support package src/oscar/test:
(cd workdir/django-oscar && cloc --json --fullpath \
  --not-match-d '(node_modules|/locale/|/fixtures/|/static(/|$))' \
  --exclude-ext=json,yaml,yml,svg,po,mo,txt,rst,md src)
# -> SUM 44159; sandbox demo adds ~492 non-CSV lines; still < 50k under every variant

# 6. Ground-truth / boundary spot checks (for the record; no map frozen on FAIL)
ls workdir/django-oscar/src/oscar/apps        # 16 app dirs + __init__.py
grep -l 'OscarConfig\|AppConfig' workdir/django-oscar/src/oscar/apps/*/apps.py | wc -l  # 15
grep -rl 'importlinter\|import-linter\|import_linter' \
  workdir/django-oscar/{setup.py,setup.cfg,pyproject.toml,tox.ini,Makefile,.github} 2>/dev/null
# -> no matches; .github/workflows = test.yml + codeql-analysis.yml only
