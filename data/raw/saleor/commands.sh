#!/usr/bin/env bash
# Repo: saleor/saleor
# Clone URL: https://github.com/saleor/saleor.git
# Pinned SHA: 5656e26e190fd42a022145591e01edec264ae398
# Clone date: 2026-07-17
# Phase: SCREENING (Phase 2). Blind rule respected: no dependency graph, CCI, or ISI
# computed. Execute from the lab root. Tools: git 2.x, cloc 2.10, python3 stdlib.
# Result: PASSES all screening gates.

# 1. Clone (full history, blobless -- gates and merge convention need history)
git clone --filter=blob:none https://github.com/saleor/saleor.git workdir/saleor

# 2. Pin + history depth (gate a)
git -C workdir/saleor rev-parse HEAD
# -> 5656e26e190fd42a022145591e01edec264ae398
git -C workdir/saleor log --reverse --format='%ad' --date=short | head -1   # 2013-02-12
git -C workdir/saleor log -1 --format='%ad' --date=short                    # 2026-07-16
# history ~13.4 years -> PASS

# 3. Activity gate (b): non-merge commits, 24 months, Amendment 2 bot exclusion
git -C workdir/saleor log --no-merges --since='2024-07-17' --oneline | wc -l
# -> 1180 (bots included)
git -C workdir/saleor log --no-merges --since='2024-07-17' --format='%an <%ae>' \
  | grep -Ei '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot' | sort | uniq -c
# -> dependabot[bot] 88, github-actions[bot] 3; 1180-91 = 1089 bot-excluded -> PASS
# Service-account audit: top-25 author|email list in the window inspected; all other
# authors are human maintainers/contributors (saleor.io + personal addresses); no
# per-repo service accounts found.
git -C workdir/saleor log --no-merges --since='2024-07-17' --format='%an <%ae>' | sort | uniq -c | sort -rn | head -25

# 4. Monolith criterion (gate c): single deployable at HEAD
head -60 workdir/saleor/Dockerfile           # one image: python3.12, uv sync, collectstatic
grep -n 'CMD' workdir/saleor/Dockerfile      # CMD uvicorn saleor.asgi:application (single ASGI app)
grep -n 'worker.cmd' workdir/saleor/pyproject.toml   # celery worker from the SAME codebase (saleor.celeryconf)
ls workdir/saleor/deployment                 # elasticbeanstalk config only
cat workdir/saleor/package.json              # release-it tooling only; no frontend workspace in repo
grep -n -i 'API-only' workdir/saleor/README.md
# Judgment: single-deployable Django/ASGI application + celery worker from the same
# image. The API-first split moved storefront/dashboard to separate repos (out of this
# deployable); extension "apps"/webhooks are external third-party services, not parts
# of this repo. PASS (judgment logged in module map).

# 5. Size gate (d): canonical cloc invocations
# loc_total: repo-wide minus vendored (no vendored dirs present besides node_modules)
cloc --json --quiet --fullpath --not-match-d='(^|/)(node_modules|\.git)/' workdir/saleor
# -> SUM code 695227 (Python 639587 incl. ~425k test lines, YAML 19027, JSON 17799,
#    GraphQL 13691, HTML 3375, rest small)
# loc_application: saleor/ package only, excluding tests, conftest, static assets,
# json_schemas payload data, docs/scripts/deployment/CI, lockfiles
cloc --json --quiet --fullpath \
  --not-match-d='(^|/)(node_modules|\.git|tests|json_schemas|static|templates|docs|scripts|deployment|\.github|\.worktree-container)/' \
  --not-match-f='(^|/)(conftest\.py|test_[^/]*\.py|[^/]*_test\.py|uv\.lock|package-lock\.json)$' \
  workdir/saleor/saleor
# -> Python 214892, HTML 3123 (plugin email templates), GraphQL 13691 (schema.graphql,
#    GENERATED: pyproject.toml poe task build-schema.capture_stdout -> excluded),
#    JSON 37 + Markdown 54 (excluded as data/docs)
# loc_application = 214892 + 3123 = 218015 -> PASS (>= 50k)
grep -n 'build-schema' workdir/saleor/pyproject.toml   # proves schema.graphql is generated

# 6. Module-map viability (gate e): declared Django apps
grep -n 'INSTALLED_APPS' workdir/saleor/saleor/settings.py
sed -n '296,340p' workdir/saleor/saleor/settings.py
# -> 27 local "saleor.*" apps declared -> PASS (>= 3 named domain modules)
# Per-app file census + coverage (python3 one-off, logic reproduced in module map):
# git ls-files saleor | .py files minus tests/conftest, first path segment under
# saleor/ matched against the 27 declared apps
# -> 2576 mapped .py files, 2561 in named apps, coverage 0.994; residual 15 files
#    (saleor/asgi/*, saleor/translations/*, settings.py, urls.py, celeryconf.py, ...)

# 7. Merge convention
git -C workdir/saleor log --merges --since='2024-07-17' --oneline | wc -l          # 44
git -C workdir/saleor log --no-merges --since='2024-07-17' --format='%s' | grep -cE '\(#[0-9]+\)$'
# -> 1080/1180 non-merge commits carry (#NNNN) suffix -> squash-dominant

# 8. Stratification facts (boundary declaration / enforcement / CI)
grep -rn 'importlinter\|import-linter\|import_linter' workdir/saleor/pyproject.toml workdir/saleor/setup.cfg
# -> none; no .importlinter file
grep -n '^\[tool' workdir/saleor/pyproject.toml       # ruff/mypy/deptry/pytest; no boundary tool
sed -n '270,330p' workdir/saleor/pyproject.toml       # ruff select: no TID/banned-api boundary rules
ls workdir/saleor/.github/workflows/                  # graphql-inspector = external API schema diff,
                                                      # not a module-boundary check
# -> boundary_decl: other (Django INSTALLED_APPS declares units, not edges)
# -> boundary_enforcement: none; boundary_ci_blocking: null
