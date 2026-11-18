# ISI sample-size sensitivity sample: ofbiz-framework

**Unverified LLM ratings.** Every label below is a first-pass LLM rating with no
author verification. The 60 sites are a sampling-sensitivity check for the frozen
20-site ISI (analysis/EXTENSION-PLAN.md, section E3). They do not replace, and are
not merged into, the frozen value in `data/raw/ofbiz-framework/metrics.json`.

- Clone URL: https://github.com/apache/ofbiz-framework.git
- Pinned SHA: 2bc6eefafc91857d2de72c968e1b197790f5451d (clone HEAD verified against `data/repos.csv`)
- Frame: the logged union of cross-component import sites (`graph.json`) and resolved
  string-channel sites (`channel-sites-pool.json`), 16,356 sites over 254 pairs after
  dropping the residual `root` and test paths, the frame of the frozen sample. Each
  pair's site list is sorted before the draw so the result does not depend on scan
  order; a reference that occurs k times in a file counts as k sites.
- Design: two-stage, as in the frozen sample. Stage 1 draws a module pair with
  probability proportional to its reference-site weight; stage 2 draws one uniform
  non-test site within the pair. Seed 20261118, n = 60, duplicates redrawn
  (`scripts/isi_ext_draw_ofbiz-framework.py`; draw log `data/raw/ofbiz-framework/isi-draw-ext.json`).
- Exclusion: every site of the frozen sample with all its occurrences in the file: the 20
  rows logged in `isi-sample.md` and the 20 draws in `isi-draw.json` (the two lists
  differ in stage 2 because the pool order changed between runs; 38 distinct
  file and reference keys in total).
- Classification: `analysis/ISI_Classification_Rulebook.md`, decision tree of
  Section 2 (first matching branch wins) with the Section 4 utility-function
  convention. Each site was read in the clone: the referencing code and the
  definition of the referenced target. The last column names the decision-tree
  question that decided the label. A lab-local "implementation" label, where the
  frozen sample used one, is recorded as intrusive, as in
  `scripts/isi_apply_convention.py`.
- File and line: the line is the first non-import use of the referenced name
  (import sites) or the matched string reference (channel sites).

## Result

| Sample | n | contract | model | functional | intrusive | ISI |
|---|---|---|---|---|---|---|
| Frozen | 20 | 10 | 9 | 0 | 1 | 0.5000 |
| New (this file) | 60 | 29 | 27 | 1 | 3 | 0.4833 |
| Combined | 80 | 39 | 36 | 1 | 4 | 0.4875 |

Absolute difference, new versus frozen: 0.0167
(`data/derived/isi_ext_ofbiz-framework.json`).

## Rejected draws

Scan artifacts are rejected by their position in the seeded stream and replaced by
the next draw of the same stream.

- stream position 25, entity->base, `framework/entity/src/main/java/org/apache/ofbiz/entity/test/EntityQueryTestSuite.java:286`, `org.apache.ofbiz.base.util.UtilDateTime`: test site: EntityQueryTestSuite is a test-suite class kept in the main source tree (org.apache.ofbiz.entity.test); the frame's path filter (/src/test/, /testdef/) does not catch it and the design samples non-test sites only.

## Sites

