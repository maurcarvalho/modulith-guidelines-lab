# ISI sample: OrchardCMS/OrchardCore

- Repo: OrchardCMS/OrchardCore
- Clone URL: https://github.com/OrchardCMS/OrchardCore.git
- Pinned SHA: 6b7e61a9c552f1e16147d6df13bd2ad360ca5b22
- Clone date: 2026-07-17
- Evaluator agent: dotnet-modularity-evaluator (Phase 3 full evaluation)
- Sampling design: fixed two-stage (protocol step 9); module pairs drawn with
  probability proportional to reference-site weight, then one uniform-random
  non-test site within the pair; seed 42 (`random.seed(42)` in
  scripts/orchardcore_graph.py); frame = 1,857 cross-module using-directive
  sites among the 95 named modules (test/ tree excluded by the frozen map).
- Classification: Khononov four levels (contract / model / functional /
  intrusive), LLM first pass, all 20 snippets read in context by the evaluator
  (verified_share 1.0).
- Level rule applied: implementing or consuming an interface / extension-point
  base class published for consumers = contract (even when the type is hosted
  outside a `.Abstractions` project; OrchardCore hosts some extension points in
  main/Core projects); consuming another module's data/constants types = model;
  reusing another module's implementation classes = functional; reaching
  internals not intended for consumers = intrusive.

## Result

ISI = contract / total = 17 / 20 = 0.85 (>= 0.8 default: pass).
Model 1/20, functional 2/20, intrusive 0/20.

## Classifications

