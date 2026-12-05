# ISI sample extension (sampling-sensitivity check): orchardcore

**Unverified LLM ratings.** These 60 labels were produced by an LLM applying the
decision tree of `analysis/ISI_Classification_Rulebook.md` (including the Section 4
utility-function convention). No author verification was done. They serve only the
sample-size sensitivity check of `analysis/EXTENSION-PLAN.md` section E3 and do not
replace or modify the frozen 20-site value in `data/raw/orchardcore/metrics.json`.

- Pinned SHA: 6b7e61a9c552f1e16147d6df13bd2ad360ca5b22 (HEAD of `workdir/orchardcore` verified against `data/repos.csv`)
- Frame: 1857 cross-module reference sites, 456 module pairs (same frame as the frozen sample)
- Draw: `scripts/isi_ext_draw_orchardcore.py`, seed 20261118, two-stage (pair with probability
  proportional to site weight, then one uniform site in the pair); the 20 frozen
  sites are excluded; 70 raw draws, 8 rejected as scan artifacts and
  replaced from the same seeded stream. Draw output: `data/raw/orchardcore/isi-ext-candidates.json`.
- Each site was read in the source at the pinned SHA: the referencing code and the
  definition of the referenced target.

## Result

| Sample | n | contract | model | functional | intrusive | ISI |
|---|---|---|---|---|---|---|
| frozen | 20 | 17 | 1 | 2 | 0 | 0.85 |
| new | 60 | 55 | 4 | 1 | 0 | 0.9167 |
| combined | 80 | 72 | 5 | 3 | 0 | 0.9 |

Absolute difference, new 60 vs frozen 20: 0.0667.

## Reading notes

- A site is a frame row (file, line, target module). Rejected draws are pair
  attribution artifacts of the namespace-ownership scan: the using directive is
  real, but no type hosted in the drawn target module is used in the file. The
  frozen 20-site sample kept two rows of this kind (frozen sites 13 and 19) as
  contract; rejecting them here is the stricter reading and is the only procedural
  difference from the frozen sample.
- Level rule as in the frozen sample: published extension point or service
  interface = contract (also when hosted outside an Abstractions project);
  upstream data or constant types = model; reuse of upstream implementation
  classes = functional.

## Rejected draws

- OrchardCore.AzureAI -> OrchardCore.Deployment.Remote | src/OrchardCore.Modules/OrchardCore.AzureAI/Startup.cs:12 | `using OrchardCore.Deployment;` | pair attribution artifact: the using resolves to OrchardCore.Deployment (AddDeployment, Deployment.Abstractions); no Deployment.Remote type is used
- OrchardCore.Queries -> OrchardCore.Deployment.Remote | src/OrchardCore.Modules/OrchardCore.Queries/Startup.cs:4 | `using OrchardCore.Deployment;` | pair attribution artifact: the using resolves to OrchardCore.Deployment (AddDeployment, Deployment.Abstractions); no Deployment.Remote type is used
- OrchardCore.Roles -> OrchardCore.Security | src/OrchardCore/OrchardCore.Roles.Core/DefaultSystemRoleProvider.cs:5 | `using OrchardCore.Security;` | intra-module: Role and IRole are hosted in OrchardCore.Roles.Abstractions, the source module itself
- OrchardCore.Layers -> OrchardCore.Settings | src/OrchardCore.Modules/OrchardCore.Layers/Drivers/LayerSiteSettingsDisplayDriver.cs:8 | `using OrchardCore.Settings;` | pair attribution artifact: the types used are hosted in platform core, none in the target module
- OrchardCore.ContentLocalization -> OrchardCore.Localization | src/OrchardCore.Modules/OrchardCore.ContentLocalization/Drivers/ContentCulturePickerNavbarDisplayDriver.cs:8 | `using OrchardCore.Localization;` | pair attribution artifact: the types used are hosted in platform core, none in the target module
- OrchardCore.RateLimits -> OrchardCore.Deployment.Remote | src/OrchardCore.Modules/OrchardCore.RateLimits/Startup.cs:7 | `using OrchardCore.Deployment;` | pair attribution artifact: the using resolves to OrchardCore.Deployment (AddDeployment, Deployment.Abstractions); no Deployment.Remote type is used
- OrchardCore.ContentLocalization -> OrchardCore.Localization | src/OrchardCore.Modules/OrchardCore.ContentLocalization/Drivers/LocalizationPartDisplayDriver.cs:9 | `using OrchardCore.Localization;` | pair attribution artifact: the types used are hosted in platform core, none in the target module
- OrchardCore.OpenId -> OrchardCore.Security | src/OrchardCore.Modules/OrchardCore.OpenId/Startup.cs:36 | `using OrchardCore.Security;` | pair attribution artifact: the types used are hosted in OrchardCore.Roles.Abstractions and platform core, none in the target module

