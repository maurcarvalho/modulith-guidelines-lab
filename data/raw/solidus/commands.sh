#!/usr/bin/env bash
# Repo: solidusio/solidus
# Clone URL: https://github.com/solidusio/solidus.git
# Pinned SHA: d4463ad0109036caf507624ad521dd9879406bd9
# Clone date: 2026-07-17
# Phase: SCREENING (Phase 2). Blind rule: no Study B metrics computed.
# Tools: git 2.50.1 (Apple Git-155), cloc 2.10, python3 (stdlib only).
# Execute from the lab root.

# 1. Clone (full history, no old blobs; CCI-capable)
git clone --filter=blob:none https://github.com/solidusio/solidus.git workdir/solidus
cd workdir/solidus
git rev-parse HEAD                                  # d4463ad0109036caf507624ad521dd9879406bd9

# 2. History gate: first and last commit dates
git log -1 --format='%ci'                           # 2026-07-17
git log --reverse --format='%ci' | head -1          # 2008-02-25  -> ~18.4 years

# 3. Activity gate: non-merge commits in 24 months, bot-excluded (Amendment 2)
git log --no-merges --since="2024-07-17" --oneline | wc -l          # 1419
git log --no-merges --since="2024-07-17" --format='%an|%ae' \
  | grep -Ei '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot' \
  | sort | uniq -c                                   # (empty) -> 0 bot commits in window
git log --no-merges --since="2024-07-17" --format='%an|%ae' \
  | grep -Eiv '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot' | wc -l   # 1419
# Service-account audit over full history (only dependabot[bot], 21 commits, pre-window):
git log --format='%an|%ae' | grep -Ei 'bot|ci|auto' | sort | uniq -c | sort -rn | head -15

# 4. Merge convention
git log --since="2024-07-17" --merges --oneline | wc -l             # 375
git log --since="2024-07-17" --merges --format='%s' | head -5       # "Merge pull request #NNNN ..."
git log --no-merges --since="2024-07-17" --format='%s' | grep -Ec '\(#[0-9]+\)$'   # 1
# -> merge-commit convention

# 5. Monolith criterion evidence
ls                                                   # core api backend admin promotions legacy_promotions sample storefront ...
grep -E 'add_dependency' solidus.gemspec             # umbrella meta-gem, single-version platform release
ls .github/workflows                                 # test.yml drives per-gem test_solidus.yml jobs
cat docker-compose.yml Procfile.dev >/dev/null       # single dev app boot

# 6. LOC (canonical invocation)
# loc_total (repo-wide code lines, cloc defaults):
cloc --json --quiet .                                # SUM code = 189287
# loc_application: exclusions + code languages only (SVG/YAML/JSON/Markdown/Text/INI dropped as data):
cloc --json --quiet --fullpath \
  --not-match-d='(^|/)(spec|vendor|node_modules|fixtures|docs)(/|$)|config/locales' .
# -> Ruby 42127, ERB 16355, JavaScript 4912, SCSS 2969, Handlebars 346, CSS 153,
#    Bash 232, Dockerfile 100, sh 24  => loc_application = 67218
# Per-gem loc_application: same invocation per module dir (core 18328, api 3126,
# backend 17297, admin 10168, promotions 6826, legacy_promotions 4670, sample 1229)
# Cross-check spec mass: cloc --quiet --include-lang=Ruby --fullpath --match-d='/spec/' .   # 69083

# 7. Module-map viability + coverage (7 named gems; storefront has no gemspec -> scoped out)
ls */*.gemspec
for f in */*.gemspec; do echo "== $f"; grep -E "add_dependency ['\"]solidus" $f; done
# Coverage: application files (post-exclusions) inside named modules / all such files
python3 - <<'EOF'
import subprocess, re
files = subprocess.run(['git','ls-files'],capture_output=True,text=True).stdout.splitlines()
exts = ('.rb','.erb','.js','.mjs','.scss','.css','.hbs','.handlebars')
def is_app(f):
    if not f.endswith(exts): return False
    if re.search(r'(^|/)(spec|vendor|node_modules|fixtures|docs)/', f): return False
    if 'config/locales' in f: return False
    return True
app = [f for f in files if is_app(f)]
mods = ['core/','api/','backend/','admin/','promotions/','legacy_promotions/','sample/']
named = [f for f in app if any(f.startswith(m) for m in mods)]
print(len(app), len(named), round(len(named)/len(app),3))   # 2085 1907 0.915
EOF

# 8. Stratification facts (boundary_decl/enforcement/ci_blocking)
sed -n 1,60p .github/workflows/test.yml              # per-gem jobs on push+pull_request
sed -n 80,110p .github/workflows/test_solidus.yml    # cd <gem>; rake test_app; rspec (dummy app per gem)

