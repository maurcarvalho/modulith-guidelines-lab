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

# ============================================================================
# Phase: FULL EVALUATION (Phase 3), 2026-07-18
# Repo: ietf-tools/datatracker @ a828b395dd0c275ae2b1e9ab6ac4e0343f7708d0
# Tools: python3.13 3.13.0 (Homebrew), grimp 3.15, git 2.50.1, ripgrep 14.1.1,
#        python3 3.9.4 (git_cci.py only; stdlib, version-insensitive).
# Execute from the lab root.
# ============================================================================

# 10. Verify pin
git -C workdir/datatracker rev-parse HEAD   # a828b395dd0c275ae2b1e9ab6ac4e0343f7708d0

# 11. Actual graph (grimp, tool-resolved) -> graph.json + sites.jsonl
#     TOOLING WORKAROUND (logged): grimp 3.13/3.15's rust scanner panics on the
#     PEP 263 "# coding: latin-1" line in ietf/cookies/__init__.py
#     (TypeError -> panic at import_scanning.rs:130). The script neutralizes the
#     coding line for the scan and restores the file; ietf/cookies/__init__.py
#     contains only two comment lines and zero imports, so the graph is unaffected.
python3.13 -m pip install --break-system-packages grimp   # grimp 3.15
python3.13 scripts/datatracker_graph.py
# -> 466 files kept, 34 nodes (33 named + residual), 240 unweighted edges,
#    1221 import sites, 1 SCC of 24 modules, attraction 0.9118, newman_q 0.2005

# 12. CCI (Amendment 2 bot pattern; dependabot[bot] is the only service account).
#     Derived CCI map: frozen-map exclusions minus the test-file globs (protocol
#     test-co-change rule: module-owned tests count); migrations stay excluded.
python3 data/raw/datatracker/derive_cci_map.py
python3 scripts/git_cci.py --repo workdir/datatracker \
  --map data/raw/datatracker/cci-map.json --pin-date 2026-07-17 \
  --apply-excludes > data/raw/datatracker/cci.json
# -> n50 0.2, n200 0.185, months12 0.2025 (237 commits), 225 bot commits excluded
# per-PR variant: 100% PR linkage in n50 and zero duplicate suffixes -> identity
git -C workdir/datatracker log --no-merges -n 300 --format='%s' \
  | grep -oE '\(#[0-9]+\)$' | sort | uniq -d   # (empty)

# 13. Public-surface proxy (defined symbols; Django has no public-API convention:
#     api_boundary_ratio n/c no-public-surface-convention, adapter delta in map log)
git -C workdir/datatracker tag | grep -E '^[0-9]+\.[0-9]+(\.[0-9]+)?$' | sort -V | tail -4
# -> 12.67.1 12.68.0 12.69.0 (two latest minors: 12.68.0, 12.69.0)
git -C workdir/datatracker worktree add --detach ../dt-12.68.0 12.68.0
git -C workdir/datatracker worktree add --detach ../dt-12.69.0 12.69.0
python3.13 scripts/datatracker_surface.py
# -> complexity_concentration 8.0106 (named-only 7.9249; doc=686 symbols vs mean 85.6),
#    contract_stability 2826/2826 = 1.0
# release-thinness check backing the 1.0:
git -C workdir/datatracker diff --stat 12.68.0 12.69.0 -- ietf | tail -1  # 11 files
# NOTE: an earlier run under python3 3.9.4 undercounted (2677 symbols): files with
# post-3.9 syntax fail ast.parse and are skipped. python3.13 output is canonical.

