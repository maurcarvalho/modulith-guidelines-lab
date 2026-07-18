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
