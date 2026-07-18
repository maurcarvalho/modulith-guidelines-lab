# Module map: OrchardCMS/OrchardCore

- Repo: OrchardCMS/OrchardCore
- Clone URL: https://github.com/OrchardCMS/OrchardCore.git
- Pinned SHA: 6b7e61a9c552f1e16147d6df13bd2ad360ca5b22
- Clone date: 2026-07-17
- Evaluator agent: dotnet-modularity-evaluator (Phase 2 SCREENING, group B)
- Frozen at screening; blind rule respected (no dependency graph, CCI, or ISI computed).

## Chosen method

Explicit boundary config (playbook §2 priority 1): OrchardCore's own module system.
Each directory under `src/OrchardCore.Modules/` is a module with (a) its own csproj
(compiled as a separate assembly, loaded by the OrchardCore shell), and (b) a
`Manifest.cs` carrying `[assembly: Module(...)]` and `[assembly: Feature(...)]`
attributes; the `Dependencies = [...]` arrays on Feature attributes are the project's
own declared dependency graph (126 dependency declarations across the 95 manifests).
This matches the repos.json ground truth ("src/OrchardCore.Modules/* + Manifest.cs
per module"). 95/95 module directories have a Manifest.cs.

## Module list (name -> path globs)

95 named modules, one per directory under `src/OrchardCore.Modules/` (glob
`src/OrchardCore.Modules/<Name>/**`). Full list and globs in orchardcore.json.

Companion-project attribution: 67 projects under `src/OrchardCore/` whose name is
`<ModuleName>` or starts with `<ModuleName>.` (longest-prefix match; e.g.
`OrchardCore.Contents.Core`, `OrchardCore.Users.Abstractions`,
`OrchardCore.Autoroute.Core`) are attributed to their owning module (48 modules have
at least one companion). Rationale: OrchardCore's convention places a module's
public contract (Abstractions) and shared implementation (Core) projects in
`src/OrchardCore/`, and cross-module compile-time integration goes through those
projects; leaving them in the residual would erase the modules' declared public
surface. This attribution is the map's main judgment call; recorded here for
cross-examination.

## Residual module

`platform-core` (residual = true): the 35 remaining project dirs under
`src/OrchardCore/` that name-match no module: the framework substrate
(OrchardCore, OrchardCore.Abstractions, ContentManagement*, DisplayManagement*,
Data*, Infrastructure*, ResourceManagement*, FileStorage*, Mvc.Core, Logging.*,
Shells.Azure, SourceGenerators, *.Targets packaging projects,
Configuration.KeyVault, MetaWeblog.Abstractions). Every module depends on this
substrate by construction; treating it as a designed module would saturate fan-in.
Metrics involving it describe the remainder, not a designed module.

`module_map_coverage` = 0.8394 (5,986 files in named modules / 7,131 mapped files;
mapped scope = src/OrchardCore.Modules/** + src/OrchardCore/**, exclusions applied).

## Exclusions (canonical list, shared by LOC, graph, CCI)

- Generated/vendored: `**/wwwroot/**` (compiled asset output + vendored JS libs;
  `OrchardCore.Resources/wwwroot` alone is 69 MB of vendored jQuery/Bootstrap etc.;
  source assets live in each module's `Assets/`), `**/bin/**`, `**/obj/**`,
  `**/node_modules/**`, `*.min.js`, `*.min.css`, lockfiles.
- Locale data: `**/Localization/**` (.po files).
- Hosts (deployable shells, not modules): `src/OrchardCore.Cms.Web/**`,
  `src/OrchardCore.Mvc.Web/**`, `src/OrchardCore.AspireHost/**`.
- Out of module system: `src/OrchardCore.Build/**`, `src/Templates/**`, `src/docs/**`,
  `docs/**`, `test/**` (for graph/public-surface; module-owned tests would count for
  CCI, but OrchardCore keeps tests in the top-level `test/` tree, not per module).
- Themes: `src/OrchardCore.Themes/**` (6 theme packages with Manifest.cs; they are
  shell-loadable extensions but UI skins, not domain modules; excluded from the map,
  logged here).

## Scope decisions (logged)

- loc_application counts src/ source languages (C#, Razor, JS, TS, SCSS, CSS, LESS,
  HTML, liquid, Pug) = 325,263; JSON/Markdown/SVG/MSBuild/XML data excluded.
  Frontend source under module `Assets/` counts; compiled `wwwroot/` does not.
- Declared graph (for measurement phase): Manifest.cs Feature `Dependencies` arrays,
  feature-id -> owning-module mapping. NOTE: modules' csproj files contain ZERO
  module-to-module ProjectReferences (verified: 0 matches); compile-time integration
  is exclusively via companion Abstractions/Core projects and the platform substrate,
  runtime integration via the shell's feature/DI system. The interesting actual-graph
  edges at measurement will be (a) ProjectReferences into other modules' companion
  projects and (b) manifest feature dependencies.
- Known invisible channels for the measurement phase (named, not counted at
  screening per the blind rule): shell DI feature activation by string feature id,
  content-type/content-part string references (ContentManagement is stringly-typed
  by design), Liquid/Razor shape and template overrides across modules, workflow
  activity registry, GraphQL schema contributions, recipe step names,
  `InternalsVisibleTo` (observed for OrchardCore.Tests; cross-module occurrences to
  be counted at measurement).

## Merge convention / bot audit (screening facts)

- Squash: 3 merge vs 530 non-merge commits in the last 6 months; 193/200 recent
  subjects end in `(#NNNN)`.
- Bot/service accounts found (Amendment 2 pattern + audit): renovate[bot],
  github-actions[bot], allcontributors[bot], dependabot[bot]; per-repo service
  account: GitHub Copilot coding agent (`198982749+Copilot@users.noreply.github.com`,
  36 commits in 24 mo) — excluded as bot-authored.

## Measurement-phase annotations (Phase 3, 2026-07-18)

- Declared graph realized: 185 feature-dependency declarations across 178
  feature ids in the 95 manifests (the screening figure of 126 counted
  `Dependencies` lines, not individual declarations) collapse to 104 direct
  module-level edges. Constant feature ids (UserConstants.Features.*, OpenId/
  Facebook/TwitterConstants) resolved against `const string` definitions; 0
  unresolved, 0 deps mapping outside the 95 modules.
- Actual graph: union of csproj ProjectReferences (compiler-exact, 396 module
  edges, zero direct module-to-module; all via companion Abstractions/Core
  projects) and C# using-directive scan (456 module edges; SDK-style
  ProjectReferences flow transitively, so using edges legally exceed direct
  csproj edges) = 520 edges. Graph precision: scan-verified.
- Namespace-resolution decisions (logged for cross-examination):
  (1) 14 namespaces are co-declared by platform-core and a named module
  (e.g. OrchardCore.Settings, OrchardCore.DisplayManagement,
  OrchardCore.BackgroundTasks; 616 sites): resolved per site by type-level
  matching of the file body against each owner's declared type names; sites
  matching only platform types count as platform refs (573), extension-method
  -only imports fall back to the namespace home module (41) or platform (50).
  (2) 27 cross-module namespace-squatting declarations (a module declaring
  types in another module's namespace, the extension-method idiom) counted as
  a channel; a site in the squatter's own squatted namespace is self-reference.
  (3) Sites resolving to platform-core (4,373) are excluded from
  module-to-module metrics; every one of the 95 modules references the
  platform substrate (94 csproj edges into it), as the map predicted.
- Guarded/optional violation edges: none observed; no #if guards on
  cross-module usings; optionality is expressed as separate manifest feature
  ids, not conditional code.
- Residual (platform-core) excluded from edges_actual, fan/instability,
  newman_q (named-module files only), violations; its saturation is reported
  separately in metrics.json caveats.
- Merging rule: string channels (feature-id literals, RequireFeatures,
  recipes) are counted in string_reference_channels and NEVER merged into
  graph edges.
- Razor (.cshtml/.liquid) cross-module template references not scanned (C#
  only); named as an invisible channel.
