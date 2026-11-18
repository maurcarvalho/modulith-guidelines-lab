#!/usr/bin/env bash
# Repo: netbox-community/netbox
# Clone URL: https://github.com/netbox-community/netbox.git
# Pinned SHA: 5d05fcc9832b6e039c174ab8afbaa2a9b1ad3579
# Clone date: 2026-07-17
# Stage: Phase 2 SCREENING only (blind rule: no Study B metrics computed).
# Execution from the lab root. Tools: git 2.50.1, cloc 2.10, python3 (stdlib).

# 1. Clone (full history, no old blobs) and pin
git clone --filter=blob:none https://github.com/netbox-community/netbox.git workdir/netbox
cd workdir/netbox
git rev-parse HEAD                       # 5d05fcc9832b6e039c174ab8afbaa2a9b1ad3579
git log -1 --format='%ci'                # 2026-07-17 14:40:05 -0400

# 2. Gate (a) history depth
git log --reverse --format='%ci' | head -1   # 2016-03-01 -> 10.4 years

# 3. Gate (b) activity, 24 months, non-merge, bot-excluded (Amendment 2)
git log --no-merges --since=2024-07-17 --format='%an' | wc -l      # 2310 raw
git log --no-merges --since=2024-07-17 --format='%an <%ae>' \
  | grep -Ei '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot' \
  | sort | uniq -c
#   1 dependabot[bot]; 288 github-actions[bot]; 10 transifex-integration[bot]
# service-account audit: author census (sort | uniq -c | sort -rn), no extra bots
# => commits24mo = 2310 - 299 = 2011

# 4. Merge convention
git log --merges --since=2024-07-17 --oneline | wc -l              # 300 PR merges
git log --no-merges -200 --format='%s' | grep -Ec '\(#[0-9]+\)$'   # 90/200 squash-style
# => mixed

# 5. Gate (c) monolith criterion (evidence inspection)
# contrib/netbox.service (gunicorn/uwsgi WSGI app) + contrib/netbox-rq.service (RQ
# worker of the same codebase); single Django project netbox/ with manage.py;
# plugins load into the same process (netbox/netbox/plugins/). => single deployable.

# 6. Gate (d) LOC (cloc 2.10, --fullpath --not-match-d, canonical exclusion list
#    mirrored in data/module-maps/netbox.json "exclude")
# loc_total (repo-wide minus vendored/generated bundles):
cloc --json --quiet --fullpath --not-match-d '(node_modules|project-static/dist)' .
#   SUM code = 813124 (incl. PO 144989, contrib/openapi.json 328740, Markdown 18834)
# loc_application (code langs only; excl. tests, migrations, translations,
# generated dist, docs, contrib, .github):
cloc --json --quiet --fullpath --not-match-d '(node_modules|project-static/dist|netbox/translations|/migrations|/tests|^\./docs|^\./contrib|\.github)' .
#   code languages: Python 222141 + HTML 10780 + TypeScript 2459 + SCSS 912
#   + JavaScript 232 + Jinja 99 = 236623  (non-code JSON/YAML/MD/Text excluded)

# 7. Gate (e) module map: first-party Django apps from INSTALLED_APPS
grep -n -A40 "INSTALLED_APPS = " netbox/netbox/settings.py   # lines 472-509
for a in core account circuits dcim ipam extras tenancy users utilities virtualization vpn wireless; do
  find netbox/$a -name '*.py' -not -path '*/migrations/*' -not -path '*/tests/*' | wc -l
  find netbox/templates/$a -type f 2>/dev/null | wc -l
done                                          # named .py total = 642
find netbox/netbox -name '*.py' -not -path '*/tests/*' | wc -l   # residual = 108
# module_map_coverage = 642/750 = 0.856

# 8. Boundary declaration / enforcement scan
grep -rn "importlinter\|import-linter\|import_linter" pyproject.toml .github 2>/dev/null  # none
ls .github/workflows                          # ci.yml: ruff (style) + tests; no boundary job
ls .github/CODEOWNERS CODEOWNERS              # absent

# ============================================================================
# Phase: FULL EVALUATION, held-out replication (analysis/EXTENSION-PLAN.md E1),
# 2026-11-18
# Repo: netbox-community/netbox @ 5d05fcc9832b6e039c174ab8afbaa2a9b1ad3579
# Clone URL: https://github.com/netbox-community/netbox.git (cloned 2026-07-17)
# Tools: python3.13 3.13.0, grimp 3.15, git 2.50.1, ripgrep (adoption evidence).
# Frozen map data/module-maps/netbox.json consumed unrevised. No sampling.
# Execute from the lab root.
# ============================================================================

# 9. Verify pin
git -C workdir/netbox rev-parse HEAD   # 5d05fcc9832b6e039c174ab8afbaa2a9b1ad3579

