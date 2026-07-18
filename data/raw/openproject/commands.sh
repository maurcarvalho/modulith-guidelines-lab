#!/usr/bin/env bash
# Repo: opf/openproject
# Clone URL: https://github.com/opf/openproject.git
# Pinned SHA: deefa5d02dcc079dd9f184e1560be3d8cee92788
# Clone date: 2026-07-17
# Phase: SCREENING (Phase 2). Blind rule: no Study B metrics computed.
# Execute from the lab root. Tool versions: scripts/ENVIRONMENT.md
# (git 2.50.1 Apple Git-155, cloc 2.10, python3 for JSON summing only).

# --- Clone + pin ---
git clone --filter=blob:none https://github.com/opf/openproject.git workdir/openproject
cd workdir/openproject
git rev-parse HEAD                       # -> deefa5d02dcc079dd9f184e1560be3d8cee92788
git log -1 --format=%ci                  # -> 2026-07-17 18:05:23 +0200
git log --reverse --format=%ci | head -1 # -> 2006-06-28 (history_years ~ 20.1)

# --- Gate (b): activity, 24 months, non-merge, bot-excluded (Amendment 2) ---
git log --no-merges --since="2024-07-17" --oneline | wc -l   # 20663 (pre-exclusion)
git log --no-merges --since="2024-07-17" --format='%an <%ae>' | sort | uniq -c | sort -rn | head -25
# bot/service audit hits: dependabot[bot] (1308), copilot-swe-agent[bot] (21),
#   OpenProject Actions CI / OpenProject CI <operations+ci@openproject.com> (1356+3)
git log --no-merges --since="2024-07-17" --format='%an|%ae' \
  | grep -vE '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|operations\+ci@openproject' \
  | wc -l                                                    # -> commits24mo = 17975

# --- Gate (c): monolith criterion evidence ---
cat Procfile                     # web/worker/backup/check from one Rails app
grep -E 'image:|build:' docker-compose.yml
ls docker                        # ci dev prod pullpreview
grep -n "hocuspocus" docker/prod/Dockerfile
# extensions/op-blocknote-hocuspocus (Node sidecar, ~423 LOC TS) is COPY'd into the
# single all-in-one prod image and run under supervisord: still one deployable.
head -40 Gemfile.modules         # group :opf_plugins, 30 path gems -> modules/*
grep -c "path: 'modules/" Gemfile.modules   # 30

# --- Gate (d): LOC (canonical cloc invocations) ---
# loc_total: repo-wide minus vendored/generated dirs
cloc --json --quiet --fullpath \
  --not-match-d '(^|/)(vendor|vendored-plugins|node_modules|tmp|log)(/|$)' .
# -> SUM code = 1834873 (YAML 850767 = Crowdin locales; Ruby 682109; TS 100060)
# loc_application: source only; tests/locales/fixtures/assets/docs/deploy excluded
cloc --json --quiet --fullpath \
  --not-match-d '(^|/)(vendor|vendored-plugins|node_modules|tmp|log|spec|test|locales|fixtures|docs|help|assets|files|public|screenshots|packaging|docker|nix|extra|lookbook|script|bin)(/|$)' \
  --not-match-f '(_spec\.rb|\.spec\.ts)$' .
# loc_application = sum over source languages (Ruby 240381, TypeScript 83618,
#   ERB 45246, Sass 17552, HTML 9352, SCSS 378, JavaScript 274, CSS 3) = 396804
# (note: extensions/ [423 LOC TS sidecar] not excluded from these cloc runs;
#  effect < 0.2%, excluded from the frozen module-map scope going forward)

# --- Gate (e): module map (>= 3 named domain modules) ---
ls modules | wc -l               # 30
for m in $(ls modules); do ls modules/$m/*.gemspec; find modules/$m -name engine.rb | head -1; done
# all 30 have <name>.gemspec + lib/**/engine.rb

# --- Boundary mechanism facts (stratification) ---
find . -maxdepth 3 \( -name "packwerk*" -o -name "package_todo*" \) -not -path "*/node_modules/*"
# -> none; no packwerk in Gemfile/Gemfile.lock either
grep -iE "packwerk|packs-rails" Gemfile Gemfile.lock | head -3       # -> none
grep -iE "packwerk|boundar|BoundedContext" .rubocop.yml              # -> none
ls .github/workflows/            # rubocop-core, eslint-core, test-core... no boundary job
grep -h "add_dependency" modules/*/*.gemspec | sort | uniq -c | sort -rn
# sparse inter-module gemspec deps: grids x2, openproject-webhooks x2, costs, auth_plugins

# --- Module-map coverage (non-test .rb files) ---
find modules -name '*.rb' -not -path '*/spec/*' | wc -l              # 2442
find app lib lib_static -name '*.rb' -not -path '*/spec/*' | wc -l   # 3688 (residual core)
# coverage = 2442 / 6130 = 0.398

# --- Merge convention ---
git log --since="2024-07-17" --oneline | wc -l           # 27107 (with merges)
git log --merges --since="2024-07-17" --oneline | wc -l  # 6444 (~24% merge density)
git log --no-merges --since="2024-07-17" --format='%s' | grep -cE '\(#[0-9]+\)$'  # 1263 (~6%)
# -> merge-commit
