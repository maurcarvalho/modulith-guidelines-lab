# ISI adjudication checklist (post-convention, 3 Oct 2026)

Generated from `analysis/isi_reliability.json` after the utility-function convention was applied (`scripts/isi_apply_convention.py`). Utility-case sites are settled by the convention and no longer appear. What is left is every site where the rulebook second rating disagrees with the recorded first-pass label.

**How to use.** For each site, open the file at the location given, read the rulebook's reason, and tick one box. T1 sites change the ISI value if you accept the rulebook; T2 sites change only the label. When a repo is done, set `isi.verified_share` to 1.0 in its `metrics.json` (and correct `isi.levels`/`isi.value` for any accepted T1 change), then run `python3 scripts/aggregate.py && python3 scripts/summary_stats.py && python3 scripts/sensitivity.py && python3 scripts/figures.py` and refresh the ISI figures in FINDINGS.md Sections 4, 5, 6 and 9.

Totals: 26 sites across the unverified repos (17 T1, 9 T2) and 6 residual disagreements on already-verified repos (optional, one each).

## A. Unverified repos (sets verified_share)

### canvas-lms  (2 sites; ISI now 0.7)

- **S4 [canvas-core -> event_stream] · T2** · first pass **functional** → rulebook **model** (Q3; pp. 128,133)  
  `app/models/auditors/grade_change.rb:434` — EventStream::IndexStrategy::ActiveRecord  
  Rulebook: No shared business rule; host binds to a nested internal strategy type and exchanges ActiveRecord scope objects, an implementation model.  
  - [ ] keep first pass (functional)  - [ ] accept rulebook (model)  - [ ] other: ____

- **S5 [account_reports -> canvas-core] · T2** · first pass **functional** → rulebook **model** (Q3; pp. 128,133)  
  `gems/plugins/account_reports/lib/account_reports/developer_key_reports.rb:94` — Account  
  Rulebook: Plugin navigates host's core Account entity and its shard association; shared knowledge is the host domain model, not a business rule.  
  - [ ] keep first pass (functional)  - [ ] accept rulebook (model)  - [ ] other: ____

### documenso  (2 sites; ISI now 0.25)

- **S4 · T1** · first pass **functional** → rulebook **contract** (Q4; pp. 134,137,138)  
  (see isi-sample.md)  
  Rulebook: Mailer is an SMTP-protocol facade, a published integration surface; deep import is hygiene, not intrusive intent.  
  - [ ] keep first pass (functional)  - [ ] accept rulebook (contract)  - [ ] other: ____

- **S11 · T1** · first pass **contract** → rulebook **model** (Q4a; pp. 139,140)  
  (see isi-sample.md)  
  Rulebook: Form-output schema mirrors the component's internal form state 1:1, encapsulating nothing; shallow module demoted to model.  
  - [ ] keep first pass (contract)  - [ ] accept rulebook (model)  - [ ] other: ____

### elasticsearch  (4 sites; ISI now 0.45)

- **S1 [xpack:watcher -> server] · T1** · first pass **contract** → rulebook **model** (Q3; pp. 128,133)  
  `Watcher.java: `afterBulk(long, BulkRequest, BulkResponse)` implements server's BulkProcessor2 listener interface` — contract  
  Rulebook: Listener callback carries BulkRequest/BulkResponse, server's own implementation models, not an integration-dedicated abstraction; Q4a would also demote.  
  - [ ] keep first pass (contract)  - [ ] accept rulebook (model)  - [ ] other: ____

- **S10 [modules:lang-mustache -> server] · T1** · first pass **functional** → rulebook **contract** (Q4a; pp. 134,139)  
  `TransportMultiSearchTemplateAction.java: `TransportService` wired into a transport action` — functional  
  Rulebook: TransportService is domain-free RPC infrastructure abstracting the network layer; no shared business rule or mutable domain state.  
  - [ ] keep first pass (functional)  - [ ] accept rulebook (contract)  - [ ] other: ____

- **S15 [xpack:stateless -> server] · T1** · first pass **functional** → rulebook **contract** (Q4a; pp. 134,139)  
  `TransportRegisterCommitForRecoveryAction.java: `extends HandledTransportAction<...>`, inheriting server behavior` — functional  
  Rulebook: HandledTransportAction is a sanctioned abstract extension point encapsulating registration and task handling; framework behavior, not shared business logic.  
  - [ ] keep first pass (functional)  - [ ] accept rulebook (contract)  - [ ] other: ____

