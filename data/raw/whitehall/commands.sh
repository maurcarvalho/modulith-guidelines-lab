#!/usr/bin/env bash
# alphagov/whitehall -- SCREENING (Phase 2) command log
# URL: https://github.com/alphagov/whitehall.git
# SHA: de262c088dd6114f67b3e62065e07ccb1657235f
# Clone date: 2026-07-17
# Executed from the lab root. Blind screening: no Study B metrics computed.
# Tools: git 2.x, cloc 2.10, python3 (stdlib)

# 1. Clone (full history, no old blobs)
git clone --filter=blob:none https://github.com/alphagov/whitehall.git workdir/whitehall

# 2. Pin + history depth (gate a)
git -C workdir/whitehall rev-parse HEAD
# -> de262c088dd6114f67b3e62065e07ccb1657235f
git -C workdir/whitehall log --reverse --format='%ci' | head -1   # 2011-09-19 -> ~14.8 years

# 3. Activity gate (b): non-merge, bot-excluded commits in 24 months (Amendment 2 pattern)
git -C workdir/whitehall log --no-merges --since="24 months ago" --format='%an <%ae>' \
  | grep -vE '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot' | wc -l
# -> 2995
# Service-account audit (only dependabot[bot] found; GDS-suffixed accounts are humans):
git -C workdir/whitehall log --no-merges --since="24 months ago" --format='%an|%ae' | sort -u | grep -iE 'bot|\[|automation'

# 4. Monolith gate (c): single deployable (Dockerfile builds one image; Procfile = web unicorn + sidekiq worker from same tree)
head -30 workdir/whitehall/Dockerfile workdir/whitehall/Procfile

# 5. Size gate (d): canonical cloc
# loc_total (repo minus vendored):
cloc --json --quiet --fullpath --not-match-d '(^|/)(vendor|node_modules)($|/)' workdir/whitehall
# -> SUM code = 143636
# loc_application (canonical exclusion list; source languages Ruby+ERB+JS+SCSS only):
cloc --json --quiet --fullpath --not-match-d '(^|/)(vendor|node_modules|test|spec|features|tmp|log|public|db)($|/)|config/locales' workdir/whitehall
# -> Ruby 31561 + ERB 16468 + JavaScript 1791 + SCSS 1213 = 51033

# 6. Module-map gate (e): named-namespace file counts + coverage
# python3 glob count per data/module-maps/whitehall.json globs (recursive=True), universe =
# non-test .rb under app/ + lib/ minus app/assets:
# publishing-api-integration 83, asset-manager-integration 13, authority 18,
# taxonomy 6, configurable-documents 19; universe 672; coverage 139/672 = 0.2068

# 7. Merge convention (24 months)
git -C workdir/whitehall log --since="24 months ago" --oneline | wc -l            # 5650
git -C workdir/whitehall log --since="24 months ago" --merges --oneline | wc -l   # 1945
git -C workdir/whitehall log --since="24 months ago" --no-merges --format='%s' | grep -cE '\(#[0-9]+\)$'  # 1
# -> merge-commit convention (merge density 34%, no squash (#NNNN) suffixes)

# 8. Boundary stratification facts
find workdir/whitehall -name "packwerk.yml" -o -name "package.yml" -not -path "*/node_modules/*"   # none
find workdir/whitehall -name "*.gemspec" -not -path "*/vendor/*"                                    # none
grep -iE "packwerk|packs" workdir/whitehall/Gemfile workdir/whitehall/.github/workflows/ci.yml      # none
# -> boundary_decl=none, boundary_enforcement=none, boundary_ci_blocking=null

# =====================================================================
# FULL EVALUATION (held-out replication, analysis/EXTENSION-PLAN.md E1), 2026-11-18
# alphagov/whitehall  https://github.com/alphagov/whitehall.git
# SHA de262c088dd6114f67b3e62065e07ccb1657235f  (clone date 2026-07-17)
# Executed from the lab root. Frozen map data/module-maps/whitehall.{md,json} consumed unchanged.
# Tools: git 2.50.1, cloc 2.10, ripgrep 14.1.1, python3.13 3.13.0,
#        tree-sitter 0.26.1 + tree-sitter-language-pack 1.25.2 (ruby grammar), networkx 3.6.1
# =====================================================================

# 9. Pin check
git -C workdir/whitehall rev-parse HEAD   # -> de262c088dd6114f67b3e62065e07ccb1657235f

# 10. LOC (same invocations as screening steps 5; same values)
cloc --json --quiet --fullpath --not-match-d '(^|/)(vendor|node_modules)($|/)' workdir/whitehall   # SUM code 143636
cloc --json --quiet --fullpath --not-match-d '(^|/)(vendor|node_modules|test|spec|features|tmp|log|public|db)($|/)|config/locales' workdir/whitehall
# -> Ruby 31561 + ERB 16468 + JavaScript 1791 + SCSS 1213 = 51033

