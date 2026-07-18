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