- **S18 [xpack:inference -> server] · T1** · first pass **model** → rulebook **contract** (Q4; pp. 134,143)  
  `HuggingFaceRerankTaskSettings.java: `new ValidationException()` shared exception/model type` — model  
  Rulebook: ValidationException is a generic domain-free error type constructed with primitive messages; it models no business domain, so data coupling.  
  - [ ] keep first pass (model)  - [ ] accept rulebook (contract)  - [ ] other: ____

### forem  (1 site; ISI now 0.05)

- **S11 · T1** · first pass **functional** → rulebook **contract** (Q4; pp. 134,143)  
  (see isi-sample.md)  
  Rulebook: Public worker entry point invoked with primitive positional arguments; data-coupling analog. Async does not raise strength; weight-constant sharing debatable.  
  - [ ] keep first pass (functional)  - [ ] accept rulebook (contract)  - [ ] other: ____

### gitlabhq  (1 site; ISI now 0.5)

- **S14 · T2** · first pass **model** → rulebook **functional** (Q2; pp. 126,127)  
  (see isi-sample.md)  
  Rulebook: One alert domain split across two modules; a payload business-requirement change forces coordinated change in both.  
  - [ ] keep first pass (model)  - [ ] accept rulebook (functional)  - [ ] other: ____

### keycloak  (1 site; ISI now 0.45)

- **S7 · T1** · first pass **model** → rulebook **contract** (Q4 (NO branch: plain call passing primitive data); pp. 134, 143 (data-coupling analog); 139 (degree))  
  (see isi-sample.md)  
  Rulebook: DISAGREE with the first pass. RoleMapperConfig does `throw new ModelException("Roles DN is null! ...")`. Strength is a function of the knowledge that crosses the boundary (pp. 121, 143), not of the package the type lives in. Here the only knowledge shared is one type name plus a String message - no business-domain structure of the upstream is reused. Q1 no, Q2 no. Q3 NO: ModelException does not reflect how the upstream models the business; it is a generic error type, so the 'internal domain model' test fails even though it sits in org.keycloak.models. Q4 falls through to the plain-call/primitive-payload leaf -> contract (data-coupling analog, pp. 134, 143) at connascence of name. Not a utility_case: nothing behavioural is shared, so the functional/contract double-label does not apply. Residue 6: the first pass classified by package membership; the book classifies by whether the type is used to implement upstream functionality, which is a judgment call.  
  - [ ] keep first pass (model)  - [ ] accept rulebook (contract)  - [ ] other: ____

### magento2  (2 sites; ISI now 0.5)

