# ISI sample: elastic/elasticsearch

- Repo: elastic/elasticsearch
- Clone URL: https://github.com/elastic/elasticsearch.git
- Pinned SHA: 1ced785cfb634fcaa70eaf653b82b380a70fd837
- Clone date: 2026-07-17
- Design: two-stage (module pair drawn proportional to import-site weight, then
  uniform-random non-test site within the pair), seed 20260718, 20 sites, no
  replacement at the (pair, file, import) level. Site frame: the 77,421
  cross-module production import sites in data/raw/elasticsearch/graph.json.
- Classification: Khononov four levels (contract / model / functional /
  intrusive). First pass by the evaluator agent (LLM-assisted per the
  study's AI-use controls); researcher verification pending at the
  FINDINGS stage (verified_share 0.0 at submission).
- Classification convention used (logged for cross-examination): sites
  consuming an intentionally published integration surface (standalone API
  libraries such as libs:x-content and libs:ip-location-api, designed plugin
  extension points such as REST route registration, listener interfaces, DI
  annotations, action-framework signature types) = contract; sites consuming
  another module's domain/data model types for their own logic = model; sites
  invoking or extending another module's behavior (services, utility
  functions, behavior base classes) = functional; sites reaching non-exported
  implementation internals = intrusive.

| # | Pair (src -> dst) | Site | Level |
|---|---|---|---|
| 1 | xpack:watcher -> server | Watcher.java: `afterBulk(long, BulkRequest, BulkResponse)` implements server's BulkProcessor2 listener interface | contract |
| 2 | xpack:sql -> xpack:ql | SqlDataTypes.java: `import static ...ql.type.DataTypes.OBJECT`; sql's type system built on ql's shared type model | model |
| 3 | xpack:ent-search -> server | TransportCheckInConnectorSyncJobAction.java: `@Inject` (org.elasticsearch.injection.guice), platform DI wiring annotation | contract |
| 4 | server -> libs:x-content | XContentHelper.java: `ToXContent.Params` in method signatures; libs:x-content is a standalone exported API library | contract |
| 5 | server -> libs:x-content | MinAgeCondition.java: `fromXContent(XContentParser parser)`, parsing via the x-content API | contract |
| 6 | xpack:stateless -> server | RemoveRefreshClusterBlockService.java: `ClusterService` constructor-injected and used as a service | functional |
| 7 | server -> libs:x-content | RootFlattenedDocValuesBlockLoader.java: `XContentFactory.jsonBuilder()` | contract |
| 8 | xpack:ml -> xpack:core | DateFormatDateTransformer.java: `DateTimeFormatterTimestampConverter.ofPattern(...)`, invoking xpack:core utility behavior | functional |
| 9 | modules:ip-location -> libs:ip-location-api | Database.java: `DatabaseProperty.RESIDENTIAL_PROXY` enum constants from the dedicated API library | contract |
| 10 | modules:lang-mustache -> server | TransportMultiSearchTemplateAction.java: `TransportService` wired into a transport action | functional |
| 11 | xpack:ml -> xpack:core | TrainedModelStatsService.java: `MlMetadata.getMlMetadata(clusterState).isResetMode()`, shared ML domain state model | model |
| 12 | xpack:security -> server | RestGetBuiltinPrivilegesAction.java: `Route(GET, "/_security/privilege/_builtin")` in the designed REST handler extension point | contract |
| 13 | xpack:core -> server | QueryUserRequest.java: `List<FieldSortBuilder>` embeds server's search domain type in its own request model | model |
| 14 | modules:legacy-geo -> server | CircleBuilder.java: `DistanceUnit.Distance` domain value type | model |
| 15 | xpack:stateless -> server | TransportRegisterCommitForRecoveryAction.java: `extends HandledTransportAction<...>`, inheriting server behavior | functional |
| 16 | xpack:core -> server | Recall.java: `PipelineAggregatorBuilders.avgBucket(...)` constructing server aggregation domain objects | model |
| 17 | xpack:core -> server | CheckNotDataStreamWriteIndexStep.java: `DataStream` cluster-state domain model inspected by an ILM step | model |
| 18 | xpack:inference -> server | HuggingFaceRerankTaskSettings.java: `new ValidationException()` shared exception/model type | model |
| 19 | xpack:security -> server | IndicesAndAliasesResolver.java: `instanceof GetAliasesRequest`, server action request model | model |
| 20 | xpack:inference -> server | TransportGetCCMConfigurationAction.java: `doExecute(Task task, ...)` action-framework signature type in the designed override | contract |

## Tally

- contract: 8 (sites 1, 3, 4, 5, 7, 9, 12, 20)
- model: 8 (sites 2, 11, 13, 14, 16, 17, 18, 19)
- functional: 4 (sites 6, 8, 10, 15)
- intrusive: 0

ISI = 8/20 = 0.40.

## Reading

The mass of the site frame points at server (fan-in 150) and the shared libs,
so the sample is dominated by plugin-to-platform coupling. The platform's Java
classes ARE the published in-process language for plugins (there is no
narrower plugin-facing DTO layer for most of it), which pushes half the sample
into model/functional rather than contract; the deliberate API libraries
(libs:x-content, libs:ip-location-api, libs:plugin-api) and the designed
extension points read as contract. Zero intrusive sites in the sample is
consistent with the JPMS export discipline (api_boundary_ratio 0.99).
