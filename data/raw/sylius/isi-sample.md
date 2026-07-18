# ISI sample — Sylius/Sylius

- Clone URL: https://github.com/Sylius/Sylius.git
- Pinned SHA: 9ab28ca4b5ad5797216fe14e72e4d6cfe29c3fdb
- Clone date: 2026-07-17
- Sampling: two-stage per protocol step 9. 20 draws of a module pair with probability
  proportional to cross-module reference-site weight (with replacement), then one
  uniform-random non-test site within the pair. Frame: 3,344 cross-module reference
  sites from the use-statement/FQCN scan (data/raw/sylius/sites.json). Seed 20260718,
  scripts/sylius_isi_sample.py.
- Classification: Khononov four levels (contract / model / functional / intrusive),
  LLM first pass (Claude, Fable 5), logged verbatim for researcher verification.
  Working rule for this ecosystem, logged: interface-typed service ports and
  designed extension ports = contract; domain-model interfaces/entities of another
  module (including `as Base...` model inheritance) = model; references to concrete
  classes, traits, or class extension of another module's implementation = functional;
  reaching past any published type into internals = intrusive.
- ISI = contract / total = 7/20 = 0.35. Levels: contract 7, model 8, functional 5,
  intrusive 0.

| # | Edge | Site | Target | Level | Reasoning |
|---|------|------|--------|-------|-----------|
| 1 | Component/Core -> Component/Taxation | src/Sylius/Component/Core/Taxation/Applicator/OrderItemsTaxesApplicator.php:25 | `Taxation\Calculator\CalculatorInterface` | contract | Injected service port; Taxation publishes the calculator abstraction precisely for consumers. |
| 2 | Component/Core -> Component/Channel | src/Sylius/Component/Core/Model/OrderInterface.php:18 | `Channel\Model\ChannelInterface as BaseChannelInterface` | model | Core's OrderInterface composes Channel's domain-model interface (`as Base...` inheritance); shared domain model. |
| 3 | Bundle/CoreBundle -> Component/Core | src/Sylius/Bundle/CoreBundle/Telemetry/Provider/Business/MetricsCountsDataProvider.php:20 | `Core\Telemetry\DataProvider\DataProviderInterface` | contract | Bundle implements the component's published provider port (class itself marked @internal, the port is the contract). |
| 4 | Bundle/AdminBundle -> Component/Core | src/Sylius/Bundle/AdminBundle/Twig/Component/Order/FormComponent.php:18 | `Core\Model\OrderInterface` | model | UI component typed against Core's domain entity interface; domain-model coupling. |
| 5 | Bundle/AdminBundle -> Bundle/UiBundle | src/Sylius/Bundle/AdminBundle/Twig/Component/Taxon/FormComponent.php:19 | `UiBundle\Twig\Component\TemplatePropTrait` | functional | Trait use copies UiBundle behavior into AdminBundle; white-box implementation reuse, beyond a contract. |
| 6 | Component/Core -> Component/Order | src/Sylius/Component/Core/Repository/OrderItemRepositoryInterface.php:18 | `Order\Repository\OrderItemRepositoryInterface as Base...` | contract | Extends Order's published repository port; port-to-port integration. |
| 7 | Component/Core -> Component/Order | src/Sylius/Component/Core/StateResolver/OrderShippingStateResolver.php:21 | `Order\Model\OrderInterface as BaseOrderInterface` | model | Resolver manipulates Order's domain model directly. |
| 8 | Bundle/ApiBundle -> Bundle/CoreBundle | src/Sylius/Bundle/ApiBundle/Doctrine/ORM/QueryExtension/Shop/Country/ChannelBasedExtension.php:22 | `CoreBundle\SectionResolver\SectionProviderInterface` | contract | Injected section-provider port published by CoreBundle. |
| 9 | Bundle/ApiBundle -> Bundle/CoreBundle | src/Sylius/Bundle/ApiBundle/Doctrine/ORM/Filter/OwnerBasedProductAssociationTypesFilter.php:24 | `CoreBundle\SectionResolver\SectionProviderInterface` | contract | Same port as #8, different consumer (pair drawn twice by weight; distinct site). |
| 10 | Bundle/PayumBundle -> Component/Payment | src/Sylius/Bundle/PayumBundle/PaymentRequest/Processor/RequestProcessorInterface.php:16 | `Payment\Model\PaymentRequestInterface` | model | Payum's own port signature is typed on Payment's domain model; the domain model crosses the boundary. |
| 11 | Bundle/ShopBundle -> Bundle/CoreBundle | src/Sylius/Bundle/ShopBundle/Controller/ContactController.php:16 | `CoreBundle\Form\Type\ContactType` | functional | Controller instantiates CoreBundle's concrete form type; invokes concrete behavior, not an interface. |
| 12 | Bundle/ApiBundle -> Component/Core | src/Sylius/Bundle/ApiBundle/CommandHandler/Checkout/SendShipmentConfirmationEmailHandler.php:19 | `Core\Repository\ShipmentRepositoryInterface` | contract | Repository port injection. |
| 13 | Bundle/AdminBundle -> Bundle/UiBundle | src/Sylius/Bundle/AdminBundle/Event/ProductVariantMenuBuilderEvent.php:18 | `UiBundle\Menu\Event\MenuBuilderEvent` | functional | Extends UiBundle's concrete event class; implementation inheritance across the boundary (designed for extension, still class-level). |
| 14 | Bundle/CoreBundle -> Component/Core | src/Sylius/Bundle/CoreBundle/Resources/config/services/context.php:26 | `Core\Provider\ChannelBasedLocaleProvider` | functional | DI config registers the component's concrete class as a service; concrete-implementation wiring. |
| 15 | Bundle/CoreBundle -> Component/Addressing | src/Sylius/Bundle/CoreBundle/Fixture/Factory/AddressExampleFactory.php:20 | `Addressing\Model\CountryInterface` | model | Fixture factory builds Addressing domain entities; domain-model coupling. |
| 16 | Bundle/ReviewBundle -> Component/Review | src/Sylius/Bundle/ReviewBundle/DependencyInjection/Compiler/RegisterReviewFactoryPass.php:16 | `Review\Factory\ReviewFactory` | functional | Compiler pass wires the concrete factory class. |
| 17 | Bundle/TaxationBundle -> Component/Taxation | src/Sylius/Bundle/TaxationBundle/Doctrine/ORM/TaxCategoryRepository.php:17 | `Taxation\Model\TaxCategoryInterface` | model | ORM repository typed on the component's domain-model interface. |
| 18 | Bundle/OrderBundle -> Component/Order | src/Sylius/Bundle/OrderBundle/Context/SessionBasedCartContext.php:16 | `Order\Context\CartContextInterface` | contract | Implements Order's published cart-context port. |
| 19 | Bundle/CoreBundle -> Component/Product | src/Sylius/Bundle/CoreBundle/Fixture/Factory/ProductExampleFactory.php:37 | `Product\Model\ProductAttributeValueInterface` | model | Fixture factory manipulates Product's domain model. |
| 20 | Bundle/ApiBundle -> Component/Core | src/Sylius/Bundle/ApiBundle/Doctrine/ORM/QueryExtension/Shop/Customer/ShopUserBasedExtension.php:25 | `Core\Model\CustomerInterface` | model | API query extension typed on Core's domain entity interface. |

## Finding

The Bundle-implements-Component architecture pins most coupling at the two middle
levels: no intrusive site was drawn, but 8/20 sites couple to another module's
domain-model interfaces (Sylius's resource pattern deliberately shares model
interfaces across packages), and 5/20 reference concrete classes/traits (DI wiring,
form types, UI traits). Only 7/20 go through behavior-abstracting service ports.
ISI 0.35 against the paper's >= 0.8 gate is therefore an architectural signature of
the shared-resource-model style, not an accident of sampling.

Full context snippets: reproduce with `python3 scripts/sylius_isi_sample.py`
(deterministic, seed 20260718); classification above is the log of record.
