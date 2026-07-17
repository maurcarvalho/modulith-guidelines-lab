# Module map — evolutionary-architecture/evolutionary-architecture-by-example#chapter-3

- Repo: evolutionary-architecture/evolutionary-architecture-by-example (Chapter-3-microservice-extraction)
- Clone URL: https://github.com/evolutionary-architecture/evolutionary-architecture-by-example.git
- Pinned SHA: 04c3f717d96f505d8355fac517c780904982d5bd
- Clone date: 2026-07-17
- Evaluator agent: dotnet-modularity-evaluator (Phase 1 calibration)
- Protocol state: agents/EVALUATION-PROTOCOL.md at lab HEAD, 2026-07-17
- Machine-readable map: data/module-maps/evolutionary-architecture-ch3.json

## Context — OUT-OF-MONOLITH-SCOPE FLAG

Stage 3 extracts the Contracts module into its own deployable (`Fitnet.Contracts`
service with its own Program/AppHost), integrated with the remaining Fitnet monolith
via MassTransit/RabbitMQ and the versioned NuGet package
`EvolutionaryArchitecture.Fitnet.Contracts.IntegrationEvents` (v1.0.8); `Fitnet.Common`
is published as NuGet packages. This stage is a DISTRIBUTED system, outside the
monolith population; it is measured anyway for the monotonicity series and flagged in
metrics.json caveats and in monotonicity.md.

## Chosen method

Explicit boundary config (priority 1): top-level solution folders
(`Fitnet/` monolith, `Fitnet.Contracts/` service, `Fitnet.Common/` packages) plus
module folders inside the monolith; declared graph = `<ProjectReference>` +
internal `<PackageReference>` (EvolutionaryArchitecture.Fitnet.* packages, matched
case-insensitively; the repo mixes `EvolutionaryArchitecture.Fitnet.Common.Api` and
`evolutionaryarchitecture.fitnet.common.core` spellings).

## Module list

| Module | Globs (repo-relative) | Notes |
|---|---|---|
| Contracts | `Chapter-3-microservice-extraction/Fitnet.Contracts/Src/**` | extracted service (own deployable) |
| Offers | `Chapter-3-microservice-extraction/Fitnet/Src/Offers/**` | monolith module |
| Passes | `Chapter-3-microservice-extraction/Fitnet/Src/Passes/**` | monolith module |
| Reports | `Chapter-3-microservice-extraction/Fitnet/Src/Reports/**` | monolith module |
| Common | `Chapter-3-microservice-extraction/Fitnet.Common/**` | shared kernel, distributed as NuGet packages |
| Host | `Chapter-3-microservice-extraction/Fitnet/Src/Fitnet/**` | RESIDUAL: monolith composition root |

Coverage 0.9709 (Host holds 3 of 103 mapped files).

## Declared graph (ground truth)

csproj parse (evidence in chapter-3/graph.json `declared_evidence`): 9 direct module
edges. Passes→Contracts is now exclusively via the versioned IntegrationEvents
package (the chapter-2 deep reference into Contracts.Application is gone).

VIOLATION (1): Host (`Fitnet/Src/Fitnet/Program.cs`) uses
`EvolutionaryArchitecture.Fitnet.Common.Api.ErrorHandling` and
`...Common.Infrastructure` namespaces with NO direct package/project reference to
Common in `Fitnet.csproj`; it compiles only because NuGet flows transitive
dependencies from the referenced module Api projects. Counted against the DIRECT
declared graph per playbook §4; annotated here as the .NET transitive-flow trap
(the compiler does not enforce direct-ness for package references).

## Exclusions (canonical list)

`**/obj/**`, `**/bin/**`, `**/*AppHost/**`, `**/Tests/**`, `**/*Tests/**`,
`**/*TestsToolbox/**`, `**/*UnitTesting/**`, `**/Docs/**`, `**/Assets/**`,
`**/Migrations/**`.

## Guarded-edge annotations / invisible channels

- guarded_violations = 0.
- Reports→Passes cross-schema Dapper SQL persists (3 sites).
- MassTransit/RabbitMQ wiring + EF outbox (`Fitnet.Passes.Api/Common/EventBus/Outbox`)
  are runtime channels counted in `string_reference_channels`, not merged into edges.

## Adapter deltas

Same instrument as chapters 1-2. Cross-deployable event integration
(monolith↔Contracts service) appears in the static graph only through the
IntegrationEvents package types; the transport (RabbitMQ topology) is invisible and
named here.