# ============================================================================
# Phase: FULL EVALUATION (Phase 3), 2026-07-18
# Repo: solidusio/solidus @ d4463ad0109036caf507624ad521dd9879406bd9
# Tools: git 2.50.1 (Apple Git-155), cloc 2.10, python3.13 3.13.0, ripgrep 14.1.1
# Frozen map consumed: data/module-maps/solidus.json (unchanged)
# Execute from the lab root.
# ============================================================================

# 0. Verify pin
git -C workdir/solidus rev-parse HEAD          # d4463ad0109036caf507624ad521dd9879406bd9

# 1. LOC re-verification (canonical invocations; reproduce screening values)
(cd workdir/solidus && cloc --json --quiet .) > data/raw/solidus/cloc-total.json  # SUM code 189287
(cd workdir/solidus && cloc --json --quiet --fullpath \
  --not-match-d='(^|/)(spec|vendor|node_modules|fixtures|docs)(/|$)|config/locales' .) \
  > data/raw/solidus/cloc-app.json
# code languages only (Ruby 42127, ERB 16355, JS 4912, SCSS 2969, Handlebars 346,
# CSS 153, Bash 232, Dockerfile 100, sh 24) => loc_application = 67218

# 2. Declared graph (9 direct inter-module edges; umbrella solidus.gemspec excluded)
(cd workdir/solidus && for f in */*.gemspec solidus.gemspec; do echo "== $f"; \
  grep -E "add_(runtime_)?dependency" "$f"; done)

# 3. Actual graph + cross-module sites + newman_q + surface proxy
#    scripts/solidus_graph.py v2 (comment stripping, defining-file newman graph,
#    sites JSONL, string-site split); seedless, deterministic.
python3.13 scripts/solidus_graph.py workdir/solidus data/raw/solidus/xmodule-sites.jsonl \
  > data/raw/solidus/graph.json
# 19 edges, 1790 cross-module sites (47 in-string), 0 unresolved/4700, 0 collisions,
# newman_q 0.3574 (1507 nodes, 2581 deduped undirected file edges), instability_mean 0.581,
# 1 SCC size 5 {core,api,backend,admin,legacy_promotions}, median fan-in/out 3/3

# 4. Violations vs declared (site inspection for guardedness; see module map table)
#    declared = {admin->backend, admin->core, api->core, backend->api, backend->core,
#                legacy_promotions->api, legacy_promotions->core, promotions->core, sample->core}
#    violations = 11 of 19 actual edges; transitive variant identical.
#    Guard-idiom evidence commands:
sed -n 40,75p workdir/solidus/promotions/lib/solidus_promotions/engine.rb
rg -n "SolidusSupport|defined\?" workdir/solidus/promotions/lib/solidus_promotions/engine.rb \
  workdir/solidus/legacy_promotions/lib/solidus_legacy_promotions/engine.rb
sed -n 1,40p workdir/solidus/promotions/lib/solidus_promotions.rb   # begin require ... rescue LoadError
sed -n 95,112p workdir/solidus/core/lib/spree/testing_support/preferences.rb
sed -n 100,112p workdir/solidus/core/lib/generators/solidus/update/update_generator.rb
sed -n 180,195p workdir/solidus/core/lib/generators/solidus/install/install_generator.rb

# 5. CCI (protocol runner, Amendment 2 pattern, frozen map)
python3.13 scripts/git_cci.py --repo workdir/solidus --map data/module-maps/solidus.json \
  --pin-date 2026-07-17 > data/raw/solidus/cci.json
# n50 0.10 (50), n200 0.13 (200), months12 0.1104 (308), 22 bot commits excluded,
# pr_linkage_share 0.0 -> per_pr n/c no-pr-linkage
# per-PR sensitivity variant (merge-commit repo): first-parent diffs of last 50
# 'Merge pull request' merges touching mapped files, via inline python3.13 script
# (see per_pr_merge_diff_variant in metrics.json): cci 0.18, mean_span 1.48

# 6. Study A adoption evidence
cat workdir/solidus/.github/CODEOWNERS                       # '* @solidusio/core-team'
sed -n 1,60p workdir/solidus/.github/workflows/test.yml      # per-gem jobs, on: push+pull_request
sed -n 1,120p workdir/solidus/.github/workflows/test_solidus.yml  # cd <gem>; rake test_app; rspec
head -50 workdir/solidus/.github/workflows/lint.yml          # repo-wide standardrb/erb/eslint
head -40 workdir/solidus/.github/workflows/test_solidus_rubocops.yml
ls workdir/solidus/tasks/linting/                            # migration-version cop, not boundaries
(cd workdir/solidus && for d in core api backend admin promotions legacy_promotions sample; do \
  echo "$d: $(ls $d/db/migrate 2>/dev/null | wc -l) migrations"; done)
(cd workdir/solidus && rg -il "prometheus|statsd|opentelemetry|datadog|ddtrace|yabeda|newrelic|sentry" \
  --glob 'Gemfile*' --glob '*.gemspec' .)                    # no hits -> observability none
(cd workdir/solidus && rg -iln "saga|outbox" core/app core/lib --glob '!spec/**')  # no relevant hits
(cd workdir/solidus && rg -n "subscribe_to\(" -g '*.rb' -g '!**/spec/**' \
  core api backend admin promotions legacy_promotions)       # 3 Omnes bus subscription sites

# 7. string_reference_channels counts (non-spec sources)
(cd workdir/solidus && rg -c "Spree::Bus\.publish|\.publish\(" core/app core/lib api backend admin \
  promotions legacy_promotions sample -g '!*/spec/*' -g '*.rb' | awk -F: '{s+=$2} END {print s}')  # 11
(cd workdir/solidus && rg -c "\.constantize|const_get|safe_constantize" core/app core/lib api/app api/lib \
  backend/app backend/lib admin/app admin/lib promotions/app promotions/lib \
  legacy_promotions/app legacy_promotions/lib sample | awk -F: '{s+=$2} END {print s}')            # 21
(cd workdir/solidus && rg -c "Deface::Override" core api backend admin promotions legacy_promotions \
  -g '!**/spec/**' | awk -F: '{s+=$2} END {print s}')        # 0
(cd workdir/solidus && rg -c "class_name_attribute" core/lib -g '!**/spec/**' \
  | awk -F: '{s+=$2} END {print s}')                          # 63 string-class DI points
(cd workdir/solidus && rg -c "class_name: ['\"](Spree|Solidus)" core/app api/app backend/app admin/app \
  promotions/app legacy_promotions/app -g '*.rb' | awk -F: '{s+=$2} END {print s}')                # 169
(cd workdir/solidus && rg -c 'initializer "' core/lib api/lib backend/lib admin/lib promotions/lib \
  legacy_promotions/lib sample/lib | awk -F: '{s+=$2} END {print s}')                              # 34
(cd workdir/solidus && rg -c "\.prepend\b" core/app core/lib api backend admin promotions \
  legacy_promotions -g '*.rb' -g '!**/spec/**' | awk -F: '{s+=$2} END {print s}')                  # 32

# 8. ISI two-stage seeded sample (seed 20260717, python3.13 random.Random):
#    stage 1 PPS over the 19 edges by site count, stage 2 uniform site in pair,
#    duplicates redrawn; 20 sites from data/raw/solidus/xmodule-sites.jsonl.
#    Inline python3.13 script (documented in data/raw/solidus/isi-sample.md);
#    classifications logged there. ISI = 2/20 = 0.10 contract-level.

# 9. Contract stability: path-derived constant surface, v4.6.0 -> v4.7.0
#    (two latest repo-global semver minors; v4.6.1/v4.6.2 are patches, skipped).
#    Inline python3.13 script: git ls-tree -r --name-only <tag>, camelize
#    <mod>/{app,lib} .rb paths (same rules as solidus_graph.py), spec excluded.
#    retained/previous overall = 938/939 = 0.9989 (only promotions changed: 110/111)
git -C workdir/solidus tag | grep -E '^v[0-9]+\.[0-9]+\.[0-9]+$' | sort -V | tail -8

# --- smell study eligibility gate (2026-12-05) ---
# Gates G-3 (table ownership) and G-4 (application shell) of analysis/SMELL-RULEBOOKS.md Part 1.
# Structure only; read-only on the clone. python3.13 + tree-sitter-language-pack (ruby grammar).
git -C workdir/solidus rev-parse HEAD   # equals the sha pinned in data/repos.csv
python3.13 scripts/smells_gate_rails.py --selftest
python3.13 scripts/smells_gate_rails.py solidus   # writes data/raw/solidus/smells/gate.json

# --- smell study gate G-6, prospective-test preconditions (2026-12-05) ---
python3.13 scripts/smells_gate.py history solidus
# rerun 2026-12-05 after Amendments 1 to 4 of analysis/SMELL-RULEBOOKS.md: same gate and history commands as above

# rerun 2026-12-06 after Amendments 5 and 6 (analysis/SMELL-RULEBOOKS.md): same gate commands as above; output unchanged unless the amendment text says otherwise

# rerun 2026-12-07 under Amendment 8 (ownership chain)
python3.13 scripts/smells_gate_rails.py solidus
# 2026-12-07 frozen-based smell values (SC1, SC4, BE1, SC2), all corpus repositories in one run
# python3.13 scripts/smells_frozen.py

# rerun 2026-12-07 under Amendment 9 (ownership chain readings)
python3.13 scripts/smells_gate_rails.py solidus

# 2026-12-07 data-family extractor (I5)
python3.13 scripts/smells_data_rails.py solidus
# 2026-12-13 data-family rates from data.json and gate.json
# python3.13 scripts/smells_data.py data/raw/solidus/smells data/raw/solidus/graph.json