| # | src -> dst | site | surface tier | level |
|---|---|---|---|---|
| 0 | Notifications -> Liquid | src/OrchardCore.Modules/OrchardCore.Notifications/Drivers/NotifyUserTaskActivityDisplayDriver.cs:6 `using OrchardCore.Liquid;` | abstractions | contract: consumes ILiquidTemplateManager (Liquid.Abstractions DI interface) |
| 1 | Roles -> Users | src/OrchardCore.Modules/OrchardCore.Roles/Services/RoleClaimsProvider.cs:6 `using OrchardCore.Users.Services;` | abstractions | contract: implements IUserClaimsProvider, consumes IUser (Users.Abstractions) |
| 2 | Contents -> Users | src/OrchardCore.Modules/OrchardCore.Contents/Drivers/OwnerEditorDriver.cs:11 `using OrchardCore.Users;` | core | contract: UserManager\<IUser\>; IUser is the published user abstraction |
| 3 | Queries -> Deployment | src/OrchardCore.Modules/OrchardCore.Queries/Deployment/AllQueriesDeploymentSource.cs:4 `using OrchardCore.Deployment;` | abstractions | contract: implements DeploymentSource base + DeploymentPlanResult (Deployment.Abstractions extension point) |
| 4 | AzureAI -> Contents | src/OrchardCore/OrchardCore.AzureAI.Core/Services/AzureAISearchService.cs:4 `using OrchardCore.Contents.Indexing;` | core | model: consumes Contents' indexing key/constant types from Contents.Core to shape index documents |
| 5 | AuditTrail -> Navigation | src/OrchardCore.Modules/OrchardCore.AuditTrail/Startup.cs:18 `using OrchardCore.Navigation;` | internal | contract: registers admin-menu INavigationProvider (designed extension point, hosted outside an Abstractions assembly) |
| 6 | Contents -> Sitemaps | src/OrchardCore.Modules/OrchardCore.Contents/Sitemaps/ContentTypesSitemapSourceModifiedDateProvider.cs:3 `using OrchardCore.Sitemaps.Builders;` | abstractions | contract: extends SitemapSourceModifiedDateProviderBase (Sitemaps.Abstractions) |
| 7 | Media.Azure -> Media | src/OrchardCore.Modules/OrchardCore.Media.Azure/Startup.cs:19 `using OrchardCore.Media.Core.Events;` | core | functional: reuses Media.Core media-event handler implementation base (shared implementation, not contract) |
| 8 | Resources -> Liquid | src/OrchardCore.Modules/OrchardCore.Resources/Liquid/LinkTag.cs:5 `using OrchardCore.Liquid;` | abstractions | contract: liquid tag implemented against Liquid.Abstractions template contract |
| 9 | Lucene -> Queries | src/OrchardCore.Modules/OrchardCore.Lucene/DataMigrations/LuceneQueryMigrations.cs:2 `using OrchardCore.Queries.Core;` | core | functional: migration invokes Queries.Core implementation services to rewrite stored queries |
| 10 | Indexing -> Recipes | src/OrchardCore/OrchardCore.Indexing.Core/Recipes/RebuildIndexStep.cs:7 `using OrchardCore.Recipes.Services;` | abstractions | contract: extends NamedRecipeStepHandler / RecipeExecutionContext (Recipes.Abstractions) |
| 11 | Sms -> Notifications | src/OrchardCore.Modules/OrchardCore.Sms/Startup.cs:6 `using OrchardCore.Notifications;` | internal | contract: registers SMS notification method against INotificationMethodProvider extension point (hosted in module main assembly) |
| 12 | Search -> Indexing | src/OrchardCore.Modules/OrchardCore.Search/Drivers/SearchSettingsDisplayDriver.cs:7 `using OrchardCore.Indexing;` | abstractions | contract: consumes IIndexProfileStore (Indexing.Abstractions) |
| 13 | ReCaptcha -> Settings | src/OrchardCore.Modules/OrchardCore.ReCaptcha/Drivers/RegisterUserFormDisplayDriver.cs:6 `using OrchardCore.Settings;` | internal (tier-3 home fallback) | contract: site-settings interface consumption; namespace shared with platform-core, resolution to the Settings module is the home-module fallback (noted) |
| 14 | DataLocalization -> Deployment | src/OrchardCore.Modules/OrchardCore.DataLocalization/Deployment/AllDataTranslationsDeploymentSource.cs:4 `using OrchardCore.Deployment;` | abstractions | contract: implements IDeploymentSource |
| 15 | Users -> Workflows | src/OrchardCore.Modules/OrchardCore.Users/Workflows/Activities/AssignUserRoleTask.cs:7 `using OrchardCore.Workflows.Models;` | abstractions | contract: extends TaskActivity + IWorkflowExpressionEvaluator (Workflows.Abstractions) |
| 16 | ContentFields -> Indexing | src/OrchardCore.Modules/OrchardCore.ContentFields/Indexing/HtmlFieldIndexHandler.cs:2 `using OrchardCore.Indexing;` | abstractions | contract: extends ContentFieldIndexHandler extension point |
| 17 | ContentFields -> ContentTypes | src/OrchardCore.Modules/OrchardCore.ContentFields/Settings/HtmlFieldMonacoEditorSettingsDriver.cs:7 `using OrchardCore.ContentTypes.Editors;` | abstractions | contract: extends ContentPartFieldDefinitionDisplayDriver (ContentTypes.Abstractions) |
| 18 | Media.ImageSharpV3 -> Media | src/OrchardCore.Modules/OrchardCore.Media.ImageSharpV3/Startup.cs:4 `using OrchardCore.Media.Processing;` | abstractions | contract: services.Replace of IImageProcessingEngine (published interface; Replace is a DI-level override of the default implementation, noted) |
| 19 | Roles -> Security | src/OrchardCore/OrchardCore.Roles.Abstractions/ISystemRoleProvider.cs:1 `using OrchardCore.Security;` | internal | contract: contract-to-contract, Roles' own Abstractions interface returns IRole (published role abstraction hosted in Security module namespace) |

## Reading

The sample saturates at contract level for a structural reason: OrchardCore's
dominant cross-module integration idiom is implementing another module's
extension-point base class or interface (deployment sources, workflow
activities, index handlers, navigation providers, recipe steps) and letting the
shell's DI compose them. The non-contract minority is Core-companion reuse
(shared implementation projects) rather than intrusive reach; zero intrusive
sites were drawn. Caveat: three of the 17 contract sites (5, 11, 13) integrate
through extension points hosted OUTSIDE `.Abstractions` assemblies, so
contract-level ISI is higher than the Abstractions-only API Boundary Ratio
(0.596) suggests; the two metrics disagree on where the "surface" line is, and
that disagreement is itself a finding about convention-based surfaces.
