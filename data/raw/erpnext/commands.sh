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

# ============================================================================
# FULL EVALUATION (held-out replication, extension E1), executed 2026-11-18.
# Clone URL: https://github.com/frappe/erpnext.git
# Pinned SHA: ca5bec2b77b34c92f48eaa89ab258806c952dd3b   Clone date: 2026-07-17
# Run from the lab root. Frozen map data/module-maps/erpnext.json consumed as is.
# Tools: git 2.50.1, python3.13 3.13.0, grimp 3.15 (scripts/ENVIRONMENT.md pins).
# LOC: screening outputs cloc_total.json / cloc_app.json reused (same SHA).
# ============================================================================

# 10. Verify the pin
git -C workdir/erpnext rev-parse HEAD            # ca5bec2b77b34c92f48eaa89ab258806c952dd3b

# 11. Actual graph (grimp, tool-resolved) + graph health + import sites
python3.13 scripts/erpnext_graph.py              # -> data/raw/erpnext/graph.json, sites.jsonl
# 22 nodes (21 named + residual core), 92 edges (71 named-only), 744 import sites,
# 1 cycle of 14, median fan-in 1.5 / fan-out 4.0, instability 0.6085,
# dependency_attraction 0.5909, newman_q 0.3852 (1959 file nodes, 1548 file edges).
# grimp skips 399 files in directories without __init__.py (ast supplement in
# graph.json, reported only, not merged).

# 12. String-reference channels (counted, never merged into edges)
python3.13 scripts/erpnext_channels.py           # -> data/raw/erpnext/channels.json

# 13. CCI (scripts/git_cci.py; Amendment 2 pattern + screening service accounts)
#     cci_map.json / cci_map_named.json derived from the frozen map: named modules
#     as erpnext/<dir>/* globs, residual core as a mapped module (canonical) or
#     dropped (variant); exclude list = lockfiles and generated dirs.
BOTS='\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|mergify|MochaMind|Frappe PR Bot|frappe-pr-bot'
python3.13 scripts/git_cci.py --repo workdir/erpnext --map data/raw/erpnext/cci_map.json \
  --pin-date 2026-07-17 --apply-excludes --exclude-authors "$BOTS" > data/raw/erpnext/cci.json
python3.13 scripts/git_cci.py --repo workdir/erpnext --map data/raw/erpnext/cci_map_named.json \
  --pin-date 2026-07-17 --apply-excludes --exclude-authors "$BOTS" > data/raw/erpnext/cci_named_only.json
# canonical: n50 0.28, n200 0.19, 12 months 0.148 (4087 commits); pr_linkage_share
# 0.30 / 0.21 / 0.156 < 0.5 -> per-PR CCI n/c no-pr-linkage

# 14. Surface proxy: complexity_concentration at HEAD, contract_stability between
#     the two latest repo-global semver minor tags (Python-only sparse worktrees)
git -C workdir/erpnext tag --sort=-v:refname | head -3      # v16.28.0, v16.27.0, v16.26.2
for t in v16.27.0 v16.28.0; do
  git -C workdir/erpnext worktree add --no-checkout --detach ../erpnext-$t $t
  git -C workdir/erpnext-$t sparse-checkout set --no-cone '/erpnext/**/*.py'
  git -C workdir/erpnext-$t checkout -q $t
done
python3.13 scripts/erpnext_graph.py surface workdir/erpnext-v16.27.0 workdir/erpnext-v16.28.0
# -> data/raw/erpnext/contract_stability.json (complexity_concentration 6.1624,
#    contract_stability 0.9992)
for t in v16.27.0 v16.28.0; do git -C workdir/erpnext worktree remove --force ../erpnext-$t; done

# 15. Study A evidence (-> data/raw/erpnext/adoption.json)
cat workdir/erpnext/CODEOWNERS
grep -n -A12 '^on:' workdir/erpnext/.github/workflows/server-tests-mariadb.yml   # paths-ignore by file type
grep -n 'tool.ruff' workdir/erpnext/pyproject.toml
grep -rnilE 'opentelemetry|prometheus|statsd|sentry' --include='*.py' --include='*.toml' --include='*.txt' workdir/erpnext   # no hits
grep -rniE 'saga|outbox|compensat' --include='*.py' workdir/erpnext/erpnext | grep -v 'test_'   # 1 hit, a leave-type naming string; no compensation logic
wc -l workdir/erpnext/erpnext/patches.txt        # one global patch list

# 16. ISI: two-stage weighted draw, 20 sites, seed 20261118; classification with
#     analysis/ISI_Classification_Rulebook.md (Section 2 tree + Section 4 utility
#     convention) logged in data/raw/erpnext/isi-sample.md and isi-classified.json
#     (LLM first pass, verified_share 0.0)
python3.13 scripts/erpnext_isi_sample.py > data/raw/erpnext/isi-drawn.json
# contract 11, model 2, functional 7, intrusive 0 -> ISI 0.55

# 17. data/raw/erpnext/metrics.json assembled from the JSON outputs above.
