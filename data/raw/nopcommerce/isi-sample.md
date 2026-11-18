# ISI sample: nopSolutions/nopCommerce

- Repo: nopSolutions/nopCommerce
- Clone URL: https://github.com/nopSolutions/nopCommerce.git
- Pinned SHA: 08720d3f05c16e3636d0bac5b526a18d77b971fb
- Clone date: 2026-11-18 (module map frozen at blind screening, 2026-07-17)
- Evaluation: held-out replication (analysis/EXTENSION-PLAN.md section E1)
- Sampling design: fixed two-stage (protocol step 9): module pair drawn with
  probability proportional to its reference-site count, then one uniform-random
  site within the pair, without replacement; seed 20261118
  (`random.Random(20261118)` in scripts/nopcommerce_graph.py); frame =
  2214 cross-module reference sites over 32 module pairs (all
  plugin -> core; no test files are in the frozen map). Drawn sites with snippets:
  data/raw/nopcommerce/isi_candidates.json.
- Classification: Khononov four levels by the decision tree of
  analysis/ISI_Classification_Rulebook.md (Q1 to Q4a, first match wins), including
  the Section 4 shared-utility convention. LLM first pass, NOT human-verified:
  verified_share 0.0; provisional by construction.
- Level rule applied on this platform: consuming a service interface or deriving
  from a base type that the core publishes for plugins, with only primitives or the
  plugin's own types crossing = contract; a site where a core domain entity
  (Nop.Core.Domain.*) crosses the boundary = model; shared business rule = functional;
  access to members not intended for plugins = intrusive.
- All 20 drawn sites were read in context and are true references (0 false
  positives), which is also the spot-verification behind graph_precision
  scan-verified.

## Result

ISI = contract / total = 18 / 20 = 0.90 (>= 0.8 default: pass).
Model 2/20, functional 0/20, intrusive 0/20. Wilson 95% interval 0.699 to 0.972.
Utility-convention sites: 8 of 20 (all contract under the convention; under the
stricter pre-convention reading, utility = functional, the value would be 0.50).
Frame context: 244 of 2214 frame sites (11.0%) import a Nop.Core.Domain.*
namespace, the direct signature of model coupling; the sample drew none of those
directly and found model coupling at 2 service-interface sites instead.

## Classifications

