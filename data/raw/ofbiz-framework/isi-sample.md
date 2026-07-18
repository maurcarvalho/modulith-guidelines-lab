# ISI sample: apache/ofbiz-framework

- Clone URL: https://github.com/apache/ofbiz-framework.git
- Pinned SHA: 2bc6eefafc91857d2de72c968e1b197790f5451d
- Clone date: 2026-07-17
- Sample design: fixed two-stage (protocol step 9). Stage 1 draws module pairs with
  probability proportional to reference-site weight; stage 2 one uniform-random
  non-test site within the pair. Seed 20260718 (`scripts/ofbiz_isi_sample.py`,
  recorded in commands.sh). Draw log: `data/raw/ofbiz-framework/isi-draw.json`.
- Sampling frame (logged decision): the UNION of cross-component Java/Groovy import
  sites (7,197 sites, graph.json) and RESOLVED cross-component string-channel sites
  (9,193 sites: service names via servicedef registry, entity names via entitydef
  registry, component:// URLs; channels.json). In OFBiz the string channels carry
  more cross-component traffic than imports, and they are the platform's canonical
  integration mechanism; an import-only frame would systematically miss it. Channel
  sites are NEVER merged into edges_actual; the union is used for sampling weight
  only. Pairs involving the residual `root` and test sites excluded.
- Classifier: LLM-assisted first pass (this evaluation), per the study's
  AI-use controls; verified_share = 0.0 until author verification.

## Classification rubric (Khononov's four integration-strength levels)

- **contract**: reference goes through an integration-specific, purpose-designed
  contract. In OFBiz: invoking a service by name (servicedef declares typed IN/OUT
  attributes), `<implements service=...>` interface inheritance, and the entity/
  service engines' published query APIs (EntityQuery, EntityCondition/Operator,
  ServiceUtil): the framework-tier surface designed for consumers, 0.96-stable
  across the last two minor trains.
- **model**: shared domain model knowledge: reading/writing another component's
  persistent entities by name (GenericValue records, entity-name= in widgets/
  minilang). The centralized `datamodel` component makes this the dominant channel.
- **functional**: shared business-logic knowledge without a model or contract
  (none drawn in this sample).
