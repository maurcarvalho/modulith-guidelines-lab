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

# ============================================================================
# Phase: FULL EVALUATION, held-out replication (analysis/EXTENSION-PLAN.md E1),
# 2026-11-18
# Repo: saleor/saleor @ 5656e26e190fd42a022145591e01edec264ae398
# URL: https://github.com/saleor/saleor.git  (clone date 2026-07-17)
# Tools: python3.13 3.13.0, grimp 3.15, networkx 3.6.1, git 2.50.1,
#        python3 3.9.4 (git_cci.py, derive_cci_map.py, assemble_metrics.py;
#        stdlib, version-insensitive). LOC reused from screening (same SHA).
# Frozen map data/module-maps/saleor.json consumed as is. Execute from the lab root.
# ============================================================================

# 9. Verify pin
git -C workdir/saleor rev-parse HEAD   # 5656e26e190fd42a022145591e01edec264ae398

# 10. Actual graph (grimp, tool-resolved) -> graph.json + sites.jsonl
python3.13 scripts/saleor_graph.py
# -> 2570 files (2575 mapped on disk; 5 in directories without __init__.py are
#    invisible to grimp, their 6 outbound module edges already present), 28 nodes
#    (27 named + residual), 293 unweighted edges, 4148 import sites, 1 SCC of 26,
#    attraction 0.8571, instability mean 0.49, newman_q 0.1477, median fan 8.5/8.5,
#    god_modules none. Variant without migrations recorded in graph.json.
# Violations: n/c no-declared-graph (screening recorded no declared graph).

# 11. CCI (Amendment 2 standard bot pattern = the screening bot list:
#     dependabot[bot], github-actions[bot]). Derived CCI map: test excludes
#     dropped per the map's _cci_keeps_tests note; residual glob saleor/*.py
#     expanded to direct-child files (fnmatch * crosses /).
python3 data/raw/saleor/derive_cci_map.py
python3 scripts/git_cci.py --repo workdir/saleor \
  --map data/raw/saleor/cci-map.json --pin-date 2026-07-17 \
  --apply-excludes > data/raw/saleor/cci.json
# -> n50 0.34, n200 0.50, months12 0.4871 (349 commits), 626 bot commits excluded
# per-PR variant (shared per-PR script; takes repo, map, pin date, bot regex)
BOTS='\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot'
PYTHONPATH=scripts python3.13 scripts/sentry_cci_per_pr.py workdir/saleor \
  data/raw/saleor/cci-map.json 2026-07-17 "$BOTS" > data/raw/saleor/cci-per-pr.json
# -> PR linkage 1.0 / 0.98 / 0.9857; pr_units = commits in every window
#    (identity): per-PR 0.34 at n50

# 12. Public-surface proxy (Django has no public-API convention:
#     api_boundary_ratio n/c no-public-surface-convention)
git -C workdir/saleor tag | grep -E '^[0-9]+\.[0-9]+\.[0-9]+$' | sort -V | tail -40
# -> two latest minor releases: 3.22.0, 3.23.0 (patch releases skipped)
git -C workdir/saleor worktree add --detach ../saleor-3.22.0 3.22.0
git -C workdir/saleor worktree add --detach ../saleor-3.23.0 3.23.0
python3.13 scripts/saleor_graph.py surface
# -> complexity_concentration 10.7895 (named-only 10.4444; graphql 2702 of 7012
#    symbols), contract_stability 6502/6766 = 0.961

# 13. String-reference channels -> channels.json (counted, never merged into edges)
python3.13 scripts/saleor_channels.py
# -> string_fk_cross_app 46 (of 65), signals 12, celery task defs 94, beat task
#    strings 20, webhook event names 166 defined / 939 reference sites outside
#    webhook, graphql lazy type paths 151, dataloader context keys 219,
#    plugin-manager string dispatch 193

# 14. Study A adoption evidence (data/raw/saleor/adoption.json)
cat workdir/saleor/.github/CODEOWNERS                       # single wildcard line
grep -n -A8 '^on:' workdir/saleor/.github/workflows/tests-and-linters.yml   # paths: filters
grep -inE 'opentelemetry|prometheus|statsd|sentry' workdir/saleor/pyproject.toml
grep -nE 'class Scope' -A3 workdir/saleor/saleor/core/telemetry/utils.py    # two scopes only
grep -rilE 'outbox|saga|compensat' workdir/saleor/saleor --include='*.py' | grep -v /tests/   # order/utils.py (price variable)
grep -n 'tool.mypy.overrides' -A3 workdir/saleor/pyproject.toml             # migrations only
ls workdir/saleor/.semgrep workdir/saleor/.semgrep/correctness              # no import-boundary rules
ls -d workdir/saleor/saleor/*/migrations | wc -l                            # 26
grep -rnE 'except (ImportError|ModuleNotFoundError)' workdir/saleor/saleor --include='*.py' | grep -v /tests/   # 3, all import_string guards

# 15. ISI two-stage sample (seed 20261118) + classification log
python3.13 data/raw/saleor/isi_draw.py     # -> isi-drawn.json (20 sites)
# classification in data/raw/saleor/isi-sample.md (rulebook decision tree incl.
# Section 4 utility convention): 6 contract / 12 model / 2 functional /
# 0 intrusive -> ISI 0.30; verified_share 0.0

# 16. Assemble metrics.json from the raw outputs; drop the tag worktrees
python3 data/raw/saleor/assemble_metrics.py
git -C workdir/saleor worktree remove ../saleor-3.22.0
git -C workdir/saleor worktree remove ../saleor-3.23.0
