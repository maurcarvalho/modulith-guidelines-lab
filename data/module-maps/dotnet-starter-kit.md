# Module map — fullstackhero/dotnet-starter-kit

- URL: https://github.com/fullstackhero/dotnet-starter-kit.git
- SHA: 6f381db433dbf317f5a1bdf993df3ffbc99768af
- Clone date: 2026-07-17
- Group: D (calibration reference, expected HIGH)

## Chosen method

`explicit-config` (playbook §2 top priority). Modules are the folders under
`src/Modules/<Name>/`, each grouping exactly two csproj projects:
`Modules.<Name>` (implementation) and `Modules.<Name>.Contracts` (published
surface). The `<ProjectReference>` sets of these csproj files are the DECLARED
graph: the C# compiler enforces it, so a cross-project reference absent from a
csproj cannot compile. Namespace convention verified against sources:
`FSH.Modules.<Name>` / `FSH.Modules.<Name>.Contracts`; framework namespaces are
`FSH.Framework.*`.

Note on the repos.json ground_truth field: it says `src/api/modules/*`, which
was the pre-v10 layout. The repo was rewritten for the 10.0.0 release; at the
pinned SHA the boundary artifact lives at `src/Modules/*`. Same mechanism,
different path; `ground_truth_found` = true.

## Module list (name -> path globs)

| Module | Globs |
|---|---|
| Auditing | `src/Modules/Auditing/**` |
| Billing | `src/Modules/Billing/**` |
| Catalog | `src/Modules/Catalog/**` |
| Chat | `src/Modules/Chat/**` |
| Files | `src/Modules/Files/**` |
| Identity | `src/Modules/Identity/**` |
| Multitenancy | `src/Modules/Multitenancy/**` |
| Notifications | `src/Modules/Notifications/**` |
| Tickets | `src/Modules/Tickets/**` |
| Webhooks | `src/Modules/Webhooks/**` |

10 named modules, 0 residual.

## Exclusions (one canonical list, in dotnet-starter-kit.json, reused by LOC, graph, CCI)

- `**/bin/**`, `**/obj/**`, `**/node_modules/**` — build artifacts / vendored
- `**/Migrations/**` and `src/Host/FSH.Starter.Migrations.PostgreSQL/**` — EF Core generated code
- `src/Tests/**` — tests (EXCEPT for CCI, where `src/Tests/<Module>.Tests/**`
  files count as module-owned files per the protocol's co-change rule)
- `src/Host/**` — composition root (references every module by design; not a module)
- `src/BuildingBlocks/**` — shared technical framework (`FSH.Framework.*`):
  Caching, Core, Eventing, Jobs, Mailing, Persistence, Quota, Shared, Storage,
  Web. These are layer/infrastructure partitions, not domain modules, so they
  are out of the module graph; module->BuildingBlocks references are counted
  separately in graph.json (`framework_refs_by_module_pkg`), never as module edges
- `src/Tools/**` (CLI), `clients/**` (two React SPAs: admin, dashboard),
  `templates/**`, `docs/**`, `deploy/**`, `superpowers/**` — outside the module scope

Scope decisions logged: the TypeScript clients count toward `loc_application`
(frontend code of the product) but are outside the module graph. The CLI tool
and templates are excluded from both.

## Coverage

All C# application files under the module scope are in named modules
(`module_map_coverage` = 1.0 over the mapped scope). For context: the backend
application C# splits roughly into modules ~55% / BuildingBlocks+Host ~45%
(framework and composition, excluded by design, not a residual domain module).

## Declared graph (module level, from ProjectReference)

10 edges, all of the form `Modules.<X>` -> `Modules.<Y>.Contracts` (never to
another module's implementation project):

Auditing->Identity, Billing->Multitenancy, Catalog->Files, Chat->Files,
Chat->Identity, Identity->Auditing, Multitenancy->Billing, Notifications->Billing,
Notifications->Chat, Notifications->Multitenancy.

Two module-level 2-cycles exist: Auditing<->Identity and Billing<->Multitenancy.
At the PROJECT level there is no cycle (implementations reference the other
module's Contracts project; Contracts projects never reference back), so the
build is acyclic; the cycles appear only when both projects of a module folder
are aggregated to one node. Recorded as `cycles: 2` with this note, since the
metric is defined at module level.

## Guarded / optional edges

None found: no conditional compilation (`#if`) or reflection-guarded
cross-module references. `guarded_violations` = 0 (and violations = 0 anyway).

## InternalsVisibleTo

7 occurrences, all granting visibility to the module's own test assemblies
(`<Module>.Tests`, `Integration.Tests`). Zero cross-module grants: no
boundary weakening between modules.

## Adapter deltas from the paper's metric definitions

- `newman_q` uses a file-level graph where intra-module cohesion edges are
  approximated by same-directory chains plus scanned cross-module reference
  edges (C# has no per-file import graph tool available without the .NET SDK;
  see caveats in metrics.json).
- Architecture tests (src/Tests/Architecture.Tests: NetArchTest-style suite,
  16 test classes incl. ModuleArchitectureTests, ContractsPurityTests,
  CircularReferenceTests, LayerDependencyTests) could NOT be executed: no
  dotnet SDK on the measurement machine. They run and block in CI
  (.github/workflows/backend.yml unit-test loop includes Architecture.Tests).
