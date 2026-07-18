#!/usr/bin/env bash
# Repo: koel/koel
# Clone URL: https://github.com/koel/koel.git
# Pinned SHA: 81a3ca88d727bbe51ccb4054b2a2ff3a796e19a4
# Clone date: 2026-07-17
# Phase: SCREENING (Phase 2). Blind rule: no Study B metrics computed.
# Execute from the lab root. Tools: git 2.x, cloc 2.10, python3.

# 1. Clone (full history, blobless)
git clone --filter=blob:none https://github.com/koel/koel.git workdir/koel

# 2. Pin + history depth (gate a)
git -C workdir/koel rev-parse HEAD
git -C workdir/koel log -1 --format='%ci'                      # 2026-07-13
git -C workdir/koel log --reverse --format='%ci' | head -1     # 2015-12-06 -> 10.6 years

# 3. Activity gate (b): non-merge, bot-excluded commits in 24 months (Amendment 2)
git -C workdir/koel log --no-merges --since=2024-07-17 --format='%an|%ae' \
  | grep -viE '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot' \
  | wc -l                                                      # 773

# Service-account audit (top authors; only dependabot[bot] found, 31 commits)
git -C workdir/koel log --no-merges --since=2024-07-17 --format='%an' | sort | uniq -c | sort -rn | head -20

# 4. Monolith criterion (c): single deployable; evidence:
#    single Laravel app (artisan, server.php, composer.json type=project),
#    nginx.conf.example / Caddyfile.example serve one public/ docroot,
#    Vue SPA embedded at resources/assets and built into the same deployable
#    (vite.config.ts); no docker-compose service split in-repo.

# 5. Size gate (d): canonical cloc 2.10 invocations
# loc_total: repo-wide minus vendored/generated/runtime dirs
cloc --json --quiet workdir/koel --fullpath \
  --not-match-d='(^|/)(vendor|node_modules|\.git|storage|public)($|/)'
# -> SUM.code = 121590

# loc_application: additionally exclude tests, docs, locales, fixtures, scripts
cloc --json --quiet workdir/koel --fullpath \
  --not-match-d='(^|/)(vendor|node_modules|\.git|storage|public|tests|api-docs|docs|scripts)($|/)' \
  --not-match-d='resources/(lang|assets/img|assets/css/fonts)' \
  --not-match-d='database/(factories|seeders)' \
  --not-match-d='(^|/)__tests__($|/)' \
  --not-match-f='(\.spec|\.test)\.(ts|js)$'
# code languages only (PHP 32189 + Vuejs Component 21375 + TypeScript 9253
#  + Blade 162 + JavaScript 104) -> loc_application = 63083
# (YAML/JSON/Markdown/SVG/XML/TOML/INI counted as data, not application code)

# 6. Module-map gate (e): domain-namespace census across layer dirs
#    (see data/module-maps/koel.md for the selection rule and counts)
#    census: find app -type d -name <Ns>; counts via first-match precedence
#    assignment of app/**/*.php against data/module-maps/koel.json globs:
#    subsonic 108, integrations 42, playlist 17, auth 16, scanning 15,
#    song-storage 13, streamer 13, podcast 13, core 662; coverage 0.264

# 7. Merge convention
git -C workdir/koel log --merges --since=2024-07-17 --oneline | wc -l   # 10
git -C workdir/koel log --no-merges -200 --format='%s' | grep -cE '\(#[0-9]+\)$'  # 175
# -> squash

# 8. Boundary stratification facts
grep -iE 'deptrac|phpstan|psalm|arkitect|mago' workdir/koel/composer.json
ls workdir/koel/.github/workflows/
# no deptrac config anywhere; phpstan = types, mago = format/lint; -> boundary none
