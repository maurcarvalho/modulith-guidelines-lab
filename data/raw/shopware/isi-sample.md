# ISI sample: shopware/shopware

- Clone URL: https://github.com/shopware/shopware.git
- Pinned SHA: c3c746c98dd61c81d43977866d6c3ed77521184c
- Clone date: 2026-07-17
- Sampling: two-stage per protocol step 9. Stage 1: module pairs drawn with
  probability proportional to reference-site weight (site frame 19,807 sites,
  pair frame 84 pairs, from data/raw/shopware/cross_sites.csv). Stage 2: one
  uniform-random non-test site within the drawn pair, deduped. Seed 42
  (scripts/shopware_isi_sample.py; command in data/raw/shopware/commands.sh).
- Classification: Khononov four levels (contract / model / functional /
  intrusive), LLM first pass; researcher verification pending
  (verified_share 0.0).
- Result: **ISI = 18/20 contract = 0.90** (model 1, functional 1, intrusive 0).
- Sampling texture: 5 of 20 draws landed on `Shopware\Core\Framework\Log\Package`,
  the repo-mandated team-ownership attribute (PHPStan PackageAnnotationRule
  requires it on every class). It is itself marked `@internal` yet is the
  designed, compulsory annotation mechanism; classified contract with the
  anomaly noted. Site-weighted sampling honestly reflects that the heaviest
  cross-module traffic is framework-DSL imports.

| # | Pair | Site | Target | Surface | Level |
|---|------|------|--------|---------|-------|
| 1 | Core.System -> Core.Framework | src/Core/System/Country/CountryDefinition.php:13 | DataAbstractionLayer\Field\Flag\Required | public | contract |
| 2 | Core.System -> core-shared | src/Core/System/Language/TranslationValidator.php:4 | Shopware\Core\Defaults | public | contract |
| 3 | Core.Checkout -> Core.System | src/Core/Checkout/Cart/SalesChannel/AbstractCartDeleteRoute.php:6 | SalesChannel\NoContentResponse | public | contract |
| 4 | Core.System -> Core.Framework | src/Core/System/User/UserDefinition.php:27 | DataAbstractionLayer\Field\JsonField | public | contract |
| 5 | Core.Checkout -> Core.Framework | src/Core/Checkout/Customer/SalesChannel/MergeWishlistProductRoute.php:14 | DataAbstractionLayer\Search\Criteria | public | contract |
| 6 | Core.Checkout -> Core.Framework | src/Core/Checkout/Cart/Order/Transformer/LineItemTransformer.php:20 | Framework\Feature | public | contract |
| 7 | Core.Checkout -> Core.System | src/Core/Checkout/Promotion/Cart/Discount/Calculator/DiscountFixedUnitPriceCalculator.php:13 | SalesChannel\SalesChannelContext | public | model |
| 8 | Core.Profiling -> Core.Framework | src/Core/Profiling/Routing/ProfilerWhitelist.php:4 | Log\Package | internal | contract |
| 9 | Core.Checkout -> Core.Framework | src/Core/Checkout/Order/Event/OrderPaymentMethodChangedEvent.php:15 | Event\EventData\MailRecipientStruct | public | contract |
| 10 | Core.System -> Core.Framework | src/Core/System/StateMachine/StateMachineDefinition.php:11 | Field\Flag\SearchRanking | public | contract |
| 11 | Core.Checkout -> Core.System | src/Core/Checkout/Customer/SalesChannel/LoadWishlistRoute.php:24 | SalesChannel\Entity\SalesChannelRepository | public | functional |
| 12 | Storefront -> Core.Framework | src/Storefront/Checkout/Customer/CustomerGroupSubscriber.php:17 | Search\Filter\EqualsFilter | public | contract |
| 13 | Elasticsearch -> Core.Framework | src/Elasticsearch/Admin/Indexer/ProductAdminSearchIndexer.php:27 | Log\Package | internal | contract |
| 14 | Core.System -> Core.Framework | src/Core/System/SalesChannel/Validation/SalesChannelValidator.php:15 | Validation\WriteConstraintViolationException | public | contract |
| 15 | Core.Content -> Core.Framework | src/Core/Content/MailTemplate/Service/Event/MailErrorEvent.php:10 | Event\EventData\ScalarValueType | public | contract |
| 16 | core-shared -> Core.Framework | src/Core/Migration/V6_3/Migration1600778848AddOrderMails.php:6 | Log\Package | internal | contract |
| 17 | Core.Checkout -> Core.Framework | src/Core/Checkout/Customer/SalesChannel/AccountNewsletterRecipientRouteResponse.php:7 | Log\Package | internal | contract |
| 18 | Core.Checkout -> Core.Framework | src/Core/Checkout/Shipping/ShippingMethodDefinition.php:22 | DataAbstractionLayer\Field\IntField | public | contract |
| 19 | Core.Content -> Core.Framework | src/Core/Content/Media/DataAbstractionLayer/MediaFolderIndexer.php:16 | Indexing\EntityIndexingMessage | public | contract |
| 20 | Storefront -> Core.Framework | src/Storefront/Theme/Aggregate/ThemeTranslationDefinition.php:11 | Log\Package | internal | contract |