# 10. Actual graph (grimp, tool-resolved) -> graph.json + sites.jsonl
python3.13 scripts/netbox_graph.py
# -> 748 files kept, 13 nodes (12 named + residual), 100 unweighted edges (76
#    named-only), 1824 import sites, 1 SCC of 13, attraction 0.9231,
#    instability_mean 0.5209, newman_q 0.2924, god_modules [] (median fan 8)
# declared graph: none recorded at screening -> violations n/c no-declared-graph

# 11. CCI (Amendment 2 pattern + screening bot list: github-actions[bot],
#     transifex-integration[bot], dependabot[bot]). Derived CCI map: frozen map
#     with the '**/tests/**' exclude dropped (test co-change rule); else unchanged.
python3.13 - <<'PY'
import json
mm = json.load(open('data/module-maps/netbox.json'))
out = {"_derivation": "frozen map data/module-maps/netbox.json with the '**/tests/**' exclude removed (protocol test-co-change rule: module-owned test files count as module files for CCI); every other exclude retained; module globs and order unchanged. Derived, not a revision of the frozen map.",
       "url": mm["url"], "sha": mm["sha"], "clone_date": mm["clone_date"],
       "modules": mm["modules"], "exclude": [g for g in mm["exclude"] if g != "**/tests/**"],
       "residual": mm["residual"]}
json.dump(out, open('data/raw/netbox/cci_map.json', 'w'), indent=1)
PY
python3.13 scripts/git_cci.py --repo workdir/netbox --map data/raw/netbox/cci_map.json \
  --pin-date 2026-07-17 --apply-excludes \
  --exclude-authors '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|transifex-integration' \
  > data/raw/netbox/cci.json
# -> n50 0.20, n200 0.295, months12 0.3107 (943 commits); 331 bot commits excluded;
#    PR linkage 0.62 / 0.51 / 0.5005 (>= 50%: per-PR variant computed)
# per-PR variant: scripts/sentry_cci_per_pr.py is repo-agnostic (all inputs are
# arguments; same matcher and excludes as git_cci.py)
(cd scripts && python3.13 sentry_cci_per_pr.py ../workdir/netbox ../data/raw/netbox/cci_map.json \
  2026-07-17 '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|transifex-integration' \
  > ../data/raw/netbox/cci_per_pr.json)
# -> n50 0.20 (50 units), n200 0.295 (200 units), months12 0.3114 (941 units)

# 12. Public-surface proxy (defined symbols; api_boundary_ratio n/c
#     no-public-surface-convention). Two latest repo-global minor tags:
git -C workdir/netbox tag | grep -E '^v[0-9]+\.[0-9]+\.0$' | sort -V | tail -2   # v4.5.0 v4.6.0
git -C workdir/netbox worktree add --detach ../netbox-v4.5.0 v4.5.0
git -C workdir/netbox worktree add --detach ../netbox-v4.6.0 v4.6.0
python3.13 scripts/netbox_graph.py surface workdir/netbox-v4.5.0 workdir/netbox-v4.6.0
# -> complexity_concentration 3.8362 (named-only 3.8936; dcim 1268 of 4297 symbols),
#    contract_stability 3940/3951 = 0.9972
git -C workdir/netbox worktree remove ../netbox-v4.5.0
git -C workdir/netbox worktree remove ../netbox-v4.6.0

# 13. String-reference channels (regex line counts -> channels.json; same file
#     scope as the graph; --show <channel> lists the matched lines for audit)
python3.13 scripts/netbox_channels.py
# -> string FK 274 total / 145 cross-app (34 to django contenttypes, 111 between
#    mapped modules); signals: 39 @receiver, 9 connect, 7 Signal(), 17 send;
#    registry[...] 82; register_* 1448 (1157 register_model_view);
#    ContentType/ObjectType lookups 414; GenericForeignKey 24; get_model 26;
#    import_string/import_module 33; app-label dotted strings 225; RQ wiring 17

# 14. Study A adoption evidence -> adoption.json
ls workdir/netbox/.github workdir/netbox/.github/workflows          # no CODEOWNERS; ci.yml
sed -n '1,60p' workdir/netbox/.github/workflows/ci.yml              # dorny/paths-filter area filters
grep -n -iE "sentry|prometheus|statsd|opentelemetry" workdir/netbox/requirements.txt workdir/netbox/pyproject.toml
rg -n "labels\(|register_metric" workdir/netbox/netbox -g '*.py' -g '!**/tests/**'
rg -il "outbox|saga|compensat" workdir/netbox/netbox -g '*.py'      # data tables + 1 unrelated
sed -n '262,265p' workdir/netbox/pyproject.toml                     # ruff per-file-ignores (3 files)

# 15. ISI two-stage sample (seed 20261118, n=20) + classification log
python3.13 data/raw/netbox/isi_draw.py     # -> isi-drawn.json
# classification (rulebook decision tree + Section 4 convention) in
# data/raw/netbox/isi-sample.md: 14 contract / 4 model / 2 functional /
# 0 intrusive -> ISI 0.70; verified_share 0.0
# metrics.json assembled from the outputs above.
