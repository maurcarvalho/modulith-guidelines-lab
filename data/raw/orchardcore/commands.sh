# Repo: OrchardCMS/OrchardCore
# Clone URL: https://github.com/OrchardCMS/OrchardCore.git
# Pinned SHA: 6b7e61a9c552f1e16147d6df13bd2ad360ca5b22
# Clone date: 2026-07-17
# Phase: SCREENING (Phase 2, blind rule in force: no Study B metrics computed)
# Evaluator: dotnet-modularity-evaluator; run from lab root
# Tools: git 2.x, cloc 2.10, python3 (stdlib)

# --- Clone + pin ---
git clone --filter=blob:none https://github.com/OrchardCMS/OrchardCore.git workdir/orchardcore
cd workdir/orchardcore
git rev-parse HEAD                              # 6b7e61a9c552f1e16147d6df13bd2ad360ca5b22
git log --reverse --format=%ci | head -1        # 2014-11-19 (first commit)
git log -1 --format=%ci                         # 2026-07-17 (HEAD)

# --- Gate (b): activity, 24 months, non-merge, bot-excluded (Amendment 2) ---
git log --no-merges --since="2026-07-17 -24 months" --oneline | wc -l   # 1770 total non-merge
git log --no-merges --since="2026-07-17 -24 months" --format='%an <%ae>' \
  | grep -Ecv '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot'          # 1299
# per-repo service-account audit found GitHub Copilot coding agent (198982749+Copilot@users.noreply.github.com, 36 commits)
git log --no-merges --since="2026-07-17 -24 months" --format='%an <%ae>' \
  | grep -Ecv '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|Copilot'  # 1263
git log --no-merges --since="2026-07-17 -24 months" --format='%an|%ae' | sort | uniq -c | sort -rn | head -30  # author audit

# --- Merge convention ---
git log --merges    --since="2026-07-17 -6 months" --oneline | wc -l    # 3
git log --no-merges --since="2026-07-17 -6 months" --oneline | wc -l    # 530
git log --no-merges -200 --format=%s | grep -Ec '\(#[0-9]+\)$'          # 193/200 -> squash

# --- Gate (d): LOC (cloc 2.10, canonical exclusion list, see module map) ---
# loc_total: repo-wide minus vendored/generated (wwwroot = compiled output + vendored libs)
cloc --json --quiet --fullpath \
  --not-match-d '(node_modules|/wwwroot/|/bin/|/obj/|\.git)' \
  --not-match-f '\.min\.(js|css)$' . > ../../data/raw/orchardcore/cloc_total.json   # SUM 448339
# loc_application: src/ only, plus Localization excluded; application LOC = sum of source
# languages (C#, Razor, JavaScript, TypeScript, SCSS, CSS, LESS, HTML, liquid, Pug) = 325263;
# JSON/Markdown/SVG/MSBuild/XML/YAML data excluded from the application number
cloc --json --quiet --fullpath \
  --not-match-d '(node_modules|/wwwroot/|/bin/|/obj/|\.git|/Localization/)' \
  --not-match-f '\.min\.(js|css)$' src > ../../data/raw/orchardcore/cloc_app.json

# --- Gate (e): module map (frozen; see data/module-maps/orchardcore.{md,json}) ---
find src/OrchardCore.Modules -maxdepth 2 -name Manifest.cs | wc -l      # 95 (one per module dir)
ls src/OrchardCore.Modules | grep -v 'Directory.Build' | wc -l          # 95 module dirs
ls src/OrchardCore | wc -l                                              # 104 entries (102 platform project dirs)
grep -h "Dependencies" src/OrchardCore.Modules/*/Manifest.cs | wc -l    # 126 feature-dependency declarations
# module-to-module csproj references (declared graph is manifest-level, not project-level):
grep -h "ProjectReference" src/OrchardCore.Modules/*/*.csproj \
  | grep -o 'Include="[^"]*"' | grep -c "OrchardCore.Modules"           # 0

# --- Stratification facts ---
# boundary enforcement evidence:
grep -ril "netarchtest\|archunit" test/ src/ Directory.Packages.props   # (no matches -> no arch-test tool)
head -60 .github/workflows/pr_ci.yml                                    # dotnet build blocks PRs (TreatWarningsAsErrors)
head -30 Dockerfile                                                     # single deployable: OrchardCore.Cms.Web

# ============================================================
# Phase 3 FULL EVALUATION (2026-07-18)
# Evaluator: dotnet-modularity-evaluator; run from lab root
# Tools: git 2.50.1, cloc 2.10, python3.13 + networkx 3.6.1, python3 (stdlib)
# ============================================================

# --- SHA re-verification ---
git -C workdir/orchardcore rev-parse HEAD       # 6b7e61a9c552f1e16147d6df13bd2ad360ca5b22

# --- LOC (canonical; refreshes the stale screening cloc_total.json) ---
cd workdir/orchardcore
cloc --json --quiet --fullpath \
  --not-match-d '(node_modules|/wwwroot/|/bin/|/obj/|\.git)' \
  --not-match-f '\.min\.(js|css)$' . > ../../data/raw/orchardcore/cloc_total.json  # SUM 448339
cd ../..
# loc_application = 325263 from cloc_app.json (screening invocation, unchanged):
# source languages C#/Razor/JS/TS/SCSS/CSS/LESS/HTML/liquid/Pug only

# --- Declared + actual graph, module metrics, ISI sample (seed 42) ---
# Declared: Manifest.cs Feature Dependencies (185 declarations, 178 feature ids,
#   104 module-level edges). Actual: csproj ProjectReferences (compiler-exact,
#   396 module edges) UNION using-directive scan with namespace-ownership +
#   type-level disambiguation (456 module edges); union 520 edges.
# Outputs: data/raw/orchardcore/graph.json, cross_module_sites.json
python3.13 scripts/orchardcore_graph.py