# 14. String-reference channels (counts -> channels.json; scope: non-test,
#     non-migration ietf/**/*.py; FILT = grep -v migrations/tests/factories)
cd workdir/datatracker
FILT() { grep -v -E '/(migrations)/|/tests?\.py|/tests_[^/]*\.py|/test_[^/]*\.py|/[^/]*_tests\.py|/factories\.py'; }
rg --no-heading -e "(ForeignKey|OneToOneField|ManyToManyField)\(\s*['\"]" ietf -g '*.py' | FILT | wc -l    # 51 total
#   cross-app subset counted by target-app != owner-app python one-liner            # 10 cross-app
rg --no-heading -e "apps\.get_model\(|get_model\(" ietf -g '*.py' | FILT | grep -v test_runner | wc -l     # 1
rg --no-heading -e "import_module\(" ietf -g '*.py' | FILT | grep -v test_runner | wc -l                   # 3
rg --no-heading -e "@receiver\(|= Signal\(|\.connect\(" ietf -g '*.py' | FILT | wc -l  # 7 incl 1 SMTP -> 6
rg --no-heading "@shared_task" ietf -g '*.py' | grep -v tests | wc -l                                      # 47
rg --no-heading "DBTemplate.objects" ietf -g '*.py' | FILT | grep -v "^ietf/dbtemplate" | wc -l            # 21
rg --no-heading "gather_address_lists\(|gather_relevant_expansions\(" ietf -g '*.py' | FILT | grep -v "^ietf/mailtrigger" | wc -l  # 121
rg --no-heading -e "['\"]ietf\.[a-z_.]+['\"]" ietf/settings.py | grep -v -E "INSTALLED|^\s*#" | wc -l      # 49
cd ../..

# 15. Study A adoption evidence
ls workdir/datatracker/.github/                       # no CODEOWNERS
grep -iE "sentry|prometheus|statsd|opentelemetry|scout" workdir/datatracker/requirements.txt  # otel + scout-apm
rg -n "opentelemetry" workdir/datatracker/ietf --iglob '*.py' -l   # middleware.py, context_processors.py
rg -il "outbox|saga" workdir/datatracker/ietf -g '*.py'            # test files only
sed -n '1,15p' workdir/datatracker/.github/workflows/ci-run-tests.yml  # paths: filters (area-level)
ls workdir/datatracker/setup.cfg workdir/datatracker/pyproject.toml    # absent; single mypy.ini

# 16. ISI two-stage sample (seed 20260718) + classification log
python3 data/raw/datatracker/isi_draw.py     # -> isi-drawn.json (20 sites)
# classification in data/raw/datatracker/isi-sample.md: 8 contract / 5 model /
# 7 functional / 0 intrusive -> ISI 0.40

# 17. Cleanup: drop the tag worktrees (clone retained)
git -C workdir/datatracker worktree remove ../dt-12.68.0
git -C workdir/datatracker worktree remove ../dt-12.69.0

# --- smell study eligibility gate (2026-12-05) ---
# G-3 table ownership and G-4 application shell (analysis/SMELL-RULEBOOKS.md, Part 1).
# Structure only; the clone is read, never changed. python3.13, stdlib only.
git -C workdir/datatracker rev-parse HEAD   # -> a828b395dd0c275ae2b1e9ab6ac4e0343f7708d0 (equals the sha in data/repos.csv)
git -C workdir/datatracker status --porcelain --untracked-files=no   # -> empty
python3.13 scripts/smells_gate_python.py --selftest
python3.13 scripts/smells_gate_python.py datatracker   # -> data/raw/datatracker/smells/gate.json

# --- smell study gate G-6, prospective-test preconditions (2026-12-05) ---
python3.13 scripts/smells_gate.py history datatracker
# rerun 2026-12-05 after Amendments 1 to 4 of analysis/SMELL-RULEBOOKS.md: same gate and history commands as above

# rerun 2026-12-06 after Amendments 5 and 6 (analysis/SMELL-RULEBOOKS.md): same gate commands as above; output unchanged unless the amendment text says otherwise

# rerun 2026-12-07 under Amendment 8 (ownership chain)
python3.13 scripts/smells_gate_python.py datatracker
# 2026-12-07 frozen-based smell values (SC1, SC4, BE1, SC2), all corpus repositories in one run
# python3.13 scripts/smells_frozen.py

# rerun 2026-12-07 under Amendment 9 (ownership chain readings)
python3.13 scripts/smells_gate_python.py datatracker

# 2026-12-07 data-family extractor (I5)
python3.13 scripts/smells_data_django.py --selftest
# mutation check on a copy outside workdir/ (<scratch> is a temporary directory); compares the injected sites only
python3.13 scripts/smells_data_django.py --mutate workdir/datatracker <scratch>/mut_django_datatracker
python3.13 scripts/smells_data_django.py datatracker
# 2026-12-13 data-family rates from data.json and gate.json
# python3.13 scripts/smells_data.py data/raw/datatracker/smells data/raw/datatracker/graph.json
