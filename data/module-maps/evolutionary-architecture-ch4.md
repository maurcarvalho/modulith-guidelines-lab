# Module map — evolutionary-architecture/evolutionary-architecture-by-example#chapter-4

- Repo: evolutionary-architecture/evolutionary-architecture-by-example (Chapter-4-applying-tactical-domain-driven-design)
- Clone URL: https://github.com/evolutionary-architecture/evolutionary-architecture-by-example.git
- Pinned SHA: 04c3f717d96f505d8355fac517c780904982d5bd
- Clone date: 2026-07-17
- Evaluator agent: dotnet-modularity-evaluator (Phase 1 calibration)
- Protocol state: agents/EVALUATION-PROTOCOL.md at lab HEAD, 2026-07-17
- Machine-readable map: data/module-maps/evolutionary-architecture-ch4.json

## Context — OUT-OF-MONOLITH-SCOPE FLAG

Stage 4 keeps the chapter-3 distributed topology (monolith + extracted Contracts
service + Common NuGet packages) and applies tactical DDD inside the Contracts
service (aggregates, value objects, domain events, typed IDs). Designed MODULE
separation is unchanged relative to chapter 3; the refactor is intra-module. Flagged
out-of-monolith-scope like chapter 3.

## Chosen method

Explicit boundary config (priority 1), identical mechanism to chapter 3
(ProjectReference + internal PackageReference, case-insensitive).

## Module list

| Module | Globs (repo-relative) | Notes |
|---|---|---|
| Contracts | `Chapter-4-applying-tactical-domain-driven-design/Fitnet.Contracts/Src/**` | extracted service, DDD-refactored (66 of 133 mapped files) |
| Offers | `Chapter-4-applying-tactical-domain-driven-design/Fitnet/Src/Offers/**` | monolith module |
| Passes | `Chapter-4-applying-tactical-domain-driven-design/Fitnet/Src/Passes/**` | monolith module |
| Reports | `Chapter-4-applying-tactical-domain-driven-design/Fitnet/Src/Reports/**` | monolith module |
| Common | `Chapter-4-applying-tactical-domain-driven-design/Fitnet.Common/**` | shared kernel + DDD building blocks (Entity, IDomainEvent, BusinessRuleError, ErrorOr) |
| Host | `Chapter-4-applying-tactical-domain-driven-design/Fitnet/Src/Fitnet/**` | RESIDUAL: monolith composition root |

Coverage 0.9774 (Host holds 3 of 133 mapped files).

## Declared graph (ground truth)

csproj parse (evidence in chapter-4/graph.json `declared_evidence`): 9 direct module
edges, identical shape to chapter 3.

VIOLATION (1): same Host→Common transitive-NuGet-flow usage as chapter 3 (see
evolutionary-architecture-ch3.md); counted against the DIRECT declared graph,
guarded_violations = 0.

## Exclusions (canonical list)

`**/obj/**`, `**/bin/**`, `**/AppHost/**`, `**/*AppHost/**`, `**/Tests/**`,
`**/*Tests/**`, `**/*TestsToolbox/**`, `**/*UnitTesting/**`, `**/Docs/**`,
`**/Assets/**`, `**/Migrations/**`.

## Guarded-edge annotations / invisible channels

- guarded_violations = 0.
- Reports→Passes cross-schema Dapper SQL persists (3 sites).
- MassTransit/RabbitMQ + EF outbox as in chapter 3.

## Adapter deltas + calibration note

Same instrument as chapters 1-3. NOTE for the monotonicity analysis: the DDD refactor
multiplies small interlinked files inside Contracts (96 of 178 file-graph edges are
intra-Contracts) and adds 26 Contracts→Common shared-kernel base-type reference sites
(Entity, IDomainEvent, BusinessRuleError). Newman Q drops for balance reasons, not
because domain modules couple to each other (2 cross-domain sites, unchanged). See
data/raw/evolutionary-architecture/monotonicity.md.