# 11. Actual graph (syntax-tree constant references), graph metrics, and the ISI draw (seed 20261118)
python3.13 scripts/whitehall_graph.py --repo workdir/whitehall \
    --map data/module-maps/whitehall.json --out data/raw/whitehall/graph.json \
    --isi-out data/raw/whitehall/isi-drawn.json --isi-seed 20261118
# -> 672 files (census asserted), 0 parse errors, 1022 indexed constants, 2568 resolved / 902 unresolved refs,
#    12 edges, 489 cross-module sites, 1 cycle of size 5, median fan-in 1.5 / fan-out 2.0,
#    instability_mean 0.437, dependency_attraction 0.6667, newman_q 0.2065 (626 files, 1801 pairs),
#    complexity_concentration (named, defined-constant proxy) 2.9167
# Edge spot-verification: every site of the 4 edges with <= 5 sites and 5 random sites
# (random.Random(1).sample) of each other edge were read from graph.json `sites`; no false edge.
# Classification log for the 20 drawn sites: data/raw/whitehall/isi-sample.md

# 12. String-reference channels (counted, never merged into edges)
W=workdir/whitehall; c(){ rg -c --no-filename "$@" | paste -sd+ - | bc; }
c 'class_name:\s*["'"'"']' $W/app $W/lib -g '*.rb'                    # ar_class_name 121
c 'polymorphic:\s*true' $W/app $W/lib -g '*.rb'                        # polymorphic_true 13
c '(has_many|has_one)\b.*\bas:\s*:' $W/app $W/lib -g '*.rb'            # polymorphic_as 20
c '\.(safe_)?constantize\b' $W/app $W/lib -g '*.rb'                    # constantize_or_safe_constantize 18
c '\bconst_get\b' $W/app $W/lib -g '*.rb'                              # const_get 2
c 'perform_(async|in|at)(_in_queue)?\([^)]*["'"'"'][A-Z][A-Za-z:]+["'"'"']' $W/app $W/lib -g '*.rb'   # sidekiq_string_class_args 20
c '\.subscribe\b' $W/app $W/lib $W/config -g '*.rb'                    # edition_service_listener_subscriptions 4

# 13. CCI (Amendment 2 standard bot pattern = screening bot list; pin date = HEAD date)
python3.13 data/raw/whitehall/derive_cci_map.py    # -> data/raw/whitehall/cci-map.json
python3.13 scripts/git_cci.py --repo workdir/whitehall --map data/raw/whitehall/cci-map.json --pin-date 2026-07-17 > data/raw/whitehall/cci.json
# -> n50 0.10 (50), n200 0.145 (200), months12 0.2177 (1093); pr_linkage_share 0.0 -> per-PR n/c no-pr-linkage
# Sensitivity, frozen globs matched literally by fnmatch (no test mirrors):
python3.13 scripts/git_cci.py --repo workdir/whitehall --map data/module-maps/whitehall.json --pin-date 2026-07-17 > data/raw/whitehall/cci-frozen-globs.json
# -> n50 0.06, n200 0.075, months12 0.1102 (889)

# 14. Contract stability: no semver minor tags -> n/c no-release-tags
git -C workdir/whitehall tag | wc -l      # 13177
git -C workdir/whitehall tag | grep -cE '^v?[0-9]+\.[0-9]+\.[0-9]+$'   # 0 semver tags (release_N, vN, build-N counters only)

# 15. Study A adoption evidence -> data/raw/whitehall/adoption.json
ls workdir/whitehall/.github workdir/whitehall/.github/workflows; ls workdir/whitehall/CODEOWNERS workdir/whitehall/.github/CODEOWNERS workdir/whitehall/docs/CODEOWNERS
grep -n "paths\|pull_request\|^  [a-z-]*:$" workdir/whitehall/.github/workflows/ci.yml
grep -niE "prometheus|statsd|opentelemetry|ddtrace|yabeda|govuk_app_config|packwerk|apartment" workdir/whitehall/Gemfile workdir/whitehall/Gemfile.lock
rg -n "connects_to|database:" workdir/whitehall/config/database.yml workdir/whitehall/app workdir/whitehall/lib -g '*.rb' -g '*.yml'
rg -il "saga|outbox|compensat" workdir/whitehall/app workdir/whitehall/lib
rg -n "schema_version|event_version|avro|protobuf" workdir/whitehall/app workdir/whitehall/lib -g '*.rb'
rg -n "GovukStatsd|Prometheus" workdir/whitehall/app workdir/whitehall/lib workdir/whitehall/config -g '*.rb'
ls workdir/whitehall/.rubocop*

# 16. Summary of record: data/raw/whitehall/metrics.json