# --- CCI (Amendment 2 bot pattern + Copilot coding agent service account) ---
python3 scripts/git_cci.py --repo workdir/orchardcore \
  --map data/module-maps/orchardcore.json --pin-date 2026-07-17 --apply-excludes \
  --exclude-authors '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|198982749\+Copilot@' \
  > data/raw/orchardcore/cci.json
# n50 0.42, n200 0.375, months12 0.3471; 545 bot commits excluded; squash (PR linkage 0.98)

# --- Per-PR aggregated CCI (squash convention, sensitivity variant) ---
python3 scripts/orchardcore_cci_per_pr.py       # per_pr n50 0.40, n200 0.37, 12mo 0.3441

# --- Contract stability (v2.2.0 vs v3.0.0; crosses a major boundary, see note) ---
python3 scripts/orchardcore_contract_stability.py  # modules 0.9471, platform 0.9931

# --- Study A adoption evidence ---
cd workdir/orchardcore
ls .github/workflows/                            # 17 workflows; pr_ci.yml = blocking build+test
head -50 .github/workflows/pr_ci.yml             # dotnet build TreatWarningsAsErrors blocks PRs
grep -n "paths" .github/workflows/*.yml          # paths-ignore only on docs/assets jobs -> whole-repo CI
ls .github/CODEOWNERS CODEOWNERS                 # no CODEOWNERS
grep -n "Analyzer\|TreatWarnings" Directory.Build.props   # StyleCop repo-wide, no per-module budgets
grep -ril "opentelemetry" src Directory.Packages.props    # no matches -> observability none
grep -ril "prometheus\|app.metrics" src Directory.Packages.props   # no matches
grep -rniE "outbox|saga|compensat" src --include="*.cs" -l         # no matches -> no compensation logic
grep -rl ": DataMigration" src/OrchardCore.Modules --include="*.cs" | cut -d/ -f3 | sort -u | wc -l  # 45 modules own migrations
grep -rn "\[RequireFeatures" src --include="*.cs" | wc -l          # 175
grep -rhoE 'InternalsVisibleTo\("?[^")]*' src --include="*.cs" --include="*.csproj" | sort | uniq -c  # 10 total, 0 cross-module
find src/OrchardCore.Modules -name "*.recipe.json" | wc -l         # 10
cd ../..
# feature-id string-literal channel (254 cross-module sites): inline python over
# module .cs files matching manifest feature ids of OTHER modules (documented in
# metrics.json string_reference_channels; same fnmatch scope as the frozen map)

# --- Contract stability tag inspection ---
git -C workdir/orchardcore tag -l | tail -15     # ... v2.2.0 v2.2.1 v3.0.0 v3.0.1

# --- smell study eligibility gate (2026-12-05) ---
# Gates G-3 (table ownership) and G-4 (application shell), analysis/SMELL-RULEBOOKS.md Part 1.
# Read-only on the clone; run from the repository root. No dotnet SDK: source is parsed with python3.13.
git -C workdir/orchardcore rev-parse HEAD   # equals the sha in data/repos.csv
git -C workdir/orchardcore ls-files src/OrchardCore.Cms.Web src/OrchardCore.Mvc.Web src/OrchardCore.AspireHost   # host projects
python3.13 scripts/smells_gate_dotnet_elixir.py orchardcore   # writes data/raw/orchardcore/smells/gate.json

# --- smell study gate G-6, prospective-test preconditions (2026-12-05) ---
python3.13 scripts/smells_gate.py history orchardcore
# rerun 2026-12-05 after Amendments 1 to 4 of analysis/SMELL-RULEBOOKS.md: same gate and history commands as above

# rerun 2026-12-06 after Amendments 5 and 6 (analysis/SMELL-RULEBOOKS.md): same gate commands as above; output unchanged unless the amendment text says otherwise

# rerun 2026-12-07 under Amendment 8 (ownership chain)
python3.13 scripts/smells_gate_dotnet_elixir.py --selftest
python3.13 scripts/smells_gate_dotnet_elixir.py orchardcore
# 2026-12-07 frozen-based smell values (SC1, SC4, BE1, SC2), all corpus repositories in one run
# python3.13 scripts/smells_frozen.py

# rerun 2026-12-07 under Amendment 9 (ownership chain readings)
python3.13 scripts/smells_gate_dotnet_elixir.py --selftest
python3.13 scripts/smells_gate_dotnet_elixir.py orchardcore

# 2026-12-07 data-family extractor (I5)
python3.13 scripts/smells_data_dotnet_elixir.py --selftest
# mutation check on a copy outside the repository (<scratch> is a temporary directory); only the injected sites are compared
python3.13 scripts/smells_data_dotnet_elixir.py --mutate workdir/orchardcore <scratch>/mut_orchardcore
python3.13 scripts/smells_data_dotnet_elixir.py orchardcore
# 2026-12-13 data-family rates from data.json and gate.json
# python3.13 scripts/smells_data.py data/raw/orchardcore/smells data/raw/orchardcore/graph.json
# 2026-12-13 symbol graph (I2): BE1 symbol reading and EV3
# (selftest and the C# mutation check ran on the calibration reference, see data/raw/modular-monolith-with-ddd/commands.sh)
python3.13 scripts/smells_symbols_py_dotnet_elixir.py orchardcore
# 2026-12-13 uniform BE1 (symbol reading) and EV3 values, rulebook Amendment 11; all repositories in one run
# python3.13 scripts/smells_symbols.py
