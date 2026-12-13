#!/usr/bin/env bash
# Reproduction script — fullstackhero/dotnet-starter-kit
# URL: https://github.com/fullstackhero/dotnet-starter-kit.git
# SHA: 6f381db433dbf317f5a1bdf993df3ffbc99768af
# Clone date: 2026-07-17
# Run from the lab root. Tool versions: scripts/ENVIRONMENT.md
# (git 2.50.1 Apple Git-155, python3.13 3.13.0, cloc 2.10, rg 14.1.1, networkx 3.6.1).
# NOTE: no dotnet SDK on the measurement machine; the repo's NetArchTest-style
# architecture test suite (src/Tests/Architecture.Tests) was NOT executed.

set -euo pipefail

# --- clone + pin ------------------------------------------------------------
mkdir -p workdir
git clone --filter=blob:none https://github.com/fullstackhero/dotnet-starter-kit.git workdir/dotnet-starter-kit
git -C workdir/dotnet-starter-kit checkout 6f381db433dbf317f5a1bdf993df3ffbc99768af
git -C workdir/dotnet-starter-kit rev-parse HEAD

# --- LOC --------------------------------------------------------------------
# loc_total: repo-wide minus build artifacts/vendored
cloc --json --fullpath --not-match-d '(^|/)(bin|obj|node_modules|dist|build|\.git)(/|$)' \
  workdir/dotnet-starter-kit                          # -> SUM 175443
# loc_application: backend src + SPA clients + CLI, excluding tests and EF migrations
( cd workdir/dotnet-starter-kit && \
  cloc --json --fullpath \
    --not-match-d '(^|/)(bin|obj|node_modules|dist|build|\.git|Migrations|src/Tests)(/|$)' \
    src clients/admin/src clients/dashboard/src src/Tools )
#   -> C# 55617, TypeScript 50228, CSS 2004 (loc_application = 107849)
# verification of exclusions:
( cd workdir/dotnet-starter-kit && cloc --json src/Tests )                              # C# 32476 (excluded)
( cd workdir/dotnet-starter-kit && cloc --json src/Host/FSH.Starter.Migrations.PostgreSQL ) # C# 17039 (excluded)

# --- declared graph (csproj ProjectReference) -------------------------------
( cd workdir/dotnet-starter-kit && \
  for f in $(find src/Modules -name "*.csproj"); do echo "=== $f"; \
    grep -o 'ProjectReference Include="[^"]*"' "$f"; done )

# --- declared + actual graph, metrics, ISI sample (seed 42) -----------------
python3.13 scripts/dotnet_starterkit_graph.py   # -> data/raw/dotnet-starter-kit/graph.json

# --- CCI (windows N=50, N=200, 12 months; module-owned tests count) ---------
# --no-renames required: content-based rename detection triggers blob fetches
# that fail on this promisor remote (first run aborted at commit 726/2038).
python3.13 scripts/dotnet_starterkit_cci.py     # -> data/raw/dotnet-starter-kit/cci.json

# --- merge convention -------------------------------------------------------
git -C workdir/dotnet-starter-kit rev-list --no-merges --count HEAD              # 2038
git -C workdir/dotnet-starter-kit log --merges --oneline | wc -l                 # 526
git -C workdir/dotnet-starter-kit log --merges --since="12 months ago" --oneline | wc -l    # 102
git -C workdir/dotnet-starter-kit log --no-merges --since="12 months ago" --oneline | wc -l # 782
git -C workdir/dotnet-starter-kit log --no-merges --format='%s' -300 | grep -Ec '[(]#[0-9]+[)][[:space:]]*$'  # 20 -> mixed

# --- contract stability (n/c) -----------------------------------------------
git -C workdir/dotnet-starter-kit tag --sort=-creatordate
# 10.0.0 (2026-06-20) is the ONLY non-prerelease tag of the rewritten codebase;
# the previous release tag 1.1.0 (2023-07-18) predates the src/Modules
# architecture entirely -> contract_stability {"nc": "no-release-tags"}
git -C workdir/dotnet-starter-kit ls-tree -d --name-only 1.1.0 | head

