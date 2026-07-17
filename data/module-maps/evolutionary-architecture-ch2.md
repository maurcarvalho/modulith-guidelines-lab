# Module map — evolutionary-architecture/evolutionary-architecture-by-example#chapter-2

- Repo: evolutionary-architecture/evolutionary-architecture-by-example (Chapter-2-modules-separation)
- Clone URL: https://github.com/evolutionary-architecture/evolutionary-architecture-by-example.git
- Pinned SHA: 04c3f717d96f505d8355fac517c780904982d5bd
- Clone date: 2026-07-17
- Evaluator agent: dotnet-modularity-evaluator (Phase 1 calibration)
- Protocol state: agents/EVALUATION-PROTOCOL.md at lab HEAD, 2026-07-17
- Machine-readable map: data/module-maps/evolutionary-architecture-ch2.json

## Context

Stage 2 of the group D monotonicity reference: same Fitnet system, modules promoted
from namespace folders to folders of csproj projects; the compiler enforces the
ProjectReference graph.

## Chosen method

Explicit boundary config (priority 1): module folders under `Src/` each grouping the
module's projects (Api/Application/Core/Infrastructure/DataAccess/IntegrationEvents);
the declared dependency graph is the `<ProjectReference>` set, machine-readable and
compiler-enforced.

## Module list

| Module | Globs (repo-relative) | Notes |
|---|---|---|
| Contracts | `Chapter-2-modules-separation/Src/Contracts/**` | 5 projects incl. Fitnet.Contracts.IntegrationEvents (contract surface) |
| Offers | `Chapter-2-modules-separation/Src/Offers/**` | 2 projects |
| Passes | `Chapter-2-modules-separation/Src/Passes/**` | 3 projects incl. IntegrationEvents |
| Reports | `Chapter-2-modules-separation/Src/Reports/**` | 1 project |
| Common | `Chapter-2-modules-separation/Src/Common/**` | shared kernel (Api/Core/Infrastructure projects) |
| Host | `Chapter-2-modules-separation/Src/Fitnet/**` | RESIDUAL: composition root (Program.cs + ModulesRegistry) |

Coverage 0.96 (Host residual holds 4 of 100 mapped files).

## Declared graph (ground truth)

Parsed from `<ProjectReference>` elements of all in-scope csproj files, collapsed to
module level (evidence per edge in `data/raw/evolutionary-architecture/chapter-2/
graph.json` `declared_evidence`). 11 direct module edges.

BOUNDARY-WEAKENING DATUM: `Fitnet.Passes.Api` declares a ProjectReference to
`Fitnet.Contracts.Application` (an internal layer of another module) to consume
`ContractSignedEvent` from `Fitnet.Contracts.IntegrationEvents`; the event flows
through the Application project's reference rather than a direct contract-project
reference. Legal to the compiler, counted as a declared edge, but the reference
targets a non-contract layer: recorded here as the chapter's one deep-reference
datum (chapter 3 corrects it with the versioned IntegrationEvents package).

## Exclusions (canonical list)

`**/obj/**`, `**/bin/**`, `**/Fitnet.AppHost/**`, `**/Tests/**`, `**/*Tests/**`,
`**/Docs/**`, `**/Assets/**`, `**/Migrations/**`.

## Guarded-edge annotations / invisible channels

- guarded_violations = 0.
- Reports→Passes cross-schema Dapper SQL persists (3 sites,
  `string_reference_channels.cross_schema_sql`); never merged into graph edges.
- In-memory event bus in Common.Infrastructure wires publishers to handlers at
  runtime (DI + reflection): counted in `di_registrations` / `event_publish_sites` /
  `event_handler_impls` channels.

## Adapter deltas

Same instrument and deltas as chapter 1 (scan-verified type-reference graph;
api_boundary_ratio over domain pairs with surface = IntegrationEvents projects;
public-type-count proxy for complexity_concentration).
