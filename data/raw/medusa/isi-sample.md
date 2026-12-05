# ISI sample: medusajs/medusa

- Clone URL: https://github.com/medusajs/medusa.git
- Pinned SHA: b15b8522126f094eeb435a0c479d25837a63c260
- Clone date: 2026-07-17
- Study: held-out replication (analysis/EXTENSION-PLAN.md E1)
- Design: two-stage, module pairs drawn with probability proportional to their site count, then one uniform site in the pair; seed 20261118; frame data/raw/medusa/graph_sites.json (1045 non-test cross-module sites, 96 pairs); draw in data/raw/medusa/isi_sites.json
- Classification: decision tree of analysis/ISI_Classification_Rulebook.md Section 2, with the Section 4 utility convention. LLM first pass, verified_share 0.0, provisional.
- Result: contract 18, model 2, functional 0, intrusive 0. ISI = 18/20 = 0.90. Without the utility convention (sites 1 and 9 read as functional): 16/20 = 0.80.
- Note: every module pair in this repository has the residual framework-core on one side (the 48 named modules do not import one another), so the sample describes module-to-framework integration.

## Site 1: tax -> framework-core

`packages/modules/tax/src/loaders/providers.ts:11`

```ts
import { MedusaError } from "@medusajs/framework/utils"
19: throw new MedusaError(
20: MedusaError.Types.INVALID_ARGUMENT,
```

- Level: **contract** (degree: connascence of name/type)
- Reasoning: Q1 no, Q2 no, Q3 no, Q4 no: MedusaError is a generic, domain-free error type; Section 4 utility convention. Utility site.

## Site 2: inventory -> framework-core

`packages/modules/inventory/src/index.ts:2`

```ts
import { Module, Modules } from "@medusajs/framework/utils"
4: export default Module(Modules.INVENTORY, {
```

- Level: **contract** (degree: connascence of name)
- Reasoning: Module() and the Modules key registry are the framework's published module-definition interface; no domain model or business rule crosses.

## Site 3: promotion -> framework-core

`packages/modules/promotion/src/migrations/Migration20250919122137.ts:1`

```ts
import { Migration } from "@medusajs/framework/mikro-orm/migrations"
3: export class Migration20250919122137 extends Migration {
```

- Level: **contract** (degree: connascence of type)
- Reasoning: Migration is the ORM migration base class re-exported through the framework's declared ./mikro-orm/migrations export; domain-free facade.

## Site 4: link-modules -> framework-core

`packages/modules/link-modules/src/definitions/readonly/order-region.ts:2`

```ts
import { Modules } from "@medusajs/framework/utils"
9: serviceName: Modules.ORDER,
12: serviceName: Modules.REGION,
23: serviceName: Modules.REGION,
26: serviceName: Modules.ORDER,
```

- Level: **contract** (degree: connascence of name)
- Reasoning: Modules.ORDER / Modules.REGION are registry keys from the published key enum. Note: the definition file itself names order and region fields as strings (link channel, counted separately).

## Site 5: product -> framework-core

`packages/modules/product/src/utils/build-option-value-filter-query.ts:1`

```ts
import { Context, DAL } from "@medusajs/framework/types"
14: sharedContext?: Context
15: ): Promise<DAL.FilterQuery<any> | null> {
```

- Level: **contract** (degree: connascence of type)
- Reasoning: Context and DAL.FilterQuery come from the shared types package, the published integration language; no upstream implementation model.

## Site 6: framework-core -> cache-redis

`packages/medusa/src/modules/cache-redis.ts:1`

```ts
import RedisCacheModule from "@medusajs/cache-redis"
5: export default RedisCacheModule
```

- Level: **contract** (degree: connascence of name)
- Reasoning: Default import of the module package entrypoint, whose default export is the Module(...) definition; re-exported by the app shell registration file.

## Site 7: framework-core -> region

`packages/medusa/src/modules/region.ts:1`

```ts
import RegionModule from "@medusajs/region"
5: export default RegionModule
```

- Level: **contract** (degree: connascence of name)
- Reasoning: Same pattern as site 6.

## Site 8: link-modules -> framework-core

`packages/modules/link-modules/src/definitions/product-sales-channel.ts:1`

```ts
import { ModuleJoinerConfig } from "@medusajs/framework/types"
4: export const ProductSalesChannel: ModuleJoinerConfig = {
```

- Level: **contract** (degree: connascence of type)
- Reasoning: ModuleJoinerConfig is the dedicated integration schema for link definitions.

## Site 9: fulfillment -> framework-core

`packages/modules/fulfillment/src/loaders/providers.ts:14`

```ts
import { Lifetime, asFunction, asValue } from "@medusajs/framework/awilix"
23: ["fp_" + key]: asFunction(
26: lifetime: klass.LIFE_TIME || Lifetime.SINGLETON,
31: container.registerAdd(FulfillmentIdentifiersRegistrationName, asValue(key))
45: asValue(undefined)
```

