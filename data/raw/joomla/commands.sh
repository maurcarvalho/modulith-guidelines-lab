#!/usr/bin/env bash
# Screening evidence: joomla/joomla-cms
# Clone URL: https://github.com/joomla/joomla-cms.git
# Pinned SHA: 32122f5d747dcf485e6c4e944a426f18b44e1fc9
# Clone date: 2026-07-17
# Phase: SCREENING only (blind rule: no dependency graph, no CCI, no ISI)
# Tools: git 2.x, cloc 2.10, python3 (stdlib)
# Run from the lab root.

# 1. Clone (full history, no old blobs)
git clone --filter=blob:none https://github.com/joomla/joomla-cms.git workdir/joomla

cd workdir/joomla

# 2. Pin + history gate
git rev-parse HEAD                                   # 32122f5d747dcf485e6c4e944a426f18b44e1fc9
git log --reverse --format='%ad' --date=short | head -1   # 2005-09-15 (~20.8 years)
git log -1 --format='%ad' --date=short               # 2026-07-17
git rev-list --count HEAD                            # 52923

# 3. Activity gate (24 months, non-merge, bot-excluded)
git log --no-merges --since="2024-07-17" --oneline | wc -l    # 1397
git log --merges   --since="2024-07-17" --oneline | wc -l     # 206
git log --no-merges --since="2024-07-17" --format='%an <%ae>' | sort | uniq -c | sort -rn | head -25
# bot audit (Amendment 2 pattern + repo-specific):
git log --no-merges --since="2024-07-17" --format='%an' \
  | grep -ciE '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|joomla-translation-bot'   # 82
# => commits24mo = 1397 - 82 = 1315

# 4. Merge convention
git log --no-merges --since="2024-07-17" --format='%s' | grep -cE '\(#[0-9]+\)$'   # 1180 squash-suffixed
git log --merges --since="2024-07-17" --format='%s' | grep -c '^Merge pull request' # 59
git log --merges --since="2024-07-17" --format='%s' | grep -vc '^Merge pull request' # 147 (branch upmerges)
# => squash-dominant

# 5. LOC (cloc 2.10)
# loc_total: repo-wide minus vendored
cloc --json --quiet --fullpath \
  --not-match-d '(^|/)(libraries/php-encryption|libraries/phpass|node_modules|\.git)(/|$)' .
# SUM code = 421397

# loc_application: minus tests, locales, images, cache/tmp/logs, build tooling
cloc --json --quiet --fullpath \
  --not-match-d '(^|/)(\.git|node_modules|libraries/php-encryption|libraries/phpass|tests|images|cache|tmp|logs|language|build)(/|$)' .
# PHP 236165 + XML 47957 + SQL 5990 + Vuejs 3064 + JS 1639 + SCSS 439 + HTML 118 = 295372
cloc --json --quiet build/media_source
# JS 32122 + SCSS 11377 + CSS 1248 + HTML 16 = 44763
# => loc_application = 340135 (JSON/YAML/Markdown/SVG/INI-locales/Text excluded as data assets)

# 6. Module inventory (manifest ground truth)
grep -rl '<extension' --include='*.xml' \
  administrator/components components api/components modules administrator/modules \
  plugins templates administrator/templates | wc -l          # 242 extension manifests
