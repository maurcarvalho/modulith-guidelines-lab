#!/usr/bin/env bash
# Repo: zulip/zulip
# Clone URL: https://github.com/zulip/zulip.git
# Pinned SHA: 7b3d58146f52c752c5d8cde3bd4e9ed0cd6daed0
# Clone date: 2026-07-17
# Phase: SCREENING (Phase 2, blind: no Study B metrics computed)
# Tools: git 2.x, cloc 2.10, ripgrep, python3
# Execute from the lab root.

# 1. Clone (full history, no old blobs)
git clone --filter=blob:none https://github.com/zulip/zulip.git workdir/zulip

# 2. Pin + history gate (first commit 2012-08-28, HEAD 2026-07-15 -> 13.9 years)
git -C workdir/zulip rev-parse HEAD
git -C workdir/zulip log --reverse --format='%ad' --date=short | head -1
git -C workdir/zulip log -1 --format='%ad' --date=short

# 3. Activity gate: 11472 non-merge commits since 2024-07-17; bot audit found none
git -C workdir/zulip log --no-merges --since=2024-07-17 --oneline | wc -l
git -C workdir/zulip log --no-merges --since=2024-07-17 --format='%an|%ae' | sort | uniq -c | sort -rn | head -25
git -C workdir/zulip log --no-merges --since=2024-07-17 --format='%an|%ae' \
  | grep -iE '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk|bot@|automation' | sort | uniq -c

# 4. Merge convention: 1 merge / 11473 commits; 5 squash-style "(#NNNN)" subjects -> rebase
git -C workdir/zulip log --since=2024-07-17 --oneline | wc -l
git -C workdir/zulip log --merges --since=2024-07-17 --oneline | wc -l
git -C workdir/zulip log --no-merges --since=2024-07-17 --format='%s' | grep -cE '\(#[0-9]+\)$'

# 5. Monolith evidence: single Django project (manage.py + zproject settings); apps list
grep -n "INSTALLED_APPS" workdir/zulip/zproject/computed_settings.py
sed -n 270,295p workdir/zulip/zproject/computed_settings.py
grep -n "EXTRA_INSTALLED_APPS" workdir/zulip/zproject/default_settings.py workdir/zulip/zproject/dev_settings.py

# 6. Boundary tooling check: no import-linter, no boundary CI job
ls workdir/zulip/.importlinter 2>/dev/null || true
grep -n "importlinter\|import-linter\|import_linter" workdir/zulip/pyproject.toml workdir/zulip/uv.lock || true
ls workdir/zulip/.github/workflows
grep -rn "boundary\|import-linter\|importlinter" workdir/zulip/.github/workflows/ workdir/zulip/tools/lint || true

# 7. loc_total (repo-wide minus vendored/generated/lockfiles): SUM 1295024
cloc --json --quiet --fullpath \
  --not-match-d '(web/third|web/generated|node_modules|\.git)' \
  --not-match-f '(pnpm-lock\.yaml|uv\.lock)' workdir/zulip

# 8. loc_application (size gate): app scope excl. tests/migrations/fixtures/assets/docs/ops;
#    code languages only (Python 134231 + TypeScript 113994 + CSS 36961 + HTML 16530 +
#    Handlebars 14166 + JavaScript 2426) = 318308
cd workdir/zulip && cloc --json --quiet --fullpath \
  --not-match-d '(^\./(docs|api_docs|starlight_help|static|locale|tools|scripts|puppet|patches)|web/third|web/generated|web/tests|web/e2e-tests|web/icons|web/images|node_modules|/tests$|/tests/|transaction_tests|/migrations|/fixtures|\.git)' \
  --not-match-f '(pnpm-lock\.yaml|uv\.lock)' \
  analytics confirmation corporate pgroonga zerver zilencer zproject templates web
cd ../..

# 9. Module-map coverage counts (non-test, non-migration Python files per app):
#    analytics 16, confirmation 5, corporate 38, zilencer 26, pgroonga 1 (named=86);
#    zerver 720 + zproject 18 (residual=738); coverage 86/824 = 0.1044
for d in analytics confirmation corporate zilencer pgroonga zerver zproject; do
  find workdir/zulip/$d -name '*.py' -not -path '*/tests/*' -not -path '*/migrations/*' \
    -not -path '*/transaction_tests/*' -not -name 'test_*.py' | wc -l
done
find workdir/zulip/templates -name '*.html' | awk -F/ '{print $3}' | sort | uniq -c

# 10. Guarded-import convention counts (evidence for map annotation, not a graph)
rg -n "ZILENCER_ENABLED" workdir/zulip/zerver --count-matches | awk -F: '{s+=$2} END {print s}'   # 47
rg -n "CORPORATE_ENABLED" workdir/zulip/zerver --count-matches | awk -F: '{s+=$2} END {print s}'  # 47

