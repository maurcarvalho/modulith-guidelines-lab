#!/usr/bin/env bash
# Reproduction log: meysamhadeli/booking-modular-monolith
# URL:  https://github.com/meysamhadeli/booking-modular-monolith.git
# SHA:  37104461815d230a1311f734664603ded7a94305
# Clone date: 2026-07-17
# Run from the lab root. Tools: git 2.50.1 (Apple Git-155), cloc 2.10,
# python3 3.9.4 (stdlib only; deviation from the python3.13 pin recorded in
# scripts/ENVIRONMENT.md; all scripts are stdlib-only and version-insensitive).
# Commands appear in execution order; each recorded value points to its command.
set -euo pipefail

R=workdir/booking-modular-monolith
D=data/raw/booking-modular-monolith

# 1. Clone (full history; group D but CCI was requested) and pin
git clone --filter=blob:none https://github.com/meysamhadeli/booking-modular-monolith.git "$R"
git -C "$R" rev-parse HEAD                     # -> sha 37104461815d230a1311f734664603ded7a94305

# 2. Declared graph + boundary evidence (csproj = exact declared graph)
find "$R" -name '*.csproj' | grep -v obj | sort
grep -E 'ProjectReference|RootNamespace|InternalsVisibleTo' $(find "$R" -name '*.csproj' | grep -v obj)
grep -E 'csproj' "$R/booking-modular-monolith.sln"   # sln membership; Mongo nested csproj vestigial
grep -rn 'InternalsVisibleTo' "$R/src" --include='*.cs'  # 12x, all module->own tests

# 3. LOC (canonical exclusion list in data/module-maps/booking-modular-monolith.json)
cloc --json --quiet --fullpath --not-match-d '(obj|bin|node_modules|\.git)' --not-match-f 'package-lock' "$R"   # loc_total 30757; loc_by_language
cloc --json --quiet --fullpath --not-match-d '(obj|bin|node_modules|\.git|Migrations|tests)' "$R/src"           # loc_application: C# 11350 + proto 184 = 11534

# 4. Actual graph + channels (scan-verified; false positives manually removed, see module map)
python3 "$D/graph.py" "$R"                     # edges, ns_refs, proto contract refs, channel counts
grep -n 'Identity' "$R/src/BuildingBlocks/Jwt/JwtExtensions.cs"                     # false positive check
grep -n 'namespace' "$R/src/Modules/Passenger/src/Identity/Consumers/RegisteringNewUser/V1/RegisterNewUser.cs"  # false positive check
grep -rn 'ServiceDefaults\|AddServiceDefaults' "$R/src/Api/src" --include='*.cs'    # Api->ServiceDefaults observed
grep -c '=> new' "$R"/src/Modules/*/src/*EventMapper.cs                             # event_mapper_mappings 1+4+14 (+Identity 0) = 19
grep -n 'AddGrpcClient\|GetByIdAsync\|GetAvailableSeatsAsync\|ReserveSeatAsync' \
  "$R/src/Modules/Booking/src/Extensions/Infrastructure/GrpcClientExtensions.cs" \
  "$R/src/Modules/Booking/src/Booking/Features/CreatingBook/V1/CreateBooking.cs"    # gRPC sites (4 calls + 2 registrations)
grep -rn 'UserCreated' "$R/src" --include='*.cs'                                    # 3 publish sites + 1 consumer
grep -n 'AddFlightModules\|AddIdentityModules\|AddPassengerModules\|AddBookingModules\|UseFlightModules\|UseIdentityModules\|UsePassengerModules\|UseBookingModules' "$R/src/Api/src/Program.cs"  # 8 module reg sites (+4 EventMapper DI = 12)

# 5. Public surface + Newman Q (namespace-resolved file graph, heuristic tier)
python3 "$D/surface_q.py" "$R"                 # newman_q 0.212; surface counts; complexity_concentration

# 6. CCI (windows n50/n200/12mo + per-PR sensitivity; domain and all-nodes variants)
git -C "$R" log --no-merges --oneline | wc -l  # 88
git -C "$R" log --merges --oneline | wc -l     # 25 -> merge-commit convention (0 squash '(#N)' suffixes)
python3 "$D/cci.py" "$R"                       # domain n50 0.7407 (27 counted), months12 0.5 (6); all-nodes variants; per-PR linkage 0.455

# 7. Adoption evidence
cat "$R/.github/workflows/ci.yml"              # 4 per-module build-test jobs, blocking
cat "$R/Directory.Build.props"                 # repo-wide analyzers, no per-module budgets
ls "$R/deployments/configs"                    # otel-collector/prometheus/tempo/grafana
grep -n 'ServiceName' "$R/src/Api/src/appsettings.json"   # single service identity -> not module-attributed
grep -rln 'NetArchTest\|ArchUnit' "$R/src" || true        # none: no architecture tests to run
git -C "$R" tag                                # v1.0.0 v1.0.1 -> contract_stability n/c no-release-tags

# 8. ISI census (10 sites; see isi-sample.md)  -- sites enumerated by graph.py proto refs + step-4 greps

# smell study eligibility gate on the calibration reference, 2026-12-06
# Gates G-3 (table ownership) and G-4 (application shell), analysis/SMELL-RULEBOOKS.md Part 1 with Amendments 1 to 4.
# Read-only on the clone (git ls-tree, git grep, git show at the pinned SHA); run from the repository root.
# No dotnet SDK: C# and SQL sources are parsed with python3.13 (stdlib only).
python3.13 scripts/smells_gate_dotnet_elixir.py --selftest   # Entity Framework mapping reader, inline fixture
git -C workdir/booking-modular-monolith rev-parse HEAD   # 37104461815d230a1311f734664603ded7a94305, the sha in metrics.json
git -C workdir/booking-modular-monolith ls-tree -r --name-only HEAD src/Api src/Aspire   # host project and orchestration projects
python3.13 scripts/smells_gate_dotnet_elixir.py booking-modular-monolith   # writes data/raw/booking-modular-monolith/smells/gate.json

# rerun 2026-12-06 after Amendments 5 and 6 (analysis/SMELL-RULEBOOKS.md): same gate commands as above; output unchanged unless the amendment text says otherwise

# rerun 2026-12-07 under Amendment 8 (ownership chain)
python3.13 scripts/smells_gate_dotnet_elixir.py --selftest
python3.13 scripts/smells_gate_dotnet_elixir.py booking-modular-monolith

# rerun 2026-12-07 under Amendment 9 (ownership chain readings)
python3.13 scripts/smells_gate_dotnet_elixir.py --selftest
python3.13 scripts/smells_gate_dotnet_elixir.py booking-modular-monolith

# 2026-12-07 data-family extractor (I5)
python3.13 scripts/smells_data_dotnet_elixir.py --selftest
python3.13 scripts/smells_data_dotnet_elixir.py booking-modular-monolith
python3.13 scripts/smells_data.py data/raw/booking-modular-monolith/smells