| id | Module pair | File:line | Snippet | Label | Deciding question and reason |
|---|---|---|---|---|---|
| E1 | webtools->common | `framework/webtools/widget/GeoManagementForms.xml:124` | `<entity-options entity-name="Geo" key-field-name="geoId" description="${geoName} (${geoId})">` | model | Q3 yes: upstream domain model. Drop-down options bound to the Geo entity defined in common |
| E2 | manufacturing->datamodel | `applications/manufacturing/src/main/java/org/apache/ofbiz/manufacturing/bom/BOMServices.java:525` | `orderShipment = EntityQuery.use(delegator).from("OrderShipment")` | model | Q3 yes: upstream domain model. Reads a centrally defined entity by name; the returned record is the shared domain model |
| E3 | product->datamodel | `applications/product/src/main/java/org/apache/ofbiz/product/product/ProductWorker.java:132` | `GenericValue product = EntityQuery.use(delegator).from("Product").where("productId", productId).cache().queryOne();` | model | Q3 yes: upstream domain model. Reads Product and interprets inventoryItemTypeId (connascence of meaning) |
| E4 | marketing->common | `applications/marketing/widget/sfa/forms/ForecastForms.xml:71` | `<entity-options key-field-name="uomId" description="${description} - ${abbreviation}" entity-name="Uom">` | model | Q3 yes: upstream domain model. Drop-down options bound to the Uom entity defined in common, constrained on uomTypeId |
| E5 | product->datamodel | `applications/product/src/main/java/org/apache/ofbiz/product/product/ProductEvents.java:285` | `GenericValue tempProductAssoc = delegator.makeValue("ProductAssoc", UtilMisc.toMap("productId", productId, "productIdTo",` | model | Q3 yes: upstream domain model. Builds a ProductAssoc record by entity and field names; write side, counterpart holds definitions only (same reading as frozen site 7) |
| E6 | content->datamodel | `applications/content/minilang/content/ContentEvents.xml:76` | `<make-value entity-name="ContentPurpose" value-field="newContentPurpose"/>` | model | Q3 yes: upstream domain model. Minilang make-value on ContentPurpose and sets its fields |
| E7 | content->datamodel | `applications/content/src/main/java/org/apache/ofbiz/content/ContentManagementServices.java:236` | `GenericValue electronicText = delegator.makeValue("ElectronicText");` | model | Q3 yes: upstream domain model. Makes an ElectronicText record and fills its key and non-key fields |
| E8 | manufacturing->service | `applications/manufacturing/src/main/java/org/apache/ofbiz/manufacturing/bom/BOMHelper.java:175` | `} catch (GenericEntityException \| GenericServiceException ge) {` | contract | Q4 yes, Q4a encapsulates. Catches the service engine's published exception type |
| E9 | entity->base | `framework/entity/src/main/java/org/apache/ofbiz/entity/condition/EntityComparisonOperator.java:188` | `\|\| compare(UtilGenerics.<L>cast(leftValue), UtilGenerics.<R>cast(rightValue));` | contract | Q4 no: domain-free helper (Section 4 convention). Generics cast helper |
| E10 | party->base | `applications/party/src/main/java/org/apache/ofbiz/party/party/PartyWorker.java:215` | `String firstName, String middleName, String lastName) throws GeneralException {` | contract | Q4 no: domain-free helper (Section 4 convention). Generic error type in a throws clause |
| E11 | content->datamodel | `applications/content/src/main/java/org/apache/ofbiz/content/content/ContentSearch.java:588` | `contentAssocType = EntityQuery.use(delegator).from("ContentAssocType").where("contentAssocTypeId",` | model | Q3 yes: upstream domain model. Reads a centrally defined entity by name; the returned record is the shared domain model |
| E12 | content->datamodel | `applications/content/src/main/java/org/apache/ofbiz/content/survey/PdfSurveyServices.java:583` | `GenericValue content = EntityQuery.use(delegator).from("Content").where("contentId", contentId).cache().queryOne();` | model | Q3 yes: upstream domain model. Reads Content and its dataResourceId field |
| E13 | content->datamodel | `applications/content/widget/forum/ForumScreens.xml:71` | `<entity-and entity-name="Content" list="forumGroups">` | model | Q3 yes: upstream domain model. Screen action queries Content filtered on contentTypeId |
| E14 | commonext->product | `applications/commonext/minilang/setup/SetupEvents.xml:469` | `<call-service service-name="createProductCategory" in-map-name="createPrimaryProductCategoryCtx">` | contract | Q4 yes, Q4a encapsulates. Named service createProductCategory with a servicedef IN/OUT contract and its own implementation (same shape as frozen site 15) |
| E15 | widget->base | `framework/widget/src/main/java/org/apache/ofbiz/widget/model/IterateSectionWidget.java:117` | `throws GeneralException, IOException {` | contract | Q4 no: domain-free helper (Section 4 convention). Generic error type in a throws clause |
| E16 | service->base | `framework/service/src/main/java/org/apache/ofbiz/service/jms/JmsSerializer.java:44` | `Document document = UtilXml.readXmlDocument(content, false);` | contract | Q4 no: domain-free helper (Section 4 convention). XML read and write helper on standard DOM types |
| E17 | product->entity | `applications/product/src/main/java/org/apache/ofbiz/product/category/ftl/CatalogUrlSeoTransform.java:186` | `Delegator delegator = (Delegator) request.getAttribute("delegator");` | contract | Q4 yes, Q4a encapsulates. Delegator is the entity engine's facade interface (same reading as frozen sites 9 and 18) |
| E18 | accounting->datamodel | `applications/accounting/widget/AgreementScreens.xml:407` | `<entity-and entity-name="AgreementProductAppl" list="agreementProducts">` | model | Q3 yes: upstream domain model. Screen action queries AgreementProductAppl by its key fields |
| E19 | manufacturing->datamodel | `applications/manufacturing/widget/manufacturing/ProductionRunForms.xml:137` | `<display-entity entity-name="PartyNameView" key-field-name="partyId" description="${groupName} ${firstName} ${lastName} [${partyId}]"/>` | model | Q3 yes: upstream domain model. Display-entity bound to PartyNameView and its name fields |
| E20 | product->base | `applications/product/src/main/groovy/org/apache/ofbiz/product/product/store/ProductStoreServices.groovy:40` | `return error(UtilProperties.getMessage('ProductUiLabels', 'ProductCatalogCreatePermissionError', parameters.locale))` | contract | Q4 no: domain-free helper (Section 4 convention). Localized message lookup |
| E21 | marketing->datamodel | `applications/marketing/widget/ContactListForms.xml:34` | `<entity-options entity-name="ContactListType" key-field-name="contactListTypeId">` | model | Q3 yes: upstream domain model. Form or screen binds to a shared entity by name |
| E22 | product->content | `applications/product/src/main/java/org/apache/ofbiz/product/imagemanagement/FrameImage.java:344` | `Map<String, Object> dataResourceResult = dispatcher.runSync("createDataResource", dataResourceCtx);` | contract | Q4 yes, Q4a encapsulates. Named service createDataResource with a servicedef contract and its own implementation |
| E23 | product->party | `applications/product/minilang/product/storage/FacilityContactMechServices.xml:80` | `<set-service-fields service-name="updateContactMech" map="parameters" to-map="updateContactMechMap"/>` | contract | Q4 yes, Q4a encapsulates. Builds the in-map from, and calls, the named service updateContactMech |
| E24 | product->datamodel | `applications/product/widget/catalog/StoreScreens.xml:294` | `<entity-condition entity-name="ShipmentCostEstimate" list="estimates">` | model | Q3 yes: upstream domain model. Screen action queries ShipmentCostEstimate by productStoreId |
| E25 | order->datamodel | `applications/order/widget/ordermgr/OrderForms.xml:100` | `<auto-fields-entity entity-name="OrderTerm" default-field-type="edit"/>` | model | Q3 yes: upstream domain model. Auto-fields-entity pulls the whole OrderTerm field set into the form (stamp coupling) |
| E26 | common->base | `framework/common/src/main/java/org/apache/ofbiz/common/FindServices.java:484` | `Debug.logInfo("Problem getting partial list" + e, MODULE);` | contract | Q4 no: domain-free helper (Section 4 convention). Logging |
| E27 | accounting->datamodel | `applications/accounting/widget/ReportFinancialSummaryForms.xml:92` | `<entity-options entity-name="GlFiscalType">` | model | Q3 yes: upstream domain model. Form or screen binds to a shared entity by name |
| E28 | minilang->base | `framework/minilang/src/main/java/org/apache/ofbiz/minilang/SimpleMapProcessor.java:74` | `xmlURL = FlexibleLocation.resolveLocation(xmlResource, loader);` | contract | Q4 no: domain-free helper (Section 4 convention). Resource-location resolution on a String |
| E29 | entity->base | `framework/entity/src/main/java/org/apache/ofbiz/entity/model/ModelReader.java:135` | `String entityName = UtilXml.checkEmpty(curEntityElement.getAttribute("entity-name")).intern();` | contract | Q4 no: domain-free helper (Section 4 convention). XML string helper |
| E30 | accounting->datamodel | `applications/accounting/src/main/java/org/apache/ofbiz/accounting/payment/PaymentGatewayServices.java:1578` | `List<GenericValue> paymentApplications = EntityQuery.use(delegator).from("PaymentApplication")` | model | Q3 yes: upstream domain model. Queries PaymentApplication by billingAccountId and amountApplied |
| E31 | webapp->base | `framework/webapp/src/main/java/org/apache/ofbiz/webapp/control/LoginWorker.java:486` | `Map<String, String> messageMap = UtilMisc.toMap("errorMessage", "Tenant [" + tenantId + "] not found...");` | contract | Q4 no: domain-free helper (Section 4 convention). Map construction helper |
| E32 | accounting->datamodel | `applications/accounting/minilang/ledger/GeneralLedgerServices.xml:2265` | `<entity-one entity-name="TaxAuthorityGlAccount" value-field="taxAuthorityGlAccount">` | model | Q3 yes: upstream domain model. Ledger posting looks up TaxAuthorityGlAccount by its key fields; read at this site, counterpart holds definitions only |
| E33 | order->datamodel | `applications/order/widget/ordermgr/OrderHeaderScreens.xml:58` | `<entity-one entity-name="OrderHeader" value-field="orderHeader"/>` | model | Q3 yes: upstream domain model. Screen action loads OrderHeader |
| E34 | order->party | `applications/order/src/main/groovy/org/apache/ofbiz/order/order/OrderServicesScript.groovy:511` | `run service: 'setPartyProfileDefaults', with: [partyId: partyId,` | contract | Q4 yes, Q4a encapsulates. Named service setPartyProfileDefaults with a servicedef contract |
| E35 | product->datamodel | `applications/product/src/main/java/org/apache/ofbiz/product/product/ProductServices.java:126` | `products.add(EntityQuery.use(delegator).from("Product").where("productId", oneVariant.getString("productIdTo")).queryOne());` | model | Q3 yes: upstream domain model. Reads a centrally defined entity by name; the returned record is the shared domain model |
| E36 | accounting->datamodel | `applications/accounting/widget/GlScreens.xml:296` | `<entity-one entity-name="AcctgTransEntry" value-field="acctgTransEntry">` | model | Q3 yes: upstream domain model. Screen action loads AcctgTransEntry by its key fields |
| E37 | common->service | `framework/common/src/main/java/org/apache/ofbiz/common/telecom/TelecomServices.java:43` | `public static Map<String, Object> sendTelecomMessage(DispatchContext ctx, Map<String, ? extends Object> context) {` | contract | Q4 yes, Q4a encapsulates. DispatchContext is the service engine's context type in the service-implementation signature |
| E38 | accounting->datamodel | `applications/accounting/widget/GlSetupForms.xml:52` | `<entity-condition entity-name="GlAccountOrganizationAndClass">` | model | Q3 yes: upstream domain model. Form action queries the GlAccountOrganizationAndClass view entity |
| E39 | accounting->datamodel | `applications/accounting/src/main/java/org/apache/ofbiz/accounting/invoice/InvoiceWorker.java:332` | `GenericValue shipmentView = EntityQuery.use(delegator).from("InvoiceItemAndShipmentView")` | model | Q3 yes: upstream domain model. Queries the InvoiceItemAndShipmentView view entity |
| E40 | common->base | `framework/common/src/main/java/org/apache/ofbiz/common/qrcode/QRCodeEvents.java:88` | `Debug.logWarning(e, e.getMessage(), MODULE);` | contract | Q4 no: domain-free helper (Section 4 convention). Logging |
| E41 | order->entity | `applications/order/src/main/java/org/apache/ofbiz/order/order/OrderServices.java:578` | `String invoicePerShipment = EntityUtilProperties.getPropertyValue("accounting", "create.invoice.per.shipment", delegator);` | contract | Q4 no: domain-free helper (Section 4 convention). Configuration property lookup passing Strings |
| E42 | workeffort->entity | `applications/workeffort/src/main/java/org/apache/ofbiz/workeffort/workeffort/WorkEffortWorker.java:76` | `} catch (GenericEntityException e) {` | contract | Q4 yes, Q4a encapsulates. Catches the entity engine's published exception type |
| E43 | marketing->party | `applications/marketing/widget/sfa/CommonScreens.xml:228` | `<script location="component://party/src/main/groovy/org/apache/ofbiz/party/party/ViewProfile.groovy"/>` | intrusive | Q1 yes: element not intended for integration. Runs a Groovy script inside party's source tree by file path (same reading as frozen site 3) |
| E44 | commonext->webtools | `applications/commonext/widget/ofbizsetup/CommonScreens.xml:149` | `<html><html-template location="component://webtools/template/entity/EntityExportAll.ftl"/></html>` | intrusive | Q1 yes: element not intended for integration. Includes a template file inside webtools by file path |
| E45 | securityext->base | `applications/securityext/src/main/java/org/apache/ofbiz/securityext/security/OFBizApplicationSecurity.java:245` | `Assert.notNull("delegator", delegator);` | contract | Q4 no: domain-free helper (Section 4 convention). Argument assertion helper |
| E46 | party->common | `applications/party/widget/partymgr/LookupScreens.xml:52` | `<decorator-screen name="LookupDecorator" location="component://common/widget/CommonScreens.xml">` | contract | Q4 yes, Q4a encapsulates. LookupDecorator in common is the documented global decorator with named sections; sanctioned by intent (pp. 123-124), close call against Q1 |
| E47 | widget->service | `framework/widget/src/main/java/org/apache/ofbiz/widget/renderer/ScreenRenderer.java:384` | `public void populateContextForService(DispatchContext dctx, Map<String, Object> serviceContext) {` | contract | Q4 yes, Q4a encapsulates. Service engine context type in a public method signature |
| E48 | party->accounting | `applications/party/widget/partymgr/PartyScreens.xml:1152` | `<script location="component://accounting/src/main/groovy/org/apache/ofbiz/accounting/payment/BillingAccounts.groovy"/>` | intrusive | Q1 yes: element not intended for integration. Runs a Groovy script inside accounting's source tree by file path |
| E49 | webtools->entity | `framework/webtools/src/main/java/org/apache/ofbiz/webtools/labelmanager/LabelReferences.java:67` | `private Delegator delegator;` | contract | Q4 yes, Q4a encapsulates. Holds the entity engine's facade interface |
| E50 | manufacturing->datamodel | `applications/manufacturing/src/main/java/org/apache/ofbiz/manufacturing/techdata/TechDataServices.java:126` | `listRoutingTaskAssoc = EntityQuery.use(delegator).from("WorkEffortAssoc")` | model | Q3 yes: upstream domain model. Queries WorkEffortAssoc by workEffortIdFrom and sequenceNum |
| E51 | accounting->workeffort | `applications/accounting/src/main/groovy/org/apache/ofbiz/accounting/fixedasset/FixedAssetServices.groovy:100` | `run service: 'updateWorkEffort', with: [workEffortId: workEffort.workEffortId,` | functional | Q2 yes: shared business logic (sequential). Accounting replays work effort's status sequence (CAL_ACCEPTED, then CAL_COMPLETED) through two ordered calls; a change in that status workflow changes both modules |
| E52 | entity->base | `framework/entity/src/main/java/org/apache/ofbiz/entity/util/EntityQuery.java:407` | `Debug.logWarning("Call to iterator() with cache, ignoring cache", MODULE);` | contract | Q4 no: domain-free helper (Section 4 convention). Logging |
| E53 | product->base | `applications/product/src/main/java/org/apache/ofbiz/product/subscription/SubscriptionServices.java:133` | `Debug.logWarning("Don't know anything about useTimeUomId [" + useTimeUomId + "], defaulting to month", MODULE);` | contract | Q4 no: domain-free helper (Section 4 convention). Logging |
| E54 | product->base | `applications/product/src/main/groovy/org/apache/ofbiz/product/catalog/FastLoadCache.groovy:27` | `UtilTimer ctimer = new UtilTimer()` | contract | Q4 no: domain-free helper (Section 4 convention). Timer helper |
| E55 | service->base | `framework/service/src/main/java/org/apache/ofbiz/service/calendar/RecurrenceRule.java:524` | `if (UtilValidate.isNotEmpty(bySecondList)) {` | contract | Q4 no: domain-free helper (Section 4 convention). Emptiness check |
| E56 | webtools->entity | `framework/webtools/src/main/groovy/org/apache/ofbiz/webtools/service/SetServiceParameters.groovy:108` | `ModelField modelField = modelEntity.getField(modelParam.getFieldName())` | model | Q3 yes: upstream domain model. Reads the entity engine's own metadata model (ModelEntity, ModelField) to build form fields; close call against Q4 |
| E57 | order->service | `applications/order/src/main/java/org/apache/ofbiz/order/shoppinglist/ShoppingListServices.java:200` | `} catch (GenericServiceException e) {` | contract | Q4 yes, Q4a encapsulates. Catches the service engine's published exception type |
| E58 | common->service | `framework/common/src/main/java/org/apache/ofbiz/common/login/LoginServices.java:270` | `result.put(ModelService.RESPONSE_MESSAGE, ModelService.RESPOND_SUCCESS);` | contract | Q4 yes, Q4a encapsulates. Service-result contract keys (same reading as frozen sites 19 and 20) |
| E59 | content->workeffort | `applications/content/widget/content/ContentForms.xml:548` | `<auto-fields-service service-name="updateWorkEffortContent" default-field-type="edit"/>` | model | Q4a mirrors 1:1: demoted to model. Auto-fields-service on an entity-auto service whose attributes are the WorkEffortContent fields one to one; the service contract hides nothing (pp. 139-140) |
| E60 | party->datamodel | `applications/party/widget/partymgr/PartyForms.xml:837` | `<field name="mimeTypeId" encode-output="false"><display-entity entity-name="MimeType"></display-entity></field>` | model | Q3 yes: upstream domain model. Form or screen binds to a shared entity by name |