| # | src -> dst | site | used types | tree leaf | level: reason |
|---|---|---|---|---|---|
| 0 | Tax.FixedOrByCountryStateZip -> core | src/Plugins/Nop.Plugin.Tax.FixedOrByCountryStateZip/Domain/TaxRate.cs:1 (using `Nop.Core`) | BaseEntity | Q4 | contract: extension-point base: plugin entity derives from the published BaseEntity (carries Id only) |
| 1 | Misc.Omnisend -> core | src/Plugins/Nop.Plugin.Misc.Omnisend/Components/CustomViewComponent.cs:10 (using `Nop.Services.Helpers`) | IWebHelper | Q4 + utility | contract: IWebHelper service interface, domain-free request helper (query string, protocol), primitives only |
| 2 | Shipping.UPS -> core | src/Plugins/Nop.Plugin.Shipping.UPS/Services/HttpClientExtensions.cs:3 (using `Nop.Core.Infrastructure`) | EngineContext | Q4 + utility | contract: EngineContext.Current.Resolve<ILogger>(): service-locator lookup of the logging helper; domain-free (noted: global locator) |
| 3 | Misc.Polls -> core | src/Plugins/Nop.Plugin.Misc.Polls/Infrastructure/RouteProvider.cs:5 (using `Nop.Web.Infrastructure`) | BaseRouteProvider | Q4 | contract: extension point: BaseRouteProvider / IRouteProvider published for plugin route registration |
| 4 | Pickup.PickupInStore -> core | src/Plugins/Nop.Plugin.Pickup.PickupInStore/Views/_CreateOrUpdate.cshtml:144 (inherited-viewimports `Nop.Web.Framework.Extensions`) | CommonExtensions | Q4 + utility | contract: SelectionIsNotPossible(): domain-free UI helper over IList<SelectListItem> |
| 5 | Misc.Forums -> core | src/Plugins/Nop.Plugin.Misc.Forums/Services/Caching/ForumGroupCacheEventConsumer.cs:1 (using `Nop.Core.Caching`) | NopEntityCacheDefaults | Q4 | contract: NopEntityCacheDefaults<T>.Prefix: published cache-key constant passed to the cache-consumer base; no business rule, no core entity crosses |
| 6 | Tax.Avalara -> core | src/Plugins/Nop.Plugin.Tax.Avalara/Controllers/AvalaraController.cs:9 (using `Nop.Services`) | Extensions | Q4 + utility | contract: Nop.Services.Extensions.ToSelectListAsync on a plugin enum: i18n/formatting helper |
| 7 | Widgets.Swiper -> core | src/Plugins/Nop.Plugin.Widgets.Swiper/Components/WidgetSwiperViewComponent.cs:9 (using `Nop.Services.Helpers`) | IWebHelper | Q4 + utility | contract: IWebHelper.IsCurrentConnectionSecured(): domain-free request helper |
| 8 | Misc.Polls -> core | src/Plugins/Nop.Plugin.Misc.Polls/Admin/Models/PollAnswerSearchModel.cs:1 (using `Nop.Web.Framework.Models`) | BaseSearchModel | Q4 | contract: extension-point base: BaseSearchModel (paging fields for admin grids) |
| 9 | Misc.News -> core | src/Plugins/Nop.Plugin.Misc.News/Services/NewsInstallService.cs:13 (using `Nop.Services.Messages`) | IEmailAccountService, IMessageTemplateService | Q3 | model: plugin builds and inserts core MessageTemplate entities and reads EmailAccount entities through the services: core's internal domain model crosses the boundary |
| 10 | Misc.CloudflareImages -> core | src/Plugins/Nop.Plugin.Misc.CloudflareImages/Views/_ViewImports.cshtml:17 (using `Nop.Services.Common`) | IGenericAttributeService | Q4 | contract: @inject IGenericAttributeService in _ViewImports: service interface, key/value primitives |
| 11 | Misc.WebApi.Frontend -> core | src/Plugins/Nop.Plugin.Misc.WebApi.Frontend/Views/_ViewImports.cshtml:1 (qualified `Nop.Web.Framework.Mvc.Razor`) | NopRazorPage | Q4 | contract: extension-point base: views inherit NopRazorPage<TModel> |
| 12 | Misc.Forums -> core | src/Plugins/Nop.Plugin.Misc.Forums/Public/Views/Forum.cshtml:166 (inherited-viewimports `Nop.Core.Http`) | NopRouteNames | Q4 | contract: NopRouteNames.Standard.CUSTOMER_PROFILE: published route-name constant (connascence of name) |
| 13 | Misc.News -> core | src/Plugins/Nop.Plugin.Misc.News/Public/Models/NewsItemListModel.cs:1 (using `Nop.Web.Framework.Models`) | BaseNopModel | Q4 | contract: extension-point base: BaseNopModel |
| 14 | Misc.RFQ -> core | src/Plugins/Nop.Plugin.Misc.RFQ/Controllers/RfqAdminController.cs:12 (using `Nop.Services.Configuration`) | ISettingService | Q4 + utility | contract: ISettingService.SaveSettingAsync(pluginSettings): configuration helper on the plugin's own settings |
| 15 | Tax.Avalara -> core | src/Plugins/Nop.Plugin.Tax.Avalara/Controllers/TaxTransactionLogController.cs:10 (using `Nop.Web.Areas.Admin.Controllers`) | BaseAdminController | Q4 | contract: BaseAdminController: published base for plugin admin controllers (noted: implementation inheritance from the application presentation layer, not a contracts assembly) |
| 16 | Misc.Forums -> core | src/Plugins/Nop.Plugin.Misc.Forums/Services/ForumService.cs:8 (using `Nop.Services.Common`) | IGenericAttributeService | Q3 | model: SaveAttributeAsync(customer, key, value): passes the core Customer entity; plugin state is attached to core's domain model |
| 17 | Widgets.GoogleAnalytics -> core | src/Plugins/Nop.Plugin.Widgets.GoogleAnalytics/Events.cs:4 (using `Nop.Core.Domain.Logging`) | LogLevel | Q4 + utility | contract: LogLevel enum passed to the logging helper |
| 18 | Widgets.FacebookPixel -> core | src/Plugins/Nop.Plugin.Widgets.FacebookPixel/Controllers/FacebookPixelController.cs:24 (using `Nop.Web.Framework.Validators`) | ValidateAttribute | Q4 | contract: [Validate] marker attribute published by the web framework |
| 19 | Tax.Avalara -> core | src/Plugins/Nop.Plugin.Tax.Avalara/Services/TaxTransactionLogService.cs:1 (using `Nop.Core`) | IPagedList | Q4 + utility | contract: IPagedList<T>: generic paging type over the plugin's own entity |

## Snippets

### 0. src/Plugins/Nop.Plugin.Tax.FixedOrByCountryStateZip/Domain/TaxRate.cs

```
1: using Nop.Core;
8: public class TaxRate : BaseEntity
```

### 1. src/Plugins/Nop.Plugin.Misc.Omnisend/Components/CustomViewComponent.cs