- **S3 [Magento_EncryptionKey -> Magento_Config] · T2** · first pass **functional** → rulebook **model** (Q3; pp. 126, 128, 131-132, 133)  
  `app/code/Magento/EncryptionKey/Model/ResourceModel/Key/Change.php` — Magento\Config\Model\Config\Structure  
  Rulebook: Q1 NO (Config\Model\Config\Structure is @api). Q2 NO under the book's own test: functional coupling requires interrelated functionalities with no upstream/downstream direction - 'both modules are upstream' (p.126). Here the dependency is strictly one-way (EncryptionKey queries Config) and EncryptionKey does not implement any part of Config's rules; merely calling an upstream method is not behaviour sharing (p.133 dividing line: data model = model, behaviour = functional). Q3 fires: Structure IS Config's internal domain model of the configuration tree, and the consumer navigates it while passing the magic attribute string 'backend_model', binding to the meaning of a value the two modules must agree on - static connascence of meaning (pp.131-132). The lab's first pass applied its local rubric ('invoking another module's business logic implementation'), which is broader than Khononov's functional level. Residue 4: the functional test is an explicit thought experiment about business-requirement change, not a code-observable fact (p.128).  
  - [ ] keep first pass (functional)  - [ ] accept rulebook (model)  - [ ] other: ____

- **S6 [Magento_Customer -> Magento_Newsletter] · T2** · first pass **functional** → rulebook **model** (Q3; pp. 126, 128-129, 133)  
  `app/code/Magento/Customer/Controller/Adminhtml/Index/Cart.php` — Magento\Newsletter\Model\SubscriberFactory  
  Rulebook: Q1 NO: the generated factory targets an @api model, an acknowledged integration path (cf. the ORM/reflection carve-out, pp.123-124). Q2 NO: the coupling is directional (Customer -> Newsletter) whereas functional coupling is bidirectional by definition (p.126); the subscription rules live wholly inside Newsletter, are not duplicated in Customer, involve no stated must-commit-together transaction and no ordering constraint, so none of the three functional degrees is satisfied. Q3 fires: the controller instantiates and drives Newsletter's concrete Subscriber model, i.e. it knows the upstream's internal domain model shape rather than a contract (pp.128-129, 133). Degree = static connascence of type. Residue 4: whether triggering upstream behaviour counts as shared business logic is the book's non-observable thought experiment (p.128).  
  - [ ] keep first pass (functional)  - [ ] accept rulebook (model)  - [ ] other: ____

### n8n  (5 sites; ISI now 0.7)

- **S3 [n8n → n8n-core] · T2** · first pass **functional** → rulebook **model** (Q3; pp. 128-129, 133, 143)  
  `packages/cli/src/scaling/worker-server.ts:7` — `import { InstanceSettings } from 'n8n-core'`  
  Rulebook: `InstanceSettings` is a concrete stateful service class that n8n-core uses to implement its own functionality (instance id/type/encryption key/paths) and also exposes via DI. Q2 no: the consumer delegates, it does not share a business rule that must change in lockstep; invoking a published service is not per se functional coupling (p. 126). Q3 yes: the consumer binds to an exposed internal entity of the upstream, and takes a rich object to use a few fields (stamp-coupling signature, p. 133 fn. 3) -> model. Residue item 6: whether InstanceSettings is an implementation model or an integration model is intent, not structure.  
  - [ ] keep first pass (functional)  - [ ] accept rulebook (model)  - [ ] other: ____

- **S4 [@n8n/instance-ai → n8n-workflow] · T2** · first pass **functional** → rulebook **model** (Q3; pp. 128, 131-133)  
  `packages/@n8n/instance-ai/src/tools/workflows/setup-workflow.service.ts:11-12` — `import { getParentNodes, mapConnectionsByDestination } from 'n8n-workflow'` + types  
  Rulebook: `getParentNodes`/`mapConnectionsByDestination` are domain algorithms over n8n-workflow's workflow-graph model. Q2 fails on the strict test: the consumer imports (DRY) rather than duplicating the rule, and no commit/order/duplication degree from p. 125-127 fits. Q3 fires: the consumer must share the same business-domain model of nodes/connections that the engine itself uses -> model coupling at connascence of meaning (it must interpret connection-map semantics). Residue item 4.  
  - [ ] keep first pass (functional)  - [ ] accept rulebook (model)  - [ ] other: ____

- **S5 [@n8n/instance-ai → @n8n/agents] · T1** · first pass **functional** → rulebook **contract** (Q4 -> Q4a (encapsulates knowledge); pp. 134, 138-139)  
  `packages/@n8n/instance-ai/src/agent/sub-agent-factory.ts:1` — `import { Agent, type CheckpointStore, ... } from '@n8n/agents'`  
  Rulebook: `Agent` + `CheckpointStore` from the dedicated @n8n/agents framework package. Q2 no under the strict test (no shared business rule, no transactional/sequential/symmetric degree evidenced by the import). Q4 yes: a framework entry point plus an extension-point interface designed to be constructed/implemented by consumers is an integration-dedicated model that hides the framework internals -> contract. Residue item 6: 'framework public API vs implementation model' is exactly the intent judgment the book leaves open.  
  - [ ] keep first pass (functional)  - [ ] accept rulebook (contract)  - [ ] other: ____

- **S8 [n8n-editor-ui → n8n-workflow] · T1** · first pass **contract** → rulebook **model** (Q3; pp. 128-129 (Fig. 7.7), 131-133)  
  `packages/frontend/editor-ui/src/features/agents/components/AgentToolItem.vue:15` — `import type { INode, INodeTypeDescription } from 'n8n-workflow'`  
  Rulebook: `INode` is the workflow document model - the same model of the business domain used by the engine, the cli and the editor (p. 128 definition of model coupling; p. 129 'upstream exposes its internal domain model as its public interface, downstream reuses part'). INodeTypeDescription alone would be contract, but the strongest element in the import governs -> model at connascence of type. Type-only-ness does not weaken it: strength is a function of knowledge shared, not of transport (pp. 146-147). Residue item 6.  
  - [ ] keep first pass (contract)  - [ ] accept rulebook (model)  - [ ] other: ____

- **S12 [n8n-editor-ui → n8n-workflow] · T1** · first pass **contract** → rulebook **model** (Q3 (with Q4a depth check); pp. 128, 133, 139-140)  
  `packages/frontend/editor-ui/src/features/agents/components/VersionHistory/AgentVersionList.vue:6` — `import type { IUser } from 'n8n-workflow'`  
  Rulebook: `IUser` is a domain entity type, not an extension-point descriptor: the same business-domain model of a user is used by editor-ui and by the platform, and it largely mirrors the @n8n/db User record rather than abstracting it. Under Q4a a 'contract' that mirrors the implementation model 1:1 is a shallow module and demotes to model (pp. 139-140); under Q3 the shared domain model reading gives the same answer -> model at connascence of type. Residue item 2 (contract<->model depth border has no numeric threshold).  
  - [ ] keep first pass (contract)  - [ ] accept rulebook (model)  - [ ] other: ____

### shopware  (1 site; ISI now 0.9)

- **S11 [Core.Checkout -> Core.System] · T2** · first pass **functional** → rulebook **model** (Q3; pp. 126, 128, 133, 133 fn.3, 143)  
  `src/Core/Checkout/Customer/SalesChannel/LoadWishlistRoute.php:24` — SalesChannel\Entity\SalesChannelRepository  
  Rulebook: DISAGREE with the first pass. LoadWishlistRoute injects Core.System's SalesChannelRepository and issues sales-channel-scoped searches. Q1 no (public service). Q2 no: functional coupling requires interrelated functionalities - shared rules/invariants/algorithms that must change together in BOTH modules (p. 126). Checkout does not re-implement or co-own Core.System's scoping rules; it delegates to them. Merely invoking another module's function is not by itself functional coupling. Q3 yes: what actually crosses the boundary is Core.System's data model - entity collections returned by the repository, carrying more than the route needs (stamp coupling, p. 133 fn. 3). Model coupling at static connascence of type. Residue item 4: the functional test is an explicitly non-code-observable thought experiment, so this verdict is judgment-dependent - a reader who believes wishlist-visibility rules are genuinely co-owned would reach functional.  
  - [ ] keep first pass (functional)  - [ ] accept rulebook (model)  - [ ] other: ____

### solidus  (2 sites; ISI now 0.1)

- **S9 · T1** · first pass **model** → rulebook **contract** (Q4 (no-branch default); pp. 134, 143)  
  (see isi-sample.md)  
  Rulebook: DISAGREE with first pass. Q1 no: reopening the Spree root namespace is the sanctioned Rails-engine convention, nothing private is touched. Q2 no: no business rule is shared by a module declaration. Q3 NO: a namespace is not 'a type that reflects how the upstream models the business' -- no entity, table or record shape crosses here; the only knowledge shared is the string 'Spree'. Q4: the root namespace is closest to a published language / shared convention deliberately offered to every Solidus engine and extension, so the Q4 fall-through applies and the site is contract coupling at connascence of name -- the weakest possible interface. (The superclass Spree::Api::BaseController is api-owned, so it is not a cross-module reference.) Flagged residue: whether the shared namespace counts as an integration model or as core's implementation namespace is exactly the p.134 'used to implement functionality' judgment.  
  - [ ] keep first pass (model)  - [ ] accept rulebook (contract)  - [ ] other: ____

- **S14 · T1** · first pass **model** → rulebook **contract** (Q4 (no-branch default); pp. 134, 143)  
  (see isi-sample.md)  
  Rulebook: DISAGREE, identical reasoning to site 9: namespace reopening only. Q3 does not fire because no domain type crosses the boundary; the shared knowledge is the root namespace name that Solidus publishes for all engines. Contract at connascence of name. Same p.134 intent residue as site 9.  
  - [ ] keep first pass (model)  - [ ] accept rulebook (contract)  - [ ] other: ____

### spree  (2 sites; ISI now 0.7)

- **S8 [admin->core] · T1** · first pass **contract** → rulebook **model** (Q4a-mirrors; pp. 139-140, 133, 146)  
  `spree/admin/app/views/spree/admin/orders/_refunds.html.erb:30` — `Spree.t('state_machine_states.pending')`  
  Rulebook: DISAGREE with logged contract. Spree.t('state_machine_states.pending') is not domain-free: the key's leaf token mirrors core's order/refund state-machine state names 1:1, so the i18n namespace encapsulates no knowledge over core's implementation model. Q1 no, Q2 no (admin only renders a label; transitions live in core), but the shallow-module test (Q4a) demotes it to model at connascence of meaning - a magic string whose meaning must track core's states. Residue item 2: the contract<->model depth border has no numeric threshold.  
  - [ ] keep first pass (contract)  - [ ] accept rulebook (model)  - [ ] other: ____

- **S18 [admin->core] · T1** · first pass **contract** → rulebook **model** (Q3-YES; pp. 128, 133, 133 fn.3, 143)  
  `spree/admin/app/helpers/spree/admin/navigation_helper.rb:256` — `Spree.admin.navigation.send(context)&.visible_items(self)`  
  Rulebook: DISAGREE with logged contract. Spree.admin.navigation.send(context)&.visible_items(self): admin consumes core's navigation registry/item objects (core's internal configuration model) AND hands the whole view context over via visible_items(self) - a record carrying far more than the callee needs, the stamp-coupling signature of model coupling. Q1 no: send targets the registry's public accessors and the registry exists to be queried, so intent is integration, not reflection into privates. Q2 no shared business rule. Q3 yes -> model; degree stays at connascence of name but resolved dynamically, so breakage is runtime-only. Residue item 2: whether the registry is a real (deep) contract or an exposed internal config model is a depth judgment.  
  - [ ] keep first pass (contract)  - [ ] accept rulebook (model)  - [ ] other: ____

