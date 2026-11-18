#!/usr/bin/env bash
# Repo: nopSolutions/nopCommerce
# Clone URL: https://github.com/nopSolutions/nopCommerce.git
# Pinned SHA: 08720d3f05c16e3636d0bac5b526a18d77b971fb
# Clone date: 2026-07-17
# Phase: SCREENING (blind: no Study B metrics). Execute from lab root.
# Tools: git 2.x, cloc 2.10, python3 (stdlib json only)

# --- Clone (full history, no old blobs) ---
git clone --filter=blob:none https://github.com/nopSolutions/nopCommerce.git workdir/nopcommerce
cd workdir/nopcommerce
git rev-parse HEAD                                        # 08720d3f05c16e3636d0bac5b526a18d77b971fb

# --- Gate a: history depth ---
git log --reverse --format='%ad' --date=short | head -1   # 2010-07-06 (first commit)
git log -1 --format='%ad' --date=short                    # 2026-07-10 (HEAD) -> 16.0 years

# --- Gate b: activity (24 months, non-merge, bot-excluded per Amendment 2) ---
git log --no-merges --since="2024-07-17" --oneline | wc -l                             # 842
git log --no-merges --since="2024-07-17" --format='%an' \
  | grep -vEi '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot' | wc -l  # 842 (0 bot commits)
git log --format='%an' | sort -u                          # full-history service-account audit: no bot accounts

# --- Gate c: monolith criterion (evidence) ---
grep -n "Nop.Web" Dockerfile                              # dotnet publish Nop.Web.csproj; ENTRYPOINT Nop.Web.dll
grep -n "OutputPath" src/Plugins/Nop.Plugin.Payments.Manual/Nop.Plugin.Payments.Manual.csproj
                                                          # plugin output -> src/Presentation/Nop.Web/Plugins/<SystemName>

# --- Gate d: LOC (cloc 2.10, canonical exclusion list = data/module-maps/nopcommerce.json "exclude") ---
# loc_total: repo minus vendored/generated
cloc . --json --quiet --timeout=0 --fullpath \
  --not-match-d '(wwwroot/lib|wwwroot/lib_npm|node_modules|/bin/|/obj/|\.git)' \
  --exclude-ext=lock --out=cloc_total.json                # SUM.code = 449662  -> data/raw/nopcommerce/cloc_total.json
# loc_application: src/ only, minus Tests + App_Data (locales/browscap) + vendored;
# counted languages: C#, Razor, JavaScript, CSS, HTML (source only; JSON/XML/SQL/MSBuild/Text excluded as data/build)
cloc src --json --quiet --timeout=0 --fullpath \
  --not-match-d '(wwwroot/lib|wwwroot/lib_npm|node_modules|/bin/|/obj/|src/Tests|App_Data)' \
  --exclude-ext=lock --out=cloc_app.json                  # C# 205346 + Razor 81179 + CSS 19643 + JS 2942 + HTML 48 = 309158

