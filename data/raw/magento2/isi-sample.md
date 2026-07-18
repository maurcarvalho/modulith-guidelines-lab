# ISI sample: magento/magento2

- Repo: magento/magento2
- Clone URL: https://github.com/magento/magento2.git
- Pinned SHA: 515d3dd3f21d961885d965a4dbea36c818ef0779
- Clone date: 2026-07-17
- Sampling: fixed two-stage design (protocol step 9), seed 20260718,
  `scripts/magento2_isi_sample.py`. Frame = 610 module pairs with >= 1
  cross-module `use`-site where at least one endpoint is in the 20-module
  giant-repo sample (10 central + 10 random, see `data/raw/magento2/sample.json`).
  20 pairs drawn without replacement, probability proportional to
  reference-site weight; one uniform non-test site per pair.
- Classifier: LLM first pass (evaluator agent, Fable 5 via Claude Code);
  researcher verification pending (verified_share 0.0 at submission; the
  protocol's 10% researcher check happens at aggregation).

## Classification rubric (Khononov four levels, Magento adaptation, logged)

- **contract**: target is the module's published integration contract: `Api\`
  namespace (service contracts, `Api\Data` DTOs, Api exceptions) or an
  `@api`-annotated INTERFACE used as an opaque abstraction
  (StoreManagerInterface, ScopeInterface constants, UserContextInterface).
- **model**: coupling to another module's domain/implementation model as a
  TYPE (concrete Model/Block/Context classes used as parameters, instanceof,
  inheritance scaffolding), even when `@api`-annotated: the consumer knows the
  producer's model shape, not just a contract.
- **functional**: invoking another module's business logic implementation
  (helpers that perform operations, factories used to trigger behavior,
  calling concrete model methods to make the other module act).
- **intrusive**: dependence on non-published internals: classes WITHOUT `@api`
  (Magento's stability marker), including di.xml plugin interception of
  another module's non-`@api` concrete classes.

## Sites and classifications

| # | Pair (src -> tgt) | Site | Imported symbol | Target status | Level |
|---|---|---|---|---|---|
| 1 | Magento_Theme -> Magento_Backend | app/code/Magento/Theme/Block/Adminhtml/Design/Config/Edit/BackButton.php | Magento\Backend\Block\Widget\Context | class, @api | model |
| 2 | Magento_Tax -> Magento_Sales | app/code/Magento/Tax/Helper/Data.php | Magento\Sales\Model\EntityInterface | interface, @api | contract |
| 3 | Magento_EncryptionKey -> Magento_Config | app/code/Magento/EncryptionKey/Model/ResourceModel/Key/Change.php | Magento\Config\Model\Config\Structure | class, @api | functional |
| 4 | Magento_Swatches -> Magento_Customer | app/code/Magento/Swatches/Block/Product/Renderer/Configurable.php | Magento\Customer\Helper\Session\CurrentCustomer | class, no @api | intrusive |
| 5 | Magento_Persistent -> Magento_Store | app/code/Magento/Persistent/Model/ResourceModel/ExpiredPersistentQuotesCollection.php | Magento\Store\Model\ScopeInterface | interface, @api | contract |
| 6 | Magento_Customer -> Magento_Newsletter | app/code/Magento/Customer/Controller/Adminhtml/Index/Cart.php | Magento\Newsletter\Model\SubscriberFactory | generated factory for @api model | functional |
| 7 | Magento_Multishipping -> Magento_Checkout | app/code/Magento/Multishipping/Controller/Checkout/OverviewPost.php | Magento\Checkout\Api\Exception\PaymentProcessingRateLimitExceededException | Api class, @api | contract |
| 8 | Magento_Catalog -> Magento_MediaStorage | app/code/Magento/Catalog/Model/ImageUploader.php | Magento\MediaStorage\Helper\File\Storage\Database | class, @api | functional |
| 9 | Magento_OfflineShipping -> Magento_Quote | app/code/Magento/OfflineShipping/Model/Carrier/Freeshipping.php | Magento\Quote\Model\Quote\Address\RateRequest | class, @api | model |
| 10 | Magento_RelatedProductGraphQl -> Magento_Catalog | app/code/Magento/RelatedProductGraphQl/Model/Resolver/Batch/AbstractLikedProducts.php | Magento\Catalog\Api\Data\ProductInterface | Api interface, @api | contract |
| 11 | Magento_Quote -> Magento_Authorization | app/code/Magento/Quote/Model/QuoteManagement.php | Magento\Authorization\Model\UserContextInterface | interface, @api | contract |
| 12 | Magento_Customer -> Magento_Store | app/code/Magento/Customer/Controller/Account/Confirm.php | Magento\Store\Model\StoreManagerInterface | interface, @api | contract |
| 13 | Magento_Shipping -> Magento_Backend | app/code/Magento/Shipping/Controller/Adminhtml/Order/Shipment/AddComment.php | Magento\Backend\App\Action\Context | class, @api | model |
| 14 | Magento_CatalogInventory -> Magento_Catalog | app/code/Magento/CatalogInventory/Model/Plugin/FilterCustomAttribute.php | Magento\Catalog\Model\FilterProductCustomAttribute | class, no @api | intrusive |
| 15 | Magento_Catalog -> Magento_Store | app/code/Magento/Catalog/Model/ResourceModel/Product/Option.php | Magento\Store\Model\ScopeInterface | interface, @api | contract |
| 16 | Magento_Bundle -> Magento_Catalog | app/code/Magento/Bundle/Setup/Recurring.php | Magento\Catalog\Api\Data\ProductInterface | Api interface, @api | contract |
| 17 | Magento_Tax -> Magento_Quote | app/code/Magento/Tax/Model/Quote/ToOrderConverter.php | Magento\Quote\Model\Quote\Address\ToOrder | class, no @api | intrusive |
| 18 | Magento_Elasticsearch -> Magento_Eav | app/code/Magento/Elasticsearch/Model/Adapter/BatchDataMapper/ProductDataMapper.php | Magento\Eav\Api\Data\AttributeOptionInterface | Api interface, @api | contract |
| 19 | Magento_ConfigurableProductGraphQl -> Magento_Quote | app/code/Magento/ConfigurableProductGraphQl/Model/Cart/BuyRequest/SuperAttributeDataProvider.php | Magento\Quote\Model\Quote | class, @api | model |
| 20 | Magento_CatalogUrlRewrite -> Magento_Catalog | app/code/Magento/CatalogUrlRewrite/Model/Category/ChildrenCategoriesProvider.php | Magento\Catalog\Model\Category | class, @api | model |

## Snippets (evidence per site)

1. `BackButton.php:29-34` — `public function __construct(Context $context, ...)`;
   Backend's block-widget Context injected as UI scaffolding type. The consumer
   binds to Backend's concrete construction model. **model**
2. `Tax/Helper/Data.php:700` — `protected function calculateTaxForOrder(EntityInterface $current)`;
   Sales entity handled purely through the published interface. **contract**
3. `Key/Change.php:161` — walks `Structure` via
   `getFieldPathsByAttribute('backend_model', ...)` to find encrypted config
   paths: invokes Config's structure-query logic. **functional**
4. `Configurable.php:107-122` — injects `CurrentCustomer` (no `@api`), a
   Customer session helper not part of the published surface. **intrusive**
5. `ExpiredPersistentQuotesCollection.php:48` — `ScopeInterface::SCOPE_WEBSITE`
   constant from the published scope contract. **contract**
6. `Index/Cart.php:77-107` — `SubscriberFactory` injected; controller triggers
   Newsletter subscription behavior via the concrete model. **functional**
7. `OverviewPost.php:138` — `catch (PaymentProcessingRateLimitExceededException ...)`,
   an `Api\Exception` published by Checkout. **contract**
8. `ImageUploader.php:26-91` — `MediaStorage\Helper\File\Storage\Database`
   invoked to sync uploaded files to DB storage: calling MediaStorage's
   operation implementation. **functional**
9. `Freeshipping.php:88` — `collectRates(RateRequest $request)`: Quote's
   concrete rate-request data model as parameter type. **model**
10. `AbstractLikedProducts.php:93-125` — arrays of `ProductInterface`
    (service-contract DTO). **contract**
11. `QuoteManagement.php:239` — `UserContextInterface` injected as published
    abstraction. **contract**
12. `Confirm.php:103` — `StoreManagerInterface` injected (`@api` interface).
    **contract**
13. `AddComment.php:68` — `Backend\App\Action\Context` injected: binds to
    Backend's admin-action construction model. **model**
14. `FilterCustomAttribute.php:22-44` + `CatalogInventory/etc/di.xml:38-40` —
    di.xml plugin on `Magento\Catalog\Model\FilterProductCustomAttribute`
    (no `@api`): interception of another module's non-published internals.
    **intrusive**
15. `Product/Option.php:109,204` — `ScopeInterface::SCOPE_STORE/WEBSITE`
    constants. **contract**
16. `Recurring.php:72` — `$this->metadataPool->getMetadata(ProductInterface::class)`.
    **contract**
17. `ToOrderConverter.php:40-53` — `beforeConvert`/`afterConvert` plugin on
    `Quote\Model\Quote\Address\ToOrder` (no `@api`): interception of a
    non-published concrete class. **intrusive**
18. `ProductDataMapper.php:28` — `AttributeOptionInterface[]` (Api DTO).
    **contract**
19. `SuperAttributeDataProvider.php:97` — `if (!$cart instanceof Quote)`:
    depends on Quote's concrete model class identity. **model**
20. `ChildrenCategoriesProvider.php:25` — `getChildren(Category $category, ...)`
    traverses Catalog's concrete Category model. **model**

## Result

- contract: 9 / model: 5 / functional: 3 / intrusive: 3
- **ISI = 9/20 = 0.45** (paper default >= 0.8: FAIL)
- Reading: Magento's service-contract program (Api/ dirs, @api markers) is real
  and carries 45% of the sampled integrations, but the majority of sampled
  cross-module coupling still flows through concrete models, helpers, and
  interception of non-published classes. The three intrusive sites are all
  coupling to classes Magento itself does NOT mark stable, two of them via the
  di.xml plugin (interception) mechanism.
