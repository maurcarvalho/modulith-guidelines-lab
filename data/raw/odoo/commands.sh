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

# =============================================================================
# Stage: Phase 3 FULL EVALUATION, held-out replication
#        (analysis/EXTENSION-PLAN.md E1), executed 2026-11-18
# Repo: odoo/odoo  URL: https://github.com/odoo/odoo.git
# Pinned SHA: 76573511fd58dac5bc0bcb0944c8ae809e82ea3c  Clone date: 2026-07-17
# Frozen map data/module-maps/odoo.{md,json} consumed unchanged.
# Tools: git 2.50.1, python3.13 3.13.0, grimp 3.15 (pins in scripts/ENVIRONMENT.md)
# Execute from the lab root. (The screening block above ends inside
# workdir/odoo; return to the lab root first.)
# =============================================================================
cd ../..   # back to the lab root from workdir/odoo
git -C workdir/odoo rev-parse HEAD        # -> 76573511fd58dac5bc0bcb0944c8ae809e82ea3c
git -C workdir/odoo tag | wc -l           # -> 0 (contract_stability n/c no-release-tags)

# --- actual graph (grimp, tool-resolved) -------------------------------------
# Copies the mapped .py files into workdir/odoo_grimp/ as one `odoo` package
# (addons/<x> relocated to odoo/addons/<x>, two empty namespace __init__.py
# added), builds the grimp graph, collapses through the frozen map.
python3.13 scripts/odoo_graph.py          # -> data/raw/odoo/graph.json
#   mapped files named=19595 residual=210 (reproduces screening coverage 0.989)
#   426 named->named edges, 762 sites (3 ast-supplement sites in path-loaded
#   migration scripts), newman_q 0.1826

# --- declared graph, violations, graph health, sampling, channels, ISI draw --
# seed 20261118 (giant sampling and ISI two-stage draw), fixed in the script
python3.13 scripts/odoo_metrics.py
#   -> data/raw/odoo/metrics_graph.json, sampled.json, isi_candidates.json,
#      channels.json
#   declared 1275, violations 135 (11 vs transitive closure), guarded 61,
#   declared-unused 984, 1 cycle (size 3), attraction 0.2357

# --- CCI (Amendment 2 bots: standard pattern + screening service accounts) ---
# cci_map.json / cci_map_named.json: derived mechanically from the frozen map
# (drop the '**/tests/**' exclude so module-owned tests count; cci_map.json
# adds the residual as a unit: ["odoo/**", "odoo-bin", "setup.py"] matched
# after the named globs and after the excludes)
python3.13 - <<'PY'
import json
mm = json.load(open("data/module-maps/odoo.json"))
hdr = {k: mm[k] for k in ("repo", "url", "sha", "clone_date")}
excl = [g for g in mm["exclude"] if g != "**/tests/**"]
base = {**hdr, "derived_from": "data/module-maps/odoo.json (mechanical; CCI stage re-includes module-owned tests per protocol step 7 by dropping the '**/tests/**' exclude; every other exclude kept; run with --apply-excludes)"}
json.dump({**base, "modules": dict(mm["modules"]), "exclude": excl, "residual": None,
           "note": "named addons only (611); residual framework core not a CCI unit in this variant"},
          open("data/raw/odoo/cci_map_named.json", "w"), indent=1)
mods = dict(mm["modules"])
mods[mm["residual"]] = ["odoo/**", "odoo-bin", "setup.py"]
json.dump({**base, "modules": mods, "exclude": excl, "residual": mm["residual"],
           "note": "611 named addons + residual odoo-framework-core (odoo/** outside the named and excluded addon dirs, plus odoo-bin and setup.py, per the frozen map's residual definition)"},
          open("data/raw/odoo/cci_map.json", "w"), indent=1)
PY
BOTS='\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|c3p@odoo\.com|robodoo@odoo\.com|26houseRobot'
python3.13 scripts/git_cci.py --repo workdir/odoo --map data/raw/odoo/cci_map.json \
  --apply-excludes --pin-date 2026-07-17 --exclude-authors "$BOTS" > data/raw/odoo/cci.json
#   -> n50 0.12, n200 0.12, months12 0.2039 (10015 commits), 859 bot commits excluded
python3.13 scripts/git_cci.py --repo workdir/odoo --map data/raw/odoo/cci_map_named.json \
  --apply-excludes --pin-date 2026-07-17 --exclude-authors "$BOTS" > data/raw/odoo/cci_named_only.json
#   -> named-only variant: 0.12 / 0.12 / 0.2004
# PR linkage is in commit-body trailers, not subject suffixes:
git -C workdir/odoo log --no-merges -n 300 --format='@%h %an%n%b' \
  | awk '/^@/{n++} /closes odoo\/odoo#[0-9]+/{c++} /^Part-of: odoo\/odoo#[0-9]+/{p++} END{print n, "closes", c, "part-of", p}'
#   -> 300 closes 263 part-of 27
python3.13 scripts/odoo_cci_per_pr.py > data/raw/odoo/cci_per_pr.json
#   -> per-PR n50 0.1765 (34 units), n200 0.1364, months12 0.216

# --- Study A adoption evidence -> data/raw/odoo/adoption.json -----------------
ls workdir/odoo/.github                                   # ISSUE_TEMPLATE, PULL_REQUEST_TEMPLATE.md
git -C workdir/odoo ls-files | grep -ci codeowners        # -> 0
ls workdir/odoo/odoo/addons/test_lint/tests/              # repo-wide lint suite
grep -n "depends" workdir/odoo/odoo/modules/module.py workdir/odoo/odoo/modules/module_graph.py
grep -rlE "prometheus|opentelemetry|statsd|sentry_sdk" --include='*.py' workdir/odoo/odoo workdir/odoo/addons | grep -v /static/lib/
grep -rliE "\bsaga\b|outbox|compensat" --include='*.py' workdir/odoo/odoo workdir/odoo/addons | grep -v tests
git -C workdir/odoo ls-files | grep -E "^(addons|odoo/addons)/[^/]+/(migrations|upgrades)/" \
  | sed 's#^odoo/##' | cut -d/ -f2 | sort -u | wc -l      # -> 49 addons with migration scripts

# --- ISI: 20 drawn sites (isi_candidates.json) classified with the rulebook
# decision tree -> data/raw/odoo/isi-sample.md (LLM first pass, verified_share 0.0)
# --- summary of record -> data/raw/odoo/metrics.json (assembled from the JSON
# outputs above; no value is typed by hand except the ISI level tallies)
