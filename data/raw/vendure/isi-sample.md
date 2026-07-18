# ISI sample: vendure-ecommerce/vendure

- Clone URL: https://github.com/vendure-ecommerce/vendure.git
- Pinned SHA: 461da1a56a5cf701649fd74d324cec530cad4efb
- Clone date: 2026-07-17 (evaluation run 2026-07-18)
- Sampling design (protocol step 9, fixed two-stage): module pairs drawn with
  probability proportional to their cross-module reference-site weight
  (572 sites total after excluding test dirs), then one uniform-random
  non-test site per draw without replacement inside the pair.
  Seed 20260718 (recorded in commands.sh). Sample size 20.
- Classification: Khononov four levels (contract / model / functional /
  intrusive). First pass by the evaluator agent reading each site's code;
  every snippet logged below; verified_share 1.0 (all 20 sites read in
  context, not classified from the specifier alone).
- Classification conventions used (logged for cross-examination):
  - Published type/interface/constant imports from `@vendure/common/lib/*`
    (sanctioned exports-map subpaths: shared-types, shared-constants) and
    core's published extension-point interfaces = **contract**.
  - Shared utility FUNCTION imports (normalizeString, unique,
    notNullOrUndefined): behavior sharing, not a published integration
    contract = **functional** (conservative; deflates ISI rather than
    inflating it).
  - Use of core's plugin-framework services/decorators (VendurePlugin,
    Logger, Injector, PluginCommonModule) = **functional**.
  - No model-level (no plugin imports core entities to manipulate their
    persisted state directly in the sample) and no intrusive-level
    (no deep-src/internal imports drawn; only 1 of 572 sites in the pool is
    a deep-dist leak) sites were drawn.

## Sites

| # | From -> To | File | Import | Level |
|---|---|---|---|---|
| 1 | telemetry-plugin -> common | packages/telemetry-plugin/src/service/method-hooks.service.ts | `import { Type } from '@vendure/common/lib/shared-types'` | contract |
| 2 | core -> common | packages/core/src/event-bus/events/facet-event.ts | `import { ID } from '@vendure/common/lib/shared-types'` | contract |
| 3 | core -> common | packages/core/src/api/common/custom-field-relation-resolver.service.ts | `import { ID } from '@vendure/common/lib/shared-types'` | contract |
| 4 | admin-ui -> common | packages/admin-ui/src/lib/core/src/shared/dynamic-form-inputs/product-selector-form-input/product-selector-form-input.component.ts | `import { notNullOrUndefined } from '@vendure/common/lib/shared-utils'` | functional |
| 5 | admin-ui -> common | packages/admin-ui/src/lib/settings/src/components/shipping-method-detail/shipping-method-detail.component.ts | `import { normalizeString } from '@vendure/common/lib/normalize-string'` | functional |
| 6 | core -> common | packages/core/src/entity/region/region-translation.entity.ts | `import { DeepPartial } from '@vendure/common/lib/shared-types'` | contract |
| 7 | core -> common | packages/core/src/api/resolvers/admin/tax-category.resolver.ts | `import { PaginatedList } from '@vendure/common/lib/shared-types'` | contract |
| 8 | core -> common | packages/core/src/service/helpers/entity-hydrator/entity-hydrator.service.ts | `import { Type } from '@vendure/common/lib/shared-types'` | contract |
| 9 | admin-ui -> common | packages/admin-ui/src/lib/core/src/shared/components/asset-file-input/asset-file-input.component.ts | `import { notNullOrUndefined } from '@vendure/common/lib/shared-utils'` | functional |
| 10 | admin-ui -> common | packages/admin-ui/src/lib/catalog/src/components/bulk-add-facet-values-dialog/bulk-add-facet-values-dialog.component.ts | `import { unique } from '@vendure/common/lib/unique'` | functional |
| 11 | core -> common | packages/core/src/service/services/collection.service.ts | `import { ID, PaginatedList } from '@vendure/common/lib/shared-types'` | contract |
| 12 | core -> common | packages/core/src/service/helpers/settings-store/settings-store.service.ts | `import { JsonCompatible } from '@vendure/common/lib/shared-types'` | contract |
| 13 | core -> common | packages/core/src/api/resolvers/shop/shop-order.resolver.ts | `import { unique } from '@vendure/common/lib/unique'` | functional |
| 14 | asset-server-plugin -> core | packages/asset-server-plugin/src/types.ts | `import { AssetNamingStrategy, AssetPreviewStrategy, AssetStorageStrategy, RequestContext } from '@vendure/core'` | contract |
| 15 | admin-ui -> common | packages/admin-ui/src/lib/core/src/shared/dynamic-form-inputs/combination-mode-form-input/combination-mode-form-input.component.ts | `import { DefaultFormComponentConfig, DefaultFormComponentId } from '@vendure/common/lib/shared-types'` | contract |
| 16 | email-plugin -> common | packages/email-plugin/src/sender/nodemailer-email-sender.ts | `import { normalizeString } from '@vendure/common/lib/normalize-string'` | functional |
| 17 | admin-ui-plugin -> common | packages/admin-ui-plugin/src/plugin.ts | `import { DEFAULT_AUTH_TOKEN_HEADER_KEY, DEFAULT_CHANNEL_TOKEN_KEY } from '@vendure/common/lib/shared-constants'` (+ AdminUiConfig types from shared-types) | contract |
| 18 | asset-server-plugin -> core | packages/asset-server-plugin/src/plugin.ts | `import { Injector, Logger, PluginCommonModule, ProcessContext, registerPluginStartupMessage, VendurePlugin } from '@vendure/core'` | functional |
| 19 | core -> common | packages/core/src/config/catalog/stock-location-strategy.ts | `import { ID } from '@vendure/common/lib/shared-types'` | contract |
| 20 | core -> common | packages/core/src/config/system/in-memory-cache-strategy.ts | `import { JsonCompatible } from '@vendure/common/lib/shared-types'` | contract |

