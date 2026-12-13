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

# =========================================================================
# Stage: Phase 3 FULL EVALUATION (2026-07-18)
# Evaluator: python-modularity-evaluator
# Tools: git 2.50.1, python3.13 (uv venv), tach 0.35.0, grimp 3.15,
#        import-linter 2.11.x (installed, not separately run: tach check
#        covers the boundary contracts; importlinter contracts are
#        intra-product), networkx 3.6.1, cloc 2.10 (LOC reused from screening)
# Execution dir: lab root. VENV = uv venv --python 3.13 (see below).

# --- Tool install (versions in scripts/ENVIRONMENT.md) -------------------
uv venv --python 3.13 .venv-posthog
uv pip install --python .venv-posthog/bin/python 'tach~=0.34' 'grimp~=3.14' 'import-linter~=2.11' networkx

# --- Declared-boundary check with the repo's own tool --------------------
( cd workdir/posthog && <VENV>/bin/tach check --dependencies --interfaces )
# -> "All modules validated!" exit 0 (data/raw/posthog/tach_check.txt)
#    (warning about '<root>' in config under default root_module=ignore)

# --- Actual graph (grimp, tool-resolved) + declared graph + graph health --
<VENV>/bin/python scripts/posthog_graph.py workdir/posthog data/module-maps/posthog.json data/raw/posthog
# -> data/raw/posthog/graph.json (module edges, violations, SCCs, fans,
#    instability, newman_q, dependency_attraction, declared_unused)
# -> data/raw/posthog/import_sites.json (6,317 cross-named-module import
#    sites with line numbers: ISI sampling universe)
# Key outputs: 4,415 py modules kept, 17,266 file edges, 338 named-module
# edges vs 411 declared; violations tach-semantics 3 (all TYPE_CHECKING-only,
# tach ignores typing imports hence its clean pass), raw-direct 9 (6 extra
# are edges into tach 'utility' modules = implicitly declared);
# declared_unused 82; 1 SCC of 56 modules (declared graph itself has a
# 62-module SCC: cycle is declared/tolerated, forbid_circular unset).

# --- CCI (shared script, Amendment 2 pattern + posthog-bot) --------------
python3 scripts/git_cci.py --repo workdir/posthog --map data/module-maps/posthog.json \
  --pin-date 2026-07-17 \
  --exclude-authors '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|posthog-bot' \
  > data/raw/posthog/cci.json
# -> n50 0.32, n200 0.23, months12 0.2553 (14,545 commits), pr_linkage 1.0

# --- Surface metrics, api_boundary_ratio, per-PR CCI, ISI draw -----------
<VENV>/bin/python scripts/posthog_metrics.py workdir/posthog data/module-maps/posthog.json data/raw/posthog
# -> data/raw/posthog/metrics2.json
#    complexity_concentration 25.0362 (surface proxy: module-level public
#    def/class symbols; posthog core 8,514 vs mean 340);
#    api_boundary_ratio 0.2898 = 415 facade-hitting / 1,432 sites whose
#    TARGET is a products.* module (facade convention scope; targets
#    posthog/ee/common have no public-surface convention: adapter delta);
#    per-PR CCI == commit CCI (squash, PR numbers unique 1:1);
#    ISI sample seed 20260718 (20 sites -> data/raw/posthog/isi-sample.md)

# --- Contract stability (two latest repo-global semver minors) -----------
git -C workdir/posthog tag | grep -E '^[0-9]+\.[0-9]+\.[0-9]+$' | sort -V | tail -3
# -> 1.42.0, 1.43.0, 1.43.1: latest two minors 1.43 (patch 1.43.1) vs 1.42.0
#    (release-1.38.1/release-1.22.0-beta and all agent-skills-v*/posthog-cli*/
#     hobby-*/posthog-live-*/posthog-symbol-data* tags are prerelease or
#     component-scoped: skipped per playbook rule)
git -C workdir/posthog archive 1.42.0 posthog ee | tar -x -C <tmp>/rel142
git -C workdir/posthog archive 1.43.1 posthog ee | tar -x -C <tmp>/rel1431
# python (inline, ast): public top-level def/class per non-test py file,
# stability = |prev ∩ cur| / |prev| = 1242/1323 = 0.9388
# ADAPTER DELTA: tags date to 2023-05, predating products/; surface is the
# then-existing posthog+ee tree; path-derived symbol proxy (no export
# convention).

