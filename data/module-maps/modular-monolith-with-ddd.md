# Module map: kgrzybek/modular-monolith-with-ddd

- Repo: kgrzybek/modular-monolith-with-ddd
- Clone URL: https://github.com/kgrzybek/modular-monolith-with-ddd.git
- Pinned SHA: 91c8ef24b4cb6ef558c95d8267fa07d68c7059f8
- Clone date: 2026-07-17
- Evaluator agent: dotnet-modularity-evaluator (Phase 1 calibration, group D)
- Protocol state: lab main branch at evaluation time (pre-commit working tree)

## Chosen method

**Explicit boundary config** (playbook §2 priority 1). Two mutually consistent
declared artifacts:

1. `src/Modules/<Name>/` directory convention with one folder per bounded context,
   each containing Application / Domain / Infrastructure / IntegrationEvents
   csproj projects. `.csproj` `<ProjectReference>` elements form a machine-readable,
   compiler-enforced declared dependency graph.
2. NetArchTest architecture-test projects (`src/Tests/ArchTests` +
   `src/Modules/*/Tests/ArchTests`, 118 test methods, NetArchTest.Rules 1.3.2)
   declaring layer and boundary rules beyond compilation.

This matches the repos.json ground_truth ("src/Modules/*; architecture tests
(NetArchTest)"). Ground truth found: yes.

## Module list (name -> path globs)

| Module | Globs |
|---|---|
| Administration | `src/Modules/Administration/**` |
| Meetings | `src/Modules/Meetings/**` |
| Payments | `src/Modules/Payments/**` |
| Registrations | `src/Modules/Registrations/**` |
| UserAccess | `src/Modules/UserAccess/**` |

5 named modules; no residual module (`residual: null`).

## Context units that are NOT modules (excluded from module metrics)

- `src/API/**` — composition root / host (ASP.NET Core). Wires all five modules.
- `src/BuildingBlocks/**` — shared kernel (EventBus, Outbox/Inbox plumbing,
  domain base classes). Every module depends on it by design; counting it as a
  module would fabricate a god module out of a declared shared kernel.
- `src/Database/**` — SSDT database project + migrator; SQL organized in
  per-module schema folders (administration, meetings, payments, registrations,
  users, app). Used as schema-separation evidence (Study A), not as a module.
- `src/Tests/**` — system-level test projects (ArchTests, IntegrationTests, SUT).

`module_map_coverage` = non-test .cs files in named modules / all non-test .cs
files in mapped scope (modules + API + BuildingBlocks) = 807 / 912 = 0.885.
The remainder is the documented host and shared kernel, not an unnamed residual.

## Exclusions

- `**/obj/**`, `**/bin/**` (generated), `docs/**` (prose + images), `build/**`
  (Nuke build scripts), `.github/**`, `*.sln`, lockfiles.
- Tests policy: test projects excluded from the cross-module reference graph and
  from LOC-application; module-owned test files DO count as module files for CCI
  (test co-change is co-change, playbook §4).
- LOC scope decision: `src/Database` SQL (3,588 lines app scope) counted in
  `loc_application` (schema of the single deployable, organized per module);
  logged here because the module graph scopes it out.

## Declared graph (csproj ProjectReference, module level, direct)

13 directed module edges from 14 cross-module ProjectReference entries.
12 of 14 project-level references point at `*.IntegrationEvents` contract
projects. The remaining 2 are Registrations.Infrastructure ->
UserAccess.Application and UserAccess.Infrastructure: the documented
strangler-style gateway (`UserAccessGateway`, `UserAccessAutofacModule`) added by
"Extract registrations (#309)", a deliberate pre-extraction proxy, not drift.

## Guarded / deliberate edge annotations

- Registrations -> UserAccess (non-contract): deliberate, declared in csproj,
  documented extraction gateway. NOT a violation (present in the declared direct
  graph); annotated so ISI/ABR readers do not over-read it. The
  `UserAccessAutofacModule` site reaches `UserAccess.Infrastructure` (another
  module's composition internals) — the one intrusive-coupling site in the repo.
- `guarded_violations` = 0 (violation set is empty).

## Adapter deltas from the paper's metric definitions

- `complexity_concentration` public surface = public types in each module's
  declared surface (IntegrationEvents project + Application/Contracts dir),
  counts: Administration 9, Meetings 11, Payments 10, Registrations 12,
  UserAccess 10.
- `newman_q` file-level reference graph built by C# type-name resolution
  (declared type index + using-directive visibility), not a Roslyn semantic
  model; 807 nodes, 1963 undirected deduped edges.
- Actual module edges are namespace-qualified using-directive sites resolved to
  projects via RootNamespace defaults ( = project name); project-level violations
  are structurally impossible in .NET (an unreferenced project's namespace does
  not compile), so the interesting layer is namespace-level surface analysis,
  reported via api_boundary_ratio and the annotation above.
