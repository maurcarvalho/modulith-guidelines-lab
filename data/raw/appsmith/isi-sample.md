# ISI sample: appsmithorg/appsmith

- Clone URL: https://github.com/appsmithorg/appsmith.git
- Pinned SHA: 098e53694ee104fa3d7e38f78898d6b69bf0145e
- Clone date: 2026-07-17
- Held-out replication (analysis/EXTENSION-PLAN.md E1).
- Sampling: two-stage per protocol step 9. Stage 1: module pairs drawn with
  probability proportional to cross-module reference-site weight from
  data/raw/appsmith/graph.json (2301 sites over 29 module edges); stage 2:
  uniform-random site within the drawn pair; duplicates redrawn. Seed 20261118,
  n=20 (scripts/keycloak_isi_sample.py, repo-agnostic; raw draw in
  data/raw/appsmith/isi_draw.json). All sites are main-source.
- Classification: decision tree of analysis/ISI_Classification_Rulebook.md
  Section 2, with the Section 4 utility-function convention. LLM first pass
  (evaluator agent), no researcher verification: verified_share 0.0.
- Reading logged for cross-examination: every drawn site targets
  appsmith-interfaces, the shared module that holds BOTH the plugin SPI with its
  request/result DTOs AND shared domain entities. The contract/model line is
  drawn on the role of the referenced type (integration DTO, constant, or
  domain-free helper = contract; persisted or host-owned domain type = model),
  not on its module.

## ISI = contract / total = 14 / 20 = 0.7

Breakdown: contract 14, model 6, functional 0, intrusive 0. Utility-convention sites: 2
(sites 3 and 10; under the stricter pre-convention reading they would be
functional and the value would be 0.6).

Finding, not a sampling problem: 20 of 20 draws land on appsmith-interfaces,
which receives 2250 of 2301 cross-module sites.

## Sites

### 1. postgresPlugin -> appsmith-interfaces | import com.appsmith.external.models.DatasourceStructure | CONTRACT (type)
`app/server/appsmith-plugins/postgresPlugin/src/main/java/com/external/plugins/PostgresPlugin.java`
```java
 788|         }
 789| 
 790|         @Override
 791|         public Mono<DatasourceStructure> getStructure(
 792|                 ConnectionContext<HikariDataSource> connectionContext,
 793|                 DatasourceConfiguration datasourceConfiguration) {
 794| 
```
Branch: Q4/Q4a. Return type of the PluginExecutor.getStructure extension-point override: the schema a plugin hands back to the host, defined in the SPI module for that purpose. Borderline at Q4a (the host stores the object as received); kept contract because it is the plugin reply format, not the host's own entity.

### 2. appsmith-server -> appsmith-interfaces | import com.appsmith.external.models.DatasourceTestResult | CONTRACT (type)
`app/server/appsmith-server/src/main/java/com/appsmith/server/controllers/ce/DatasourceControllerCE.java`
```java
 111| 
 112|     @JsonView(Views.Public.class)
 113|     @PostMapping("/test")
 114|     public Mono<ResponseDTO<DatasourceTestResult>> testDatasource(
 115|             @RequestBody DatasourceStorageDTO datasourceStorageDTO,
 116|             @RequestHeader(name = FieldName.HEADER_ENVIRONMENT_ID, required = false) String activeEnvironmentId) {
 117| 
```
Branch: Q4. Result DTO of the plugin datasource-test call, passed through to the REST response; integration-specific model.

### 3. mongoPlugin -> appsmith-interfaces | import com.appsmith.external.helpers.PluginUtils.setDataValueSafelyInFormData | CONTRACT (name)
`app/server/appsmith-plugins/mongoPlugin/src/main/java/com/external/plugins/commands/Delete.java`
```java
  90| 
  91|         Map<String, Object> configMap = new HashMap<>();
  92| 
  93|         setDataValueSafelyInFormData(configMap, SMART_SUBSTITUTION, Boolean.TRUE);
  94|         setDataValueSafelyInFormData(configMap, COMMAND, "DELETE");
  95|         setDataValueSafelyInFormData(configMap, COLLECTION, collectionName);
  96|         setDataValueSafelyInFormData(configMap, DELETE_QUERY, "{ \"_id\": ObjectId(\"id_of_document_to_delete\") }");
```
Branch: Section 4 utility convention. Static helper that sets a value at a path in a plain Map; domain-free, plain values in. Utility site.