ls -d components/com_* | wc -l                               # 16
ls -d administrator/components/com_* | wc -l                 # 36
ls -d api/components/com_* | wc -l                           # 21
ls -d modules/mod_* | wc -l                                  # 25
ls -d administrator/modules/mod_* | wc -l                    # 24
ls -d plugins/*/* | wc -l                                    # 156 entries (155 dirs + index.html)

# 7. Module map build + coverage (inline python; frozen output in
#    data/module-maps/joomla.{md,json})
#    Union of com_* across {components,administrator/components,api/components} = 36
#    + 25 site mod_* + 24 admin mod_* + 155 plugins/<group>/<name> + 2 templates
#    (cassiopeia, atum) = 242 named modules; residual joomla-framework-core.
#    Coverage: files under named globs / application-scope files (canonical
#    exclusion list of the map) = 2850 / 4374 = 0.652

# 8. Boundary enforcement evidence
head -40 phpstan.neon        # level: 0, no boundary rules
ls .github/workflows         # ci.yml (phpunit/system tests), no boundary job
head -30 .drone.yml          # packager pipeline (single-zip deployable evidence)

# =============================================================================
# FULL EVALUATION (held-out replication, analysis/EXTENSION-PLAN.md E1), 2026-11-18
# Repo: joomla/joomla-cms  URL: https://github.com/joomla/joomla-cms.git
# Pinned SHA: 32122f5d747dcf485e6c4e944a426f18b44e1fc9  Clone date: 2026-07-17
# Frozen map consumed as is: data/module-maps/joomla.{md,json}. Run from the lab root.
# Tools: git 2.50.1, cloc 2.06 (same counts as the screening cloc 2.10), python3.13 3.13.0 (stdlib), curl.
# =============================================================================

# 9. Pin check
git -C workdir/joomla rev-parse HEAD     # 32122f5d747dcf485e6c4e944a426f18b44e1fc9

# 10. LOC (canonical screening invocations rerun; totals 421397 / 312595 + 48088 raw; loc_application 340135)
(cd workdir/joomla && cloc --json --quiet --fullpath \
  --not-match-d '(^|/)(libraries/php-encryption|libraries/phpass|node_modules|\.git)(/|$)' . \
  > ../../data/raw/joomla/cloc_total.json)
(cd workdir/joomla && cloc --json --quiet --fullpath \
  --not-match-d '(^|/)(\.git|node_modules|libraries/php-encryption|libraries/phpass|tests|images|cache|tmp|logs|language|build)(/|$)' . \
  > ../../data/raw/joomla/cloc_app.json)
(cd workdir/joomla && cloc --json --quiet build/media_source > ../../data/raw/joomla/cloc_media_source.json)

# 11. Actual graph, graph health, giant sampling (seed 20261118), ISI frame (seed 20261118)
#     -> metrics_graph.json, graph.json, sites.json, sampled.json, isi_candidates.json
python3.13 scripts/joomla_graph.py --selftest
python3.13 scripts/joomla_graph.py workdir/joomla data/raw/joomla
#     edges 133, cycles 1 (size 2), median fan 0/0, attraction 0.0992, newman_q 0.0025
#     Spot check (graph_precision scan-verified): 20 cross-module sites drawn with
#     random.Random(20261118).sample(sorted(all_sites, key=str), 20) from sites.json,
#     each compared with its source line: 20/20 correct. A first run indexed the
#     vendor/framework shim classes of administrator/components/com_joomlaupdate/finalisation.php
#     (a multi-namespace standalone script) and produced false com_joomlaupdate edges;
#     the script now leaves multi-namespace files out of the class index (logged in metrics).

# 12. Invisible channels (counts only) -> channels.json
python3.13 scripts/joomla_channels.py workdir/joomla data/raw/joomla/channels.json

# 13. CCI (Amendment 2: standard bot pattern + joomla-translation-bot)
#     cci_map.json = frozen named modules + residual joomla-framework-core appended last as
#     one unit (residual globs from data/module-maps/joomla.md), generated by inline python:
python3.13 - <<'PY'
import json
mm = json.load(open('data/module-maps/joomla.json'))
res = ["libraries/src/**", "libraries/*.php", "layouts/**", "includes/**", "administrator/includes/**",
       "api/includes/**", "cli/**", "installation/**", "administrator/manifests/**", "templates/system/**",
       "administrator/templates/system/**", "index.php", "administrator/index.php", "api/index.php",
       "build/media_source/**"]
out = {k: mm[k] for k in ("repo", "url", "sha", "clone_date")}
out["derived_from"] = ("data/module-maps/joomla.json (named modules and excludes verbatim; residual "
                       "joomla-framework-core appended LAST as one unit with the residual globs listed in "
                       "data/module-maps/joomla.md; no module added, removed, or re-scoped). Use with "
                       "scripts/git_cci.py --apply-excludes.")
out["modules"] = {**mm["modules"], "joomla-framework-core": res}
out["exclude"] = mm["exclude"]; out["residual"] = mm["residual"]
json.dump(out, open('data/raw/joomla/cci_map.json', 'w'), indent=1)
PY
BOT='\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|joomla-translation-bot'
python3 scripts/git_cci.py --repo workdir/joomla --map data/raw/joomla/cci_map.json --apply-excludes \
  --pin-date 2026-07-17 --exclude-authors "$BOT" > data/raw/joomla/cci.json            # n50 0.24, n200 0.12, 12mo 0.1408 (341 commits)
python3 scripts/git_cci.py --repo workdir/joomla --map data/module-maps/joomla.json --apply-excludes \
  --pin-date 2026-07-17 --exclude-authors "$BOT" > data/raw/joomla/cci_named_only.json  # n50 0.20, n200 0.155, 12mo 0.1635 (208 commits)
# per-PR identity check: duplicate PR numbers among the last 500 non-merge non-bot subjects
git -C workdir/joomla log --no-merges -n 500 --format='%an|%s' | grep -viE "$BOT" \
  | grep -oE '\(#[0-9]+\)$' | sort | uniq -d | wc -l                                    # 0
# service-account audit over all history (others are outside every window)
git -C workdir/joomla log --no-merges --format='%an <%ae>' | grep -iE 'bot|action|renovate|depend' | sort | uniq -c | sort -rn
git -C workdir/joomla log --no-merges --since=2025-07-17 --format='%an <%ae>' \
  | grep -ciE 'release\+translation-bot|jools@joomla|release\+joomla-bot'               # 0

# 14. Contract stability: two latest minor releases 6.0.0 -> 6.1.0 (tag tarballs; blobless clone)
git -C workdir/joomla tag | grep -E '^[0-9]+\.[0-9]+\.0$' | sort -V | tail -3           # 5.4.0 6.0.0 6.1.0
for t in 6.0.0 6.1.0; do mkdir -p workdir/joomla-tag-$t && \
  curl -sL https://codeload.github.com/joomla/joomla-cms/tar.gz/refs/tags/$t \
  | tar -xz --strip-components=1 -C workdir/joomla-tag-$t; done
python3.13 scripts/joomla_contract_stability.py workdir/joomla-tag-6.0.0 workdir/joomla-tag-6.1.0 \
  data/raw/joomla/sampled.json data/raw/joomla/contract_stability.json                  # 416/416 = 1.0

# 15. Study A evidence greps -> adoption.json
cat workdir/joomla/.github/CODEOWNERS
grep -n '^  [a-z-]*:$' workdir/joomla/.github/workflows/ci.yml
grep -nE 'paths|phpstan|deptrac|psalm' workdir/joomla/.github/workflows/ci.yml
wc -l workdir/joomla/phpstan-baseline.neon
(cd workdir/joomla && grep -ciE 'opentelemetry|prometheus|statsd|open-telemetry' composer.json package.json)
(cd workdir/joomla && grep -rliE 'saga|outbox|compensat' --include='*.php' libraries/src components administrator/components plugins)
(cd workdir/joomla && grep -c 'CREATE TABLE' installation/sql/mysql/*.sql)
(cd workdir/joomla && find . -path ./tests -prune -o -name '*.sql' -print | grep -v '^./installation\|com_admin')

# 16. ISI: the 20 picks of isi_candidates.json (two-stage weighted, seed 20261118) classified with the
#     decision tree of analysis/ISI_Classification_Rulebook.md (LLM first pass, verified_share 0.0);
#     snippets and classifications in data/raw/joomla/isi-sample.md -> ISI 11/20 = 0.55

# 17. metrics.json assembled from metrics_graph.json, channels.json, cci.json, cci_named_only.json,
#     contract_stability.json and the ISI log (inline python, no new measurement).