```
10: using Nop.Services.Helpers;
28: private readonly IWebHelper _webHelper;
40: IWebHelper webHelper,
```

### 2. src/Plugins/Nop.Plugin.Shipping.UPS/Services/HttpClientExtensions.cs

```
3: using Nop.Core.Infrastructure;
34: var logger = EngineContext.Current.Resolve<ILogger>();
48: var logger = EngineContext.Current.Resolve<ILogger>();
```

### 3. src/Plugins/Nop.Plugin.Misc.Polls/Infrastructure/RouteProvider.cs

```
5: using Nop.Web.Infrastructure;
12: public class RouteProvider : BaseRouteProvider, IRouteProvider
```

### 4. src/Plugins/Nop.Plugin.Pickup.PickupInStore/Views/_CreateOrUpdate.cshtml

```
144: <div class="form-group row" @(Model.AvailableStores.SelectionIsNotPossible() ? Html.Raw("style=\"display:none\"") : null)>
```

### 5. src/Plugins/Nop.Plugin.Misc.Forums/Services/Caching/ForumGroupCacheEventConsumer.cs

```
1: using Nop.Core.Caching;
21: await RemoveByPrefixAsync(NopEntityCacheDefaults<Forum>.Prefix);
```

### 6. src/Plugins/Nop.Plugin.Tax.Avalara/Controllers/AvalaraController.cs

```
9: using Nop.Services;
```

### 7. src/Plugins/Nop.Plugin.Widgets.Swiper/Components/WidgetSwiperViewComponent.cs

```
9: using Nop.Services.Helpers;
23: protected readonly IWebHelper _webHelper;
33: IWebHelper webHelper)
```

### 8. src/Plugins/Nop.Plugin.Misc.Polls/Admin/Models/PollAnswerSearchModel.cs

```
1: using Nop.Web.Framework.Models;
8: public record PollAnswerSearchModel : BaseSearchModel
```

### 9. src/Plugins/Nop.Plugin.Misc.News/Services/NewsInstallService.cs

```
13: using Nop.Services.Messages;
27: private readonly IEmailAccountService _emailAccountService;
29: private readonly IMessageTemplateService _messageTemplateService;
44: IEmailAccountService emailAccountService,
46: IMessageTemplateService messageTemplateService,
```

### 10. src/Plugins/Nop.Plugin.Misc.CloudflareImages/Views/_ViewImports.cshtml

```
6: @inject IGenericAttributeService genericAttributeService
17: @using Nop.Services.Common
```

### 11. src/Plugins/Nop.Plugin.Misc.WebApi.Frontend/Views/_ViewImports.cshtml

```
1: @inherits Nop.Web.Framework.Mvc.Razor.NopRazorPage<TModel>
```

### 12. src/Plugins/Nop.Plugin.Misc.Forums/Public/Views/Forum.cshtml

```
166: @Html.RouteLink(topic.CustomerName, NopRouteNames.Standard.CUSTOMER_PROFILE, new { Id = topic.CustomerId })
```

### 13. src/Plugins/Nop.Plugin.Misc.News/Public/Models/NewsItemListModel.cs

```
1: using Nop.Web.Framework.Models;
8: public record NewsItemListModel : BaseNopModel
```

### 14. src/Plugins/Nop.Plugin.Misc.RFQ/Controllers/RfqAdminController.cs

```
12: using Nop.Services.Configuration;
43: private readonly ISettingService _settingService;
62: ISettingService settingService,
```

### 15. src/Plugins/Nop.Plugin.Tax.Avalara/Controllers/TaxTransactionLogController.cs

```
10: using Nop.Web.Areas.Admin.Controllers;
16: public class TaxTransactionLogController : BaseAdminController
```

### 16. src/Plugins/Nop.Plugin.Misc.Forums/Services/ForumService.cs

```
8: using Nop.Services.Common;
28: private readonly IGenericAttributeService _genericAttributeService;
54: IGenericAttributeService genericAttributeService,
```

### 17. src/Plugins/Nop.Plugin.Widgets.GoogleAnalytics/Events.cs

```
4: using Nop.Core.Domain.Logging;
164: await _logger.InsertLogAsync(LogLevel.Error, "Google Analytics. Error canceling transaction from server side", ex.ToString());
```

### 18. src/Plugins/Nop.Plugin.Widgets.FacebookPixel/Controllers/FacebookPixelController.cs

```
24: using Nop.Web.Framework.Validators;
```

### 19. src/Plugins/Nop.Plugin.Tax.Avalara/Services/TaxTransactionLogService.cs

```
1: using Nop.Core;
41: public async Task<IPagedList<TaxTransactionLog>> GetTaxTransactionLogAsync(int? customerId = null,
```

