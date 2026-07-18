# basecamp/once-campfire — SCREENING (Phase 2) commands, in execution order
# clone URL: https://github.com/basecamp/once-campfire.git
# pinned SHA: df5ed25e14300a1722659a8038a0cc1ddf6fa8d9
# clone date: 2026-07-17
# Run from the lab root. Tools: git 2.x, cloc 2.10, python3.
# Blind rule respected: no dependency graph, no CCI, no ISI computed.

# 1. Clone (full history, no old blobs)
git clone --filter=blob:none https://github.com/basecamp/once-campfire.git workdir/once-campfire

# 2. Pin + history gate (a)
cd workdir/once-campfire
git rev-parse HEAD                                         # df5ed25e14300a1722659a8038a0cc1ddf6fa8d9
git log --reverse --format='%H %ad' --date=short | head -1 # first commit df76a22 2025-08-15
git log -1 --format='%H %ad' --date=short                  # HEAD 2026-07-16
# => history depth ~0.92 years < 2 years: FAIL fails-history-gate (screen stops here)

# 3. Run for the record after the stop (context, not gate adjudication order):
# activity (b): non-merge commits in 24 months, raw and bot-excluded (Amendment 2 pattern)
git log --no-merges --since="2024-07-17" --oneline | wc -l   # 130 raw (= all-time; history < 24mo)
git log --no-merges --since="2024-07-17" --format='%an' \
  | grep -viE '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot' | wc -l  # 127
# per-repo service-account audit (only dependabot[bot] found):
git log --no-merges --format='%an|%ae' | sort -u | grep -iE 'bot|action|automation|ci|svc'

# size (d): canonical cloc, application scope = app lib config db script,
# excluding vendor/node_modules/test/tmp/log/public/db/migrate; SVG+YAML counted as data, not app code
cloc --json --fullpath --not-match-d '(vendor|node_modules|test|tmp|log|public/|db/migrate)' \
  app lib config db script
# => Ruby 3548 + JavaScript 3070 + CSS 2720 + ERB 1961 = 11299 loc_application (SVG 79, YAML 45 excluded)

# loc_total: repo-wide minus vendored
cloc --json --fullpath --not-match-d '(vendor|node_modules|tmp|log)' .
# => SUM 26105 (Text 10001 is a single fixture: test/performance/cookies.txt)
cloc --json --fullpath --not-match-d '(vendor|node_modules|tmp|log)' . --include-lang=Text --by-file

# merge convention
git log --merges --oneline | wc -l                          # 35 merge commits vs 130 non-merge
git log --no-merges --format='%s' | grep -cE '\(#[0-9]+\)$' # 8 squash-style (#NNNN) subjects
# => merge-commit dominant

# boundary facts (group C control; absence expected)
ls packwerk.yml                                             # absent
grep -riE 'packwerk|packs-rails' Gemfile Gemfile.lock       # no hits
ls app                                                      # vanilla Rails layer dirs only
ls .github/workflows                                        # ci.yml, publish-image.yml (no boundary job)
grep -riE 'monolith|vanilla|no.build|majestic|omakase' README.md CONTRIBUTING.md docs/*.md  # no hits in-repo
grep -E 'importmap|propshaft|sprockets' Gemfile             # importmap-rails + propshaft (no-build stack)
