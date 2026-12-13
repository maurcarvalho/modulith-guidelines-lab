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

# ============================================================================
# Phase: FULL EVALUATION (Phase 3), measured 2026-07-18, same pinned SHA.
# Tools: git 2.50.1, cloc 2.10, python3.13 (networkx 3.6.1), ripgrep 14.1.1.
# Execute from the lab root.

# 0. Verify pin
git -C workdir/plausible rev-parse HEAD   # 53c831a8416d3db221416cd5504b74edc609356b

# 1. LOC evidence files (same canonical invocations as screening; totals reproduced
#    exactly: 635697 / 92164)
cd workdir/plausible && cloc --json --fullpath \
  --not-match-d '(^|/)(deps|_build|node_modules|priv/static|\.git)' . \
  > ../../data/raw/plausible/cloc_total.json
cd workdir/plausible && cloc --json --fullpath \
  --not-match-d '(^|/)(node_modules|__snapshots__|dist|test|tests|test-utils|data)(/|$)' \
  --not-match-f '\.(test|spec)\.(ts|tsx|js|jsx)$' \
  lib extra/lib assets/js assets/css tracker/src tracker/installation_support \
  > ../../data/raw/plausible/cloc_app.json

# 2. Actual module graph (scan-verified: defmodule symbol table + alias/import/
#    use/require resolution + qualified-token scan; heredocs/strings/comments
#    stripped line-preservingly). Writes graph.json, sites.jsonl, file_edges.tsv,
#    file_owners.tsv.
python3.13 scripts/plausible_graph.py

# 3. Graph-health metrics (networkx 3.6.1): SCCs, fan/instability/attraction,
#    newman_q on the file graph under the module partition, surface proxies.
#    Writes graph_metrics.json.
python3.13 scripts/plausible_metrics.py

# 4. CCI. First derive the CCI map variant (protocol step 7: module-owned tests
#    count as module files): every lib/plausible/ or extra/lib/plausible/ glob
#    gains a test/plausible/ twin; exact files <stem>.ex also gain
#    test/plausible/<stem>_test.exs and test/plausible/<stem>/**; residual core
#    additionally catches test/**. Generator (inline, deterministic) wrote
#    data/raw/plausible/cci_map.json. Then:
python3.13 scripts/git_cci.py --repo workdir/plausible \
  --map data/raw/plausible/cci_map.json --pin-date 2026-07-17 \
  > data/raw/plausible/cci.json
# Sensitivity variant (named contexts only): delete "core" from the cci map's
# modules and module_precedence, rerun git_cci.py with the edited copy.
# Result: n50 0.24, n200 0.275, months12 0.2803.

# 5. Contract stability: two latest non-prerelease semver minors (v3.1.0, v3.2.0;
#    r*-date tags are deployment tags, skipped as non-semver)
git -C workdir/plausible worktree add ../plausible-v310 v3.1.0
git -C workdir/plausible worktree add ../plausible-v320 v3.2.0
# inline python: public surface = (defmodule, public def/defmacro name) over
# lib/ + extra/lib .ex files, heredocs stripped; retained/prev ->
# data/raw/plausible/contract_stability.json  (2111/2145 = 0.9841)
git -C workdir/plausible worktree remove ../plausible-v310
git -C workdir/plausible worktree remove ../plausible-v320

# 6. ISI sample: two-stage, 20 draws, seed 20260718; pair by site-count weight
#    (rng.choices), site uniform within pair (rng.choice); frame = sites.jsonl.
#    Inline python wrote data/raw/plausible/isi_sample_sites.json; every snippet
#    inspected at source line (sed -n '<l-3>,<l+3>p'); log: isi-sample.md.

# 7. String/runtime channels (counts -> channels.json)
cd workdir/plausible && rg -n "PubSub\.(broadcast|subscribe)|Endpoint\.broadcast|\.subscribe\(" lib extra/lib | wc -l   # 1
cd workdir/plausible && rg -n "Oban\.insert" lib extra/lib | wc -l                    # 10
cd workdir/plausible && rg -n "use Oban\.Worker" lib extra/lib | wc -l                # 24
cd workdir/plausible && rg -n '\{"[0-9*/ ]+ [0-9*/ ]+ [^"]*",' config/runtime.exs | wc -l  # 17 cron entries
# queues: base_queues (15) + cloud_queues (8) in config/runtime.exs:847-874 = 23
cd workdir/plausible && rg -n "\bon_ee\b|\bon_ce\b" lib extra/lib | wc -l             # 167
cd workdir/plausible && rg -n "Plausible\.ee\?|Plausible\.ce\?|ee\?\(\)|ce\?\(\)" lib extra/lib | wc -l  # 58
cd workdir/plausible && rg -n "\bapply\(" lib extra/lib | wc -l                       # 6
cd workdir/plausible && rg -n "Application\.(get_env|compile_env|fetch_env)" lib extra/lib | wc -l  # 94
cd workdir/plausible && rg -n --no-filename 'schema "' lib extra/lib | sed 's/.*schema "\([^"]*\)".*/\1/' | sort | uniq -c | sort -rn | head  # 2 shared sources
# cross_module_ecto_schema_ref_sites = 741 (tgt_is_schema in sites.jsonl)