## Per-site rationale (snippets in data/raw/shopware/isi-candidates.json)

1. `CountryDefinition` imports the DAL field-flag DSL (`Required`) to declare its
   entity schema: integration through Core.Framework's published
   entity-definition contract. **contract**
2. `TranslationValidator` uses `Shopware\Core\Defaults` (public constants class,
   system language/currency ids): shared published constants. **contract**
3. `AbstractCartDeleteRoute` returns Core.System's `NoContentResponse`, a public
   Store-API response DTO designed for route contracts. **contract**
4. `UserDefinition` uses `JsonField` from the DAL field DSL. **contract**
5. `MergeWishlistProductRoute` builds a `Criteria` query object: published query
   DSL of the DAL. **contract**
6. `LineItemTransformer` calls `Feature` (public feature-flag API,
   `Feature::isActive`-style checks). **contract**
7. `DiscountFixedUnitPriceCalculator` takes `SalesChannelContext` through its
   calculation methods: Core.System's rich domain context object shared as a
   working data structure across module logic, not a dedicated integration
   DTO. **model**
8. `ProfilerWhitelist` carries the `#[Package('framework')]` attribute; `Package`
   is the compulsory, PHPStan-enforced ownership annotation. Marked `@internal`
   (anomaly noted) but it is the designed integration artifact and shares only a
   static label. **contract**
9. `OrderPaymentMethodChangedEvent` composes `MailRecipientStruct`/EventData
   types: the Flow event-contract DSL for declaring event payloads. **contract**
10. `StateMachineDefinition` uses `SearchRanking` field flag (DAL DSL). **contract**
11. `LoadWishlistRoute` injects and queries Core.System's
    `SalesChannelRepository` to execute sales-channel-scoped searches: invoking
    another module's data-access functionality in its own flow. **functional**
12. `CustomerGroupSubscriber` builds `EqualsFilter` criteria (DAL query DSL). **contract**
13. `ProductAdminSearchIndexer`: `#[Package]` attribute site, as 8. **contract**
14. `SalesChannelValidator` throws `WriteConstraintViolationException`: published
    validation exception type of the DAL write API. **contract**
15. `MailErrorEvent` uses `ScalarValueType` from the EventData contract DSL. **contract**
16. Migration `V6_3\Migration1600778848AddOrderMails`: `#[Package]` attribute
    site (also extends public `MigrationStep`), as 8. **contract**
17. `AccountNewsletterRecipientRouteResponse`: `#[Package]` attribute site, as 8. **contract**
18. `ShippingMethodDefinition` uses `IntField` (DAL field DSL). **contract**
19. `MediaFolderIndexer` uses `EntityIndexingMessage` (public indexer framework
    API, extends public `EntityIndexer`). **contract**
20. `ThemeTranslationDefinition`: `#[Package]` attribute site, as 8. **contract**