# --- Study A adoption evidence -------------------------------------------
head .github/CODEOWNERS                                  # not used for ownership
grep -n 'owners' workdir/posthog/products/logs/product.yaml   # per-product owners
grep -n 'turbo-discover\|affected' workdir/posthog/.github/workflows/ci-backend.yml
grep -En 'prometheus|statshog|opentelemetry|structlog' workdir/posthog/pyproject.toml
ls -d workdir/posthog/products/*/backend/migrations | wc -l   # -> 63
head -30 workdir/posthog/posthog/product_db_router.py         # per-product DBs
rg -li 'rollback|compensat' workdir/posthog/posthog/temporal workdir/posthog/products/*/backend/temporal -g '*.py'  # -> 0 non-test
# -> data/raw/posthog/adoption.json

# --- String-reference channels (counted, never merged into edges) --------
# run from workdir/posthog; scope posthog products ee common; excludes
# tests/migrations/evals globs (see invocation):
# rg -c -g '*.py' -g '!**/test*/**' -g '!**/tests/**' -g '!**/migrations/**' \
#    -g '!**/evals/**' -g '!**/e2e/**' -g '!test_*.py' -g '!conftest.py' <pattern> ...
# (ForeignKey|OneToOneField|ManyToManyField)\(["']      -> 407
# apps\.get_model\(|\.get_model\(["']                   -> 44
# import_module\(                                       -> 26
# import_string\(                                       -> 1
# @receiver\(                                           -> 158
# Signal\(                                              -> 21
# send_task\(                                           -> 2
# app\.task\(|shared_task\(                             -> 212

# --- Consolidation --------------------------------------------------------
# data/raw/posthog/metrics.json written from graph.json + cci.json +
# metrics2.json + contract-stability inline run; guarded-edge annotations
# appended to data/module-maps/posthog.md

# --- smell study eligibility gate (2026-12-05) ---
# G-3 table ownership and G-4 application shell (analysis/SMELL-RULEBOOKS.md, Part 1).
# Structure only; the clone is read, never changed. python3.13, stdlib only.
git -C workdir/posthog rev-parse HEAD   # -> 09130e65b6212bc0a8314741c478ca9924358b3b (equals the sha in data/repos.csv)
git -C workdir/posthog status --porcelain --untracked-files=no   # -> empty
python3.13 scripts/smells_gate_python.py --selftest
python3.13 scripts/smells_gate_python.py posthog   # -> data/raw/posthog/smells/gate.json

# --- smell study gate G-6, prospective-test preconditions (2026-12-05) ---
python3.13 scripts/smells_gate.py history posthog
# rerun 2026-12-05 after Amendments 1 to 4 of analysis/SMELL-RULEBOOKS.md: same gate and history commands as above

# rerun 2026-12-06 after Amendments 5 and 6 (analysis/SMELL-RULEBOOKS.md): same gate commands as above; output unchanged unless the amendment text says otherwise

# rerun 2026-12-07 under Amendment 8 (ownership chain)
python3.13 scripts/smells_gate_python.py posthog
# 2026-12-07 frozen-based smell values (SC1, SC4, BE1, SC2), all corpus repositories in one run
# python3.13 scripts/smells_frozen.py

# rerun 2026-12-07 under Amendment 9 (ownership chain readings)
python3.13 scripts/smells_gate_python.py posthog

# 2026-12-07 data-family extractor (I5)
python3.13 scripts/smells_data_django.py posthog
# 2026-12-13 data-family rates from data.json and gate.json
# python3.13 scripts/smells_data.py data/raw/posthog/smells data/raw/posthog/graph.json
# 2026-12-13 symbol graph (I2): BE1 symbol reading and EV3
python3.13 scripts/smells_symbols_py_dotnet_elixir.py --selftest
# mutation check on a copy outside the repository (<scratch> is a temporary directory); only the injected items are compared
python3.13 scripts/smells_symbols_py_dotnet_elixir.py --mutate workdir/posthog <scratch>/i2mut_posthog
python3.13 scripts/smells_symbols_py_dotnet_elixir.py posthog
# 2026-12-13 uniform BE1 (symbol reading) and EV3 values, rulebook Amendment 11; all repositories in one run
# python3.13 scripts/smells_symbols.py
