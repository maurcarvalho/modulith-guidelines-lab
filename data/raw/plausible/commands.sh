#!/usr/bin/env bash
# Repo: plausible/analytics
# Clone URL: https://github.com/plausible/analytics.git
# Pinned SHA: 53c831a8416d3db221416cd5504b74edc609356b
# Clone date: 2026-07-17
# Phase: SCREENING (Phase 2). Blind rule: no Study B metrics computed.
# Execute from the lab root. Tools: git 2.x, cloc 2.10, python3.

# 1. Clone (full history, blobless)
git clone --filter=blob:none https://github.com/plausible/analytics.git workdir/plausible

# 2. Pin + history depth (gate a)
git -C workdir/plausible rev-parse HEAD
git -C workdir/plausible log -1 --format='%ci'                    # 2026-07-16
git -C workdir/plausible log --reverse --format='%ci' | head -1   # 2019-09-02 -> 6.9 years

# 3. Activity gate (b): non-merge, bot-excluded commits in 24 months (Amendment 2)
git -C workdir/plausible log --since=2024-07-17 --no-merges --format='%an' \
  | grep -vEi '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot' | wc -l   # 1442
# Per-repo service-account audit (found only standard-pattern bots:
# dependabot[bot], blacksmith-sh[bot]):
git -C workdir/plausible log --since=2024-07-17 --no-merges --format='%an|%ae' \
  | sort -u | grep -Ei 'bot|action|ci|auto'

# 4. Monolith criterion (gate c): single mix project, single OTP release, one Dockerfile
find workdir/plausible -name mix.exs -not -path '*/deps/*'        # only ./mix.exs
grep -n 'releases:' -A6 workdir/plausible/mix.exs                 # one release: plausible
grep -n 'elixirc_paths' workdir/plausible/mix.exs                 # EE = ["lib","extra/lib"], same deployable

# 5. Size gates (d): loc_total and loc_application (cloc 2.10)
# loc_total: repo-wide minus vendored/generated
cd workdir/plausible && cloc --json --fullpath \
  --not-match-d '(^|/)(deps|_build|node_modules|priv/static|\.git)' .   # SUM code = 635697
# loc_application: app source only (Elixir lib + extra/lib, dashboard frontend
# assets/js+css, tracker script src + installation_support), excluding tests,
# fixtures, data JSON, locales
cd workdir/plausible && cloc --json --fullpath \
  --not-match-d '(^|/)(node_modules|__snapshots__|dist|test|tests|test-utils|data)(/|$)' \
  --not-match-f '\.(test|spec)\.(ts|tsx|js|jsx)$' \
  lib extra/lib assets/js assets/css tracker/src tracker/installation_support
# -> code langs minus JSON/Markdown/Text = 92164
#    (Elixir 62759, TypeScript 20227, HTML EEx 4371, JavaScript 3988, CSS 587, EEx 232)

# 6. Module-map viability (gate e): census of Phoenix contexts
find workdir/plausible/lib/plausible -maxdepth 1 -type d
find workdir/plausible/extra/lib/plausible -maxdepth 1 -type d
# File census + coverage computed by globbing the frozen map
# (data/module-maps/plausible.json) over lib/ + extra/lib/ *.ex/.exs/.eex/.heex:
# named files 273, mapped files 697, coverage 0.392 (residual incl. plausible_web 345)

# 7. Merge convention
git -C workdir/plausible log --since=2024-07-17 --merges --oneline | wc -l    # 0 merge commits
git -C workdir/plausible log --since=2024-07-17 --no-merges --format='%s' \
  | head -200 | grep -cE '\(#[0-9]+\)$'                                       # 200/200 -> squash

# 8. Stratification facts (boundary declaration / enforcement / CI)
grep -nE 'boundary|credo|dialyxir' workdir/plausible/mix.exs   # no :boundary dep; credo+dialyxir only
grep -nE 'Check' workdir/plausible/.credo.exs                  # style/readability checks only
ls workdir/plausible/.github/workflows                          # no boundary job
grep -nE 'credo|dialyzer|format' workdir/plausible/.github/workflows/elixir.yml
# -> mix credo diff + mix dialyzer run in CI, but neither checks module boundaries
