#!/usr/bin/env bash
# Reproducibility log — evolutionary-architecture/evolutionary-architecture-by-example
# Clone URL: https://github.com/evolutionary-architecture/evolutionary-architecture-by-example.git
# Pinned SHA: 04c3f717d96f505d8355fac517c780904982d5bd
# Clone date: 2026-07-17
# Group: D (calibration, monotonicity instrument). One repo, FOUR measured systems:
# Chapter-1..Chapter-4 directories = the same Fitnet system at increasing designed
# modularity. Per-chapter outputs in chapter-<N>/; module maps in
# data/module-maps/evolutionary-architecture-ch<N>.{md,json}.
# All commands run from the lab root. Tools: git 2.50.1, python3.13 (3.13.0),
# networkx 3.6.1, cloc 2.10, ripgrep 14.1.1 (see scripts/ENVIRONMENT.md).
# NOTE: dotnet SDK unavailable on the measurement host; the chapter-1 NetArchTest
# architecture tests were read, not executed (self-test check pending).

set -euo pipefail

## 1. Clone + pin (depth 1 per protocol for group D; tags fetched for the
##    contract-stability diff)
git clone --depth 1 https://github.com/evolutionary-architecture/evolutionary-architecture-by-example.git workdir/evolutionary-architecture
git -C workdir/evolutionary-architecture rev-parse HEAD   # 04c3f717d96f505d8355fac517c780904982d5bd
git -C workdir/evolutionary-architecture fetch --tags --depth 1 origin
git -C workdir/evolutionary-architecture tag              # v1.0.0 v1.1.0 v1.2.0

## 2. LOC per chapter (cloc 2.10). loc_total = chapter-wide; loc_application =
##    C# code in module scope (tests/docs/assets/migrations/apphost excluded,
##    same canonical exclusion list as the module-map JSONs).
cd workdir/evolutionary-architecture
for d in Chapter-1-initial-architecture Chapter-2-modules-separation \
         Chapter-3-microservice-extraction Chapter-4-applying-tactical-domain-driven-design; do
  cloc --json --quiet --fullpath --not-match-d '(obj|bin|node_modules)' "$d"
  cloc --json --quiet --fullpath \
       --not-match-d '(obj|bin|node_modules|Tests|Docs|Assets|Migrations|AppHost|TestsToolbox|UnitTesting)' "$d"
done
cd ../..

## 3. Module maps: authored per playbook §2 (priority 1, explicit boundary config)
##    -> data/module-maps/evolutionary-architecture-ch{1,2,3,4}.{json,md}
##    Ch1 declared graph read from Src/Fitnet.ArchitectureTests/*.cs (NetArchTest);
##    Ch2-4 declared graphs parsed from csproj by the graph script below.

## 4. Declared + actual graphs, graph health, Newman Q, ABR, channels
##    (identical instrument across all four chapters; BOM-safe utf-8-sig reads;
##    case-insensitive internal-package matching; C#-style using resolution)
python3.13 scripts/evolutionary_architecture_graph.py
# -> data/raw/evolutionary-architecture/chapter-{1,2,3,4}/graph.json

## 5. Contract stability: public surface of the events contract scope diffed
##    between the two latest repo-global minor tags v1.1.0 -> v1.2.0
##    (ch1: */Events/* + *Event.cs; ch2-4: *.IntegrationEvents projects, tests excluded)
##    Inline python over `git ls-tree -r --name-only <tag> -- <chapter>` +
##    `git show <tag>:<file>` extracting public/internal type names.
##    Results: ch1 10/10=1.0, ch2 2/2=1.0, ch3 2/2=1.0,
##    ch4 n/c no-release-tags (chapter absent at v1.1.0; created after 2023-12-01).

## 6. ISI sampling (protocol step 9, seed 42, two-stage, census when pool <= 20)
python3.13 scripts/evolutionary_architecture_isi.py
# snippets classified manually -> chapter-<N>/isi-sample.md
# ch1 17/17 contract; ch2 18/18; ch3 11/11; ch4 18 contract + 2 model of 20

## 7. Study A adoption evidence (per chapter -> chapter-<N>/adoption.json)
ls workdir/evolutionary-architecture/.github/workflows/          # 9 path-filtered chapter workflows
grep -n "dotnet test\|paths" workdir/evolutionary-architecture/.github/workflows/chapter-1-workflow.yml
rg -l "NetArchTest" workdir/evolutionary-architecture/Chapter-1-initial-architecture
rg -l "OpenTelemetry|prometheus|StatsD" workdir/evolutionary-architecture || true   # empty: observability none
rg -l "Outbox" workdir/evolutionary-architecture --glob '*.cs' | grep -o 'Chapter-[0-9]' | sort -u  # ch3, ch4 only
rg -n "HasDefaultSchema" workdir/evolutionary-architecture --glob '*.cs' | head     # per-module schemas, all chapters
grep -n "<Version>" "workdir/evolutionary-architecture/Chapter-3-microservice-extraction/Fitnet.Contracts/Src/Fitnet.Contracts.IntegrationEvents/Fitnet.Contracts.IntegrationEvents.csproj"  # 1.0.8
rg -c "InternalsVisibleTo" workdir/evolutionary-architecture --glob '*.cs' --glob '*.csproj' || true
rg -n 'FROM ""' workdir/evolutionary-architecture --glob '*.cs'   # cross-schema Dapper SQL in Reports (all chapters)

## 8. CCI: NOT computed per chapter. The four chapters share one git history;
##    a single commit routinely edits several chapter directories (porting the
##    same change across stages), so per-chapter CCI would measure the authors'
##    pedagogical workflow, not intra-system co-change. Recorded as
##    {"nc": "metric-degenerate"} in every chapter's metrics.json.
##    Merge convention not classified (depth-1 clone; CCI n/c anyway) -> null.

## 9. Assemble metrics.json per chapter (consumes graph.json + constants above)
python3.13 scripts/evolutionary_architecture_metrics.py
# -> data/raw/evolutionary-architecture/chapter-{1,2,3,4}/metrics.json

## 10. Monotonicity table -> data/raw/evolutionary-architecture/monotonicity.md
