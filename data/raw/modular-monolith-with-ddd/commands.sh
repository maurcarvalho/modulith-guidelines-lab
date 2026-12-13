#!/usr/bin/env bash
# Repo: kgrzybek/modular-monolith-with-ddd
# Clone URL: https://github.com/kgrzybek/modular-monolith-with-ddd.git
# Pinned SHA: 91c8ef24b4cb6ef558c95d8267fa07d68c7059f8
# Clone date: 2026-07-17
# Executed from the lab root, in this order. Tool versions: scripts/ENVIRONMENT.md
# (git 2.50.1, cloc 2.10, ripgrep 14.1.1, python3.13 3.13.0).
# NOTE: no dotnet SDK on the measurement machine (`dotnet --version` -> command
# not found), so the NetArchTest architecture tests (118 methods) are recorded as
# present-but-not-executed (reason tooling-failed:no-dotnet-sdk).

# --- clone + pin ---
git clone --filter=blob:none https://github.com/kgrzybek/modular-monolith-with-ddd.git workdir/modular-monolith-with-ddd
git -C workdir/modular-monolith-with-ddd rev-parse HEAD   # 91c8ef24b4cb6ef558c95d8267fa07d68c7059f8

# --- LOC (cloc 2.10) ---
# loc_total scope (repo-wide code, docs/ and generated dirs excluded; Markdown prose subtracted from SUM):
( cd workdir/modular-monolith-with-ddd && cloc --json --fullpath --not-match-d '(obj|bin|node_modules|\.git|docs)' . )
# loc_application scope (src only, tests/RequestExamples additionally excluded):
( cd workdir/modular-monolith-with-ddd && cloc --json --fullpath --not-match-d '(obj|bin|node_modules|\.git)' src ) > data/raw/modular-monolith-with-ddd/cloc-full.json
( cd workdir/modular-monolith-with-ddd && cloc --json --fullpath --not-match-d '(obj|bin|node_modules|\.git|Tests|UnitTests|IntegrationTests|ArchTests|SUT|RequestExamples)' src ) > data/raw/modular-monolith-with-ddd/cloc-app.json

# --- declared + actual graphs (csproj ProjectReference parse + using-directive scan) ---
python3.13 data/raw/modular-monolith-with-ddd/graph.py data/raw/modular-monolith-with-ddd/graph.json

# --- module-graph health, newman_q, complexity concentration ---
python3.13 data/raw/modular-monolith-with-ddd/graphmetrics.py data/raw/modular-monolith-with-ddd/graphmetrics.json

# --- CCI (windows N=50, N=200, 12 months; per-PR variant gated on >=50% linkage) ---
python3.13 data/raw/modular-monolith-with-ddd/cci.py data/raw/modular-monolith-with-ddd/cci.json
# merge-convention evidence:
git -C workdir/modular-monolith-with-ddd log --oneline --no-merges | wc -l    # 286
git -C workdir/modular-monolith-with-ddd log --oneline --merges | wc -l       # 44
git -C workdir/modular-monolith-with-ddd log --no-merges --since="2022-04-20" --until="2024-04-20" --oneline | wc -l  # 42 commits/24mo
# multi-module commit subjects in the N=50 window (CCI interpretation evidence):
# inline python in evaluation session; reproduced by cci.py span data + git log subjects

# --- contract stability: no release tags ---
git -C workdir/modular-monolith-with-ddd tag   # (empty) -> nc no-release-tags

