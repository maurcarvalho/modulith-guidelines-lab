#!/usr/bin/env bash
# Repo: odoo/odoo
# Clone URL: https://github.com/odoo/odoo.git
# Pinned SHA: 76573511fd58dac5bc0bcb0944c8ae809e82ea3c
# Clone date: 2026-07-17
# Stage: Phase 2 SCREENING (blind: no Study B metrics computed; manifest
#        `depends` NOT extracted, module identity only)
# Tools: git 2.50.1 (Apple Git-155), cloc 2.10, python3 3.9.4 (stdlib only)
# Execute from the lab root.

set -euo pipefail

# --- clone + pin -------------------------------------------------------------
git clone --filter=blob:none https://github.com/odoo/odoo.git workdir/odoo
cd workdir/odoo
git rev-parse HEAD                        # -> 76573511fd58dac5bc0bcb0944c8ae809e82ea3c
git log -1 --format='%ci'                 # -> 2026-07-17 21:48:56 +0000

# --- gate (a): history depth -------------------------------------------------
git log --reverse --format='%ci' | head -1         # -> 2006-12-07 (19.6 years)
git rev-list --count HEAD                          # -> 201228 commits

# --- gate (b): activity, 24 months, non-merge, bot-excluded (Amendment 2) ----
git rev-list --count --no-merges --since=2024-07-17 HEAD   # -> 20300 raw
# bot/service-account audit (standard pattern + odoo-specific terms):
git log --no-merges --since=2024-07-17 --format='%an <%ae>' \
  | grep -iE '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk|bot@|robodoo|mergebot|-bot|bot |translation' \
  | sort | uniq -c | sort -rn
# found: Odoo Translation Bot <c3p@odoo.com> (201),
#        Odoo's Mergebot <robodoo@odoo.com> (1),
#        26houseRobot <56382927+26houseRobot@users.noreply.github.com> (1)
# commits24mo = 20300 - 203 = 20097

# --- merge convention --------------------------------------------------------
git rev-list --count --merges --since=2024-07-17 HEAD      # -> 168
git log --merges --since=2024-07-17 --format='%an <%ae>|%s' | head -8
#   -> all authored by Odoo's Mergebot <robodoo@odoo.com> (staging-batch merges)
git log --since=2024-07-17 --no-merges --format='%s' | grep -cE '\(#[0-9]+\)$'  # -> 0
# classification: rebase (mergebot fast-forwards staged batches; 0.8% merge density)

# --- gate (c): monolith criterion -------------------------------------------
head -30 odoo-bin                 # single entry point: odoo.cli.main()
grep -n "find_namespace_packages" setup.py   # one Python distribution (odoo + addons)
ls debian/                        # odoo.service: one systemd service, one deb package
ls .github/workflows 2>/dev/null  # -> none (CI is external runbot; README badge)
grep -in "runbot" README.md       # -> runbot.odoo.com build badge

# --- gate (d): LOC (canonical cloc invocations) ------------------------------
# loc_total: repo minus vendored static/lib
cloc --vcs git --json --quiet --fullpath \
  --not-match-d '(^|/)static/lib(/|$)' . \
  > ../../data/raw/odoo/cloc_total.json
# -> SUM code = 12300950 (9768404 of it is .po locale content)

# loc_application: minus tests, i18n, demo, vendored, docs/packaging, test addons
cloc --vcs git --json --quiet --fullpath \
  --not-match-d '(^|/)(static/lib|tests|i18n|demo)(/|$)|^(doc|debian|setup)(/|$)|^(addons|odoo/addons)/test_[^/]+(/|$)' . \
  > ../../data/raw/odoo/cloc_application.json
# -> loc_application = Python 430092 + XML 429261 + JavaScript 413886
#    + SCSS 50251 + CSS 4841 + TypeScript 2523 + HTML 857 + Sass 463
#    + XSLT 260 + SQL 498 = 1332932
#    (CSV/JSON/SVG/Markdown/Text/XSD/reST/TOML/YAML/shell/make excluded as
#     data assets and build tooling; scope decision in data/module-maps/odoo.md)
# note: the cloc app pass predates adding addons/l10n_test_pos_qr_payment (12
# lines, 2 files) and the two iot addons to the exclusion list; effect on
# loc_application is < 0.3% (iot_drivers Python) and does not affect any gate.

# --- gate (e): module map (mechanical enumeration, frozen) -------------------
find addons -maxdepth 2 -name __manifest__.py | wc -l        # -> 630
find odoo/addons -maxdepth 2 -name __manifest__.py | wc -l   # -> 24
# parse all 654 manifests with python3 (ast.literal_eval; 0 failures);
# inventory -> data/raw/odoo/manifests_all.json
# named modules = 654 - 41 test addons (test_*, l10n_test_pos_qr_payment)
#               - 2 installable:False separate-device addons (iot_box_image,
#                 iot_drivers) = 611
# map frozen -> data/module-maps/odoo.json ({"modules": {name: [globs]},
#   "exclude": [...], "residual": "odoo-framework-core"})
# coverage: git ls-files filtered by the canonical exclusions, assigned to
# named modules vs residual (odoo/** except odoo/addons/** + root files):
#   named_files=19595, residual_files=210 -> module_map_coverage = 0.989
# (python one-liners recorded here as logic; reproducible from
#  manifests_all.json + odoo.json with stdlib json/re/subprocess)
