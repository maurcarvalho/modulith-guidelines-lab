# ISI sample: liferay/liferay-portal

- Clone URL: https://github.com/liferay/liferay-portal.git
- Pinned SHA: 95cae24eab26962f806ee68250fc9379e76b2a3e
- Clone date: 2026-07-17
- Stage: held-out replication (extension E1), evaluated 2026-11-18.
- Sampling: two-stage per protocol step 9, restricted by giant sampling (step 10)
  to module pairs incident to the 20 sampled bundles (4,838 pairs, 244,787
  reference sites; lists in data/raw/liferay/sampling.json). Stage 1: pair drawn
  with probability proportional to its reference-site weight; stage 2: one
  uniform-random site within the pair; duplicate sites redrawn. Seed 20261118,
  n=20 (scripts/liferay_graph.py, output data/raw/liferay/isi_candidates.json).
  All sites are production sources (the graph contains no test sites).
- Classification: decision tree of analysis/ISI_Classification_Rulebook.md
  Section 2, including the Section 4 utility-function convention. LLM first pass
  (evaluator agent), no author verification: verified_share 0.0. Provisional.
- Interpretation rule (logged for cross-examination): the label follows the ROLE
  of the referenced type. Domain-free helpers and framework/SPI vocabulary of the
  kernel (string, array, parsing, i18n helpers; search filter, SQL DSL,
  persistence and security SPI types) are **contract**. Kernel-owned domain
  entities, the catch-all ServiceContext, and ServiceBuilder local-service
  facades that mirror a persisted entity 1:1 are **model**.

## ISI = contract / total = 13 / 20 = 0.65

Breakdown: contract 13, model 7, functional 0, intrusive 0.
Utility-convention sites: 6 (sites 1, 3, 6, 7, 15, 20). Without the convention
(utility read as functional) the sample would be contract 7, model 7,
functional 6: 0.35.

Finding, not a sampling problem: 16 of 20 draws land on portal-kernel, which
receives 206,616 of the 340,955 cross-bundle reference sites. Every sampled
site targets an exported package and a declared edge; no functional or
intrusive site was drawn.

## Sites

### 1. portal-impl -> com.liferay.petra.string | import com.liferay.petra.string.StringBundler | CONTRACT
`portal-impl/src/com/liferay/portlet/asset/util/AssetVocabularySettingsHelper.java`
```java
 234| 
 235| 		return StringBundler.concat(classNameId, StringPool.COLON, classTypePK);
 236| 	}
 237| 
```
Q4 plain call into a domain-free string helper passing primitives (Section 4 utility convention).

### 2. com.liferay.commerce.product.service -> portal-kernel | import com.liferay.portal.kernel.search.filter.TermsFilter | CONTRACT
`modules/apps/commerce/commerce-product-service/src/main/java/com/liferay/commerce/product/internal/search/spi/model/permission/CommerceCatalogSearchPermissionFilterContributor.java`
```java
  49| 		try {
  50| 			TermsFilter termsFilter = new TermsFilter("accountEntryId");
  51| 
  52| 			List<AccountEntry> accountEntries =
```
Q4 kernel search filter API type constructed with a field name: an integration-purpose query vocabulary, not the upstream's business model.

### 3. com.liferay.asset.display.page.service -> com.liferay.petra.lang | import com.liferay.petra.lang.SafeCloseable | CONTRACT
`modules/apps/asset/asset-display-page-service/src/main/java/com/liferay/asset/display/page/internal/upgrade/v3_0_0/UpgradeAssetDisplayPageEntry.java`
```java
  30| 
  31| 		try (SafeCloseable safeCloseable = db.addTemporaryIndex(
  32| 				connection, "AssetDisplayPageEntry", false, "classNameId",
  33| 				"type_")) {
```
Q4 generic resource-handle interface from a domain-free language helper library (utility convention).

### 4. com.liferay.commerce.qualifier.api -> com.liferay.petra.sql.dsl.api | import com.liferay.petra.sql.dsl.Table | CONTRACT
`modules/apps/commerce/commerce-qualifier-api/src/main/java/com/liferay/commerce/qualifier/metadata/CommerceQualifierMetadata.java`
```java
  41| 
  42| 	public Table getTable();
  43| 
  44| }
```
Q4 type of the SQL DSL API library (petra-sql-dsl-api), a dedicated published query language.