- Level: **contract** (degree: connascence of name/type)
- Reasoning: asFunction, asValue, Lifetime: DI container helpers re-exported by the framework (./awilix export); domain-free; Section 4 utility convention. Utility site.

## Site 10: order -> framework-core

`packages/modules/order/src/utils/actions/shipping-update.ts:1`

```ts
import { ChangeActionType, MedusaError } from "@medusajs/framework/utils"
4: OrderChangeProcessing.registerActionType(ChangeActionType.SHIPPING_UPDATE, {
10: throw new MedusaError(
11: MedusaError.Types.INVALID_DATA,
```

- Level: **model** (degree: connascence of name/meaning)
- Reasoning: Q3 yes: ChangeActionType is the order domain's change-action vocabulary kept in the shared utils package and reused by the order module and the workflow layer (shared data model, not behavior). MedusaError on the same line would be contract.

## Site 11: framework-core -> provider-auth-google

`packages/medusa/src/modules/auth-google.ts:1`

```ts
import GoogleAuthProvider from "@medusajs/auth-google"
5: export default GoogleAuthProvider
```

- Level: **contract** (degree: connascence of name)
- Reasoning: Provider package entrypoint, default export is the ModuleProvider(...) definition.

## Site 12: framework-core -> provider-file-s3

`packages/medusa/src/modules/file-s3.ts:1`

```ts
import S3FileProvider from "@medusajs/file-s3"
5: export default S3FileProvider
```

- Level: **contract** (degree: connascence of name)
- Reasoning: Same pattern as site 11.

## Site 13: cart -> framework-core

`packages/modules/cart/src/migrations/Migration20251208130704.ts:1`

```ts
import { Migration } from "@medusajs/framework/mikro-orm/migrations"
3: export class Migration20251208130704 extends Migration {
```

- Level: **contract** (degree: connascence of type)
- Reasoning: Same pattern as site 3.

## Site 14: framework-core -> provider-fulfillment-manual

`packages/medusa/src/modules/fulfillment-manual.ts:3`

```ts
export * from "@medusajs/fulfillment-manual"
```

- Level: **contract** (degree: connascence of name)
- Reasoning: export * of the provider entrypoint, which exports only the ModuleProvider(...) definition.

## Site 15: framework-core -> fulfillment

`packages/medusa/src/modules/fulfillment.ts:3`

```ts
export * from "@medusajs/fulfillment"
```

- Level: **contract** (degree: connascence of name)
- Reasoning: export * of the module entrypoint, which exports only the Module(...) definition and the module options type.

## Site 16: translation -> framework-core

`packages/modules/translation/src/migrations/Migration20251208124155.ts:1`

```ts
import { Migration } from "@medusajs/framework/mikro-orm/migrations"
3: export class Migration20251208124155 extends Migration {
```

- Level: **contract** (degree: connascence of type)
- Reasoning: Same pattern as site 3.

## Site 17: region -> framework-core

`packages/modules/region/src/types/index.ts:1`

```ts
import { Logger, UpdateRegionDTO } from "@medusajs/framework/types"
4: logger?: Logger
20: export type UpdateRegionInput = UpdateRegionDTO & { id: string }
```

- Level: **model** (degree: connascence of name/type)
- Reasoning: Q4 yes, Q4a mirrors: UpdateRegionDTO (name, currency_code, automatic_taxes, countries, metadata) repeats the region model's fields one to one, so it is a shallow contract and is demoted to model. Logger alone would be contract.

## Site 18: link-modules -> framework-core

`packages/modules/link-modules/src/services/dynamic-service-class.ts:5`

```ts
import {
  Constructor,
  ILinkModule,
  ModuleJoinerConfig,
} from "@medusajs/framework/types"
10: joinerConfig: ModuleJoinerConfig
11: ): Constructor<ILinkModule> {
32: override __joinerConfig(): ModuleJoinerConfig {
33: return joinerConfig_ as ModuleJoinerConfig
```

- Level: **contract** (degree: connascence of type)
- Reasoning: Constructor, ILinkModule, ModuleJoinerConfig: interface types of the published link-module contract.

## Site 19: link-modules -> framework-core

`packages/modules/link-modules/src/definitions/fulfillment-set-location.ts:1`

```ts
import { ModuleJoinerConfig } from "@medusajs/framework/types"
4: export const LocationFulfillmentSet: ModuleJoinerConfig = {
```

- Level: **contract** (degree: connascence of type)
- Reasoning: Same pattern as site 8.

## Site 20: product -> framework-core

`packages/modules/product/src/models/product-category.ts:1`

```ts
import { model } from "@medusajs/framework/utils"
4: const ProductCategory = model
6: id: model.id({ prefix: "pcat" }).primaryKey(),
7: name: model.text().searchable().translatable(),
8: description: model.text().searchable().translatable().default(""),
```

- Level: **contract** (degree: connascence of name/type)
- Reasoning: model is the framework's data-model definition DSL (domain-free builder); the product entity it defines stays inside the product module.
