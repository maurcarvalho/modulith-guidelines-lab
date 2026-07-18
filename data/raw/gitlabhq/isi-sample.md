# ISI sample: gitlabhq/gitlabhq

- URL: https://github.com/gitlabhq/gitlabhq
- SHA: a0e6525514ac63625589a3f8aa84d2c35a4b25d6
- Clone date: 2026-07-17
- Sampling frame: 20,604 cross-module constant-reference sites emitted by
  `scripts/gitlabhq_graph.py` (non-test by construction: spec/ and qa/ are outside
  the frozen module map). Two-stage design per protocol step 9: module pair drawn
  with probability proportional to its reference-site count (with replacement),
  then one uniform-random site within the drawn pair; duplicate sites redrawn.
  Seed: 20260718 (recorded in commands.sh). Draw log:
  `data/raw/gitlabhq/isi-sample-draw.json`.
- Classification: Khononov four-level integration strength
  (contract / model / functional / intrusive). First pass by the evaluating LLM
  agent per lab AI-use controls; researcher verification of a 10% sub-sample
  pending (verified_share = 0.0 in metrics.json until then).

## Classification conventions applied (logged for auditability)

- **contract**: purpose-built, integration-specific platform APIs whose payload
  carries minimal domain knowledge (feature flags, metrics/tracking, logging,
  settings accessors, middleware/framework extension points, shared result
  objects).
- **model**: direct use of another module's domain classes (ActiveRecord models,
  presenters, service objects, GlobalID types, shared base classes) with no
  integration-specific contract in between.
- **functional**: cross-module knowledge of another module's business rules or
  sequencing (triggering another module's workers/services to enact its rules,
  behavior-injecting mixins, enforcing another module's invariants).
- **intrusive**: reliance on internals not meant for consumption (send, instance
  variables, monkey patches). None drawn in this sample.

## Sites

| # | Edge | Site | Level | Rationale |
|---|------|------|-------|-----------|
| S01 | WorkItems -> AppResidual | app/policies/work_items/saved_views/saved_view_policy.rb:5 `class SavedViewPolicy < BasePolicy` | model | inherits the app-wide policy base class (shared application model, no contract) |
| S02 | Projects -> AppResidual | app/controllers/projects/work_items_controller.rb:6 `include WorkItemsCollections` | functional | behavior-injecting concern from the exempted app layer; controller absorbs foreign business behavior |
| S03 | AppResidual -> Packages | lib/api/composer_packages.rb:56 `::Packages::Composer::PackagesPresenter.new(...)` | model | Grape endpoint instantiates the Packages context's presenter directly |
| S04 | AppResidual -> Gitlab | app/controllers/application_controller.rb:6 `use Gitlab::Middleware::ActionControllerStaticContext` | contract | Rack middleware: purpose-built platform extension point |
| S05 | AppResidual -> DesignManagement | app/graphql/resolvers/design_management/version_resolver.rb:12 `::Types::GlobalIDType[::DesignManagement::Version]` | model | GraphQL resolver binds directly to the context's ActiveRecord model class |
| S06 | Releases -> AppResidual | app/services/releases/create_service.rb:116 `::Feature.enabled?(...)` | contract | feature-flag framework, integration-specific API |
| S07 | AppResidual -> Ci | app/services/tags/destroy_service.rb:55 `Ci::RefDeleteUnlockArtifactsWorker.perform_async(...)` | functional | tag deletion enacts Ci's artifact-unlock rule by enqueuing Ci's worker class directly (sequencing knowledge, primitive payload) |
| S08 | Import -> AppResidual | app/services/import/offline/exports/process_service.rb:42 `::BulkImports::ExportService.new(...)` | model | invokes another namespace's service object as its own |
| S09 | AppResidual -> Gitlab | app/controllers/concerns/kas_cookie.rb:21 `Gitlab::Session.current&.id&.public_id` | contract | platform session accessor, stable purpose-built API |
| S10 | AppResidual -> Gitlab | lib/api/helpers/packages_helpers.rb:187 `Gitlab::Tracking.event(...)` | contract | instrumentation API |
| S11 | Projects -> AppResidual | app/controllers/projects/legacy_archive_controller.rb:14 `< ::ApplicationController` | model | shared application base-class inheritance (Rails layering) |
| S12 | Import -> AppResidual | app/services/import/offline/exports/process_service.rb:112 `::BulkImports::Export.for_offline_export_in_progress(...).count >= ::BulkImports::Export::MAX_CONCURRENT_RELATION_EXPORTS` | functional | Import enforces BulkImports' concurrency invariant using its scope and internal constant |
| S13 | Notes -> Gitlab | app/services/notes/create_service.rb:5 `include Gitlab::InternalEventsTracking` | contract | instrumentation mixin designed for inclusion |
| S14 | AppResidual -> Gitlab | app/models/alert_management/alert.rb:171 `Gitlab::AlertManagement::Payload.parse(...)` | model | the AR model delegates to the same domain's parsing logic living in the platform catch-all: one domain model split across two modules |
| S15 | AppResidual -> Gitlab | app/graphql/types/project_type.rb:34 `connection_extension: Gitlab::Graphql::Extensions::ForwardOnlyExternallyPaginatedArrayExtension` | contract | GraphQL framework extension point |
| S16 | Projects -> Gitlab | app/controllers/projects/merge_requests/diffs_controller.rb:89 `Gitlab::Metrics.measure(:diffs_unfold)` | contract | metrics API |
| S17 | AppResidual -> Gitlab | app/workers/container_expiration_policies/cleanup_container_repository_worker.rb:136 `::Gitlab::CurrentSettings.container_registry_delete_tags_service_timeout` | contract | global settings accessor (god-object flavored, but a purpose-built consumption API) |
| S18 | AppResidual -> Gitlab | lib/unnested_in_filters/rewriter.rb:320 `::Gitlab::AppLogger.info(...)` | contract | logging API |
| S19 | AppResidual -> Namespaces | app/graphql/types/namespaces/markdown_paths.rb:13 `::Namespaces::ProjectNamespace => ...` | model | GraphQL type map keyed by the context's AR model classes |
| S20 | Ml -> AppResidual | app/services/ml/destroy_model_version_service.rb:23 `ServiceResponse.error(...)` | contract | shared-kernel result object, integration-specific |

## Tally

- contract: 10 (S04, S06, S09, S10, S13, S15, S16, S17, S18, S20)
- model: 7 (S01, S03, S05, S08, S11, S14, S19)
- functional: 3 (S02, S07, S12)
- intrusive: 0

**ISI = 10/20 = 0.50** (paper default >= 0.8 not met).

## Reading

The weight-proportional draw lands 8/20 sites on the `Gitlab` platform
catch-all (52% of named-context files), and those references are dominated by
contract-grade platform utilities (flags, metrics, logging, settings). The
domain-to-domain and domain-to-residual couplings in the sample are model- or
functional-grade: direct AR-model use, service-object invocation, worker
enqueueing across contexts, and one module enforcing another's invariant. So the
0.50 headline mixes two regimes: platform-utility coupling that behaves like
contract coupling, and inter-domain coupling that is almost never
contract-grade. Sites classified against the frozen map; AppResidual is the
registry-exempted app layer, not a designed module.