### 4. appsmith-server -> appsmith-interfaces | import com.appsmith.external.models.PluginType | MODEL (meaning)
`app/server/appsmith-server/src/main/java/com/appsmith/server/solutions/ce/AuthenticationServiceCEImpl.java`
```java
 735|         return pluginService
 736|                 .findById(datasourceStorage.getPluginId())
 737|                 .filter(plugin ->
 738|                         PluginType.SAAS.equals(plugin.getType()) || PluginType.REMOTE.equals(plugin.getType()))
 739|                 .zipWith(configService.getInstanceId())
 740|                 .flatMap(tuple -> {
 741|                     Plugin plugin = tuple.getT1();
```
Branch: Q3. Host authentication logic branches on values of the shared PluginType domain enum (the type attribute of the Plugin entity).

### 5. googleSheetsPlugin -> appsmith-interfaces | import com.appsmith.external.models.ActionConfiguration | MODEL (type)
`app/server/appsmith-plugins/googleSheetsPlugin/src/main/java/com/external/plugins/GoogleSheetsPlugin.java`
```java
  96|                 Void connection,
  97|                 ExecuteActionDTO executeActionDTO,
  98|                 DatasourceConfiguration datasourceConfiguration,
  99|                 ActionConfiguration actionConfiguration) {
 100| 
 101|             log.debug(Thread.currentThread().getName() + ": executeParameterized() called for GoogleSheets plugin.");
 102|             boolean smartJsonSubstitution;
```
Branch: Q3. ActionConfiguration is the host's own persisted action model (AppsmithDomain), handed whole to every plugin; carries far more fields than one plugin reads (stamp signature).

### 6. appsmith-server -> appsmith-interfaces | import com.appsmith.external.constants.spans.ce.ActionCollectionSpanCE.GET_ACTION_COLLECTIONS_BY_IDS | CONTRACT (name)
`app/server/appsmith-server/src/main/java/com/appsmith/server/actioncollections/base/ActionCollectionServiceCEImpl.java`
```java
 374|     public Flux<ActionCollection> findAllByIds(List<String> ids, AclPermission aclPermission) {
 375|         return repository
 376|                 .findAllByIds(ids, aclPermission)
 377|                 .name(GET_ACTION_COLLECTIONS_BY_IDS)
 378|                 .tap(Micrometer.observation(observationRegistry));
 379|     }
 380| 
```
Branch: Q4 NO branch. String constant naming an observability span; primitive, domain-free.

### 7. appsmith-server -> appsmith-interfaces | import com.appsmith.external.models.TriggerRequestDTO | CONTRACT (type)
`app/server/appsmith-server/src/main/java/com/appsmith/server/controllers/ce/PluginControllerCE.java`
```java
  68|     @PostMapping("/{pluginId}/trigger")
  69|     public Mono<ResponseDTO<TriggerResultDTO>> trigger(
  70|             @PathVariable String pluginId,
  71|             @RequestBody TriggerRequestDTO triggerRequestDTO,
  72|             @RequestHeader(name = FieldName.HEADER_ENVIRONMENT_ID, required = false) String environmentId,
  73|             ServerWebExchange serverWebExchange) {
  74|         log.debug("Trigger received for Plugin {}", pluginId);
```
Branch: Q4. Request DTO of the plugin trigger call (requestType + parameter map); integration-specific model.

### 8. appsmith-server -> appsmith-interfaces | inline-fqn com.appsmith.external.dtos.GitLogDTO | CONTRACT (type)
`app/server/appsmith-server/src/main/java/com/appsmith/server/git/fs/GitFSServiceCEImpl.java`
```java
 997|     }
 998| 
 999|     @Override
1000|     public Mono<List<com.appsmith.external.dtos.GitLogDTO>> getCommitHistory(Artifact branchedArtifact) {
1001|         GitArtifactMetadata gitData = branchedArtifact.getGitArtifactMetadata();
1002|         if (gitData == null || !StringUtils.hasText(gitData.getRefName())) {
1003|             return Mono.error(new AppsmithException(AppsmithError.INVALID_GIT_CONFIGURATION, GIT_CONFIG_ERROR));
```
Branch: Q4. Five-string commit-log DTO that hides the git library's commit object; integration-specific model.

### 9. appsmith-server -> appsmith-interfaces | import com.appsmith.external.models.BaseDomain | MODEL (type)
`app/server/appsmith-server/src/main/java/com/appsmith/server/domains/EmailVerificationToken.java`
```java
  14| @ToString
  15| @NoArgsConstructor
  16| @Document
  17| public class EmailVerificationToken extends BaseDomain {
  18|     String tokenHash;
  19|     String email;
  20|     Instant tokenGeneratedAt;
```
Branch: Q3. Host entity inherits the shared persistence base class (id, audit fields, policies): implementation inheritance from another module's domain model.