### sylius  (3 sites; ISI now 0.4)

- **S13 [Bundle/AdminBundle -> Bundle/UiBundle] · T2** · first pass **functional** → rulebook **model** (Q4a-demote; pp. 139-140)  
  `src/Sylius/Bundle/AdminBundle/Event/ProductVariantMenuBuilderEvent.php:18` — `UiBundle\Menu\Event\MenuBuilderEvent`  
  Rulebook: AdminBundle extends `UiBundle\Menu\Event\MenuBuilderEvent`. Q1 no (the class is published for extension), Q2 no (an event holder carries no business rule; menu building is framework plumbing, and nothing must commit, order or duplicate together), Q3 no (it is not a business-domain model). Q4 yes - an event class is nominally an integration-dedicated model - but Q4a demotes it: the event is a shallow holder that mirrors UiBundle's internal state (menu item + factory) 1:1 and encapsulates no knowledge, so it is model coupling, not contract (pp.139-140). Disagrees with the first pass, which scored class extension as functional; extension shares structure, not behaviour, and Khononov's model/functional line is data vs behaviour (p.133). Residue 2: the contract-vs-model depth border has no numeric threshold.  
  - [ ] keep first pass (functional)  - [ ] accept rulebook (model)  - [ ] other: ____

- **S14 [Bundle/CoreBundle -> Component/Core] · T1** · first pass **functional** → rulebook **contract** (Q4-no (plain reference / data-coupling analog); pp. 134, 143)  
  `src/Sylius/Bundle/CoreBundle/Resources/config/services/context.php:26` — `Core\Provider\ChannelBasedLocaleProvider`  
  Rulebook: A CoreBundle DI config file names `Core\Provider\ChannelBasedLocaleProvider` to register it as a service. Q1 no - wiring the component's classes is precisely what its bundle exists for, so the reference is sanctioned, not a reach into an unintended internal (intent test, pp.123-124). Q2 no - container wiring transports no business rule; no ordering, transaction or duplicated algorithm. Q3 no - a provider service is not a business-domain model. Q4 no dedicated integration model either, so the tree's Q4-NO leaf applies: a plain reference sharing only a class name and constructor argument order -> contract (data-coupling analog) at connascence of position. Disagrees with the first pass, which treated any concrete-class reference as functional. Residue 6: the class IS used to implement Core's own functionality, which a human adjudicator could read as grounds to demote to model.  
  - [ ] keep first pass (functional)  - [ ] accept rulebook (contract)  - [ ] other: ____

