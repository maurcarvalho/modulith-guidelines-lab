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
