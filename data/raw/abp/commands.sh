#!/bin/sh
# Measurement commands for abpframework/abp (executed from the lab root, in order)
# Repo: https://github.com/abpframework/abp.git
# Pinned SHA: b86ef96606a00ef533ecbf9d3680ca1be4f736b6
# Clone date: 2026-07-17
# Tools: git 2.50.1 (Apple Git-155), cloc 2.10, python 3.9.4, ripgrep 14.1.1, GNU grep
# Note: blobless clone required `-c core.commitGraph=false` and `--no-renames` for
# git log --name-only (commit-graph/promisor interaction produced fatal fetch errors).

# 1. Clone + pin
git clone --filter=blob:none https://github.com/abpframework/abp.git workdir/abp
git -C workdir/abp rev-parse HEAD   # -> b86ef96606a00ef533ecbf9d3680ca1be4f736b6

# 2. LOC (loc_total: tracked tree minus vendored/generated; loc_application: framework/src + modules/*/src source code)
cd workdir/abp
cloc --vcs=git --json --fullpath --not-match-d '(node_modules|wwwroot/libs|/bin/|/obj/|/Migrations/|\.min\.)' --quiet . > ../../data/raw/abp/cloc-total.json
cloc --json --fullpath --not-match-d '(node_modules|wwwroot/libs|/bin/|/obj/|/Migrations/|\.min\.|/test/|\.Tests?/|/Localization/|/demo/|/app/)' --quiet framework/src modules/*/src > ../../data/raw/abp/cloc-app.json
cd ../..
# loc_application = code languages only from cloc-app.json (C# 220021 + Razor 14114 + JavaScript 8268 + CSS 2258 + SCSS 1654 + LESS 89 + HTML 35 = 246439);
# JSON/Markdown/SVG/XSD/MSBuild counted as data/build assets, excluded.

# 3. Module map: data/module-maps/abp.json (18 named modules = modules/<name>/**, framework scoped out; frozen)

# 4. Actual graph (compiler-enforced ProjectReference, project- and module-level) + graph-health metrics
python3 scripts/csproj_graph.py workdir/abp data/module-maps/abp.json data/raw/abp/graph.json

# 5. Declared graph ([DependsOn(typeof(...))] parsed per module class)
python3 scripts/abp_dependson.py workdir/abp data/module-maps/abp.json data/raw/abp/declared.json

# 6. CCI windows N=50, N=200, 12 months (denominator rule per playbook; per-PR variant gated on linkage share)
python3 scripts/cci.py workdir/abp data/module-maps/abp.json data/raw/abp/cci.json 2025-07-17
# Sensitivity (rationale only, not canonical): recomputed N=50/N=200 excluding the
# automated 'Update_NPM_Packages' chore commits -> 0.14 / 0.165 (inline python over
# the same git log stream; see evaluation record).

# 7. Merge convention + PR linkage
git -C workdir/abp log --merges --oneline -n 20 --pretty='%s'   # Merge pull request ... -> merge-commit
# pr_linkage_share_n200 = 0.03 (from scripts/cci.py output) -> per_pr n/c no-pr-linkage

# 8. Public surface + complexity concentration (public type declarations; contract projects = *.Application.Contracts, *.Domain.Shared, *.HttpApi.Client)
# inline python over modules/*/src (regex 'public ... class|interface|enum|record|struct|delegate'), harness trees excluded -> data/raw/abp/surface.json

# 9. Contract stability (file-set proxy over declared-surface projects, two latest minor tags)
# inline python: git -C workdir/abp -c core.commitGraph=false ls-tree -r --name-only 10.4.0|10.5.0 modules
#   filtered to modules/*/src/<contract project>/**/*.cs -> data/raw/abp/contract-stability.json (625/625 retained = 1.0)

