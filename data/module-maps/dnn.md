# Module map: dnnsoftware/Dnn.Platform

- Clone URL: https://github.com/dnnsoftware/Dnn.Platform.git
- Pinned SHA: cd16387d02cbb224fd187f68efa034b352b09c8d
- Clone date: 2026-07-17
- Frozen at: Phase 2 screening (blind rule respected: no dependency graph, no CCI, no ISI)

## Chosen method

`explicit-config` (playbook §2 priority 1). The `.dnn` XML package manifest is DNN's
native extension-boundary declaration: each manifest declares a package (module,
connector, authentication system, provider, skin, persona-bar extension) with its
owned folders and assemblies. 59 manifests exist at HEAD; 23 of them package
third-party redistributables (`DNN Platform/Components/*`: Newtonsoft, SharpZipLib,
MailKit, ASP.NET MVC/WebApi; `DNN Platform/JavaScript Libraries/*`: jQuery, Knockout,
etc.) or build symbols (`Build/Symbols`) and are vendored-packaging, not domain
modules. The remaining 36 first-party manifests map to **31 named modules** after
merging manifest pairs and dropping samples:

- `RazorHost.dnn` + `Manifest.dnn` in the same folder = one module (RazorHost).
- `DnnExportImport` + `DnnExportImportLibrary` = one module (single manifest
  `dnn_SiteExportImport.dnn` spans both projects).
- The 3 `Modules/Samples/Dnn.ContactList.*` manifests are documentation samples,
  excluded (logged decision; they are not part of the deployed platform build).
- `DotNetNuke.ClientAPI.dnn` (WebUtility) packages a core framework library; the
  project is assigned to the residual core, its manifest is packaging, not a domain
  boundary.
- `Dnn.PersonaBar.Extensions.dnn` is one package manifest covering the persona-bar
  extension suite; its per-area frontends live in `Dnn.AdminExperience/ClientSide/*`
  and are mapped into the same module.

## Module list

31 named modules; see `dnn.json` for the canonical name -> glob map. Families:
11 content/feature modules (`DNN Platform/Modules/*`), 1 admin module (Console),
4 connectors, 1 JWT auth service, 4 OAuth authentication providers, 5 provider
implementations (caching, client-capability, folder, HTML editor) + 2 SMTP OAuth
providers, 1 skin (Aperture), 3 admin-experience modules (PersonaBar.Extensions,
PersonaBar.UI, EditBar).

## Residual module

`dnn-core` (residual, does not count toward the 3-named minimum): the DotNetNuke
framework core (`DNN Platform/Library`, the `DotNetNuke.*` framework projects,
`HttpModules`, `Controls`, `Syndication`, `Dnn.ClientSide`, the source generators,
and the deployable web root `DNN Platform/Website`). Metrics touching it describe
the platform remainder, not a designed module.

`module_map_coverage` = 3000 / 6056 = **0.495** (source files in named modules /
all mapped source files; extensions counted: cs, vb, js, jsx, ts, tsx, ascx, aspx,
cshtml, less, css, scss, sql; designer files and exclusions below removed).

## Exclusions (one canonical list, reused by LOC, graph, CCI)

- Tests: `DNN Platform/Tests/**`, `Dnn.AdminExperience/Tests/**`, `**/*.Tests/**`
- Vendored: `DNN Platform/Components/**`, `DNN Platform/JavaScript Libraries/**`,
  `Website/Resources/Shared/components/**` (Monaco, SimpleMDE, etc.),
  `Website/Resources/Shared/scripts/jquery/**`, `**/node_modules/**`
- Generated: `**/obj/**`, `**/bin/**`, `**/*.designer.cs`, `**/*.Designer.cs`
- Locales/data: `**/*.resx`
- Build tooling: `Build/**`, `Packages/**`
- Samples: `DNN Platform/Modules/Samples/**`

## Bot / service-account authors (Amendment 2 audit)

- `dependabot[bot]` (178 commits in 24 mo)
- `github-actions[bot]` (31)
- `DNN Platform CI Bot <noreply@dnncommunity.org>` (14; per-repo service account
  found by audit, add to exclusion pattern for CCI)

## Guarded-edge annotations

None recorded at screening (Phase 3 concern).

## Adapter deltas from the paper's metric definitions

None yet. Phase 3 notes: `.dnn` manifests declare package identity, owned folders,
and package-level `<dependencies>` (mostly on core version, not on sibling
extensions), so `edges_declared` will likely be near-empty at the extension level;
the csproj `<ProjectReference>` graph (79 csproj files, 72 ProjectReference entries)
is the compiler-enforced declared graph and should be recorded alongside. Known
invisible channels to count in Phase 3: `Reflection.CreateObject`/`BuildManager`
string-based type loading, manifest-declared ascx control paths under
`Website/DesktopModules`, `IServiceCollection` DI wiring, ModulePipeline, JS
ServicesFramework endpoints.