### 5. com.liferay.headless.delivery.impl -> portal-kernel | import com.liferay.portal.kernel.service.ResourcePermissionLocalService | MODEL
`modules/apps/headless/headless-delivery/headless-delivery-impl/src/main/java/com/liferay/headless/delivery/internal/resource/v1_0/BaseWikiPageResourceImpl.java`
```java
1469| 
1470| 	public void setResourcePermissionLocalService(
1471| 		ResourcePermissionLocalService resourcePermissionLocalService) {
1472| 
```
Q3 ServiceBuilder local-service interface of the kernel: a facade that mirrors the persisted ResourcePermission entity 1:1 (Q4a shallow contract demoted to model).

### 6. com.liferay.portal.search -> portal-kernel | import com.liferay.portal.kernel.util.ArrayUtil | CONTRACT
`modules/apps/portal-search/portal-search/src/main/java/com/liferay/portal/search/internal/facet/site/SiteFacetSearchContributorImpl.java`
```java
  70| 
  71| 			if (ArrayUtil.isNotEmpty(_selectedGroupIds)) {
  72| 				facet.select(_selectedGroupIds);
  73| 			}
```
Q4 domain-free array helper passing plain values (utility convention).

### 7. com.liferay.petra.process -> com.liferay.petra.string | import com.liferay.petra.string.StringUtil | CONTRACT
`modules/core/petra/petra-process/src/main/java/com/liferay/petra/process/ClassPathUtil.java`
```java
  27| 
  28| 		List<String> paths = StringUtil.split(
  29| 			classPath, File.pathSeparatorChar);
  30| 
```
Q4 domain-free string split helper passing primitives (utility convention).

### 8. com.liferay.commerce.service -> portal-kernel | import com.liferay.portal.kernel.dao.db.DBManagerUtil | CONTRACT
`modules/apps/commerce/commerce-service/src/main/java/com/liferay/commerce/service/base/CommerceOrderItemLocalServiceBaseImpl.java`
```java
 585| 
 586| 		DB db = DBManagerUtil.getDB();
 587| 
 588| 		Connection currentConnection = CurrentConnectionUtil.getConnection(
```
Q4 database-abstraction locator of the kernel (infrastructure SPI), called with a SQL string; no business model crosses.

### 9. com.liferay.asset.list.web -> portal-kernel | import com.liferay.portal.kernel.security.permission.PermissionChecker | CONTRACT
`modules/apps/asset/asset-list-web/src/main/java/com/liferay/asset/list/web/internal/application/list/AssetListPanelApp.java`
```java
  42| 	@Override
  43| 	public boolean isShow(PermissionChecker permissionChecker, Group group)
  44| 		throws PortalException {
  45| 
```
Q4 security SPI interface received through the PanelApp extension-point signature.

### 10. com.liferay.commerce.product.service -> portal-kernel | import com.liferay.portal.kernel.service.ServiceContext | MODEL
`modules/apps/commerce/commerce-product-service/src/main/java/com/liferay/commerce/product/service/impl/CPAttachmentFileEntryLocalServiceImpl.java`
```java
 122| 			Map<Locale, String> titleMap, String json, double priority,
 123| 			int type, ServiceContext serviceContext)
 124| 		throws PortalException {
 125| 
```
Q3 ServiceContext is the kernel's catch-all request/domain context object; it carries far more than the consumer needs (stamp-coupling signature).

### 11. com.liferay.portal.workflow.kaleo.api -> portal-kernel | import com.liferay.portal.kernel.dao.orm.ActionableDynamicQuery | CONTRACT
`modules/apps/portal-workflow/portal-workflow-kaleo-api/src/main/java/com/liferay/portal/workflow/kaleo/service/KaleoNotificationRecipientLocalService.java`
```java
 218| 	@Transactional(propagation = Propagation.SUPPORTS, readOnly = true)
 219| 	public ActionableDynamicQuery getActionableDynamicQuery();
 220| 
 221| 	@Transactional(propagation = Propagation.SUPPORTS, readOnly = true)
```
Q4 persistence-framework query abstraction published by the kernel for service APIs; framework vocabulary, not business model.

### 12. portal-impl -> portal-kernel | import com.liferay.asset.kernel.model.AssetTag | MODEL
`portal-impl/src/com/liferay/portlet/asset/service/impl/AssetTagServiceImpl.java`
```java
  42|  */
  43| public class AssetTagServiceImpl extends AssetTagServiceBaseImpl {
  44| 
  45| 	@Override
```
Q3 AssetTag is a kernel-owned domain entity reused as the service's own return type.

