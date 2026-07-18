# Module map: nopSolutions/nopCommerce

- Clone URL: https://github.com/nopSolutions/nopCommerce.git
- Pinned SHA: 08720d3f05c16e3636d0bac5b526a18d77b971fb
- Clone date: 2026-07-17
- Frozen at: screening (Phase 2, blind: no Study B metrics computed)

## Chosen method

**explicit-config** (playbook §2 priority 1). The repository's own boundary mechanism
is the plugin system: every directory under `src/Plugins/` is a separate C# project
with a `plugin.json` manifest (SystemName, Group, Version, SupportedVersions) that
declares module identity to the runtime plugin loader. 32 plugin directories, 32
`plugin.json` manifests, 1:1 (verified by diff of directory list vs manifest list).
This matches the ground-truth claim in repos.json (`src/Plugins/* + plugin.json`).

## Module list (33 entries: 32 named + 1 residual)

32 named modules, one per plugin project; name = plugin directory name minus the
`Nop.Plugin.` prefix; glob = `src/Plugins/Nop.Plugin.<Name>/**`. Full list in
`nopcommerce.json` (DiscountRules.CustomerRoles, ExchangeRate.EcbExchange,
ExternalAuth.Facebook, Misc.AzureBlob, Misc.Brevo, Misc.CloudflareImages,
Misc.Dynamics365, Misc.Forums, Misc.News, Misc.NopMobileApp, Misc.OmnibusDirective,
Misc.Omnisend, Misc.Polls, Misc.PowerBI, Misc.RFQ, Misc.WebApi.Frontend, Misc.Zettle,
MultiFactorAuth.GoogleAuthenticator, Payments.CheckMoneyOrder, Payments.Manual,
Payments.PayPalCommerce, Pickup.PickupInStore, Search.Lucene,
Shipping.FixedByWeightByTotal, Shipping.UPS, Sms.Twilio, Tax.Avalara,
Tax.FixedOrByCountryStateZip, Widgets.FacebookPixel, Widgets.GoogleAnalytics,
Widgets.Jotform, Widgets.Swiper).

Plugins are domain-oriented partitions (payment methods, shipping/pickup providers,
tax providers, external auth, search, widgets, storefront feature modules such as
Forums/News/Polls/RFQ), not layer directories; they qualify as named modules.

**RESIDUAL module `core`** = `src/Libraries/**` (Nop.Core, Nop.Data, Nop.Services) +
`src/Presentation/**` (Nop.Web, Nop.Web.Framework). The core is a classic layered
architecture (entities/data/services/presentation); its five projects are LAYERS,
not domain modules, so per protocol they cannot be named modules. Domain-oriented
namespaces exist INSIDE the layers (Nop.Services/Catalog, Nop.Services/Orders, ...)
but they are folder conventions repeated per layer, with no boundary artifact of
their own; treating them as modules would be a structural-convention map overriding
an available explicit-config map, which the playbook priority forbids. The residual
does not count toward the 3-named minimum (satisfied by the 32 plugins).

`module_map_coverage` = files in named modules / all mapped files
= 1122 / (1122 + 3358) = **0.2504** (source files: .cs/.cshtml/.js/.css after
exclusions; Libraries 1157 + Presentation 2201 = 3358 residual files). Low coverage
is the expected shape of a plugin-mechanism platform: the monolithic core carries
~75% of the mapped files. Metrics involving `core` at measurement time describe the
layered remainder, not a designed module.

## Exclusions (one canonical list, reused by LOC, graph, CCI)

- `src/Tests/**` (Nop.Tests: test code; no plugin owns test files in this repo,
  all tests live in the central Nop.Tests project)
- `upgradescripts/**` (historical SQL upgrade scripts, 53k lines, not application
  code at HEAD)
- `src/Build/**` (MSBuild helper project ClearPluginAssemblies)
- `src/Presentation/Nop.Web/App_Data/**` (localization XML ~21k lines, browscap
  data, installation locale files)
- `src/Presentation/Nop.Web/wwwroot/lib/**` and `wwwroot/lib_npm/**` (vendored
  frontend libraries, ~43 MB)
- `**/bin/**`, `**/obj/**`, `**/node_modules/**`, lockfiles

## Declared-graph shape (recorded for measurement phase; no metrics computed here)

Each plugin csproj carries exactly ONE `<ProjectReference>`, and it points at
`src/Presentation/Nop.Web/Nop.Web.csproj` (verified on Tax.Avalara and
Payments.Manual; grep count = 1 reference per plugin csproj). So the declared graph
is a pure star: every plugin depends (transitively, via Nop.Web) on the ENTIRE
core including the presentation layer; no plugin declares a reference to another
plugin. Plugin build output is redirected into `src/Presentation/Nop.Web/Plugins/
<SystemName>` (csproj `<OutputPath>`), i.e. plugins deploy INSIDE the single Nop.Web
application and are loaded by reflection at startup.

## Merge convention / bot audit

- Merge convention: **merge-commit** (440 merge commits vs 842 non-merge in the 24
  months before the pin; merge subjects are `Merge branch '...' into develop`;
  recent non-merge subjects rarely carry `(#NNNN)` squash suffixes: 3/200).
- Bot/service accounts: none found. Amendment 2 pattern matched 0 authors in the
  24-month window; full-history author audit (`git log --format='%an' | sort -u`)
  surfaced no bot-like accounts.

## Known invisible channels (for measurement phase, named not counted at screening)

ASP.NET Core DI container registrations (INopStartup per plugin), event consumers
(IConsumer<T> event bus), reflection-based plugin loading via plugin.json SystemName
strings, widget zone string identifiers, scheduled task type-name strings, Razor
view overrides by path convention.