# 10. Cross-module using sites + fixed-seed ISI sample (n=10, seed=42)
python3 scripts/abp_using_sites.py workdir/abp data/module-maps/abp.json data/raw/abp/using-sites.json 10 42
# False-positive audit of using-derived pairs (namespace-split check):
grep -rln "namespace Volo.Abp.Users" workdir/abp/framework/src
grep -rn "using Volo.Abp.Users" workdir/abp/modules/account/src workdir/abp/modules/basic-theme/src workdir/abp/modules/openiddict/src workdir/abp/modules/permission-management/src

# 11. String reference channels (counts, non-test module code)
grep -rhE "InternalsVisibleTo" workdir/abp/modules --include="*.cs" | wc -l                                    # 5 (all to own test assemblies; 0 cross-module)
grep -rE "class \w+Eto\b" workdir/abp/modules --include="*.cs" -l | grep -vE "/(test|demo|app|host)/" | xargs grep -hE "class \w+Eto\b" | wc -l   # 25
grep -rE "I(Local|Distributed)EventHandler<" workdir/abp/modules --include="*.cs" -l | grep -vE "/(test|demo|app|host)/" | wc -l                  # 26
grep -rE "Services\.Replace" workdir/abp/modules --include="*.cs" | grep -vE "/(test|demo|app|host)/" | wc -l  # 1
grep -rE "ObjectExtensionManager" workdir/abp/modules --include="*.cs" -l | grep -vE "/(test|demo|app|host)/" | wc -l  # 0
find workdir/abp/modules -name "*ClientProxy.Generated.cs" -not -path "*/test/*" | wc -l                       # 46

# 12. Study A adoption evidence
head -120 workdir/abp/.github/workflows/build-and-test.yml            # blocking build+test, path-filtered
ls workdir/abp/.github/CODEOWNERS workdir/abp/CODEOWNERS              # absent
grep -iE "opentelemetry|prometheus|app\.metrics|statsd" workdir/abp/Directory.Packages.props   # none
grep -rliE "netarchtest|archunit" workdir/abp/modules workdir/abp/framework workdir/abp/test   # none (no architecture tests to run; dotnet SDK also unavailable)
grep -n "DbTablePrefix" workdir/abp/modules/identity/src/Volo.Abp.Identity.Domain/Volo/Abp/Identity/AbpIdentityDbProperties.cs
ls workdir/abp/framework/src/Volo.Abp.EventBus/Volo/Abp/EventBus/Distributed/ | grep -iE "box"  # Outbox/Inbox

# smell study eligibility gate on the calibration reference, 2026-12-06
# Gates G-3 (table ownership) and G-4 (application shell), analysis/SMELL-RULEBOOKS.md Part 1 with Amendments 1 to 4.
# Read-only on the clone (git ls-tree, git grep, git show at the pinned SHA); run from the repository root.
# No dotnet SDK: C# and SQL sources are parsed with python3.13 (stdlib only).
python3.13 scripts/smells_gate_dotnet_elixir.py --selftest   # Entity Framework mapping reader, inline fixture
git -C workdir/abp rev-parse HEAD   # b86ef96606a00ef533ecbf9d3680ca1be4f736b6, the sha in metrics.json
git -C workdir/abp ls-tree -r --name-only HEAD modules | grep -E "/(host|app|demo)/.*(Program|Startup)\.cs$"   # entry points of the harness trees, reported and not counted
python3.13 scripts/smells_gate_dotnet_elixir.py abp   # writes data/raw/abp/smells/gate.json

# rerun 2026-12-06 after Amendments 5 and 6 (analysis/SMELL-RULEBOOKS.md): same gate commands as above; output unchanged unless the amendment text says otherwise

# rerun 2026-12-07 under Amendment 8 (ownership chain)
python3.13 scripts/smells_gate_dotnet_elixir.py --selftest
python3.13 scripts/smells_gate_dotnet_elixir.py abp

# rerun 2026-12-07 under Amendment 9 (ownership chain readings)
python3.13 scripts/smells_gate_dotnet_elixir.py --selftest
python3.13 scripts/smells_gate_dotnet_elixir.py abp