### 10. appsmithAiPlugin -> appsmith-interfaces | import com.appsmith.external.helpers.PluginUtils | CONTRACT (name)
`app/server/appsmith-plugins/appsmithAiPlugin/src/main/java/com/external/plugins/services/features/TextGenerationServiceImpl.java`
```java
  25|             ExecuteActionDTO executeActionDTO) {
  26|         Map<String, Object> formData = actionConfiguration.getFormData();
  27|         validateTextInput(formData, TEXT_GENERATION);
  28|         String input = PluginUtils.getDataValueSafelyFromFormData(formData, TEXT_GENERATION_INPUT, STRING_TYPE);
  29|         Query query = new Query();
  30|         query.setInput(input);
  31|         query.setFileIds(getCommonFileIds(actionConfiguration, datasourceConfiguration));
```
Branch: Section 4 utility convention. Static helper that reads a typed value from a plain Map; domain-free. Utility site.

### 11. appsmith-server -> appsmith-interfaces | import com.appsmith.external.models.PluginType | MODEL (type)
`app/server/appsmith-server/src/main/java/com/appsmith/server/dtos/ce/ActionCollectionCE_DTO.java`
```java
  69|     List<ErrorDTO> errorReports;
  70| 
  71|     @JsonView({Views.Public.class, Git.class})
  72|     PluginType pluginType;
  73| 
  74|     @JsonFormat(pattern = "yyyy-MM-dd'T'HH:mm:ss'Z'", timezone = "UTC")
  75|     @JsonView(Views.Public.class)
```
Branch: Q3. Shared PluginType domain enum embedded as a field of a host DTO.

### 12. appsmith-server -> appsmith-interfaces | import com.appsmith.external.models.WidgetType | MODEL (meaning)
`app/server/appsmith-server/src/main/java/com/appsmith/server/helpers/WidgetSuggestionHelper.java`
```java
 128|             }
 129|             return getWidgetsForTypeArray(fields, numericFields);
 130|         }
 131|         return List.of(getWidget(WidgetType.TABLE_WIDGET_V2));
 132|     }
 133| 
 134|     /*
```
Branch: Q3. WidgetType enum carries widget binding templates; the host's widget-suggestion logic selects its values. Shared domain model, not an integration model.

### 13. appsmith-server -> appsmith-interfaces | import com.appsmith.external.constants.spans.ConsolidatedApiSpanNames.ACTIONS_SPAN | CONTRACT (name)
`app/server/appsmith-server/src/main/java/com/appsmith/server/services/ce/ConsolidatedAPIServiceCEImpl.java`
```java
 352|                         .as(this::toResponseDTO)
 353|                         .doOnError(e -> log.error("Error fetching actions for view mode", e))
 354|                         .doOnSuccess(consolidatedAPIResponseDTO::setPublishedActions)
 355|                         .name(getQualifiedSpanName(ACTIONS_SPAN, mode))
 356|                         .tap(Micrometer.observation(observationRegistry)));
 357|             }
 358| 
```
Branch: Q4 NO branch. Span-name string constant; primitive, domain-free.

### 14. appsmith-server -> appsmith-interfaces | import com.appsmith.external.constants.spans.OrganizationSpan.FETCH_DEFAULT_ORGANIZATION_SPAN | CONTRACT (name)
`app/server/appsmith-server/src/main/java/com/appsmith/server/services/ce/OrganizationServiceCEImpl.java`
```java
 253|         // Fetching Organization from redis cache
 254|         return organizationIdMono
 255|                 .flatMap(organizationId -> cacheableRepositoryHelper.getOrganizationById(organizationId))
 256|                 .name(FETCH_DEFAULT_ORGANIZATION_SPAN)
 257|                 .tap(Micrometer.observation(observationRegistry))
 258|                 .flatMap(organization -> {
 259|                     log.info(
```
Branch: Q4 NO branch. Span-name string constant; primitive, domain-free.

