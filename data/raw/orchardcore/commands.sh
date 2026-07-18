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