# --- adoption evidence ------------------------------------------------------
( cd workdir/dotnet-starter-kit && \
  sed -n '1,110p' .github/workflows/backend.yml && \
  ls .github/workflows && \
  ls src/Tests/Architecture.Tests && \
  ls .github/CODEOWNERS CODEOWNERS 2>/dev/null || true && \
  rg -l 'class \w+DbContext' src/Modules --no-heading && \
  rg -o 'HasDefaultSchema\("[^"]*"\)' src -N --no-heading | sort | uniq -c && \
  cat src/BuildingBlocks/Eventing.Abstractions/IIntegrationEvent.cs && \
  rg -il "outbox" src | head && \
  rg -n 'ActivitySource\("|Meter\("|AddMeter' src --no-heading | head && \
  sed -n '1,20p' src/Modules/Auditing/Modules.Auditing/Core/AuditingTelemetry.cs )

# --- string reference channels ----------------------------------------------
( cd workdir/dotnet-starter-kit && \
  rg -n "PublishAsync|IEventPublisher" src/Modules --no-heading | wc -l && \
  rg -n "IIntegrationEventHandler<" src/Modules --no-heading | wc -l && \
  rg -c "assembly: FshModule" src/Modules --no-heading | wc -l && \
  rg -o 'InternalsVisibleTo\("[^"]*"' src -g '*.cs' -g '*.csproj' --no-heading | wc -l && \
  rg -n 'Add(Scoped|Singleton|Transient)[<(].*FSH\.Modules\.' src/Modules --no-heading | wc -l )

# smell study eligibility gate on the calibration reference, 2026-12-06
# Gates G-3 (table ownership) and G-4 (application shell), analysis/SMELL-RULEBOOKS.md Part 1 with Amendments 1 to 4.
# Read-only on the clone (git ls-tree, git grep, git show at the pinned SHA); run from the repository root.
# No dotnet SDK: C# and SQL sources are parsed with python3.13 (stdlib only).
python3.13 scripts/smells_gate_dotnet_elixir.py --selftest   # Entity Framework mapping reader, inline fixture
# The clone directory was absent on 2026-12-06 and was cloned again at the pinned SHA:
git clone --filter=blob:none --no-checkout https://github.com/fullstackhero/dotnet-starter-kit.git workdir/dotnet-starter-kit
git -C workdir/dotnet-starter-kit checkout -q 6f381db433dbf317f5a1bdf993df3ffbc99768af
git -C workdir/dotnet-starter-kit rev-parse HEAD   # 6f381db433dbf317f5a1bdf993df3ffbc99768af, the sha in metrics.json
git -C workdir/dotnet-starter-kit ls-tree -r --name-only HEAD src/Host   # host project, migration runner, orchestration host, migrations project
python3.13 scripts/smells_gate_dotnet_elixir.py dotnet-starter-kit   # writes data/raw/dotnet-starter-kit/smells/gate.json

# rerun 2026-12-06 after Amendments 5 and 6 (analysis/SMELL-RULEBOOKS.md): same gate commands as above; output unchanged unless the amendment text says otherwise

# rerun 2026-12-07 under Amendment 8 (ownership chain)
python3.13 scripts/smells_gate_dotnet_elixir.py --selftest
python3.13 scripts/smells_gate_dotnet_elixir.py dotnet-starter-kit

# rerun 2026-12-07 under Amendment 9 (ownership chain readings)
python3.13 scripts/smells_gate_dotnet_elixir.py --selftest
python3.13 scripts/smells_gate_dotnet_elixir.py dotnet-starter-kit

# 2026-12-07 data-family extractor (I5)
python3.13 scripts/smells_data_dotnet_elixir.py --selftest
python3.13 scripts/smells_data_dotnet_elixir.py dotnet-starter-kit
python3.13 scripts/smells_data.py data/raw/dotnet-starter-kit/smells data/raw/dotnet-starter-kit/graph.json