# ============================================================
# Phase 3 FULL EVALUATION (2026-07-18), executed from lab root
# Tools: git 2.50.1 (Apple Git-155), cloc 2.10, python3.13 3.13.0, grimp 3.15, ripgrep
# ============================================================

# 11. Verify pin
git -C workdir/zulip rev-parse HEAD   # 7b3d58146f52c752c5d8cde3bd4e9ed0cd6daed0

# 12. LOC (canonical exclusion list, data/module-maps/zulip.json)
( cd workdir/zulip && cloc --json --quiet --fullpath \
  --not-match-d '(web/third|web/generated|node_modules|\.git)' \
  --not-match-f '(pnpm-lock\.yaml|uv\.lock)' . ) > data/raw/zulip/cloc-full.json     # SUM code 1295024
( cd workdir/zulip && cloc --json --quiet --fullpath \
  --not-match-d '(^\./(docs|api_docs|starlight_help|static|locale|tools|scripts|puppet|patches)|web/third|web/generated|web/tests|web/e2e-tests|web/icons|web/images|node_modules|/tests$|/tests/|transaction_tests|/migrations|/fixtures|\.git)' \
  --not-match-f '(pnpm-lock\.yaml|uv\.lock)' \
  analytics confirmation corporate pgroonga zerver zilencer zproject templates web ) > data/raw/zulip/cloc-app.json
# loc_application = code languages only (Python+TS+CSS+HTML+Handlebars+JS) = 318308

# 13. Actual import graph (grimp 3.15 fine-grained, collapsed to the frozen 6-node partition)
python3.13 scripts/zulip_graph.py > data/raw/zulip/graph.json
# -> 734 file nodes, 3672 file edges, 15 module edges, SCC {analytics,confirmation,corporate,zerver-core,zilencer},
#    fan_in {analytics 3, confirmation 2, corporate 2, pgroonga 0, zerver-core 4, zilencer 4},
#    instability_mean 0.499, dependency_attraction 0.6667, newman_q 0.0673,
#    symbol surface {zerver-core 4500, corporate 270, zilencer 117, analytics 58, confirmation 12, pgroonga 0}

# 14. CCI canonical (frozen map incl. zerver-core residual; Amendment 2 default bot pattern)
python3.13 scripts/git_cci.py --repo workdir/zulip --map data/raw/zulip/cci-map.json --pin-date 2026-07-17 > data/raw/zulip/cci.json
# n50 0.0, n200 0.025, months12 0.0525 (1829 commits), all-history 0.0483 (29586); 1 bot commit excluded (dependabot); merges 2/71231, pr-suffix share 0.0004 -> rebase, per-PR n/c no-pr-linkage

# 15. CCI sensitivity variant A: named-apps-only map (coverage-conditioned; residual dropped)
python3.13 scripts/git_cci.py --repo workdir/zulip --map data/raw/zulip/cci-named-map.json --pin-date 2026-07-17 > data/raw/zulip/cci-named.json
# n50 0.0, n200 0.03, months12 0.0386 (285 commits), all-history 0.0983 (3694)

# 16. CCI sensitivity variant B: named-conditioned denominator, full-partition span
python3.13 data/raw/zulip/cci_named_conditioned.py > data/raw/zulip/cci-named-conditioned.json
# n50 0.1, n200 0.265, months12 0.3368 (285 commits), all-history 0.3871 (3694)

# 17. Contract stability (tags 12.0 -> 12.1, symbol-surface proxy, temp worktrees)
git -C workdir/zulip tag | grep -E '^[0-9]+\.[0-9]+(\.[0-9]+)?$' | sort -V | tail -2   # 12.0 12.1
python3.13 data/raw/zulip/contract_stability.py > data/raw/zulip/contract-stability.json
# prev 4912, new 4914, retained 4912 -> 1.0

# 18. ISI two-stage sample (seed 20260718), classification in data/raw/zulip/isi-sample.md
python3.13 data/raw/zulip/isi_draw.py > data/raw/zulip/isi-drawn.json
# contract 0 / model 6 / functional 11 / intrusive 3 -> ISI 0.0