- **S16 [Bundle/ReviewBundle -> Component/Review] · T1** · first pass **functional** → rulebook **contract** (Q4-no (plain reference / data-coupling analog); pp. 134, 143)  
  `src/Sylius/Bundle/ReviewBundle/DependencyInjection/Compiler/RegisterReviewFactoryPass.php:16` — `Review\Factory\ReviewFactory`  
  Rulebook: A ReviewBundle compiler pass names `Review\Factory\ReviewFactory` to register a service definition. Same branch as #14: sanctioned wiring by the component's own bundle (not intrusive), no business rule shared, no domain model referenced, no dedicated integration model - only the class name plus constructor argument order. Q4-NO leaf -> contract at connascence of position. Disagrees with the first pass. Residue 6: the factory is an implementation type used to implement Review's functionality, so a demotion to model is defensible.  
  - [ ] keep first pass (functional)  - [ ] accept rulebook (contract)  - [ ] other: ____

## B. Already-verified repos (second-rater disagreement, optional)

### discourse  (1 site; ISI now 0.6316)

- **S10 · T2** · first pass **model** → rulebook **functional** (Q2; pp. 125-126, 128, 144-145)  
  (see isi-sample.md)  
  Rulebook: Post.transaction do ... end is not a read of core's model, it is the chat plugin enrolling core's persistence into its own atomic unit of work over core-owned mutable data. Q1 no (transaction is a public AR affordance). Q2 fires BEFORE Q3: 'operations must commit/rollback as one unit of work' and 'concurrency control present over a shared mutable data set' are the transactional degree of functional coupling (pp. 125-126; the write-plus-publish must-succeed-together case, pp. 144-145). Degree = transactional (connascence of value/identity, strength 8). The lab logged this as model because it classified by the token (Post) rather than by the construct; the decision tree's first-match rule reaches Q2 first. Residue item 4: whether the surrounding operations genuinely must commit together is the unobservable thought experiment the book leaves to the analyst.  
  - [ ] keep first pass (model)  - [ ] accept rulebook (functional)  - [ ] other: ____