## Per-site notes

1. `Type<T>` (class-constructor type) used to type instrumented-class targets;
   published shared type. Contract.
2. `ID` scalar type in the FacetEvent payload signature. Contract.
3. `ID` in resolver-service signatures. Contract.
4. `notNullOrUndefined` predicate used in an RxJS filter chain. Shared utility
   behavior. Functional.
5. `normalizeString` used to derive shipping-method codes; the same function
   normalizes codes server-side (behavioral contract enforced by shared
   implementation). Functional.
6. `DeepPartial` in the entity constructor signature (TypeORM idiom). Contract.
7. `PaginatedList` published list-envelope type in resolver return types.
   Contract.
8. `Type<T>` in hydrator generics. Contract.
9. As 4. Functional.
10. `unique` array dedup helper in dialog logic. Functional.
11. `ID`, `PaginatedList` in service signatures. Contract.
12. `JsonCompatible` constraint type in settings-store generics. Contract.
13. `unique` dedup in shop order resolver. Functional.
14. Strategy interfaces (AssetNamingStrategy/AssetPreviewStrategy/
    AssetStorageStrategy) are core's published extension points; RequestContext
    appears only as an opaque parameter type in those interface signatures.
    Contract.
15. Published form-input config types shared between server config and
    admin-ui rendering. Contract.
16. `normalizeString` for attachment/file naming. Functional.
17. Auth/channel header-token constants: the published HTTP protocol contract
    between server and UI clients. Contract (also imports AdminUiConfig types).
18. Plugin class uses core's framework behavior: `@VendurePlugin` decorator,
    PluginCommonModule, Logger, Injector, ProcessContext,
    registerPluginStartupMessage. Behavioral integration with core's plugin
    framework through the public barrel. Functional.
19. `ID` in strategy interface signatures. Contract.
20. `JsonCompatible` in cache-strategy generics. Contract.

## Result

- contract: 13; functional: 7; model: 0; intrusive: 0
- **ISI = 13/20 = 0.65** (sample_size 20, verified_share 1.0)
- Reading: the drawn mass sits on the two hub edges (core->common 12 draws
  by weight, admin-ui->common 5); integration there is dominated by published
  shared TYPES (contract-level). The functional share is almost entirely tiny
  shared utility functions from @vendure/common plus core's plugin-framework
  services; there is no model-level entity sharing and no intrusive site in
  the sample. Under a convention that counts shared utility helpers as
  contract-like library code, ISI would rise to 1.0; the conservative reading
  is reported.