# 19. Study A adoption evidence (data/raw/zulip/adoption.json)
ls workdir/zulip/.github/CODEOWNERS workdir/zulip/CODEOWNERS 2>/dev/null || true      # none
ls workdir/zulip/.github/workflows                                                     # zulip-ci.yml has no path filters
grep -n -B3 "prometheus-client" workdir/zulip/pyproject.toml                          # 'Used for monitoring memcached'
rg -l "prometheus_client" workdir/zulip                                                # only puppet/kandra/files/memcached_exporter + uv.lock
rg -c -iE "saga|transactional outbox|compensat" --type py workdir/zulip/{analytics,confirmation,corporate,zilencer,zerver} || true   # zero
grep -n "API_FEATURE_LEVEL" workdir/zulip/version.py                                   # 507 (external API contract)
for d in analytics confirmation corporate zilencer pgroonga zerver; do ls workdir/zulip/$d/migrations/*.py | wc -l; done  # 23/19/49/72/4/784

# 20. String-reference / runtime channels (counted, never merged into graph edges)
rg -c "ZILENCER_ENABLED" workdir/zulip/zerver --type py | awk -F: '{s+=$2} END {print s}'    # 47
rg -c "CORPORATE_ENABLED" workdir/zulip/zerver --type py | awk -F: '{s+=$2} END {print s}'   # 47
rg -c "BILLING_ENABLED" workdir/zulip/zerver --type py | awk -F: '{s+=$2} END {print s}'     # 67
rg -n "ForeignKey\(\s*['\"]" --type py workdir/zulip/{analytics,confirmation,corporate,zilencer,zerver}   # all string FKs same-app -> cross-app string FK = 0
# cross-app relational fields via imported classes: AST walk (13 total; see module map annotation)
rg -n "apps\.get_model\(" --type py workdir/zulip/{analytics,confirmation,corporate,zilencer,zerver,zproject,pgroonga} -g '!**/migrations/**' -g '!**/tests/**' -g '!*test_*' | wc -l   # 0
rg -n "importlib\.import_module|import_string" --type py workdir/zulip/{analytics,confirmation,corporate,zilencer,zerver,zproject} -g '!**/tests/**' -g '!*test_*' | wc -l              # 10
rg -n "@receiver\(" --type py workdir/zulip/{analytics,confirmation,corporate,zilencer,zerver,zproject} -g '!**/tests/**' -g '!*test_*' | wc -l    # 3
rg -n "\.connect\(" --type py workdir/zulip/{zerver,zproject,analytics,corporate,zilencer,confirmation} -g '!**/tests/**' -g '!*test_*' | grep -iE "signal|post_save|pre_save|post_delete|user_logged" | wc -l  # 19
rg -n "@assign_queue\(" workdir/zulip/zerver --type py | wc -l                          # 17
rg -n "queue_json_publish|queue_event_on_commit" --type py workdir/zulip/{analytics,confirmation,corporate,zilencer,zerver} -g '!**/tests/**' -g '!*test_*' | wc -l   # 70
rg -n '"(zerver|zproject|zilencer|corporate|analytics|confirmation)\.[A-Za-z_.]+"' workdir/zulip/zproject/computed_settings.py workdir/zulip/zproject/default_settings.py workdir/zulip/zproject/settings.py | wc -l   # 50
# guarded-edge audit of core->optional-app import sites (script inline, results in module map):
# zerver-core->corporate 25 guarded + 5 lazy-unguarded of 30; zerver-core->zilencer 6/6 guarded;
# zerver-core->analytics 16 top-level + 1 lazy, unguarded; zerver-core->confirmation 26 top-level + 1 lazy, unguarded

# --- smell study eligibility gate (2026-12-05) ---
# G-3 table ownership and G-4 application shell (analysis/SMELL-RULEBOOKS.md, Part 1).
# Structure only; the clone is read, never changed. python3.13, stdlib only.
git -C workdir/zulip rev-parse HEAD   # -> 7b3d58146f52c752c5d8cde3bd4e9ed0cd6daed0 (equals the sha in data/repos.csv)
git -C workdir/zulip status --porcelain --untracked-files=no   # -> empty
python3.13 scripts/smells_gate_python.py --selftest
python3.13 scripts/smells_gate_python.py zulip   # -> data/raw/zulip/smells/gate.json

# --- smell study gate G-6, prospective-test preconditions (2026-12-05) ---
python3.13 scripts/smells_gate.py history zulip
# rerun 2026-12-05 after Amendments 1 to 4 of analysis/SMELL-RULEBOOKS.md: same gate and history commands as above

# rerun 2026-12-06 after Amendments 5 and 6 (analysis/SMELL-RULEBOOKS.md): same gate commands as above; output unchanged unless the amendment text says otherwise

# rerun 2026-12-07 under Amendment 8 (ownership chain)
python3.13 scripts/smells_gate_python.py zulip
# 2026-12-07 frozen-based smell values (SC1, SC4, BE1, SC2), all corpus repositories in one run
# python3.13 scripts/smells_frozen.py

# rerun 2026-12-07 under Amendment 9 (ownership chain readings)
python3.13 scripts/smells_gate_python.py zulip