### 13. com.liferay.commerce.product.service -> portal-kernel | import com.liferay.portal.kernel.service.ServiceContext | MODEL
`modules/apps/commerce/commerce-product-service/src/main/java/com/liferay/commerce/product/model/impl/CPConfigurationEntrySettingModelImpl.java`
```java
 697| 	@Override
 698| 	public void setExpandoBridgeAttributes(ServiceContext serviceContext) {
 699| 		ExpandoBridge expandoBridge = getExpandoBridge();
 700| 
```
Q3 ServiceContext passed through to the expando bridge (shared kernel context model).

### 14. com.liferay.commerce.product.service -> portal-kernel | import com.liferay.portal.kernel.service.persistence.change.tracking.CTPersistence | CONTRACT
`modules/apps/commerce/commerce-product-service/src/main/java/com/liferay/commerce/product/service/base/CPConfigurationListRelLocalServiceBaseImpl.java`
```java
 438| 	@Override
 439| 	public CTPersistence<CPConfigurationListRel> getCTPersistence() {
 440| 		return cpConfigurationListRelPersistence;
 441| 	}
```
Q4 change-tracking persistence SPI interface implemented by the generated service base class.

### 15. com.liferay.change.tracking.web -> portal-kernel | import com.liferay.portal.kernel.util.GetterUtil | CONTRACT
`modules/apps/change-tracking/change-tracking-web/src/main/java/com/liferay/change/tracking/web/internal/portlet/action/SaveDisplayPreferenceMVCResourceCommand.java`
```java
  49| 
  50| 			long hideContextChangeWarningExpiryTime = GetterUtil.getLong(value);
  51| 
  52| 			if (hideContextChangeWarningExpiryTime > 0) {
```
Q4 domain-free value-parsing helper passing primitives (utility convention).

### 16. com.liferay.commerce.product.service -> portal-kernel | import com.liferay.portal.kernel.service.ServiceContextThreadLocal | MODEL
`modules/apps/commerce/commerce-product-service/src/main/java/com/liferay/commerce/product/service/persistence/impl/CPDefinitionLinkPersistenceImpl.java`
```java
1550| 		ServiceContext serviceContext =
1551| 			ServiceContextThreadLocal.getServiceContext();
1552| 
1553| 		Date date = new Date();
```
Q3 ambient ServiceContext read from a thread-local and inspected for create-date/user fields: shared kernel context model (Q2 no: no business rule is shared).

### 17. com.liferay.commerce.product.api -> portal-kernel | import com.liferay.portal.kernel.model.PersistedModel | MODEL
`modules/apps/commerce/commerce-product-api/src/main/java/com/liferay/commerce/product/service/CommerceChannelLocalService.java`
```java
 110| 	 */
 111| 	public PersistedModel createPersistedModel(Serializable primaryKeyObj)
 112| 		throws PortalException;
 113| 
```
Q3 PersistedModel is the kernel's base entity model interface exposed in the service signature.

### 18. portal-impl -> portal-kernel | import com.liferay.portal.kernel.security.permission.PermissionChecker | CONTRACT
`portal-impl/src/com/liferay/portal/service/impl/LayoutServiceImpl.java`
```java
 146| 
 147| 		PermissionChecker permissionChecker = getPermissionChecker();
 148| 
 149| 		if (parentLayoutId == LayoutConstants.DEFAULT_PARENT_LAYOUT_ID) {
```
Q4 security SPI interface used for permission checks; the site consumes the published checker, not kernel internals.

### 19. portal-impl -> portal-kernel | import com.liferay.portal.kernel.model.Country | MODEL
`portal-impl/src/com/liferay/portal/service/base/CountryLocalServiceBaseImpl.java`
```java
  90| 	@Override
  91| 	public Country addCountry(Country country) {
  92| 		country.setNew(true);
  93| 
```
Q3 Country is a kernel-owned domain entity persisted by the implementation bundle.

### 20. com.liferay.site.impl -> portal-kernel | import com.liferay.portal.kernel.util.LocaleUtil | CONTRACT
`modules/apps/site/site-impl/src/main/java/com/liferay/site/internal/manager/SitemapManagerImpl.java`
```java
 225| 				alternateURLElement.addAttribute(
 226| 					"hreflang", LocaleUtil.toW3cLanguageId(locale));
 227| 				alternateURLElement.addAttribute("rel", "alternate");
 228| 			}
```
Q4 domain-free i18n helper passing a Locale value (utility convention).