### home-assistant  (1 site; ISI now 0.9)

- **S2 · T1** · first pass **functional** → rulebook **contract** (Q4-plain-public-call; pp. 134, 143)  
  (see isi-sample.md)  
  Rulebook: rapt_ble -> bluetooth. Q1 no: async_request_active_scan is a documented public helper. Q2 no: this is invocation of upstream behaviour, not SHARED business logic; Khononov's functional coupling requires interrelated functionality with no upstream/downstream direction (p.126) and a business-requirement change that must hit both modules (p.128). If bluetooth changes how active scanning works, rapt_ble's code need not change in lockstep - the scan-result contract is what it depends on. Q3 no: the only argument passed is the ambient `hass` runtime handle, not bluetooth's internal domain model. Q4 falls through to the plain public function call leaf -> CONTRACT (data-coupling analog, pp.134,143). Disagrees with the first pass, which treated 'calls a function that executes the other integration's logic' as functional; under the book, calling a public API is data coupling, not common/control coupling. Residue item 4: the functional test is an explicitly non-code-observable thought experiment, so this exact boundary is human-adjudication residue.  
  - [ ] keep first pass (functional)  - [ ] accept rulebook (contract)  - [ ] other: ____

### kibana  (1 site; ISI now 0.85)

- **S4 [@kbn/security-solution-plugin -> @kbn/inference-connectors] · T1** · first pass **contract** → rulebook **model** (Q3-YES; pp. 128, 129 (Fig. 7.7), 133; degrees 131-132)  
  `x-pack/solutions/security/plugins/security_solution/public/onboarding/.../ai_connector/types.ts:8 `import type { AIConnector } from '@kbn/inference-connectors';`` — contract: type-only import of a published integration type  
  Rulebook: `type AIConnector` from @kbn/inference-connectors. Q1 no; Q2 no. Q3 YES: AIConnector is a domain entity type describing how the upstream models a connector, reused verbatim to type the downstream onboarding state (p. 129, Fig. 7.7). Q4 would not rescue it: the type abstracts nothing away from the implementation model - it mirrors it 1:1, which is the Q4a shallow-module demotion to model coupling (pp. 139-140). Structurally this is the same shape as sites 9 and 13 (type-only import of another package's domain entity), both of which the first pass called model; being a published type-only export is a packaging fact and packaging does not change shared knowledge (pp. 146-147). DISAGREE with first pass (contract). Residue 6.  
  - [ ] keep first pass (contract)  - [ ] accept rulebook (model)  - [ ] other: ____

### mastodon  (1 site; ISI now 0.1)

- **S11 [core->annual_report] · T2** · first pass **functional** → rulebook **model** (Q3; pp. 128, 131-132, 133 fn. 3, 134, 139-140, 143)  
  `app/serializers/initial_state_serializer.rb:104` — `state: AnnualReport.new(object.current_account, current_campaign).state,`  
  Rulebook: Core's InitialStateSerializer calls AnnualReport.new(object.current_account, current_campaign).state. Q1 no. Q2 does not fire: no shared rule, ordering, transaction or duplicated algorithm - core merely embeds whatever the report module produces, and a change in annual-report business rules does not force a core code change. Q3 fires in both directions: core passes its own Account entity into the module, and consumes the module's untyped internal `state` structure verbatim (stamp signature, pp. 133 fn. 3, 143). Q4 would need a dedicated integration model; the sample's own preamble records that none exists in this codebase, and a facade returning the implementation model 1:1 encapsulates no knowledge (pp. 139-140). DISAGREES with the first pass, which labelled it functional on the weaker ground that it is 'a plain class call with no versioned contract' - absence of a contract argues for model, not for functional. Residue item 6.  
  - [ ] keep first pass (functional)  - [ ] accept rulebook (model)  - [ ] other: ____

### plausible  (1 site; ISI now 0.4)

- **S6 · T1** · first pass **functional** → rulebook **contract** (Q4 (no) -> plain public call passing primitives; pp. 123-124, 126, 128, 134, 143)  
  (see isi-sample.md)  
  Rulebook: DISAGREE with the logged `functional`. Q1: TrackerScriptIdCache is a named public submodule with no reflection or private-state access, so not intrusive (intent is unobservable - residue 5 in the background). Q2 is the deciding branch: telemetry_event_refresh(:all) is telemetry/cache-invalidation infrastructure, not a shared business rule, invariant or algorithm; hypothesising a business-requirement change (p. 128) does not force coordinated change in the metrics reporter. The lab convention 'call into a non-entry internal module => functional' over-fires here, because Khononov reserves functional coupling for shared business responsibility (p. 126); treating every cross-module call as functional would collapse the taxonomy. Q3 fails (no schema/struct crosses), Q4 falls through to a plain public call passing a primitive atom => contract, data-coupling analog (pp. 134, 143). Residue item 4: the Q2 verdict rests on the book's explicit thought experiment, not on code-observable evidence.  
  - [ ] keep first pass (functional)  - [ ] accept rulebook (contract)  - [ ] other: ____

### strapi  (1 site; ISI now 0.85)

- **S9 · T2** · first pass **functional** → rulebook **model** (Q3; pp. 128, 129 Fig. 7.7, 133; not-intrusive 123-124)  
  (see isi-sample.md)  
  Rulebook: DISAGREEMENT. Q1 no: the hook is deliberately barrel-exported (admin/src/index.ts:78), so the integration is acknowledged and intrusive is ruled out on intent grounds (pp. 123-124). Q2 no: `useGetCountDocumentsQuery` is data retrieval; no business rule/invariant/algorithm is duplicated or must change simultaneously in both modules - invoking a query is not, by itself, interrelated functionality (pp. 125-126, 133 'sharing a data model = model coupling; sharing behaviour = functional'). Q3 YES: what actually crosses is admin's internal homepage data-access layer - its own model of a document count and the RTK-Query endpoint shape - i.e. the upstream's internal model exposed as public interface (p. 129, Fig. 7.7). Verdict model at connascence of type. The lab's 'functional' over-reads a data-access call as behaviour sharing; residue 5 because the whole call turns on whether the barrel export signals integration intent.  
  - [ ] keep first pass (functional)  - [ ] accept rulebook (model)  - [ ] other: ____