# --- Study A adoption evidence (ripgrep 14.1.1) ---
( cd workdir/modular-monolith-with-ddd && cat .github/workflows/buildPipeline.yml )
( cd workdir/modular-monolith-with-ddd && sed -n '40,110p' build/Build.cs )   # ArchitectureTests target triggered by BuildAndUnitTests
( cd workdir/modular-monolith-with-ddd && grep -n "NetArchTest" src/Directory.Packages.props )  # NetArchTest.Rules 1.3.2
( cd workdir/modular-monolith-with-ddd && rg -c "\[Test\]" src/Tests/ArchTests src/Modules/*/Tests/ArchTests -g '!*obj*' | awk -F: '{s+=$2} END {print s}' )  # 118
( cd workdir/modular-monolith-with-ddd && find src/Database -maxdepth 3 -type d )  # per-module schema folders
( cd workdir/modular-monolith-with-ddd && rg -n "Version" src/Modules/*/IntegrationEvents/*.cs )  # 0 hits -> unversioned contracts
( cd workdir/modular-monolith-with-ddd && rg -il "saga" src/Modules -g '!*obj*' )  # 0 hits
( cd workdir/modular-monolith-with-ddd && rg -in "opentelemetry|prometheus|app\.metrics|serilog" src -g '!*obj*' -l )  # Serilog only
( cd workdir/modular-monolith-with-ddd && rg -n 'ForContext\("Module"' src/Modules -g '!*obj*' )  # module-attributed logging

# --- string reference channels (runtime coupling, counted not merged) ---
( cd workdir/modular-monolith-with-ddd && rg -c "SubscribeToIntegrationEvent<" src/Modules -g '!*obj*' )  # 3+5+4+2+2 = 16
( cd workdir/modular-monolith-with-ddd && rg -n "\.GetType\(\w+\.Type\)|GetType\(message\.Type\)|GetType\(internalCommand\.Type\)" src -g '!*obj*' | wc -l )  # 17
( cd workdir/modular-monolith-with-ddd && rg -n "InternalsVisibleTo" src | wc -l )  # 0
( cd workdir/modular-monolith-with-ddd && rg -n "RegisterModule\(" src/API -g '!*obj*' | wc -l )  # 4 (+ per-module startup Initialize calls in Startup.cs = 5 modules composed)
# cross-module DI registration (the one): src/Modules/Registrations/Infrastructure/Configuration/UserAccess/UserAccessAutofacModule.cs

# --- ISI sample (seed 42, two-stage pair-weighted, n=10, frame = graph.json edge_sites) ---
# draw reproduced by:
python3.13 - <<'EOF'
import json, random
g = json.load(open('data/raw/modular-monolith-with-ddd/graph.json'))
random.seed(42)
pairs = list(g['edge_sites'].keys()); weights = [len(g['edge_sites'][p]) for p in pairs]
chosen, seen = [], set()
total = sum(weights)
while len(chosen) < 10 and len(seen) < total:
    p = random.choices(pairs, weights=weights)[0]
    s = random.choice(g['edge_sites'][p])
    key = (p, s[0], s[1])
    if key in seen: continue
    seen.add(key); chosen.append((p, s[0], s[1], s[2]))
for c in chosen: print(c)
EOF
# each sampled file inspected with sed -n ranges; classifications in isi-sample.md

# --- architecture tests: NOT RUN ---
# dotnet --version -> command not found; NetArchTest suite present (118 tests, CI-blocking
# per buildPipeline.yml) but not executed on the measurement machine.

# smell study eligibility gate on the calibration reference, 2026-12-06
# Gates G-3 (table ownership) and G-4 (application shell), analysis/SMELL-RULEBOOKS.md Part 1 with Amendments 1 to 4.
# Read-only on the clone (git ls-tree, git grep, git show at the pinned SHA); run from the repository root.
# No dotnet SDK: C# and SQL sources are parsed with python3.13 (stdlib only).
python3.13 scripts/smells_gate_dotnet_elixir.py --selftest   # Entity Framework mapping reader, inline fixture
git -C workdir/modular-monolith-with-ddd rev-parse HEAD   # 91c8ef24b4cb6ef558c95d8267fa07d68c7059f8, the sha in metrics.json
git -C workdir/modular-monolith-with-ddd ls-tree -r --name-only HEAD src/Database   # SQL database project: Structure/<schema>/Tables/*.sql (table list), Scripts/Migrations (not read)
git -C workdir/modular-monolith-with-ddd ls-tree -r --name-only HEAD src/API        # host project
python3.13 scripts/smells_gate_dotnet_elixir.py modular-monolith-with-ddd   # writes data/raw/modular-monolith-with-ddd/smells/gate.json

# rerun 2026-12-06 after Amendments 5 and 6 (analysis/SMELL-RULEBOOKS.md): same gate commands as above; output unchanged unless the amendment text says otherwise

# rerun 2026-12-07 under Amendment 8 (ownership chain)
python3.13 scripts/smells_gate_dotnet_elixir.py --selftest
python3.13 scripts/smells_gate_dotnet_elixir.py modular-monolith-with-ddd

# rerun 2026-12-07 under Amendment 9 (ownership chain readings)
python3.13 scripts/smells_gate_dotnet_elixir.py --selftest
python3.13 scripts/smells_gate_dotnet_elixir.py modular-monolith-with-ddd

# 2026-12-07 data-family extractor (I5)
python3.13 scripts/smells_data_dotnet_elixir.py --selftest
python3.13 scripts/smells_data_dotnet_elixir.py modular-monolith-with-ddd
python3.13 scripts/smells_data.py data/raw/modular-monolith-with-ddd/smells data/raw/modular-monolith-with-ddd/graph.json
# mutation check on a copy outside the repository (<scratch> is a temporary directory)
python3.13 scripts/smells_data_dotnet_elixir.py --mutate workdir/modular-monolith-with-ddd <scratch>/mut_ddd
# 2026-12-13 symbol graph (I2): BE1 symbol reading and EV3
python3.13 scripts/smells_symbols_py_dotnet_elixir.py --selftest
# mutation check on a copy outside the repository (<scratch> is a temporary directory); only the injected items are compared
python3.13 scripts/smells_symbols_py_dotnet_elixir.py --mutate workdir/modular-monolith-with-ddd <scratch>/i2mut_ddd
# calibration reading: every dead surface symbol and bypassing reference of the unmutated reference
python3.13 scripts/smells_symbols_py_dotnet_elixir.py modular-monolith-with-ddd --list