### 15. appsmith-server -> appsmith-interfaces | import com.appsmith.external.models.Datasource | MODEL (type)
`app/server/appsmith-server/src/main/java/com/appsmith/server/imports/internal/ImportServiceImpl.java`
```java
  27|             TransactionalOperator transactionalOperator,
  28|             AnalyticsService analyticsService,
  29|             ImportableService<Plugin> pluginImportableService,
  30|             ImportableService<Datasource> datasourceImportableService,
  31|             GsonBuilder gsonBuilder,
  32|             ArtifactExchangeJsonAdapter artifactExchangeJsonAdapter,
  33|             JsonSchemaMigration jsonSchemaMigration) {
```
Branch: Q3. Datasource is a persisted @Document entity that lives in the shared module and is used by the host to implement import; the same business model on both sides.

### 16. postgresPlugin -> appsmith-interfaces | import com.appsmith.external.dtos.ExecuteActionDTO | CONTRACT (type)
`app/server/appsmith-plugins/postgresPlugin/src/main/java/com/external/plugins/PostgresPlugin.java`
```java
 248|         @Override
 249|         public Mono<ActionExecutionResult> executeParameterized(
 250|                 ConnectionContext<HikariDataSource> connectionContext,
 251|                 ExecuteActionDTO executeActionDTO,
 252|                 DatasourceConfiguration datasourceConfiguration,
 253|                 ActionConfiguration actionConfiguration) {
 254| 
```
Branch: Q4. Execution request DTO in the signature of the PluginExecutor.executeParameterized override (ids, params, pagination); distinct from the host's action entity.

### 17. mysqlPlugin -> appsmith-interfaces | import com.appsmith.external.datatypes.ClientDataType | CONTRACT (meaning)
`app/server/appsmith-plugins/mysqlPlugin/src/main/java/com/external/plugins/datatypes/MySQLSpecificDataTypes.java`
```java
  16| import java.util.Map;
  17| 
  18| public class MySQLSpecificDataTypes {
  19|     public static final Map<ClientDataType, List<AppsmithType>> pluginSpecificTypes;
  20| 
  21|     static {
  22|         pluginSpecificTypes = new HashMap<>();
```
Branch: Q4. Closed vocabulary of client parameter data types used as the key of a plugin type map; published language of the execution protocol.

### 18. mongoPlugin -> appsmith-interfaces | import com.appsmith.external.models.DatasourceStructure | CONTRACT (type)
`app/server/appsmith-plugins/mongoPlugin/src/main/java/com/external/plugins/commands/UpdateMany.java`
```java
 101|     }
 102| 
 103|     @Override
 104|     public List<DatasourceStructure.Template> generateTemplate(Map<String, Object> templateConfiguration) {
 105|         String collectionName = (String) templateConfiguration.get("collectionName");
 106|         String filterFieldName = (String) templateConfiguration.get("filterFieldName");
 107| 
```
Branch: Q4/Q4a. DatasourceStructure.Template in a plugin command's template generator; same type and same reading as site 1.

### 19. appsmith-git -> appsmith-interfaces | import com.appsmith.external.git.constants.GitConstants.GitMetricConstants.CHECKOUT_REMOTE | CONTRACT (name)
`app/server/appsmith-git/src/main/java/com/appsmith/git/handler/ce/FSGitHandlerCEImpl.java`
```java
 608|                                     return StringUtils.equalsIgnoreCase(checkedOutBranch, "refs/heads/" + branchName);
 609|                                 })
 610|                                 .timeout(Duration.ofMillis(Constraint.TIMEOUT_MILLIS))
 611|                                 .tag(CHECKOUT_REMOTE, FALSE.toString())
 612|                                 .name(GitSpan.FS_CHECKOUT_BRANCH)
 613|                                 .tap(Micrometer.observation(observationRegistry)),
 614|                         Git::close)
```
Branch: Q4 NO branch. Metric tag-name string constant; primitive, domain-free.

### 20. oraclePlugin -> appsmith-interfaces | import com.appsmith.external.exceptions.pluginExceptions.BasePluginErrorMessages.CONNECTION_POOL_NULL_ERROR_MSG | CONTRACT (name)
`app/server/appsmith-plugins/oraclePlugin/src/main/java/com/external/plugins/utils/OracleDatasourceUtils.java`
```java
 479|             System.out.println(printMessage);
 480| 
 481|             if (connectionPool == null) {
 482|                 throw new StaleConnectionException(CONNECTION_POOL_NULL_ERROR_MSG);
 483|             } else if (connectionPool.isClosed()) {
 484|                 throw new StaleConnectionException(CONNECTION_POOL_CLOSED_ERROR_MSG);
 485|             } else if (!connectionPool.isRunning()) {
```
Branch: Q4 NO branch. Generic connection-error message string constant passed to an exception; primitive, generic error text.
