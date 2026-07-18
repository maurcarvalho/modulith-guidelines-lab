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
