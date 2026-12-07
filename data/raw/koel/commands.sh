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

# ============================================================================
# Phase: FULL EVALUATION (Phase 3), 2026-07-18
# Repo: koel/koel  SHA 81a3ca88d727bbe51ccb4054b2a2ff3a796e19a4 (verified below)
# Tools: git 2.50.1 (Apple Git-155), cloc 2.10, python3 3.9.4 (stdlib only)
# ============================================================================

# 0. Verify pinned SHA of the existing clone
git -C workdir/koel rev-parse HEAD                              # 81a3ca88d727...

# 1. LOC (canonical invocations re-run; identical to screening values)
cloc --json --quiet workdir/koel --fullpath \
  --not-match-d='(^|/)(vendor|node_modules|\.git|storage|public)($|/)'
# -> loc_total 121590
cloc --json --quiet workdir/koel --fullpath \
  --not-match-d='(^|/)(vendor|node_modules|\.git|storage|public|tests|api-docs|docs|scripts)($|/)' \
  --not-match-d='resources/(lang|assets/img|assets/css/fonts)' \
  --not-match-d='database/(factories|seeders)' \
  --not-match-d='(^|/)__tests__($|/)' \
  --not-match-f='(\.spec|\.test)\.(ts|js)$'
# -> loc_application 63083 (PHP 32189, Vuejs Component 21375, TypeScript 9253, Blade 162, JS 104)

# 2. Actual graph: PSR-4 use-statement + inline-FQCN scan through the frozen map
python3 scripts/koel_graph.py --repo workdir/koel \
  --map data/module-maps/koel.json --out data/raw/koel/graph.json
# -> files=899 module_edges=21 file_edges=2398 cross_sites=692 unresolved=0
# Spot verification (scan-verified tier):
grep -n 'use App' workdir/koel/app/Services/Streamer/Streamer.php | head
grep -rn 'SongStorages' workdir/koel/app/Services/Streamer/ | head -4

# 3. Graph-health metrics (SCC, fans, instability, newman_q, attraction,
#    symbol-surface proxies, god modules, contract stability v9.10.0->v9.11.0)
python3 scripts/koel_metrics.py > data/raw/koel/metrics-graph.json
# Contract-stability verification (no class file added/removed in the minor):
git -C workdir/koel log -1 --format='%ci' v9.10.0     # 2026-06-27
git -C workdir/koel log -1 --format='%ci' v9.11.0     # 2026-07-13
git -C workdir/koel diff --name-status v9.10.0 v9.11.0 -- app/   # 22 M, 0 A/D

# 4. CCI (Amendment 2 bot pattern is git_cci.py default)
# Canonical map variant: frozen map + mirrored module-owned test globs
python3 data/raw/koel/build_cci_map.py    # -> data/raw/koel/cci-map.json
python3 scripts/git_cci.py --repo workdir/koel \
  --map data/raw/koel/cci-map.json --pin-date 2026-07-17 > data/raw/koel/cci.json
# Sensitivity variant: frozen map only (no test mirror)
python3 scripts/git_cci.py --repo workdir/koel \
  --map data/module-maps/koel.json --pin-date 2026-07-17 > data/raw/koel/cci-nospec.json
# Per-PR aggregation + span histograms
python3 data/raw/koel/cci_perpr.py > data/raw/koel/cci-perpr.json
# 12-month sanity check for the months12==n200 coincidence (524 non-merge in 12mo)
git -C workdir/koel log --no-merges --since=2025-07-17 --oneline | wc -l

# 5. Study A adoption evidence
ls workdir/koel/.github/workflows/
head -25 workdir/koel/.github/workflows/test-backend-sqlite.yml   # paths-ignore split
grep -iE 'deptrac|phpstan|psalm|arkitect|mago' workdir/koel/composer.json
grep -iE 'sentry|telescope|horizon|pulse|prometheus|otel' workdir/koel/composer.json  # none
grep -n 'level' workdir/koel/phpstan.neon.dist | head -3          # level 5, global
ls workdir/koel/database/migrations | wc -l                       # 100, single tree
grep -rn 'saga\|compensat\|outbox' workdir/koel/app -il           # none

# 6. String-reference channel census (counted, never merged into edges)
grep -rEn -e '->(bind|singleton|scoped|instance|when)\(' workdir/koel/app/Providers | wc -l   # 13
ls workdir/koel/app/Facades/*.php | wc -l                                                     # 5
grep -rc 'use App\\Facades' workdir/koel/app -r | awk -F: '{s+=$2} END {print s}'             # 45
awk '/protected \$listen/,/^    \];/' workdir/koel/app/Providers/EventServiceProvider.php | grep -c '=> \['  # 8
grep -c '::class' workdir/koel/app/Providers/EventServiceProvider.php                         # 17
grep -rn '#\[ObservedBy' workdir/koel/app/Models | wc -l                                      # 9
sed -n '91,98p' workdir/koel/app/Providers/AppServiceProvider.php                             # morphMap: 6 aliases
grep -rEo 'App\\[A-Za-z\\]+' workdir/koel/config | wc -l                                      # 8
grep -rEo 'App\\[A-Za-z\\]+' workdir/koel/routes | wc -l                                      # 166
grep -rEn "(hasMany|belongsTo|hasOne|morphTo|belongsToMany)\('(App|\\\\App)" workdir/koel/app/Models | wc -l  # 0

# 7. ISI two-stage sample (seed 20260718), snippets read from source
python3 data/raw/koel/isi_draw.py     # -> isi-drawn.json + site list
# classifications logged in data/raw/koel/isi-sample.md (ISI = 6/20 = 0.30)

# --- smell study eligibility gate (2026-12-05) ---
# G-3 table ownership and G-4 application shell (analysis/SMELL-RULEBOOKS.md, Part 1).
# Run from the lab root; the clone is read only.
git -C workdir/koel rev-parse HEAD                 # equals the sha in data/repos.csv
python3.13 scripts/smells_gate_php.py --selftest
python3.13 scripts/smells_gate_php.py koel   # -> data/raw/koel/smells/gate.json

# --- smell study gate G-6, prospective-test preconditions (2026-12-05) ---
python3.13 scripts/smells_gate.py history koel
# rerun 2026-12-05 after Amendments 1 to 4 of analysis/SMELL-RULEBOOKS.md: same gate and history commands as above

# rerun 2026-12-06 after Amendments 5 and 6 (analysis/SMELL-RULEBOOKS.md): same gate commands as above; output unchanged unless the amendment text says otherwise

# rerun 2026-12-07 under Amendment 8 (ownership chain)
python3.13 scripts/smells_gate_php.py --selftest
python3.13 scripts/smells_gate_php.py koel   # -> data/raw/koel/smells/gate.json
# 2026-12-07 frozen-based smell values (SC1, SC4, BE1, SC2), all corpus repositories in one run
# python3.13 scripts/smells_frozen.py

# rerun 2026-12-07 under Amendment 9 (ownership chain readings)
python3.13 scripts/smells_gate_php.py --selftest
python3.13 scripts/smells_gate_php.py koel   # -> data/raw/koel/smells/gate.json
