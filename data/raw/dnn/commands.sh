#!/usr/bin/env bash
# Repo: dnnsoftware/Dnn.Platform
# Clone URL: https://github.com/dnnsoftware/Dnn.Platform.git
# Pinned SHA: cd16387d02cbb224fd187f68efa034b352b09c8d
# Clone date: 2026-07-17
# Phase: 2 SCREENING (blind rule: no Study B metrics computed)
# Execute from the lab root. Tools: git 2.x, cloc 2.10, python3.

# Clone (full history, no old blobs)
git clone --filter=blob:none https://github.com/dnnsoftware/Dnn.Platform.git workdir/dnn

# Pin + history gate
cd workdir/dnn
git rev-parse HEAD                                            # cd16387d02cbb224fd187f68efa034b352b09c8d
git log --reverse --format='%ad' --date=short | head -1       # 2013-08-13 (first commit; project pre-dates GitHub import)
git log -1 --format='%ad' --date=short                        # 2026-07-14 -> 12.9 years
git rev-list --count HEAD                                     # 20972 commits total

# Activity gate (24 months, non-merge, bot-excluded per Amendment 2 + audit)
git log --no-merges --since=2024-07-17 --oneline | wc -l      # 1672
git log --no-merges --since=2024-07-17 --format='%an <%ae>' | sort | uniq -c | sort -rn | head -25
# bots: dependabot[bot] 178, github-actions[bot] 31, DNN Platform CI Bot 14
# 1672 - 178 - 31 - 14 = 1449 >= 200 PASS

# Merge convention
git log --since=2024-07-17 --oneline | wc -l                  # 2172
git log --merges --since=2024-07-17 --oneline | wc -l         # 500 (23% merge density)
git log --no-merges --since=2024-07-17 --format='%s' | grep -cE '\(#[0-9]+\)$'  # 44 squash-suffixed of 1672
# -> merge-commit

# Ground truth (.dnn manifests)
find . -name "*.dnn" -not -path "./.git/*" | wc -l            # 59
find . -name '*.dnn' ! -path './.git/*' ! -path '*Components*' \
  ! -path '*JavaScript Libraries*' ! -path './Build/*' | sort # 36 first-party
find . -name "*.csproj" -not -path "./.git/*" | wc -l         # 79
grep -c ProjectReference $(find . -name "*.csproj") | awk -F: '{s+=$2} END {print s}'  # 72

# Size gate (cloc 2.10, canonical exclusion list, see data/module-maps/dnn.md)
EXCL='(^|/)(\.git|node_modules|obj|bin|packages|Packages)(/|$)|JavaScript Libraries|DNN Platform/Components/|Website/Resources/Shared/components|Website/Resources/Shared/scripts/jquery'
# loc_total (repo minus vendored):
cloc --json --quiet --timeout 60 --fullpath --not-match-d "$EXCL" .   # SUM.code = 722764
# loc_application (additionally minus tests, build tooling; source languages only):
cloc --json --quiet --timeout 60 --fullpath \
  --not-match-d "$EXCL"'|(^|/)[Tt]ests?(/|$)|\.Tests(/|$)|Test\.Utilities|(^|/)Build(/|$)' \
  --include-lang='C#,JavaScript,JSX,TypeScript,Visual Basic .NET,CSS,LESS,SCSS,HTML,ASP.NET,Razor,SQL,XSLT' . \
  # SUM.code = 555167 (C# 322378, JS 96633, JSX 56118, CSS 22666, LESS 21770, VB 9950, TS 8203, ASP.NET 7740, SCSS 4173, SQL 3011, HTML 1551, Razor 686, XSLT 288)

# Module-map coverage (file counts, source extensions, exclusions applied)
# named modules dirs -> 3000 files; residual core dirs -> 3056 files; coverage 3000/6056 = 0.495
# (find over the glob roots in data/module-maps/dnn.json with
#  \( -name '*.cs' -o ... -o -name '*.sql' \) ! -path '*node_modules*' ! -path '*/obj/*'
#  ! -path '*/bin/*' ! -path '*Tests*' ! -path '*/Samples/*' ! -name '*.designer.cs' ! -name '*.Designer.cs')

# Monolith / CI evidence
head -40 azure-pipelines.yml                                  # single Cake BuildAll pipeline
grep -nE 'name:|run:' .github/workflows/ci.yml | head -30     # "Build and Validate": whole-solution build + unit tests on every PR
grep -n 'Website' DNN_Platform.build | head -3                # build assembles single Website deployable

# ============================================================
# HELD-OUT REPLICATION, FULL EVALUATION (2026-11-18)
# analysis/EXTENSION-PLAN.md E1; agents/EVALUATION-PROTOCOL.md unchanged.
# Repo: https://github.com/dnnsoftware/Dnn.Platform.git
# Pinned SHA: cd16387d02cbb224fd187f68efa034b352b09c8d (clone date 2026-07-17)
# Frozen map consumed as-is: data/module-maps/dnn.json (31 named modules + residual dnn-core)
# Run from the lab root. Tools: git 2.50.1, cloc 2.06 (screening logged 2.10; totals identical), python3.13 + networkx 3.6.1, python3 (stdlib)
# No build: the dotnet SDK is not installed; no architecture-test project exists to run.
# ============================================================

# --- SHA re-verification ---
git -C workdir/dnn rev-parse HEAD       # cd16387d02cbb224fd187f68efa034b352b09c8d

