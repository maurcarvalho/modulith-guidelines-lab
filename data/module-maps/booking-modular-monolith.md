# Module map: meysamhadeli/booking-modular-monolith

- URL: https://github.com/meysamhadeli/booking-modular-monolith.git
- SHA: 37104461815d230a1311f734664603ded7a94305
- Clone date: 2026-07-17
- Group: D (reference modular monolith, instrument calibration)

## Chosen method

**explicit-config** (playbook §2 priority 1). The `.csproj` `<ProjectReference>` graph is
an exact machine-readable declared graph enforced by the C# compiler; module identity is
declared by the `src/Modules/<Name>/` convention plus one project per module in
`booking-modular-monolith.sln`. Ground truth from repos.json ("src/Modules or
equivalent") verified live: `src/Modules/{Booking,Flight,Identity,Passenger}` exist,
each with its own `src/` project and `tests/` projects.

## Module list

Named DOMAIN modules (these 4 satisfy the 3-named minimum and are what
`modules_declared`/`modules_detected` count):

| Module | Path glob | Project |
|---|---|---|
| Booking | src/Modules/Booking/** | Booking.csproj (EventStoreDB write model + Mongo read model) |
| Flight | src/Modules/Flight/** | Flight.csproj (EF Core Postgres + Mongo read, gRPC server) |
| Identity | src/Modules/Identity/** | Identity.csproj (Duende IdentityServer, EF Core) |
| Passenger | src/Modules/Passenger/** | Passenger.csproj (EF Core + Mongo read, gRPC server) |

Named INFRASTRUCTURE nodes (mapped for graph/CCI completeness; NOT domain modules and
excluded from module-count-based claims; each is a designed unit, so no residual):

| Node | Path glob | Role |
|---|---|---|
| BuildingBlocks | src/BuildingBlocks/** | shared kernel (CQRS/core abstractions, EventStoreDB, EFCore, Mongo, MassTransit, outbox, OTel, shared integration-event contracts in `Contracts/EventBus.Messages`) |
| Api | src/Api/** | composition root / single deployable host |
| ServiceDefaults | src/Aspire/src/ServiceDefaults/** | Aspire service defaults (health, OTel wiring) |
| AppHost | src/Aspire/src/AppHost/** | Aspire orchestration host (dev-time) |

`residual: null`; `module_map_coverage = 1.0` (every non-excluded source file belongs to
a named node; domain-module share of mapped .cs files: 187/345 = 0.54).

## Exclusions

- `**/obj/**`, `**/bin/**` (build output), `**/Migrations/**` (EF generated),
  `package-lock.json` (generated lockfile), `deployments/**` (Grafana dashboards,
  compose/k8s configs; counted for adoption evidence only), `assets/**`, `docs/**`.
- `src/BuildingBlocks/Mongo/MicroBootstrap.Persistence.Mongo.csproj` is a **vestigial
  nested csproj**: not in the .sln, references `MicroBootstrap.Abstractions/Core`
  projects that do not exist in the tree. The `Mongo/` .cs files themselves compile into
  BuildingBlocks and stay mapped.
- Tests policy: `src/Modules/*/tests/**` are module-owned; **counted for CCI**
  (test co-change is co-change), **excluded** from loc_application, the reference graph,
  and ISI sampling. Test project `ProjectReference`s (tests -> Api) excluded from the
  declared graph.

## Declared graph (direct, production projects only): 11 edges

Api -> {ServiceDefaults, Booking, Flight, Identity, Passenger}; AppHost -> Api;
ServiceDefaults -> BuildingBlocks; {Booking, Flight, Identity, Passenger} -> BuildingBlocks.

**Zero declared module-to-module edges among the 4 domain modules.**

## Actual graph: 12 edges, 1 violation

All 11 declared edges observed (declared_unused_edges = 0; Api->ServiceDefaults observed
at `src/Api/src/Extensions/SharedInfrastructureExtensions.cs:25` `AddServiceDefaults()`;
AppHost->Api via `Projects.Api` in `src/Aspire/src/AppHost/Program.cs`).

Violation (1): **Api -> BuildingBlocks** (9 using sites, e.g. `src/Api/src/Program.cs:3`,
`src/Api/src/Extensions/SharedInfrastructureExtensions.cs:2-9`). No DIRECT
ProjectReference exists; it compiles via .NET transitive references (ServiceDefaults and
the modules). Composition-root shortcut, unguarded but benign; `guarded_violations = 0`.

False positives removed during verification (scan-verified grade):
- "BuildingBlocks -> Identity" (`src/BuildingBlocks/Jwt/JwtExtensions.cs`): regex matched
  `User.Identity.Name` / `IdentityConstant.Role.*` (a BuildingBlocks.Constants type), not
  the Identity module.
- "Passenger -> Identity" (`src/Modules/Passenger/src/PassengerEventMapper.cs:7`):
  `using Identity.Consumers.RegisteringNewUser.V1;` resolves to Passenger's INTERNAL
  `Passenger.Identity.*` namespace (relative using inside `namespace Passenger`), not the
  Identity module. Verified via the namespace declaration in
  `src/Modules/Passenger/src/Identity/Consumers/RegisteringNewUser/V1/RegisterNewUser.cs:1`.

## Channel-merging rule

Wire-level integration (gRPC via duplicated protos, MassTransit in-memory bus via shared
`BuildingBlocks.Contracts.EventBus.Messages`) is counted in `string_reference_channels`
and classified in the ISI sample; it is NEVER merged into `edges_actual`. Logical
runtime module-pair flows for reference: Booking=>Flight (gRPC, 3 call sites),
Booking=>Passenger (gRPC, 1 call site), Identity=>Passenger (UserCreated event,
3 publish sites / 1 consumer).

## Guarded edges

None observed (no conditional/optional cross-module wiring idioms).

## Metric adapter deltas

- `dependency_attraction` computed on the full 8-node mapped graph (0.75, hub =
  BuildingBlocks); the domain-only variant is degenerate (0 compile-time edges among
  domain modules).
- `complexity_concentration` primary over the 4 domain modules (2.2275, largest =
  Flight); all-nodes variant 3.673 (BuildingBlocks) recorded in metrics.json.
- `newman_q` on the namespace-resolved file reference graph (usings -> declaring files,
  undirected, deduped); namespace-clique approximation, no compiler symbol resolution
  (dotnet SDK unavailable on the measurement host): grade heuristic for this one metric.
- CCI primary variant counts co-change across the 4 DOMAIN modules only; the all-nodes
  variant (BuildingBlocks/Api/Aspire included) is recorded in metrics.json. Aspire
  (`src/Aspire/`) grouped as one path in the CCI infra variant.
- `InternalsVisibleTo`: 12 occurrences, ALL module -> own test assemblies
  (`src/Modules/*/src/AssemblyInfo.cs`); cross-module count = 0.