- **implementation**: reliance on another component's concrete internals: utility
  classes, caches, or file paths to another component's screen/form definitions
  (component:// URLs address files, not published interfaces).

## Sites

| # | Pair | Site | Reference | Level |
|---|------|------|-----------|-------|
| 1 | workeffort->datamodel | applications/workeffort/src/main/java/org/apache/ofbiz/workeffort/workeffort/WorkEffortWorker.java:57 | `EntityQuery.use(delegator).from("WorkEffortAssoc")` | model |
| 2 | webtools->base | framework/webtools/src/main/java/org/apache/ofbiz/webtools/artifactinfo/ArtifactInfoFactory.java:315 | `import org.apache.ofbiz.base.concurrent.ExecutionPool; ... ExecutionPool.GLOBAL_FORK_JOIN.submit(...)` | implementation |
| 3 | manufacturing->party | applications/manufacturing/webapp/manufacturing/WEB-INF/controller.xml:888 | `<view-map name="LookupPartyName" type="screen" page="component://party/widget/partymgr/LookupScreens.xml#LookupPartyName"/>` (file path into party's widget internals) | implementation |
| 4 | accounting->datamodel | applications/accounting/widget/GlSetupForms.xml:995 | `<display-entity entity-name="PartyNameView" key-field-name="partyId" .../>` | model |
| 5 | accounting->datamodel | applications/accounting/widget/GlForms.xml:286 | `<display-entity entity-name="GlAccountClass"/>` | model |
| 6 | widget->base | framework/widget/src/main/java/org/apache/ofbiz/widget/model/GridFactory.java:52 | `private static final UtilCache<String, ModelGrid> GRID_LOCATION_CACHE = UtilCache.createUtilCache(...)` | implementation |
| 7 | accounting->datamodel | applications/accounting/minilang/ledger/GeneralLedgerServices.xml:25 | minilang `quickCreateAcctgTransAndEntries` writing `AcctgTransEntry` records | model |
| 8 | product->datamodel | applications/product/widget/catalog/ProductScreens.xml:221 | `<entity-condition entity-name="SupplierProduct" list="supplierProductAgreements">` | model |
| 9 | accounting->entity | applications/accounting/src/main/java/org/apache/ofbiz/accounting/invoice/InvoiceServices.java:600 | `EntityCondition.makeCondition("orderId", EntityOperator.EQUALS, ...)` (entity engine query API) | contract |
| 10 | accounting->entity | applications/accounting/src/main/groovy/org/apache/ofbiz/accounting/reports/BalanceSheet.groovy:50 | `GenericValue assetGlAccountClass = from('GlAccountClass')...queryOne()` (untyped shared record type) | model |
| 11 | webapp->base | framework/webapp/src/main/java/org/apache/ofbiz/webapp/event/SOAPEventHandler.java:175 | `UtilGenerics.cast(SoapSerializer.deserialize(...))` | implementation |
| 12 | product->datamodel | applications/product/widget/catalog/ProdCatalogForms.xml:138 | `<auto-fields-entity entity-name="ProductStoreCatalog" default-field-type="display"/>` | model |
| 13 | product->service | applications/product/servicedef/services_perm.xml:29 | `<implements service="permissionInterface"/>` (service interface inheritance) | contract |
| 14 | content->datamodel | applications/content/src/main/java/org/apache/ofbiz/content/blog/BlogRssServices.java:76 | `EntityQuery.use(delegator).from("Content").where("contentId", contentId).queryOne()` | model |
| 15 | accounting->order | applications/accounting/src/main/java/org/apache/ofbiz/accounting/payment/GiftCertificateServices.java:1256 | `dispatcher.runSync("createReturnItem", returnItemInfo)` (named service with servicedef IN/OUT contract owned by order) | contract |
| 16 | widget->base | framework/widget/src/main/java/org/apache/ofbiz/widget/model/ModelMenuItem.java:131 | `UtilXml.firstChildElement(menuItemElement, "link")` | implementation |
| 17 | content->datamodel | applications/content/widget/content/DataResourceForms.xml:31 | `<entity-options entity-name="DataResourceType" key-field-name="dataResourceTypeId">` | model |
| 18 | content->entity | applications/content/src/main/java/org/apache/ofbiz/content/survey/PdfSurveyServices.java:212 | `EntityQuery.use(delegator).from("Survey")...queryOne()` (entity engine query API) | contract |
| 19 | order->service | applications/order/src/main/groovy/org/apache/ofbiz/order/entry/catalog/ProductDetail.groovy:151 | `ServiceUtil.isError(catNextPreviousResult)` (service framework result API) | contract |
| 20 | marketing->service | applications/marketing/src/main/java/org/apache/ofbiz/sfa/vcard/VCard.java:82 | `ServiceUtil.returnSuccess()` / `ServiceUtil.returnError(...)` | contract |

## Tally

- contract: 6 (#9, #13, #15, #18, #19, #20)
- model: 9 (#1, #4, #5, #7, #8, #10, #12, #14, #17)
- implementation: 5 (#2, #3, #6, #11, #16)
- functional: 0

**ISI = contract / total = 6/20 = 0.30** (sample_size 20, verified_share 0.0).

## Reading

The sample is dominated by model coupling to the centralized `datamodel`
component: OFBiz deliberately consolidated the domain entity definitions there, so
every application reads and writes shared entities by string name through one
delegator. Only one drawn site (#15) is a true business-to-business service
contract between two applications; the other contract-level sites are framework
API usage (entity/service engine surface). Boundary-crossing through another
component's file paths (component:// URLs, #3) and base-utility internals round
out the picture: the platform's designed contract mechanism (3,472 named services)
exists, but the weighted traffic mostly bypasses it in favor of the shared data
model. This saturation is a finding about the architecture, not a sampling
artifact.