# --- LOC (screening invocations re-run, JSON persisted) ---
cd workdir/dnn
EXCL='(^|/)(\.git|node_modules|obj|bin|packages|Packages)(/|$)|JavaScript Libraries|DNN Platform/Components/|Website/Resources/Shared/components|Website/Resources/Shared/scripts/jquery'
cloc --json --quiet --timeout 60 --fullpath --not-match-d "$EXCL" . > ../../data/raw/dnn/cloc_total.json   # SUM 722764
cloc --json --quiet --timeout 60 --fullpath \
  --not-match-d "$EXCL"'|(^|/)[Tt]ests?(/|$)|\.Tests(/|$)|Test\.Utilities|(^|/)Build(/|$)' \
  --include-lang='C#,JavaScript,JSX,TypeScript,Visual Basic .NET,CSS,LESS,SCSS,HTML,ASP.NET,Razor,SQL,XSLT' . \
  > ../../data/raw/dnn/cloc_app.json                                                                        # SUM 555167
cd ../..

# --- Declared + actual graph, graph-health metrics, surface, ISI draw (seed 20261118) ---
# Declared: csproj ProjectReference collapsed through the frozen map (7 named-module edges)
#   + .dnn managedPackage deps on sibling packages (1, duplicates a csproj edge).
# Actual: C# source scan, comments/strings stripped, type-ownership resolution; a using
#   directive alone is never an edge. 479 named-to-named sites over 3 module pairs.
# Instrument fix before any value was recorded: using-alias names now resolve to the alias
#   target (first run mis-attributed `using Constants = <own type>;` files); full re-run.
# Outputs: data/raw/dnn/graph.json, cross_module_sites.json, type_owners.json
python3.13 scripts/dnn_graph.py
# named graph: edges_declared 7, edges_actual 3, violations 0, declared_unused 4, cycles 0,
#   median fan 0/0, instability_mean 0.6 (5 modules), newman_q 0.6062, attraction 0.0645,
#   complexity_concentration 14.3807, api_boundary_ratio 1.0
# with residual: 39 declared, 33 actual, 0 violations, newman_q 0.1603, attraction 0.9375

# --- Runtime-coupling channels (counts only; data/raw/dnn/channels.json) ---
python3 scripts/dnn_channels.py

# --- CCI (Amendment 2 pattern + screening service account "DNN Platform CI Bot") ---
BOTS='\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|DNN Platform CI Bot|noreply@dnncommunity\.org'
python3 scripts/git_cci.py --repo workdir/dnn --map data/module-maps/dnn.json \
  --pin-date 2026-07-17 --apply-excludes --exclude-authors "$BOTS" > data/raw/dnn/cci.json
# n50 0.28, n200 0.255, months12 0.2685 (406 commits); 598 bot commits excluded;
# PR-linkage share 0.0 / 0.045 / 0.032 -> per-PR CCI n/c no-pr-linkage (merge-commit convention)
# Variant with the residual core as a module (reported in metrics.json, not canonical):
python3 -c "
import json
m=json.load(open('data/module-maps/dnn.json'))
m['modules'][m['residual']]=m['residual_globs']
json.dump(m,open('data/raw/dnn/cci_map_with_residual.json','w'),indent=1)"
python3 scripts/git_cci.py --repo workdir/dnn --map data/raw/dnn/cci_map_with_residual.json \
  --pin-date 2026-07-17 --apply-excludes --exclude-authors "$BOTS" > data/raw/dnn/cci_with_residual.json
# n50 0.24, n200 0.23, months12 0.2218 (717 commits)

# --- Contract stability (two latest repo-global minor tags; prereleases and patches skipped) ---
git -C workdir/dnn tag -l | grep -E '^v?[0-9]+\.[0-9]+\.[0-9]+$' | sort -V | tail -12   # ... v10.2.0 ... v10.3.0 v10.3.1 v10.3.2
python3 scripts/dnn_contract_stability.py v10.2.0 v10.3.0   # 929 / 930 = 0.9989 (fetches the tags' missing blobs from origin)

# --- ISI: 20 sites = isi_draw in data/raw/dnn/graph.json (seed 20261118, two-stage weighted);
#     classified per analysis/ISI_Classification_Rulebook.md incl. Section 4 convention;
#     log in data/raw/dnn/isi-sample.md: contract 18, model 2 -> 0.90; verified_share 0.0

# --- Study A adoption evidence (data/raw/dnn/adoption.json) ---
cd workdir/dnn
ls .github/workflows/ ; ls .github/CODEOWNERS CODEOWNERS                    # 6 workflows; no CODEOWNERS
grep -n "pull_request\|run:" .github/workflows/ci.yml | head                # Cake build + unit tests on every PR, no path filters
grep -rli "opentelemetry\|prometheus\|App\.Metrics\|statsd" --include='*.csproj' --include='*.props' --include='packages.config' . | grep -v node_modules   # no matches
grep -rliE "outbox|saga|compensat" --include='*.cs' "DNN Platform" Dnn.AdminExperience | grep -v Tests   # 1 unrelated hit
find "DNN Platform/Modules" "DNN Platform/Providers" "DNN Platform/Connectors" "DNN Platform/Admin Modules" Dnn.AdminExperience "DNN Platform/Dnn.AuthServices.Jwt" \
  -name "*.SqlDataProvider" | grep -v node_modules | awk -F/ '{print $2"/"$3}' | sort | uniq -c   # module-owned SQL scripts in 9 named modules
grep -rniE "NetArchTest|ArchUnit" --include='*.csproj' --include='*.props' .   # no matches
find . -name ".editorconfig" -not -path "*/node_modules/*"                  # root + tests + 2 frontend packages
cd ../..
