# Module map — evolutionary-architecture/evolutionary-architecture-by-example#chapter-1

- Repo: evolutionary-architecture/evolutionary-architecture-by-example (Chapter-1-initial-architecture)
- Clone URL: https://github.com/evolutionary-architecture/evolutionary-architecture-by-example.git
- Pinned SHA: 04c3f717d96f505d8355fac517c780904982d5bd
- Clone date: 2026-07-17
- Evaluator agent: dotnet-modularity-evaluator (Phase 1 calibration)
- Protocol state: agents/EVALUATION-PROTOCOL.md at lab HEAD, 2026-07-17
- Machine-readable map: data/module-maps/evolutionary-architecture-ch1.json

## Context

Group D calibration subject. The repo implements ONE fitness system (Fitnet) at four
increasing designed-modularity stages, one per chapter directory; each chapter is
measured as its own system. This map covers Chapter 1 (initial architecture): a single
csproj (`Src/Fitnet`) whose modules are namespace folders.

## Chosen method

Explicit boundary config (priority 1): NetArchTest.Rules architecture tests in
`Src/Fitnet.ArchitectureTests` enumerate the four domain modules by namespace
(`Common/Modules.cs`: Contracts, Reports, Offers, Passes) and declare the allowed
dependencies between them. Folder structure matches the declared namespaces exactly.

## Module list

| Module | Globs (repo-relative) | Notes |
|---|---|---|
| Contracts | `Chapter-1-initial-architecture/Src/Fitnet/Contracts/**` | domain module |
| Offers | `Chapter-1-initial-architecture/Src/Fitnet/Offers/**` | domain module |
| Passes | `Chapter-1-initial-architecture/Src/Fitnet/Passes/**` | domain module |
| Reports | `Chapter-1-initial-architecture/Src/Fitnet/Reports/**` | domain module |
| Common | `Chapter-1-initial-architecture/Src/Fitnet/Common/**` | shared kernel (event bus, business-rules engine, validation, error handling); named module but not a domain partition |
| Host | `Chapter-1-initial-architecture/Src/Fitnet/*.cs`, `.../Fitnet/Properties/**` | RESIDUAL: composition root (Program.cs, ApiPaths, GlobalUsings) |

4 named domain modules + shared kernel: minimum met. `module_map_coverage` = 0.9615
(Host residual holds 3 of 78 mapped files).

## Declared graph (ground truth)

From the NetArchTest rules + documented conventions:

- `ContractsArchitectureTests`: Contracts must not depend on Passes/Offers/Reports.
- `PassesArchitectureTests`: Passes must not depend on Offers/Reports; may depend on
  Contracts ONLY on types ending `Event` (events-only edge Passes→Contracts).
- `OffersArchitectureTests`: Offers must not depend on Contracts/Reports; events-only
  edge Offers→Passes.
- `ReportsArchitectureTests`: Reports must not depend on any domain module (it reads
  other modules' data via SQL views instead, see guarded/invisible channels).
- Convention (docs + shared-kernel role): every module may use Common; Host may use all.

Declared direct edges (11): Passes→Contracts, Offers→Passes, {Contracts, Offers,
Passes, Reports}→Common, Host→{Contracts, Offers, Passes, Reports, Common}.
The events-only refinement on Passes→Contracts and Offers→Passes was checked
separately: 0 breaches (every site targets an `*Event` type or an `Events/` file).

## Exclusions (canonical list, shared by LOC, graph, ISI)

`**/obj/**`, `**/bin/**`, `**/Fitnet.AppHost/**` (Aspire local-dev orchestrator, not
the deployable), `**/Fitnet.ArchitectureTests/**`, `**/Fitnet.IntegrationTests/**`,
`**/Fitnet.UnitTests/**` (tests excluded from cross-module edges per playbook §2),
`**/Docs/**`, `**/Assets/**`, `**/Migrations/**` (EF-generated designer/snapshot code).

## Guarded-edge annotations / invisible channels

- No `defined?`-style guarded violations (guarded_violations = 0).
- Reports→Passes exists ONLY as raw Dapper SQL against the `"Passes"` PostgreSQL
  schema (`Reports/GenerateNewPassesRegistrationsPerMonthReport/DataRetriever/...`):
  invisible to the static type graph, deliberately NOT merged into edges, counted in
  `string_reference_channels.cross_schema_sql` (3 sites). The chapter's own
  architecture-decision log names this coupling as the future extraction seam.

## Adapter deltas from the paper's metric definitions

- Actual graph is a type-reference + using-directive scan (`scripts/
  evolutionary_architecture_graph.py`), not compiler resolution (no dotnet SDK on the
  measurement host); precision tier scan-verified.
- api_boundary_ratio scoped to domain-module pairs (Common-as-target and Host-as-source
  excluded); declared surface in this chapter = `*Event` types / `Events/` folders,
  matching the arch tests' events-only rule.
- complexity_concentration uses public C# type counts per named module as the public
  surface proxy (single-digit counts: fragile, reported with caveat).
