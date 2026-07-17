# Module map: abpframework/abp

- Repo: abpframework/abp
- Clone URL: https://github.com/abpframework/abp.git
- Pinned SHA: b86ef96606a00ef533ecbf9d3680ca1be4f736b6
- Clone date: 2026-07-17
- Evaluator agent: dotnet-modularity-evaluator (Phase 1 calibration, group D)
- Protocol state: lab tree at evaluation time (pre-first-commit; EVALUATION-PROTOCOL.md + MEASUREMENT_PLAYBOOK.md as of 2026-07-17)

## Chosen method

Explicit boundary config (playbook §2 priority 1): the repository's own module system.
Each directory under `modules/` is a shipped ABP application module with (a) its own
solution, (b) a set of `.csproj` projects whose `<ProjectReference>` declarations are
the compiler-enforced dependency graph, and (c) `AbpModule` classes carrying
`[DependsOn(typeof(...))]` attributes, ABP's declared module graph. This matches the
repos.json ground truth ("modules/* with an AbpModule per module").

## Scope decision (logged per task instruction)

The module system measured is the `modules/*` tree (18 named modules). The
`framework/` core is SCOPED OUT as platform substrate, not treated as a module:
every module depends on it by construction (260 `[DependsOn]` refs and 268
ProjectReference sites from modules into framework were counted and reported
separately as platform edges), so including it as a 19th module would trivially
saturate fan-in and dependency attraction and drown the inter-module signal.
`templates/`, `studio/`, `npm/`, `abp_io/`, top-level `docs/` (repo documentation,
distinct from the Docs MODULE at `modules/docs`), `tools/`, `test/` are out of the
module system.

## Module list (name -> path glob)

18 named modules, one glob each: `modules/<name>/**` for
account, audit-logging, background-jobs, basic-theme, blob-storing-database,
blogging, client-simulation, cms-kit, docs, feature-management, identity,
identityserver, openiddict, permission-management, setting-management,
tenant-management, users, virtual-file-explorer.

Residual module: none. `module_map_coverage` = 1.0 over the mapped scope.

Known impurity (logged, kept): `modules/identity/src/Volo.Abp.PermissionManagement.Domain.Identity`
is a permission-management extension project physically located in the identity
module folder; path-based assignment puts it in `identity`. It contributes to the
identity->permission-management edge, which is declared anyway.

## Exclusions

- Vendored/generated (canonical list, shared by LOC, graph, CCI): node_modules,
  wwwroot/libs, bin, obj, Migrations, *.min.js, *.min.css, lockfiles.
- Graph + public-surface scope additionally excludes module harness trees
  `modules/*/{test,host,app,demo}` (dev host apps and test projects; the cms-kit
  `host/` apps alone added 9 spurious module edges before this exclusion).
- Tests policy: test/harness projects are EXCLUDED from cross-module edges but
  INCLUDED as module-owned files for CCI (test co-change is co-change).
- LOC application scope: `framework/src` + `modules/*/src`, excluding tests,
  Localization data, and data-asset languages (JSON, Markdown, SVG, XSD, MSBuild
  scripts); see data/raw/abp/commands.sh.

## Declared vs actual graph

- Declared: 15 module-level edges from `[DependsOn(typeof(...))]` (parsed by
  scripts/abp_dependson.py; 0 unresolved typeofs).
- Actual: 15 module-level edges from `<ProjectReference>` (scripts/csproj_graph.py,
  compiler-enforced, tool-resolved). The two sets are IDENTICAL: 0 violations,
  0 declared-unused edges, 0 cycles.
- Guarded/optional violation edges: none observed (guarded_violations = 0).

## Namespace-resolution caveats (false positives dismissed by inspection)

A `using`-directive scan (scripts/abp_using_sites.py, 152 cross-module sites)
initially suggested 4 extra edges: account->users, basic-theme->users,
openiddict->users, permission-management->users. Type-level inspection showed all
4 are artifacts of the SPLIT `Volo.Abp.Users` namespace: `ICurrentUser`/`CurrentUser`
live in framework `Volo.Abp.Security` under that namespace; 3 pairs use only those
framework types, and the openiddict and account/Manage sites are vestigial unused
using directives. `Volo.Abp.BackgroundJobs` is likewise shared between framework
runtime packages and the background-jobs module and was excluded from using-based
resolution. Conclusion: no namespace-level boundary crossings into non-public
module internals were found inside allowed references.

## Adapter deltas from paper metric definitions

1. newman_q computed on the PROJECT-level reference graph (201 non-test module
   projects) under the module partition, not the file-level graph: C# file-level
   reference resolution needs Roslyn and no dotnet SDK is available in the
   environment (tooling-failed at file granularity; project granularity is exact).
2. api_boundary_ratio computed at project-reference granularity: cross-module
   ProjectReference edges whose target project is a declared-surface project
   (*.Application.Contracts, *.Domain.Shared, *.HttpApi.Client) / all cross-module
   ProjectReference edges (3/46). ABP's documented convention publishes EVERY src
   project as a public NuGet package and integrates same-layer (Domain->Domain), so
   the contracts-only surface definition structurally under-reads this ecosystem.
3. contract_stability proxied by the retained-file set of declared-surface projects
   between tags 10.4.0 and 10.5.0 (625/625 = 1.0); public-type-level diff would
   require blob checkout of both tags (blobless clone, time-boxed out).
4. complexity_concentration uses public type counts in declared-surface projects
   (contract variant, canonical per .NET surface convention: 5.99); whole-module
   public-type variant also recorded (4.59). Largest module: cms-kit in both.
