#!/usr/bin/env bash
# Repo: PostHog/posthog
# Clone URL: https://github.com/PostHog/posthog.git
# Pinned SHA: 09130e65b6212bc0a8314741c478ca9924358b3b
# Clone date: 2026-07-17
# Stage: Phase 2 SCREENING (blind: no Study B metrics computed)
# Evaluator: python-modularity-evaluator
# Tools: git 2.50.1 (Apple Git-155), cloc 2.10, python3 (stdlib only)
# Execution dir: lab root

# --- Clone + pin ---------------------------------------------------------
git clone --filter=blob:none https://github.com/PostHog/posthog.git workdir/posthog
git -C workdir/posthog rev-parse HEAD
# -> 09130e65b6212bc0a8314741c478ca9924358b3b

# --- Gate (a): history depth --------------------------------------------
git -C workdir/posthog log --reverse --format='%ad' --date=short | head -1
# -> 2020-01-23  (6.5 years at 2026-07-17)

# --- Gate (b): activity + bot audit (Amendment 2) ------------------------
git -C workdir/posthog log --no-merges --since=2024-07-17 --oneline | wc -l
# -> 33583 non-merge
git -C workdir/posthog log --merges --since=2024-07-17 --oneline | wc -l
# -> 0 merge commits (squash convention)
git -C workdir/posthog log --no-merges --since=2024-07-17 --format='%an <%ae>' | sort | uniq -c | sort -rn | head -30
git -C workdir/posthog log --no-merges --since=2024-07-17 --format='%an <%ae>' \
  | grep -Ei '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|bot@|automation|machine' \
  | sort | uniq -c | sort -rn
# per-repo service account found: "PostHog Bot <69588470+posthog-bot@users.noreply.github.com>" (365)
git -C workdir/posthog log --no-merges --since=2024-07-17 --format='%an <%ae>' \
  | grep -cEv '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|posthog-bot'
# -> 31828 bot-excluded non-merge commits in 24 months

# --- Gate (c): monolith criterion (evidence reads) -----------------------
# root Dockerfile: single self-hosted production image, frontend baked in
grep -E 'FROM|Dockerfile' workdir/posthog/Dockerfile | head -8
# docker-compose.hobby.yml: web/worker/temporal-django-worker all run $POSTHOG_APP_TAG;
# nodejs services use a separate -node image; rust services build from ./posthog/rust
grep -E 'image:|build:|context:|dockerfile:|command:' workdir/posthog/docker-compose.hobby.yml
head -15 workdir/posthog/nodejs/README.md   # plugin-server successor lives at nodejs/

# --- Gate (d): LOC (cloc 2.10, canonical invocations) --------------------
# loc_total (repo-wide minus VCS/caches; node_modules not committed):
cd workdir/posthog && cloc --json --quiet --fullpath \
  --not-match-d '(^|/)(\.git|node_modules|dist|build|__pycache__|\.venv)(/|$)' . \
  > ../../data/raw/posthog/cloc_total.json; cd ../..
# -> SUM code 6,086,548 (Python 2,502,200; TypeScript 2,054,135; JSON 524,808; Rust 387,348; ...)

# loc_application (Django deployable scope: posthog products ee common frontend;
# tests/fixtures/snapshots/mocks/e2e/evals/migrations dirs and test-named files excluded):
cd workdir/posthog && cloc --json --quiet --fullpath \
  --not-match-d '(^|/)(\.git|node_modules|__pycache__|test|tests|__tests__|__snapshots__|fixtures|test_fixtures|testdata|mocks|__mocks__|e2e|evals|eval_harness|migrations)(/|$)' \
  --not-match-f '(test_.*\.py|.*\.test\.tsx?|.*\.spec\.tsx?|conftest\.py|.*\.stories\.tsx?)$' \
  posthog products ee common frontend \
  > ../../data/raw/posthog/cloc_app.json; cd ../..
# loc_application = code languages only (JSON/YAML/Markdown/CSV/SVG/Text/HCL/TOML/shell/
# Dockerfile/CMake/INI excluded as data/infra; HCL is posthog/clickhouse/hcl infra config):
# TypeScript 1,212,031 + Python 1,080,147 + SQL 20,176 + C++ 19,561 + JavaScript 19,222
# + SCSS 17,161 + HTML 9,195 + C/C++ Header 3,929 + Jinja 1,040 + ANTLR 715 + CSS 703
# + EJS 118 = 2,383,998

# --- Gate (e): module map from explicit boundary config ------------------
grep -E '^path = ' workdir/posthog/tach.toml | sed 's/path = //;s/"//g' | sort
# -> 75 entries: <root> + 74 named (posthog, ee, common.{hogql_parser,hogvm.python,alerting}, 69 products.*)
grep -c '\[\[modules\]\]' workdir/posthog/tach.toml   # -> 75
# products dirs vs tach modules diff + coverage count: python3 stdlib walk
# (script inline in screening transcript; logic: named-module dir prefixes vs
#  all py/ts/tsx/js/jsx/scss/css/html/sql/cpp/h non-test files under
#  posthog+products+ee+common+frontend)
# -> 11 product stub dirs not in tach (frontend-only stubs, see module map .md)
# -> coverage: 12,587 named / 16,962 total = 0.742
# map frozen: data/module-maps/posthog.md + data/module-maps/posthog.json

# --- Stratification facts ------------------------------------------------
# boundary_decl + enforcement + CI blocking:
sed -n '498,510p' workdir/posthog/pyproject.toml          # [tool.importlinter] facade contracts
grep -n 'tach\|lint-imports' workdir/posthog/.github/workflows/ci-backend.yml
# -> line 1092-1093: "Check module boundaries (tach)" -> tach check --dependencies --interfaces
# -> line 1096: lint-imports
# both are plain steps of the repo-checks job (no continue-on-error on these steps;
# a "Flag deterministic failure" step converts any static-check failure into a run-cancel)

# --- Merge convention ----------------------------------------------------
git -C workdir/posthog log --no-merges -20 --format='%s'
# -> 20/20 subjects end in "(#NNNNN)"; 0 merge commits in 24 months -> squash