## Sites

| id | module pair | file:line | snippet | label | deciding question |
|---|---|---|---|---|---|
| E1 | OrchardCore.UrlRewriting -> OrchardCore.Recipes | src/OrchardCore.Modules/OrchardCore.UrlRewriting/Startup.cs:7 | `using OrchardCore.Recipes;` | contract | Q4 yes: DI registration helper for a published extension point |
| E2 | OrchardCore.Elasticsearch -> OrchardCore.Indexing | src/OrchardCore.Modules/OrchardCore.Elasticsearch/Migrations/PermissionMigrations.cs:7 | `using OrchardCore.Indexing;` | contract | Q2 no (the migration rewrites its own permissions); Q4 yes: resolves a published index-profile manager interface |
| E3 | OrchardCore.Search -> OrchardCore.Deployment | src/OrchardCore.Modules/OrchardCore.Search/Deployment/SearchSettingsDeploymentStep.cs:2 | `using OrchardCore.Deployment;` | contract | Q4 yes, Q4a encapsulates: derives from or implements a published extension point |
| E4 | OrchardCore.Facebook -> OrchardCore.Navigation | src/OrchardCore.Modules/OrchardCore.Facebook/StartupPixel.cs:7 | `using OrchardCore.Navigation;` | contract | Q4 yes: DI registration helper for a published extension point |
| E5 | OrchardCore.ReCaptcha -> OrchardCore.Users | src/OrchardCore.Modules/OrchardCore.ReCaptcha/Users/Handlers/LoginFormEventEventHandler.cs:3 | `using OrchardCore.Users;` | contract | Q3 no (only the minimal user interface crosses); Q4 yes, Q4a encapsulates |
| E6 | OrchardCore.ContentTypes -> OrchardCore.Recipes | src/OrchardCore.Modules/OrchardCore.ContentTypes/Startup.cs:12 | `using OrchardCore.Recipes;` | contract | Q4 yes: DI registration helper for a published extension point |
| E7 | OrchardCore.Contents -> OrchardCore.Sitemaps | src/OrchardCore.Modules/OrchardCore.Contents/Sitemaps/ContentTypesSitemapSourceModifiedDateProvider.cs:4 | `using OrchardCore.Sitemaps.Models;` | model | Q3 yes: reads fields of the upstream persisted sitemap-source model (IndexAll, LimitItems, LimitedContentType) |
| E8 | OrchardCore.Contents -> OrchardCore.Liquid | src/OrchardCore.Modules/OrchardCore.Contents/Liquid/ContentItemFilter.cs:4 | `using OrchardCore.Liquid;` | contract | Q4 yes, Q4a encapsulates: derives from or implements a published extension point |
| E9 | OrchardCore.Roles -> OrchardCore.Users | src/OrchardCore.Modules/OrchardCore.Roles/Workflows/Activities/UnassignUserRoleTask.cs:5 | `using OrchardCore.Users.Services;` | contract | Q4 yes, Q4a encapsulates: consumes a published service interface |
| E10 | OrchardCore.Contents -> OrchardCore.Liquid | src/OrchardCore.Modules/OrchardCore.Contents/Liquid/ContentAnchorTag.cs:11 | `using OrchardCore.Liquid;` | contract | Q4 yes: template context type in the published tag signature |
| E11 | OrchardCore.Contents -> OrchardCore.Navigation | src/OrchardCore.Modules/OrchardCore.Contents/AdminNodes/ContentTypesAdminNodeDriver.cs:7 | `using OrchardCore.Navigation;` | contract | Q3 no (no menu-item field is read); Q4 yes: type key of the display-driver extension point |
| E12 | OrchardCore.ContentFields -> OrchardCore.Contents | src/OrchardCore.Modules/OrchardCore.ContentFields/Indexing/UserPickerFieldIndexHandler.cs:2 | `using OrchardCore.Contents.Indexing;` | model | Q3 yes: upstream indexing constants that fix how content is represented in an index (connascence of meaning); same case as frozen site 4 |
| E13 | OrchardCore.Contents -> OrchardCore.Navigation | src/OrchardCore.Modules/OrchardCore.Contents/Deployment/ExportContentToDeploymentTarget/ExportContentToDeploymentTargetStartup.cs:8 | `using OrchardCore.Navigation;` | contract | Q4 yes: DI registration helper for a published extension point |
| E14 | OrchardCore.Contents -> OrchardCore.AuditTrail | src/OrchardCore.Modules/OrchardCore.Contents/AuditTrail/Services/ContentAuditTrailEventHandler.cs:1 | `using OrchardCore.AuditTrail.Services;` | contract | Q4 yes, Q4a encapsulates: derives from or implements a published extension point |
| E15 | OrchardCore.Contents -> OrchardCore.Workflows | src/OrchardCore.Modules/OrchardCore.Contents/Workflows/Activities/UnpublishContentTask.cs:6 | `using OrchardCore.Workflows.Services;` | contract | Q4 yes, Q4a encapsulates: consumes a published service interface |
| E16 | OrchardCore.ContentPreview -> OrchardCore.Liquid | src/OrchardCore.Modules/OrchardCore.ContentPreview/Handlers/PreviewPartHandler.cs:8 | `using OrchardCore.Liquid;` | contract | Q4 yes, Q4a encapsulates: consumes a published service interface |
| E17 | OrchardCore.Tenants -> OrchardCore.Workflows | src/OrchardCore.Modules/OrchardCore.Tenants/Workflows/Activities/SetupTenantTask.cs:14 | `using OrchardCore.Workflows.Services;` | contract | Q4 yes, Q4a encapsulates: consumes a published service interface |
| E18 | OrchardCore.ReverseProxy -> OrchardCore.Settings | src/OrchardCore.Modules/OrchardCore.ReverseProxy/Startup.cs:12 | `using OrchardCore.Settings.Deployment;` | contract | Q4 yes: DI registration helper for a published extension point |
| E19 | OrchardCore.AzureAI -> OrchardCore.Indexing | src/OrchardCore/OrchardCore.AzureAI.Core/Models/SearchIndexDefinition.cs:1 | `using OrchardCore.Indexing.Models;` | model | Q3 yes: holds the upstream index-profile entity as a property of its own definition object |
| E20 | OrchardCore.Elasticsearch -> OrchardCore.Indexing | src/OrchardCore/OrchardCore.Elasticsearch.Core/Services/ElasticsearchSearchContext.cs:2 | `using OrchardCore.Indexing.Models;` | model | Q3 yes: holds the upstream index-profile entity in its search context |
| E21 | OrchardCore.Media.AmazonS3 -> OrchardCore.Media | src/OrchardCore.Modules/OrchardCore.Media.AmazonS3/Startup.cs:18 | `using OrchardCore.Media.Core.Events;` | functional | Q2 yes: registers the upstream Core default cache event handler, shared implementation that must fire at defined points of the media lifecycle; sequential degree; same case as frozen site 7 |
| E22 | OrchardCore.Flows -> OrchardCore.ContentTypes | src/OrchardCore.Modules/OrchardCore.Flows/Settings/FlowPartSettingsDisplayDriver.cs:3 | `using OrchardCore.ContentTypes.Editors;` | contract | Q4 yes, Q4a encapsulates: derives from or implements a published extension point |
| E23 | OrchardCore.Sitemaps -> OrchardCore.Admin | src/OrchardCore.Modules/OrchardCore.Sitemaps/Controllers/SitemapIndexController.cs:8 | `using OrchardCore.Admin;` | contract | Q4 no: published admin routing attribute with primitive arguments |
| E24 | OrchardCore.DataLocalization -> OrchardCore.Deployment | src/OrchardCore.Modules/OrchardCore.DataLocalization/Deployment/TranslationsDeploymentStep.cs:2 | `using OrchardCore.Deployment;` | contract | Q4 yes, Q4a encapsulates: derives from or implements a published extension point |
| E25 | OrchardCore.Markdown -> OrchardCore.Apis.GraphQL | src/OrchardCore.Modules/OrchardCore.Markdown/GraphQL/MarkdownFieldQueryObjectType.cs:8 | `using OrchardCore.Apis.GraphQL;` | contract | Q4 no: domain-free GraphQL resolver helper (Section 4 utility convention) |
| E26 | OrchardCore.Users -> OrchardCore.Deployment | src/OrchardCore.Modules/OrchardCore.Users/Deployment/AllUsersDeploymentStepDriver.cs:1 | `using OrchardCore.Deployment;` | contract | Q4 yes, Q4a encapsulates: derives from or implements a published extension point |
| E27 | OrchardCore.Contents -> OrchardCore.Workflows | src/OrchardCore.Modules/OrchardCore.Contents/Workflows/Activities/RetrieveContentTask.cs:5 | `using OrchardCore.Workflows.Activities;` | contract | Q4 yes: activity result type of the published workflow activity contract |
| E28 | OrchardCore.Forms -> OrchardCore.Workflows | src/OrchardCore.Modules/OrchardCore.Forms/Startup.cs:14 | `using OrchardCore.Workflows.Helpers;` | contract | Q4 yes: DI registration helper for a published extension point |
| E29 | OrchardCore.ContentFields -> OrchardCore.Apis.GraphQL | src/OrchardCore.Modules/OrchardCore.ContentFields/GraphQL/Types/HtmlFieldQueryObjectType.cs:8 | `using OrchardCore.Apis.GraphQL;` | contract | Q4 no: domain-free GraphQL resolver helper (Section 4 utility convention) |
| E30 | OrchardCore.Tenants -> OrchardCore.Workflows | src/OrchardCore.Modules/OrchardCore.Tenants/Workflows/Activities/CreateTenantTask.cs:4 | `using OrchardCore.Workflows.Abstractions.Models;` | contract | Q4 yes: outcome type of the published workflow activity contract |
| E31 | OrchardCore.Autoroute -> OrchardCore.Sitemaps | src/OrchardCore.Modules/OrchardCore.Autoroute/Startup.cs:32 | `using OrchardCore.Sitemaps.Services;` | contract | Q4 yes: registers an implementation of a published provider interface |
| E32 | OrchardCore.Liquid -> OrchardCore.Indexing | src/OrchardCore.Modules/OrchardCore.Liquid/Indexing/LiquidPartIndexHandler.cs:1 | `using OrchardCore.Indexing;` | contract | Q4 yes, Q4a encapsulates: derives from or implements a published extension point |
| E33 | OrchardCore.Facebook -> OrchardCore.Navigation | src/OrchardCore.Modules/OrchardCore.Facebook/AdminMenu.cs:3 | `using OrchardCore.Navigation;` | contract | Q4 yes, Q4a encapsulates: derives from or implements a published extension point |
| E34 | OrchardCore.Users -> OrchardCore.Workflows | src/OrchardCore.Modules/OrchardCore.Users/Workflows/Drivers/UserDisabledEventDisplayDriver.cs:5 | `using OrchardCore.Workflows.Display;` | contract | Q4 yes, Q4a encapsulates: derives from or implements a published extension point |
| E35 | OrchardCore.ContentFields -> OrchardCore.ContentLocalization | src/OrchardCore.Modules/OrchardCore.ContentFields/Services/DefaultContentPickerResultProvider.cs:4 | `using OrchardCore.ContentLocalization;` | contract | Q4 yes, Q4a encapsulates: published aspect object populated through the content manager, only the culture crosses |
| E36 | OrchardCore.Contents -> OrchardCore.Admin | src/OrchardCore.Modules/OrchardCore.Contents/Deployment/Download/DownloadController.cs:6 | `using OrchardCore.Admin;` | contract | Q4 no: published admin routing attribute with primitive arguments |
| E37 | OrchardCore.Autoroute -> OrchardCore.Sitemaps | src/OrchardCore.Modules/OrchardCore.Autoroute/Sitemaps/AutorouteContentTypeProvider.cs:6 | `using OrchardCore.Sitemaps.Builders;` | contract | Q4 yes, Q4a encapsulates: derives from or implements a published extension point |
| E38 | OrchardCore.AzureAI -> OrchardCore.Indexing | src/OrchardCore.Modules/OrchardCore.AzureAI/Drivers/AzureAISearchIndexRebuildDeploymentStepDriver.cs:4 | `using OrchardCore.Indexing;` | contract | Q4 yes, Q4a encapsulates: consumes a published service interface |
| E39 | OrchardCore.Lucene -> OrchardCore.Indexing | src/OrchardCore.Modules/OrchardCore.Lucene/Services/LuceneContentPickerResultProvider.cs:4 | `using OrchardCore.Indexing;` | contract | Q4 yes, Q4a encapsulates: consumes a published service interface |
| E40 | OrchardCore.Workflows -> OrchardCore.Liquid | src/OrchardCore.Modules/OrchardCore.Workflows/Drivers/ForLoopTaskDisplayDriver.cs:4 | `using OrchardCore.Liquid;` | contract | Q4 yes, Q4a encapsulates: consumes a published service interface |
| E41 | OrchardCore.Deployment -> OrchardCore.Navigation | src/OrchardCore.Modules/OrchardCore.Deployment/Controllers/DeploymentPlanController.cs:15 | `using OrchardCore.Navigation;` | contract | Q2 no; Q4 no: generic paging helpers passing primitives (Section 4 utility convention) |
| E42 | OrchardCore.Cors -> OrchardCore.Admin | src/OrchardCore.Modules/OrchardCore.Cors/Controllers/AdminController.cs:5 | `using OrchardCore.Admin;` | contract | Q4 no: published admin routing attribute with primitive arguments |
| E43 | OrchardCore.Roles -> OrchardCore.Recipes | src/OrchardCore.Modules/OrchardCore.Roles/Startup.cs:13 | `using OrchardCore.Recipes;` | contract | Q4 yes: DI registration helper for a published extension point |
| E44 | OrchardCore.Tenants -> OrchardCore.Workflows | src/OrchardCore.Modules/OrchardCore.Tenants/Workflows/Activities/DisableTenantTask.cs:7 | `using OrchardCore.Workflows.Services;` | contract | Q4 yes, Q4a encapsulates: consumes a published service interface |
| E45 | OrchardCore.OpenId -> OrchardCore.Recipes | src/OrchardCore.Modules/OrchardCore.OpenId/Recipes/OpenIdValidationSettingsStep.cs:4 | `using OrchardCore.Recipes.Models;` | contract | Q4 yes: execution context of the published recipe-step contract |
| E46 | OrchardCore.Users -> OrchardCore.AuditTrail | src/OrchardCore.Modules/OrchardCore.Users/AuditTrail/ResetPassword/UserResetPasswordEventHandler.cs:4 | `using OrchardCore.AuditTrail.Services.Models;` | contract | Q4 yes, Q4a encapsulates: integration-dedicated audit event context |
| E47 | OrchardCore.ContentLocalization -> OrchardCore.Sitemaps | src/OrchardCore.Modules/OrchardCore.ContentLocalization/Sitemaps/LocalizedContentItemsQueryProvider.cs:6 | `using OrchardCore.Sitemaps.Builders;` | contract | Q4 yes, Q4a encapsulates: derives from or implements a published extension point |
| E48 | OrchardCore.Resources -> OrchardCore.Liquid | src/OrchardCore.Modules/OrchardCore.Resources/Liquid/StyleBlock.cs:8 | `using OrchardCore.Liquid;` | contract | Q4 yes: template context type of the published templating contract, used to reach the service provider |
| E49 | OrchardCore.Queries -> OrchardCore.Liquid | src/OrchardCore.Modules/OrchardCore.Queries/Sql/Controllers/AdminController.cs:11 | `using OrchardCore.Liquid;` | contract | Q4 yes, Q4a encapsulates: consumes a published service interface |
| E50 | OrchardCore.Sms -> OrchardCore.Workflows | src/OrchardCore.Modules/OrchardCore.Sms/Activities/SmsTask.cs:4 | `using OrchardCore.Workflows.Models;` | contract | Q4 yes: context and expression types of the published workflow activity contract |
| E51 | OrchardCore.Lists -> OrchardCore.AdminMenu | src/OrchardCore.Modules/OrchardCore.Lists/AdminNodes/ListsAdminNode.cs:1 | `using OrchardCore.AdminMenu.Models;` | contract | Q4 yes, Q4a encapsulates: derives from or implements a published extension point |
| E52 | OrchardCore.Lucene -> OrchardCore.Search | src/OrchardCore/OrchardCore.Lucene.Core/Services/LuceneSearchService.cs:5 | `using OrchardCore.Search.Abstractions;` | contract | Q4 yes, Q4a encapsulates: derives from or implements a published extension point |
| E53 | OrchardCore.Contents -> OrchardCore.Admin | src/OrchardCore.Modules/OrchardCore.Contents/Deployment/AddToDeploymentPlan/AddToDeploymentPlanController.cs:4 | `using OrchardCore.Admin;` | contract | Q4 no: published admin routing attribute with primitive arguments |
| E54 | OrchardCore.CustomSettings -> OrchardCore.Deployment | src/OrchardCore.Modules/OrchardCore.CustomSettings/Deployment/CustomSettingsDeploymentStepDriver.cs:3 | `using OrchardCore.Deployment;` | contract | Q4 yes, Q4a encapsulates: derives from or implements a published extension point |
| E55 | OrchardCore.Facebook -> OrchardCore.ContentTypes | src/OrchardCore.Modules/OrchardCore.Facebook/Widgets/Settings/FacebookPluginPartSettingsDisplayDriver.cs:3 | `using OrchardCore.ContentTypes.Editors;` | contract | Q4 yes, Q4a encapsulates: derives from or implements a published extension point |
| E56 | OrchardCore.Search -> OrchardCore.Deployment | src/OrchardCore.Modules/OrchardCore.Search/Deployment/SearchSettingsDeploymentSource.cs:2 | `using OrchardCore.Deployment;` | contract | Q4 yes, Q4a encapsulates: derives from or implements a published extension point |
| E57 | OrchardCore.Placements -> OrchardCore.Navigation | src/OrchardCore.Modules/OrchardCore.Placements/Startup.cs:7 | `using OrchardCore.Navigation;` | contract | Q4 yes: DI registration helper for a published extension point |
| E58 | OrchardCore.ContentFields -> OrchardCore.ContentTypes | src/OrchardCore.Modules/OrchardCore.ContentFields/Settings/LocalizationSetContentPickerFieldSettingsDriver.cs:3 | `using OrchardCore.ContentTypes.Editors;` | contract | Q4 yes, Q4a encapsulates: derives from or implements a published extension point |
| E59 | OrchardCore.Users -> OrchardCore.Admin | src/OrchardCore.Modules/OrchardCore.Users/Drivers/UserMenuNavbarDisplayDriver.cs:1 | `using OrchardCore.Admin.Models;` | contract | Q3 no (empty shape-key entity, no field read); Q4 yes: type key of the display-driver extension point |
| E60 | OrchardCore.Media -> OrchardCore.Navigation | src/OrchardCore.Modules/OrchardCore.Media/MediaCacheAdminMenu.cs:2 | `using OrchardCore.Navigation;` | contract | Q4 yes, Q4a encapsulates: derives from or implements a published extension point |