# --- Gate e: module map (explicit-config: plugin projects + plugin.json manifests) ---
ls -d src/Plugins/*/ | wc -l                              # 32 plugin directories
ls src/Plugins/*/plugin.json | wc -l                      # 32 manifests (1:1, verified by diff of the two sorted lists)
grep -c ProjectReference src/Plugins/*/*.csproj           # 1 declared reference per plugin (all -> Nop.Web.csproj)
# module_map_coverage: source files (.cs/.cshtml/.js/.css, after exclusions) per scope
find src/Plugins      -type f \( -name '*.cs' -o -name '*.cshtml' -o -name '*.js' -o -name '*.css' \) \
  -not -path '*/bin/*' -not -path '*/obj/*' -not -path '*node_modules/*' | wc -l        # 1122
find src/Libraries    -type f \( -name '*.cs' -o -name '*.cshtml' -o -name '*.js' -o -name '*.css' \) \
  -not -path '*/bin/*' -not -path '*/obj/*' | wc -l                                     # 1157
find src/Presentation -type f \( -name '*.cs' -o -name '*.cshtml' -o -name '*.js' -o -name '*.css' \) \
  -not -path '*/bin/*' -not -path '*/obj/*' -not -path '*wwwroot/lib/*' \
  -not -path '*wwwroot/lib_npm/*' -not -path '*node_modules/*' -not -path '*App_Data*' | wc -l  # 2201
# coverage = 1122 / (1122 + 1157 + 2201) = 0.2504

# --- Merge convention ---
git log --since="2024-07-17" --merges --oneline | wc -l   # 440 merges (subjects: "Merge branch '...' into develop")
git log --no-merges -200 --format='%s' | grep -cE '\(#[0-9]+\)$'   # 3/200 squash-style suffixes -> merge-commit

# --- Stratification facts (Study A pointers) ---
cat .github/workflows/dotnet.yml                          # dotnet restore/build/test on push+PR to develop (blocking build)
head -20 src/Plugins/Nop.Plugin.Payments.PayPalCommerce/plugin.json   # manifest fields

# =====================================================================
# HELD-OUT REPLICATION, full evaluation (analysis/EXTENSION-PLAN.md E1)
# Repo: nopSolutions/nopCommerce
# Clone URL: https://github.com/nopSolutions/nopCommerce.git
# Pinned SHA: 08720d3f05c16e3636d0bac5b526a18d77b971fb
# Clone date: 2026-11-18 (fresh clone of the screening SHA; map frozen 2026-07-17)
# Execute from the lab root. Tools: git 2.50.1, cloc 2.10, python3 3.9.4 (stdlib only)
# =====================================================================

# --- Clone: full history, no old blobs; check out the pinned SHA ---
git clone --filter=blob:none https://github.com/nopSolutions/nopCommerce.git workdir/nopcommerce
git -C workdir/nopcommerce checkout --detach 08720d3f05c16e3636d0bac5b526a18d77b971fb
git -C workdir/nopcommerce rev-parse HEAD                 # 08720d3f05c16e3636d0bac5b526a18d77b971fb

# --- LOC (canonical screening invocation re-run; screening left cloc_app.json empty) ---
(cd workdir/nopcommerce && cloc src --json --quiet --timeout=0 --fullpath \
  --not-match-d '(wwwroot/lib|wwwroot/lib_npm|node_modules|/bin/|/obj/|src/Tests|App_Data)' \
  --exclude-ext=lock --out=../../data/raw/nopcommerce/cloc_app.json)
  # C# 205346 + Razor 81179 + CSS 19643 + JS 2942 + HTML 48 = 309158 (loc_application)
(cd workdir/nopcommerce && cloc . --json --quiet --timeout=0 --fullpath \
  --not-match-d '(wwwroot/lib|wwwroot/lib_npm|node_modules|/bin/|/obj/|\.git)' \
  --exclude-ext=lock --out=../../data/raw/nopcommerce/cloc_total_recheck.json)   # SUM.code = 449662 (loc_total)

# --- CCI (Amendment 2 standard bot pattern; screening found no service accounts) ---
python3 scripts/git_cci.py --repo workdir/nopcommerce --map data/module-maps/nopcommerce.json \
  --pin-date 2026-07-17 --apply-excludes \
  --exclude-authors '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot' \
  > data/raw/nopcommerce/cci.json
# n50 0.10 (5/50), n200 0.115 (23/200), months12 0.1148 (41/357); 0 bot commits excluded;
# merge-commit convention, PR linkage 0.06 at n50 -> per-PR CCI n/c no-pr-linkage

# --- Declared + actual graph, graph health, public surface, runtime channels, ISI draw (seed 20261118) ---
python3 scripts/nopcommerce_graph.py --selftest            # selftest ok
python3 scripts/nopcommerce_graph.py workdir/nopcommerce data/module-maps/nopcommerce.json data/raw/nopcommerce
# -> graph.json, cross_module_sites.json, isi_candidates.json
# declared 32 (csproj ProjectReference: 17 -> Nop.Web, 15 -> Nop.Web.Framework; plugin.json DependsOn: 0)
# actual 32, violations 0, unused 0, cycles 0; median fan-in 0 / fan-out 1; instability 0.9697;
# dependency attraction 0.9697 (core 32/33); newman_q 0.148 (named-only 0.8938);
# complexity concentration 23.4055 (named-only 6.3762); api boundary 2214/2214 public = 1.0;
# sites: 2214 (1998 .cs, 216 .cshtml); channels in graph.json string_reference_channels

# --- Contract stability (two latest minor release lines: 4.90 -> 5.00) ---
git -C workdir/nopcommerce tag --sort=-creatordate | head -30
git clone --quiet --depth 1 --branch release-4.90.0 https://github.com/nopSolutions/nopCommerce.git workdir/nopcommerce-tags/release-4.90.0   # e7a52b9199f9c7651839e92826df47f668f3c767
git clone --quiet --depth 1 --branch release-5.00.0 https://github.com/nopSolutions/nopCommerce.git workdir/nopcommerce-tags/release-5.00.0   # fbdbe18d43b42b7e269f7118cfc9533349ed2dc0
python3 scripts/nopcommerce_contract_stability.py workdir/nopcommerce-tags/release-4.90.0 \
  workdir/nopcommerce-tags/release-5.00.0 data/module-maps/nopcommerce.json release-4.90.0 release-5.00.0 \
  > data/raw/nopcommerce/contract_stability.json
# all map modules 3331/3518 = 0.9468; named only 866/874 = 0.9908; core only 2465/2644 = 0.9323

# --- Study A evidence (-> adoption.json), run inside workdir/nopcommerce ---
cat .github/workflows/dotnet.yml                           # restore + build + test on push/PR to develop
find . -iname CODEOWNERS -not -path './.git/*'             # none
grep -rliE 'NetArchTest|ArchUnitNET' src --include='*.cs' --include='*.csproj'          # none
grep -rliE 'OpenTelemetry|prometheus|App\.Metrics|StatsD|ApplicationInsights' src \
  --include='*.csproj' --include='*.cs' --include='*.props'                              # none
grep -rlE ':\s*(Migration|AutoReversingMigration|ForwardOnlyMigration)\b|\[NopMigration' src/Plugins \
  --include='*.cs' | cut -d/ -f3 | sort -u | wc -l         # 19 plugins with own migrations
grep -rlE 'class \w+ : (BaseEntity|.*\bBaseEntity\b)' src/Plugins --include='*.cs' | cut -d/ -f3 | sort -u | wc -l   # 13
grep -rliE 'outbox|saga|compensat' src/Libraries src/Presentation src/Plugins --include='*.cs'   # none
grep -rn 'InternalsVisibleTo' src --include='*.cs' --include='*.csproj'                  # none

# --- ISI: 20 drawn sites (isi_candidates.json) read in context and classified with the
# decision tree of analysis/ISI_Classification_Rulebook.md incl. section 4 -> isi-sample.md
# contract 18, model 2, functional 0, intrusive 0 -> 0.90; verified_share 0.0
# metrics.json assembled from graph.json, cci.json, contract_stability.json, cloc_*.json, isi-sample.md
