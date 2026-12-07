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

# ============================================================================
# Phase: FULL EVALUATION (Phase 3), 2026-07-18. Execute from the lab root.
# Tool versions: git 2.50.1 (Apple Git-155), python3.13 3.13.0 (Homebrew).
# LOC values reused from the canonical screening cloc invocations above (same
# pinned SHA; loc_total = 1834873, loc_application = 396804).
# Module map consumed frozen from data/module-maps/openproject.{md,json}.

# --- SHA verification ---
git -C workdir/openproject rev-parse HEAD   # deefa5d02dcc079dd9f184e1560be3d8cee92788

# --- Actual graph (constant-resolution scan; see script docstring for method) ---
python3.13 scripts/openproject_graph.py workdir/openproject \
  data/module-maps/openproject.json data/raw/openproject/graph.json
# -> modules=31 consts=5913 edges=80 file_edges=19460 sites=4874
#    resolved=31094 unresolved=32536 collisions=1 (Entry: costs/reporting)
# Weak-edge audit: every site of every edge with <= 3 sites read in source
# (sed -n context per site); 2 false-positive edges removed (prose strings),
# exclusions hardcoded + documented in FALSE_POSITIVE_SITES in the script.

# --- Declared graph (gemspec sibling dependencies) ---
grep -rn "add_dependency" workdir/openproject/modules/*/*.gemspec
# 6 inter-module edges: github_integration->webhooks, gitlab_integration->webhooks,
# openid_connect->auth_plugins, my_page->grids, reporting->costs, overviews->grids

# --- Graph-health metrics + violations (declared graph embedded in script) ---
python3.13 scripts/openproject_metrics.py data/raw/openproject/graph.json \
  > data/raw/openproject/graph-metrics.json

# --- Contract stability (two latest repo-global minor tags; ls-tree, no blobs) ---
git -C workdir/openproject tag | grep -E '^v[0-9]+\.[0-9]+\.[0-9]+$' | sort -V | tail -8
python3.13 scripts/openproject_contract_stability.py workdir/openproject \
  data/module-maps/openproject.json v17.5.0 v17.6.0 \
  > data/raw/openproject/contract-stability.json     # 0.9934

# --- CCI (Amendment 2 bot exclusion + per-repo service account) ---
python3.13 scripts/git_cci.py --repo workdir/openproject \
  --map data/module-maps/openproject.json --pin-date 2026-07-17 \
  --exclude-authors '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|operations\+ci@openproject' \
  > data/raw/openproject/cci.json
# n50=0.10 n200=0.12 months12=0.0999; per-PR n/c (linkage 3-8% < 50%)

# --- Guarded-violation check (defined?-style idioms at inversion sites) ---
grep -rn "defined?(" workdir/openproject/app/models/journal.rb \
  workdir/openproject/app/workers/principals/delete_job.rb \
  workdir/openproject/lib/redmine/menu_manager/wiki_menu_helper.rb  # none on module consts -> 0

# --- String-reference channels (counted, never merged into edges) ---
grep -rn "OpenProject::Notifications.subscribe\|Notifications.subscribe(" \
  workdir/openproject/{app,lib,modules} --include='*.rb' | grep -v spec | wc -l   # 25
grep -rn "OpenProject::Notifications.send" \
  workdir/openproject/{app,lib,modules} --include='*.rb' | grep -v spec | wc -l   # 32
grep -rn "call_hook(" workdir/openproject/{app,lib,modules} \
  --include='*.rb' --include='*.erb' | grep -v spec | wc -l                        # 58
grep -rln "OpenProject::Hook::" workdir/openproject/{app,lib,modules} \
  --include='*.rb' | grep -v spec | wc -l                                          # 10
grep -rn "\.constantize\|\.safe_constantize\|const_get" \
  workdir/openproject/{app,lib,modules} --include='*.rb' | grep -v spec | wc -l   # 123
grep -rln "ActsAsOpEngine" workdir/openproject/modules/*/lib | wc -l              # 30
find workdir/openproject/modules -path "*/patches/*.rb" -not -path "*spec*" | wc -l  # 64
# cross-module class_name sites: graph.json sites whose source line contains
# 'class_name' (python one-liner over sites + file cache)                          # 37

# --- Study A adoption evidence ---
find workdir/openproject -maxdepth 3 -name "packwerk*" -o -name "package_todo*"   # none
ls workdir/openproject/.github/workflows/                                          # area-scoped, no boundary job
find workdir/openproject -name CODEOWNERS -maxdepth 3                              # none
ls workdir/openproject/modules/*/.rubocop.yml                                      # none
ls -d workdir/openproject/modules/*/db/migrate | wc -l                             # 25
grep -iE "outbox|saga_|compensat" -rl workdir/openproject/{app,lib,modules} --include='*.rb' | grep -v spec  # none
grep -E "appsignal|opentelemetry" workdir/openproject/Gemfile                      # otel sdk+otlp, appsignal
grep -n "resource" workdir/openproject/config/initializers/opentelemetry.rb        # global resource, no module attribution

# --- ISI two-stage sample (seed 20260717, python3.13 random.Random) ---
# Stage 1: pairs proportional to site weight; stage 2: uniform site in pair.
# 23 deterministic draws; draws 12, 14, 15 audited invalid (scan artifacts,
# documented in data/raw/openproject/isi-sample.md); first 20 valid kept.
# Reproduce: rerun the sampler block in isi-sample.md header with seed 20260717.

# --- smell study eligibility gate (2026-12-05) ---
# Gates G-3 (table ownership) and G-4 (application shell) of analysis/SMELL-RULEBOOKS.md Part 1.
# Structure only; read-only on the clone. python3.13 + tree-sitter-language-pack (ruby grammar).
git -C workdir/openproject rev-parse HEAD   # equals the sha pinned in data/repos.csv
python3.13 scripts/smells_gate_rails.py --selftest
python3.13 scripts/smells_gate_rails.py openproject   # writes data/raw/openproject/smells/gate.json

# --- smell study gate G-6, prospective-test preconditions (2026-12-05) ---
python3.13 scripts/smells_gate.py history openproject
# rerun 2026-12-05 after Amendments 1 to 4 of analysis/SMELL-RULEBOOKS.md: same gate and history commands as above

# rerun 2026-12-06 after Amendments 5 and 6 (analysis/SMELL-RULEBOOKS.md): same gate commands as above; output unchanged unless the amendment text says otherwise

# rerun 2026-12-07 under Amendment 8 (ownership chain)
python3.13 scripts/smells_gate_rails.py openproject
# 2026-12-07 frozen-based smell values (SC1, SC4, BE1, SC2), all corpus repositories in one run
# python3.13 scripts/smells_frozen.py

# rerun 2026-12-07 under Amendment 9 (ownership chain readings)
python3.13 scripts/smells_gate_rails.py openproject
