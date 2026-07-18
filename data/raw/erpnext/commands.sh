#!/usr/bin/env bash
# frappe/erpnext — SCREENING (Phase 2) commands, in execution order.
# Clone URL: https://github.com/frappe/erpnext.git
# Pinned SHA: ca5bec2b77b34c92f48eaa89ab258806c952dd3b
# Clone date: 2026-07-17
# Run from the lab root. Blind screening: no Study B metrics computed.
# Tools: git 2.50.1 (Apple Git-155), cloc 2.10, python3 (json summarization + file counts only).

# 1. Clone (full history, no old blobs: gates + merge convention need history)
git clone --filter=blob:none https://github.com/frappe/erpnext.git workdir/erpnext

cd workdir/erpnext

# 2. Pin + history-depth gate (>= 2 years)
git rev-parse HEAD                              # ca5bec2b77b34c92f48eaa89ab258806c952dd3b
git log --reverse --format='%ad' --date=short | head -1   # 2011-06-08 -> ~15.1 years
git log -1 --format='%ad' --date=short                    # 2026-07-17

# 3. Bot / service-account audit (Amendment 2) then activity gate (>= 200)
git log --no-merges --since="2024-07-17" --format='%an <%ae>' | sort | uniq -c | sort -rn | head -25
git log --no-merges --author="MochaMind" --oneline -5     # all crowdin translation syncs -> service account
git log --no-merges --author="Frappe PR Bot" --oneline -5 # backport/translation automation -> service account
git log --no-merges --since="2024-07-17" --format='%an' \
  | grep -iE '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|bot$' | sort | uniq -c
# standard-pattern hits: dependabot[bot] 3, mergify[bot] 16, frappe-pr-bot 13
git log --no-merges --since="2024-07-17" --format='%an' \
  | grep -vciE '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|^MochaMind$|^Frappe PR Bot$|^frappe-pr-bot$|mergify' \
                                                # 6703 bot-excluded non-merge commits in 24 mo
git log --no-merges --since="2024-07-17" --oneline | wc -l  # 7692 before bot exclusion

# 4. Merge convention
git log --merges --since="2024-07-17" --oneline | wc -l     # 3146 merges vs 7692 non-merge
git log --merges --since="2025-01-17" --format='%s' | head -5  # "Merge pull request #NNNNN from ..." -> merge-commit
git log --no-merges --since="2025-01-17" --format='%an|%s' \
  | grep -viE '\[bot\]|dependabot|mergify|^MochaMind\||^Frappe PR Bot\||^frappe-pr-bot\|' \
  | head -400 | grep -cE '\(#[0-9]+\)$'                     # 58/400 (#NNNN) subjects, mostly backport copies

# 5. Monolith criterion evidence (unit-of-analysis judgment logged in data/module-maps/erpnext.md)
head -60 pyproject.toml            # single package "erpnext"; frappe framework pinned as dependency (>=17,<18)
head -40 erpnext/hooks.py          # single Frappe app manifest (app_name = "erpnext")
head -25 .github/workflows/docker-release.yml  # release dispatches one frappe_docker image build

# 6. LOC gates (canonical cloc invocations; JSON outputs kept as evidence)
cloc --json --quiet --fullpath --not-match-d '(^|/)(node_modules|dist)(/|$)' . \
  > ../../data/raw/erpnext/cloc_total.json
cloc --json --quiet --fullpath \
  --not-match-d '(^|/)(locale|gettext|node_modules|dist|fixtures|demo_data|change_log|tests)(/|$)' \
  --not-match-f '(^|/)test_[^/]*\.py$' \
  --include-lang="Python,JavaScript,TypeScript,HTML,SCSS,CSS,Vue" . \
  > ../../data/raw/erpnext/cloc_app.json
# loc_total = SUM.code in cloc_total.json                                  = 1,544,152
#   (locale PO files alone are 793,456 lines; DocType schema JSON 340,548)
# loc_application = SUM.code in cloc_app.json (source languages only,
#   tests/locale/fixtures/demo_data/change_log excluded)                   = 276,665
#   (Python 180,078 + JavaScript 69,393 + TypeScript 16,334 + HTML 7,744 + SCSS 1,959 + CSS 1,157)

# 7. Module-map viability gate (>= 3 named domain modules)
cat erpnext/modules.txt            # 21 named modules; all 21 map 1:1 to erpnext/<scrubbed-name>/ dirs
grep -m1 '"module"' erpnext/accounts/doctype/journal_entry/journal_entry.json  # "module": "Accounts"

# 8. Map coverage (named vs residual), source-extension files under the canonical exclusions
#    (python3 os.walk over .py/.js/.ts/.vue/.html/.scss/.css minus the exclusion list in
#     data/module-maps/erpnext.json; per-module counts logged in data/module-maps/erpnext.md)
# named-module files 2475 / all mapped source files 3168 -> module_map_coverage = 0.7812

# 9. Boundary-enforcement stratification evidence
ls .github/workflows/              # no boundary/import checker job
head -30 .github/workflows/linters.yml   # pre-commit + semgrep, blocking on PRs, but:
head -30 semgrep/test-correctness.yml    # semgrep rules are test-hygiene only, not boundaries
grep -n "frappe-dependencies" -A2 pyproject.toml  # framework pin, not module boundaries