# 8. Adoption evidence
grep -nE 'boundary|credo|dialyxir' workdir/plausible/mix.exs
grep -nE 'credo|dialyzer|format' workdir/plausible/.github/workflows/elixir.yml   # global ratchet, style/types only
ls workdir/plausible/.github/CODEOWNERS 2>/dev/null                                # absent
cd workdir/plausible && rg -il 'outbox|saga|compensat' lib extra/lib               # no hits
grep -nE 'paths' workdir/plausible/.github/workflows/tracker.yml                   # tracker path-scoped
sed -n '75,97p' workdir/plausible/.github/workflows/elixir.yml                     # paths-filter gates tracker build only
grep -nE 'opentelemetry|prom_ex|sentry' workdir/plausible/mix.exs
sed -n '1,60p' workdir/plausible/lib/plausible/prom_ex.ex
cd workdir/plausible && rg -n ":telemetry\.execute|telemetry_event" lib extra/lib | head  # context-prefixed events

# --- smell study eligibility gate (2026-12-05) ---
# Gates G-3 (table ownership) and G-4 (application shell), analysis/SMELL-RULEBOOKS.md Part 1.
# Read-only on the clone; run from the repository root.
git -C workdir/plausible rev-parse HEAD   # equals the sha in data/repos.csv
# Freshness of the kept schema dumps against the pinned commit and the migrations
git -C workdir/plausible log -1 --format='%cs'
git -C workdir/plausible log -3 --format='%h %cs %s' -- priv/repo/structure.sql
git -C workdir/plausible log -3 --format='%h %cs %s' -- priv/ingest_repo/structure.sql
ls workdir/plausible/priv/repo/migrations | tail -5
ls workdir/plausible/priv/ingest_repo/migrations | tail -3
python3.13 scripts/smells_gate_dotnet_elixir.py plausible   # writes data/raw/plausible/smells/gate.json

# --- smell study gate G-6, prospective-test preconditions (2026-12-05) ---
python3.13 scripts/smells_gate.py history plausible
# rerun 2026-12-05 after Amendments 1 to 4 of analysis/SMELL-RULEBOOKS.md: same gate and history commands as above

# rerun 2026-12-06 after Amendments 5 and 6 (analysis/SMELL-RULEBOOKS.md): same gate commands as above; output unchanged unless the amendment text says otherwise

# rerun 2026-12-07 under Amendment 8 (ownership chain)
python3.13 scripts/smells_gate_dotnet_elixir.py --selftest
python3.13 scripts/smells_gate_dotnet_elixir.py plausible
# 2026-12-07 frozen-based smell values (SC1, SC4, BE1, SC2), all corpus repositories in one run
# python3.13 scripts/smells_frozen.py

# rerun 2026-12-07 under Amendment 9 (ownership chain readings)
python3.13 scripts/smells_gate_dotnet_elixir.py --selftest
python3.13 scripts/smells_gate_dotnet_elixir.py plausible

# 2026-12-07 data-family extractor (I5)
python3.13 scripts/smells_data_dotnet_elixir.py --selftest
# mutation check on a copy outside the repository (<scratch> is a temporary directory); only the injected sites are compared
python3.13 scripts/smells_data_dotnet_elixir.py --mutate workdir/plausible <scratch>/mut_plausible
python3.13 scripts/smells_data_dotnet_elixir.py plausible
# 2026-12-13 data-family rates from data.json and gate.json
# python3.13 scripts/smells_data.py data/raw/plausible/smells data/raw/plausible/graph.json
# 2026-12-13 symbol graph (I2): BE1 symbol reading and EV3
python3.13 scripts/smells_symbols_py_dotnet_elixir.py --selftest
# mutation check on a copy outside the repository (<scratch> is a temporary directory); only the injected items are compared
python3.13 scripts/smells_symbols_py_dotnet_elixir.py --mutate workdir/plausible <scratch>/i2mut_plausible
python3.13 scripts/smells_symbols_py_dotnet_elixir.py plausible
# 2026-12-13 uniform BE1 (symbol reading) and EV3 values, rulebook Amendment 11; all repositories in one run
# python3.13 scripts/smells_symbols.py
