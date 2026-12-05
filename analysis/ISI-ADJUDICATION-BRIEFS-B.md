# ISI adjudication evidence briefs, part B

Scope: the 13 disputed sites of n8n, shopware, solidus, spree and sylius (checklist section A), followed by the 6 optional residual sites on already-verified repos (checklist section B). Source of the dispute list: `analysis/ISI-ADJUDICATION-CHECKLIST.md`. Rules cited: `analysis/ISI_Classification_Rulebook.md` (decision tree Q1 to Q4a, page numbers as given there).

These briefs present evidence only. They carry no recommendation, change no label, and touch no `metrics.json`.

**How to read a brief.** File paths are relative to the repo checkout under `workdir/<repo>/` at the SHA pinned in `data/repos.csv` (each checkout's HEAD was confirmed equal to the pinned SHA). "First pass" is the label recorded in `data/raw/<repo>/isi-sample.md`; "rulebook" is the second rating in `analysis/isi_rulebook_raw/<repo>.json`. T1 means the choice changes the ISI value; T2 means it changes only the label. ISI is the contract share of the sample, so the figures below are recomputed from `isi.levels` in each `metrics.json` as (contract count) / (sample size).

**Reading coverage.** Every referencing file and target definition was opened in the checkout. Files under 450 lines were read in full. Four larger files were read in part (imports, the function index, and every region that uses or defines the disputed symbol): n8n `setup-workflow.service.ts` (1,245 lines), n8n `agent.ts` (1,260 lines), spree `navigation_helper.rb` (448 lines), strapi `Widgets.tsx` (461 lines). Each brief says so where it applies.

**Two location findings.**

1. spree S18: the checklist line number (256) is not the physical line. The reference sits at physical line 332. The frame for this Ruby file counts lines after removing full-line comments, and 256 is that comment-stripped index of line 332 (checked by counting; the same offset holds for the frame record at 178, physical line 227).
2. solidus S9 and S14: the checklist says "see isi-sample.md"; both resolve to line 3 of an API controller, a `module Spree` line.

---

## n8n (5 sites; ISI now 14/20 = 0.70)

Combined outcomes for the three T1 sites: accept only S5, 15/20 = 0.75; accept only S8 or only S12, 13/20 = 0.65; accept S8 and S12, 12/20 = 0.60; accept all three, 13/20 = 0.65; keep all three, 0.70.

### n8n S3 · n8n → n8n-core · T2

- **Reference:** `packages/cli/src/scaling/worker-server.ts:7` (import), `:59` (constructor injection), `:63` (only use).
- **Target:** `packages/core/src/instance-settings/instance-settings.ts:32` (class `InstanceSettings`), `:65` (`readonly instanceType`), assigned at `:71-72`; re-exported at `packages/core/src/index.ts:12`.

**What the code does.**
- `WorkerServer` receives the `InstanceSettings` singleton through constructor injection.
- The only member it touches in this file is `instanceType`, read once in `assert(this.instanceSettings.instanceType === 'worker')`.
- No method of `InstanceSettings` is called, nothing is passed to it, and nothing else is read from it.
- `InstanceSettings` is a stateful `@Service()` class: its constructor reads or creates the settings file, derives the instance id and an HMAC secret from the encryption key, and it tracks leader or follower role and exposes instance paths. `instanceType` is derived from `process.argv[2]` and takes one of `main`, `worker`, `webhook`.

**Strongest case for the first pass (functional).** The repo convention logged in the sample file scores imports of service classes as functional. The consumer binds to a concrete class whose construction runs file I/O and key derivation, and the assertion encodes a rule about which process type may host this server. That rule depends on how the upstream derives the instance type, so a change in the instance-type taxonomy would have to land in both modules (Q2 thought experiment, p. 128; functional definition, pp. 125-126).

**Strongest case for the rulebook (model).** Q2 does not fire: the consumer delegates and duplicates no rule, and no sequential, transactional or symmetric degree is in evidence (pp. 125-127). Q3 fires: the consumer binds to an entity the upstream uses for its own implementation and also exposes, and it takes a rich object to read one field, the stamp-coupling signature (pp. 128-129, 133 fn. 3, 143).

**Decisive question.** Does this site invoke behavior of `InstanceSettings`, or only read data from it? Observed: the single use is a property read compared against a string literal (`worker-server.ts:63`); there is no method call. The class is used inside n8n-core and exported through the package barrel, so the code does not show whether it was meant as an integration model or an implementation model (residue item 6).

**Effect.** T2. ISI stays 0.70 under either choice.

### n8n S4 · @n8n/instance-ai → n8n-workflow · T2

- **Reference:** `packages/@n8n/instance-ai/src/tools/workflows/setup-workflow.service.ts:11-12` (imports); uses at `:1118` (`mapConnectionsByDestination`), `:1124` and `:1166` (`getParentNodes`); type uses at `:1111`, `:1115`, `:1232`.
- **Target:** `packages/workflow/src/common/get-parent-nodes.ts:11`, `packages/workflow/src/common/map-connections-by-destination.ts:5`, traversal body in `packages/workflow/src/common/get-connected-nodes.ts:13`; `IConnections` at `packages/workflow/src/interfaces.ts:455`, `INode` at `:1498`.
- **Coverage:** referencing file read in part (lines 1-30, the function index, 640-765, 1100-1245).

**What the code does.**
- `buildSubnodeToRootNodeMap` passes the workflow's connections map to `mapConnectionsByDestination` and receives the same structure re-indexed by destination node.
- It then calls `getParentNodes(map, nodeName, 'ALL_NON_MAIN', depth)` with depth 1 and with depth -1, and receives an array of node-name strings.
- The caller must know that connections are keyed by source node, that non-main connection types denote sub-nodes, the `'ALL_NON_MAIN'` selector, and the depth convention (-1 means unlimited).
- The connections value is cast at `:1232` (`as unknown as IConnections`) from the workflow-SDK JSON shape. `INode` is used only as `Pick<INode, 'name' | 'type' | 'typeVersion' | 'id'>`.
- The engine's own `Workflow` class uses the same two helpers (`packages/workflow/src/workflow.ts:146`, `:600`). The referencing file also contains a separate hand-written traversal over the same connections structure (`:646-765`) that splits main from non-main edges without using these helpers.

**Strongest case for the first pass (functional).** The import invokes algorithms, and the book's dividing line is that sharing a data model is model coupling while sharing behavior is functional (p. 133). The definition of parent and sub-node is a rule of the workflow domain; a change in connection semantics would have to reach both the engine and this consumer (Q2, p. 128). The file's own parallel traversal at `:646-765` encodes the same main versus non-main distinction a second time, which is the duplicated-logic signature discussed at pp. 126-127 (that traversal is the consumer's own code, not the sampled import).

**Strongest case for the rulebook (model).** Q2 fails on the strict test: at the sampled lines the consumer imports the rule instead of duplicating it, and no ordering, transaction or duplication degree fits the call (pp. 125-127). Q3 fires: what is exchanged is the engine's own connection model, and the consumer must interpret its semantics, which is model coupling at connascence of meaning (pp. 128, 131-133).

**Decisive question.** Is a business rule implemented on both sides of this boundary, or does the consumer only call the upstream's implementation over the upstream's model? Observed: at the sampled lines the two helpers are imported and called, not re-implemented; arguments and results are `IConnections` maps and node-name strings. Separately, the same file carries its own main versus non-main traversal at `:646-668`.

**Effect.** T2. ISI stays 0.70 under either choice.

### n8n S5 · @n8n/instance-ai → @n8n/agents · T1

- **Reference:** `packages/@n8n/instance-ai/src/agent/sub-agent-factory.ts:1` (import); uses at `:28`, `:34`, `:36` (option types), `:80-88` (`new Agent(...)` and the builder chain), `:101` (`.telemetry`).
- **Target:** `packages/@n8n/agents/src/sdk/agent.ts:140` (`class Agent implements BuiltAgent, AgentBuilder`), `:394` (`checkpoint`); `packages/@n8n/agents/src/types/sdk/memory.ts:341` (`interface CheckpointStore`); `src/skills/types.ts:153` (`RuntimeSkillSource`); `src/workspace/workspace.ts:13` (`class Workspace`); barrel `src/index.ts:21`, `:145`, `:188`, `:381`.
- **Coverage:** target `agent.ts` read in part (lines 100-260 and the method index).

**What the code does.**
- `createSubAgent` constructs an `Agent` with a name string and configures it through the fluent builder: model config, a system prompt string with provider options, an array of tools, and a checkpoint store (the literal `'memory'` or a `CheckpointStore` implementation); it attaches telemetry when present and returns the `Agent`.
- The caller must know the builder method names and the option shapes; it calls no run method here.
- `CheckpointStore` is an interface with `save`, `load`, optional `claimForResume`, and `delete` over an opaque string key and an opaque serializable state; its doc comment says the execution engine implements it.
- In `Agent`, the configuration fields are `private`, `build()` is `protected`, and runtime creation is `private`. The package conventions file (`packages/@n8n/agents/AGENTS.md`) states that public primitives use a fluent builder and that `build()` is kept out of the public API. The package describes itself as an "AI agent SDK" (`package.json:4`).

**Strongest case for the first pass (functional).** The repo convention scores imports that invoke behavior as functional, and the consumer instantiates the concrete `Agent` class, in which builder and runtime live together. The consumer's configuration encodes expectations about framework behavior (suspend and resume through checkpoints, tool registration, provider cache options), so a change in how the runtime handles those would need a coordinated change here (Q2, p. 128; functional definition, pp. 125-126).

**Strongest case for the rulebook (contract).** Q2 does not fire on the strict test: no shared business rule and no transactional, sequential or symmetric degree is evidenced by the import. Q4 fires: a framework entry point plus an extension-point interface designed to be constructed and implemented by consumers is an integration-dedicated model, and Q4a holds because it hides the framework internals (pp. 134, 138-139).

**Decisive question.** Is the `Agent` class an integration surface that hides the implementation, or is it the implementation? Observed: one class carries both the public builder methods and the private runtime state and methods; `CheckpointStore` is a pure interface over opaque data; both are exported from the package barrel. Whether a public class of this kind is a framework API or an implementation model is the intent judgment the rulebook lists as residue item 6.

**Effect.** T1. Keep first pass: 14/20 = 0.70. Accept rulebook: 15/20 = 0.75.

### n8n S8 · n8n-editor-ui → n8n-workflow · T1

- **Reference:** `packages/frontend/editor-ui/src/features/agents/components/AgentToolItem.vue:15` (type-only import); uses at `:23-24` (prop types), `:52-54`, `:58`, `:62-63`, `:70`.
- **Target:** `packages/workflow/src/interfaces.ts:1498` (`INode`), `:2833` (`INodeTypeDescription`, extending `INodeTypeBaseDescription` at `:2550`).

**What the code does.**
- A Vue row component types two props with the imported interfaces; the import is type-only.
- From `INode` it reads `name` and `credentials` (first credential's `name`); from `INodeTypeDescription` it reads `displayName` and `description`, and it passes the description object to an icon component.
- `INode` is the node record of a workflow document: id, name, type, typeVersion, position, parameters, credentials, and about a dozen retry and execution flags.
- The engine's `Workflow` class types its own node storage with `INode` (`packages/workflow/src/workflow.ts:49`, `:137`).
- `INodeTypeDescription` is the declarative descriptor that node authors publish (properties, inputs, outputs, credentials, hooks).

**Strongest case for the first pass (contract).** The repo convention scores type and interface imports from a package that publishes them as its integration surface as contract. n8n-workflow is the platform's SDK package, the import shares no behavior, and an interface declaration is a model offered for integration (p. 134). One of the two imported types is the node-author descriptor.

**Strongest case for the rulebook (model).** `INode` is the same model of the business domain used by the engine, the server and the editor, which is the definition of model coupling (p. 128) and matches the case where the upstream exposes its internal domain model as its public interface (p. 129, Fig. 7.7). The strongest element in the import governs. Being type-only does not weaken it, because strength depends on knowledge shared and not on transport (pp. 146-147). The record carries more than the consumer needs (p. 133 fn. 3).

**Decisive question.** Is `INode` a model dedicated to integration and distinct from what the engine works on, or is it the engine's working model? Observed: the engine's `Workflow` class stores nodes as `INode`; the component reads 2 of its fields. Whether a type "is used to implement functionality" is residue item 6.

**Effect.** T1. Keep first pass: 14/20 = 0.70. Accept rulebook: 13/20 = 0.65.

### n8n S12 · n8n-editor-ui → n8n-workflow · T1

- **Reference:** `packages/frontend/editor-ui/src/features/agents/components/VersionHistory/AgentVersionList.vue:6` (type-only import); uses at `:13-14`.
- **Target:** `packages/workflow/src/interfaces.ts:144` (`interface IUser`).

**What the code does.**
- The component declares two props of type `Array<UserAction<IUser>>` and forwards them to a child component.
- `IUser` appears only as a generic type argument; no `IUser` value is created or read in this file.
- `IUser` has four string fields: `id`, `email`, `firstName`, `lastName`. Inside n8n-workflow it types the result of OAuth2 validation and cookie-auth validation (`interfaces.ts:154`, `:1471`, `:3585`).
- The persistence entity `User` (`packages/@n8n/db/src/entities/user.ts:31-111`) has columns with those four names plus password, settings, role, MFA fields, last-active date and several relations.
- `UserAction<UserType extends IUser>` is declared in the design-system package against that package's own, different `IUser` type (`packages/frontend/@n8n/design-system/src/types/user.ts`).

**Strongest case for the first pass (contract).** The import is type-only and comes from the SDK package's published interfaces. `IUser` is a four-field projection and not the persistence entity, so it abstracts away the implementation model in the sense of p. 134, and under Q4a it encapsulates knowledge because it differs from the entity (pp. 139-140).

**Strongest case for the rulebook (model).** `IUser` is a domain entity type and not an extension-point descriptor: the same model of a user is shared by the editor and the platform (pp. 128, 133). It follows the entity's field names and types instead of abstracting them, so under Q4a it is a shallow contract that demotes to model at connascence of type (pp. 139-140).

**Decisive question.** Does `IUser` mirror the implementation model 1:1, or is it a reduced model? Observed: `IUser` has 4 fields; the entity has those 4 (same names, string-typed) plus at least 15 further columns and relations. The rulebook gives no threshold for how much reduction makes a contract (residue item 2).

**Effect.** T1. Keep first pass: 14/20 = 0.70. Accept rulebook: 13/20 = 0.65.

---

## shopware (1 site; ISI now 18/20 = 0.90)

### shopware S11 · Core.Checkout → Core.System · T2

- **Reference:** `src/Core/Checkout/Customer/SalesChannel/LoadWishlistRoute.php:24` (use), `:43` (constructor property), `:117` (`$this->productRepository->search($criteria, $context)`).
- **Target:** `src/Core/System/SalesChannel/Entity/SalesChannelRepository.php:34` (class, marked `@final`, generic over the entity collection), `:54` (`search`), `:203` (`processCriteria`).

**What the code does.**
- The route builds a `Criteria` with a filter on `wishlists.wishlistId`, two sortings and an optional closeout filter, dispatches an event, then calls `search(criteria, salesChannelContext)` on the injected repository (wired to service `sales_channel.product.repository` in `src/Core/Checkout/DependencyInjection/customer.xml:361-387`).
- It receives an `EntitySearchResult<ProductCollection>` and returns it inside the route response.
- Inside `search`, the repository clones the criteria, runs `processCriteria` (each sales-channel-aware entity definition adds its restrictions and a `sales_channel.<entity>.process.criteria` event is dispatched), then delegates to the data-abstraction reader and searcher and dispatches loaded events.
- Ownership of the types at the call: `Criteria` and `EntitySearchResult` belong to Core.Framework; `ProductCollection` belongs to Core.Content; the repository class and `SalesChannelContext` belong to Core.System. The repository class declares no entity of its own.
- On the Checkout side, the same route filters the wishlist by `salesChannelId` (`:86`) and reads `core.cart.wishlistEnabled` per sales channel (`:70`).

**Strongest case for the first pass (functional).** The route invokes another module's data-access behavior, sales-channel scoping, inside its own flow. What the wishlist shows depends on scoping rules applied inside `search`, so a change in those rules changes this route's result and may need a coordinated change (Q2, p. 128; pp. 125-126). The thing crossing from Core.System is behavior, since the repository class declares no data model, and sharing behavior is the functional side of the p. 133 line.

**Strongest case for the rulebook (model).** Q2 does not fire: Checkout neither re-implements nor co-owns the scoping rules, it delegates to them, and invoking another module's function is not by itself functional coupling (p. 126). Q3 fires: what crosses the boundary is a data model, entity collections that carry more than the route needs, the stamp signature (pp. 128, 133 fn. 3, 143), at connascence of type.

**Decisive question.** Whose data model do the returned records belong to, and is any sales-channel rule also encoded on the Checkout side? Observed: the returned collection is Core.Content's `ProductCollection` wrapped in a Core.Framework result type; the Core.System elements at the call are the repository class and the context object. The route applies its own sales-channel conditions at `:70` and `:86` and leaves product scoping to the repository. The rulebook marks the Q2 test as a thought experiment (residue item 4).

**Effect.** T2. ISI stays 0.90 under either choice.

---

## solidus (2 sites; ISI now 2/20 = 0.10)

Combined outcomes: accept one, 3/20 = 0.15; accept both, 4/20 = 0.20; keep both, 0.10.

Context common to both sites. The frame (`data/raw/solidus/xmodule-sites.jsonl`) records each site as a reference to the constant `Spree` on a `module Spree` line. The spree sample (`data/raw/spree/isi-sample.md`) logged lines of the same form as scan artifacts and redrew them; the solidus sample kept them and classified them.

### solidus S9 · api → core · T1

- **Reference:** `api/app/controllers/spree/api/stock_movements_controller.rb:3` (`module Spree`).
- **Target:** `core/lib/spree/core.rb:28` (`module Spree`, the root namespace, with `user_class`, `load_defaults` and configuration entry points).

**What the code does.**
- Line 3 reopens the root module so that `Spree::Api::StockMovementsController` is defined inside it. Nothing is passed or returned.
- The superclass `Spree::Api::BaseController` is owned by the api module (`api/app/controllers/spree/api/base_controller.rb:7`).
- Inside the lexical scope that line 3 opens, the controller refers to the bare constant `StockMovement` at `:9` and `:20`; Ruby resolves it to core's `Spree::StockMovement` because of the enclosing module.
- The frame has two records for this file: line 3 (`Spree`) and line 32 (`Spree::StockLocation`). Lines 9 and 20 have no frame record.

**Strongest case for the first pass (model).** Reopening the namespace places api's classes in the same constant space as core's domain entities and makes those entities resolvable without qualification, which the file then relies on at `:9` and `:20`. That is sharing core's model of the domain (p. 128), and no purpose-built integration model stands between the two modules (p. 134).

**Strongest case for the rulebook (contract).** Q1 no: reopening the root namespace is the sanctioned engine convention and touches nothing private. Q2 no: a module declaration shares no business rule. Q3 no: a namespace is not a type that reflects how the upstream models the business; no entity, table or record shape crosses on this line, only the name. The Q4 fall-through applies: a plain reference at connascence of name (pp. 134, 143).

**Decisive question.** Does the reference on line 3 carry knowledge beyond the name `Spree`? Observed: the line names only the root constant. The scope it opens is what lets `:9` and `:20` reach core model constants unqualified, and those two lines are not separate sites in the frame. Whether that scope effect is attributed to the line-3 site is a unit-of-analysis decision; whether the shared namespace is an integration model or core's implementation namespace is residue item 6.

**Effect.** T1. Keep first pass: 2/20 = 0.10. Accept rulebook: 3/20 = 0.15.

### solidus S14 · api → core · T1

- **Reference:** `api/app/controllers/spree/api/classifications_controller.rb:3` (`module Spree`).
- **Target:** `core/lib/spree/core.rb:28`.

**What the code does.**
- Same construct as S9: line 3 reopens the root module to define `Spree::Api::ClassificationsController`, whose superclass is api-owned.
- Inside the opened scope, bare `Product` and `Taxon` at `:7-8` resolve to core's models.
- The frame has two records for this file: line 3 (`Spree`) and line 9 (`Spree::Classification`). Lines 7 and 8 have no frame record.

**Strongest case for the first pass (model).** As for S9: the reopened namespace is the shared constant space of core's domain model, used unqualified at `:7-8` (p. 128), with no integration model in between (p. 134).

**Strongest case for the rulebook (contract).** As for S9: Q3 does not fire because no domain type crosses on this line; the shared knowledge is the root namespace name; contract at connascence of name (pp. 134, 143).

**Decisive question.** Same as S9. Observed: line 3 names only `Spree`; the unqualified uses at `:7-8` depend on it and are not frame records.

**Effect.** T1. Keep first pass: 2/20 = 0.10. Accept rulebook: 3/20 = 0.15.

---

## spree (2 sites; ISI now 14/20 = 0.70)

Combined outcomes: accept one, 13/20 = 0.65; accept both, 12/20 = 0.60; keep both, 0.70.

Paths below include the `spree/` prefix used by the frame (the gems live under `workdir/spree/spree/`).

### spree S8 · admin → core · T1

- **Reference:** `spree/admin/app/views/spree/admin/orders/_refunds.html.erb:30` (`Spree.t('state_machine_states.pending')`).
- **Target:** `spree/core/lib/spree/i18n.rb:13` (`translate`), `:28` (`alias t translate`).

**What the code does.**
- The view passes a string key to `Spree.t` and gets back a localized label for a badge.
- `Spree.translate` prepends the `:spree` scope and delegates to the framework translation helper; it holds no domain logic.
- The branch that selects this label is `refund.transaction_id.present?` at `:27`; no state attribute is read. `Spree::Refund` (`spree/core/app/models/spree/refund.rb`) declares no state machine.
- The translation entry `spree.state_machine_states.pending` is defined in the admin engine's locale file (`spree/admin/config/locales/en.yml:1058`, block opening at `:1034`). Core's locale file has no `state_machine_states` block.
- Core's payment and shipment state machines do have a `pending` state (`spree/core/app/models/spree/payment.rb:105-116`, `shipment.rb:73`). Elsewhere admin builds this key dynamically from core state names (`spree/admin/config/initializers/spree_admin_tables.rb:296`).

**Strongest case for the first pass (contract).** `Spree.t` is core's i18n facade, a domain-free helper called with a primitive and returning a string. That is the shared-utility convention in rulebook section 4: contract at connascence of name or type (pp. 134, 143).

**Strongest case for the rulebook (model).** The call is not domain-free: the key's leaf token follows core's state-machine state names 1:1, so the i18n namespace encapsulates nothing over core's implementation model. Q1 and Q2 do not fire, but the shallow-module test (Q4a) demotes it to model at connascence of meaning, a magic string that must track core's states (pp. 139-140, 133, 146).

**Decisive question.** At this site, does the literal `'state_machine_states.pending'` have to track a state name owned by core? Observed: the label is chosen by the presence of `transaction_id`, the refund model has no state machine, the key is a fixed literal, and its locale entry lives in the admin engine. What reaches core at the call is the helper `Spree.t` and the `spree` scope prefix. The contract versus model depth border is residue item 2.

**Effect.** T1. Keep first pass: 14/20 = 0.70. Accept rulebook: 13/20 = 0.65.

### spree S18 · admin → core · T1

- **Reference:** checklist location `spree/admin/app/helpers/spree/admin/navigation_helper.rb:256`; physical line **332** in the checkout (see the location finding at the top). Code: `Spree.admin.navigation.send(context)&.visible_items(self) || []`.
- **Target chain:** `Spree` root module (core, for example `spree/core/lib/spree/i18n.rb:5`); `Spree.admin` at `spree/admin/lib/spree/admin.rb:35`; `AdminConfig#navigation` at `spree/admin/lib/spree/admin.rb:47`; `NavigationEnvironment` at `spree/admin/lib/spree/admin/engine.rb:140` (context lookup through `method_missing` at `:176-182` and `get_context` at `:157`); `Navigation#visible_items` at `spree/admin/app/models/spree/admin/navigation.rb:126`; `Item#visible?` at `spree/admin/app/models/spree/admin/navigation/item.rb:28`.
- **Coverage:** referencing file read in part (lines 1-12, the method index, 225-275, 300-448).

**What the code does.**
- `navigation_items(context)` asks the navigation registry for the object registered under the context symbol and calls `visible_items(self)` on it.
- It passes the whole view context so that each item's condition lambda can be evaluated against it (to reach `can?`); it gets back an array of item objects.
- The helper then asks each item for `resolve_url(self)`, `resolve_label`, `badge_value(self)` and `active?(request.path, self)`.
- The context name is resolved dynamically; an unregistered context raises at `engine.rb:159`.
- The frame record for this site names the constant `Spree` only, with source admin and destination core.

**Strongest case for the first pass (contract).** The sample file treats `Spree.admin.*` as a registry facade: navigation is resolved through a named configuration surface that exists to be queried, which is an integration-dedicated model (p. 134) reached through public accessors acting as the boundary (p. 138). The first pass noted the dynamic `send` as a weaker form of contract.

**Strongest case for the rulebook (model).** The site consumes registry and item objects as an exposed internal configuration model and hands the whole view context to `visible_items(self)`, a record carrying far more than the callee needs, which is the stamp signature (pp. 128, 133 fn. 3, 143). Q1 no: `send` targets public accessors. Q2 no. Q3 yes, at connascence of name resolved at run time.

**Decisive question.** Which module owns the objects reached after the token `Spree` on this line? Observed: `Spree.admin`, `AdminConfig`, `NavigationEnvironment`, `Navigation` and `Item` are all defined under `spree/admin/`, the source module of this site. The only core-owned element on the line is the root constant `Spree`, which is also all the frame record names. The label therefore depends on whether the site is read as a reference to the root namespace constant or as the whole call chain, and under the second reading the chain's objects belong to the source module. The registry depth judgment is residue item 2.

**Effect.** T1. Keep first pass: 14/20 = 0.70. Accept rulebook: 13/20 = 0.65.

---

## sylius (3 sites; ISI now 8/20 = 0.40)

Combined outcomes for the two T1 sites: accept one, 9/20 = 0.45; accept both, 10/20 = 0.50; keep both, 0.40.

### sylius S13 · Bundle/AdminBundle → Bundle/UiBundle · T2

- **Reference:** `src/Sylius/Bundle/AdminBundle/Event/ProductVariantMenuBuilderEvent.php:18` (use), `:21` (`extends MenuBuilderEvent`), `:25` (`parent::__construct($factory, $menu)`).
- **Target:** `src/Sylius/Bundle/UiBundle/Menu/Event/MenuBuilderEvent.php:20` (class), `:22` (constructor), `:26`, `:31` (getters).

**What the code does.**
- The subclass adds one constructor argument and one getter (a product variant) and forwards two third-party menu objects to the parent constructor.
- It inherits two getters. It must know the parent constructor's argument order and types.
- The parent holds two private promoted properties of third-party menu types, returns them through `getFactory()` and `getMenu()`, has no other methods, and itself extends the framework's base event class.
- In this checkout nothing instantiates the subclass (a repository-wide search finds only its declaration). The parent is instantiated by two menu builders (`src/Sylius/Bundle/AdminBundle/Menu/MainMenuBuilder.php:47`, `src/Sylius/Bundle/ShopBundle/Menu/AccountMenuBuilder.php:61`).

**Strongest case for the first pass (functional).** The working rule logged for this ecosystem scores class extension of another module's implementation as functional. Inheritance from a concrete, non-final class brings the parent's constructor and accessors into the subclass, so an implementation change in the parent propagates directly, the common and control coupling analog (p. 143; pp. 125-126).

**Strongest case for the rulebook (model).** Q1 no: the class is published for extension. Q2 no: an event holder carries no business rule, and nothing must commit, order or duplicate together. Q3 no: it is not a business-domain model. Q4 yes nominally, but Q4a demotes it: the event is a shallow holder that mirrors the bundle's internal state 1:1 and encapsulates nothing (pp. 139-140). Extension here shares structure and not behavior (p. 133).

**Decisive question.** Does the parent class contain behavior beyond holding and returning its two constructor arguments? Observed: two properties, two getters, no other members; the inherited framework base class contributes the stop-propagation flag. The contract versus model depth border is residue item 2.

**Effect.** T2. ISI stays 0.40 under either choice.

### sylius S14 · Bundle/CoreBundle → Component/Core · T1

- **Reference:** `src/Sylius/Bundle/CoreBundle/Resources/config/services/context.php:26` (use), `:94-101` (service registration).
- **Target:** `src/Sylius/Component/Core/Provider/ChannelBasedLocaleProvider.php:22` (`final class ... implements LocaleProviderInterface`), `:24` (constructor).

**What the code does.**
- The container configuration names the class by its class-string to register service `sylius.provider.locale.channel_based`, declares it a decorator of `sylius.provider.locale` at priority 256, and supplies two constructor arguments by position: the channel-context service and the `%locale%` parameter.
- No instance is created and no method is called in this file.
- The class returns the current channel's locale codes and default locale, falling back to the configured default when no channel is found. It implements an interface owned by the Locale component.
- The configuration must know the class name, the constructor's argument order, and that the class fits as a decorator of the locale provider service.

**Strongest case for the first pass (functional).** The working rule scores references to another module's concrete classes as functional. The file wires a concrete behavior class and fixes its place in the decoration chain, so the order in which locale providers apply is knowledge held on both sides (sequential degree, p. 125). A change in the provider's collaborators forces a change in the bundle (Q2, p. 128).

**Strongest case for the rulebook (contract).** Q1 no: wiring the component's classes is what its bundle exists for (intent test, pp. 123-124). Q2 no: container wiring transports no business rule, ordering, transaction or duplicated algorithm. Q3 no: a provider service is not a business-domain model. Q4 finds no dedicated integration model, so the Q4-no leaf applies: a plain reference sharing a class name and constructor argument order, contract at connascence of position (pp. 134, 143).

**Decisive question.** What does the configuration file know about the class? Observed: the class name, a two-argument positional constructor signature, and its role as a priority-256 decorator of an existing service id; no method names and no return shapes. The class is used to implement the component's own functionality, which the rulebook notes as a possible ground for a model reading (residue item 6).

**Effect.** T1. Keep first pass: 8/20 = 0.40. Accept rulebook: 9/20 = 0.45.

### sylius S16 · Bundle/ReviewBundle → Component/Review · T1

- **Reference:** `src/Sylius/Bundle/ReviewBundle/DependencyInjection/Compiler/RegisterReviewFactoryPass.php:16` (use), `:28` (`new Definition(ReviewFactory::class, [$factory])`).
- **Target:** `src/Sylius/Component/Review/Factory/ReviewFactory.php:26` (`final class ReviewFactory implements ReviewFactoryInterface`), `:29` (constructor), `:33`, `:38`, `:47` (factory methods).

**What the code does.**
- For each configured review subject, the compiler pass looks up the existing definition `sylius.factory.<subject>_review`, creates a new definition whose class is `ReviewFactory` and whose single constructor argument is the old definition, marks it public, and replaces the service id with it.
- The effect is that the generic resource factory is wrapped by the component's review factory.
- No `ReviewFactory` instance is created and none of its methods is called in this file.
- The factory itself creates a review, optionally sets its subject and its author. `ReviewFactoryInterface` sits in the same directory.

**Strongest case for the first pass (functional).** The working rule scores concrete-class wiring as functional. The pass composes behavior: it decides that the component's factory wraps the resource factory, which places the component's creation rule into the container, and it names the concrete class although an interface exists beside it (pp. 125-126; Q2, p. 128).

**Strongest case for the rulebook (contract).** Same branch as S14: sanctioned wiring by the component's own bundle, no business rule shared, no domain model referenced, no dedicated integration model; only the class name and constructor argument order cross. Q4-no leaf, contract at connascence of position (pp. 134, 143).

**Decisive question.** What does the compiler pass know about the class? Observed: the class name and a one-argument positional constructor; no method names and no return shapes. The factory is an implementation type of the component (residue item 6).

**Effect.** T1. Keep first pass: 8/20 = 0.40. Accept rulebook: 9/20 = 0.45.

---

# Optional: residual disagreements on already-verified repos

These six sites sit on repos whose `verified_share` is already 1.0. The checklist marks them optional.

## discourse (optional; ISI now 12/19 = 0.6316)

### discourse S10 · chat → core · T2 · optional

- **Reference:** `plugins/chat/lib/chat/channel_archive_service.rb:271` (`Post.transaction do`).
- **Target:** `app/models/post.rb:6` (`class Post < ActiveRecord::Base`); `transaction` is the inherited ORM class method.

**What the code does.**
- `create_post(raw)` opens a database transaction through `Post`. Inside it, the method builds core's `PostCreator` with `skip_jobs`, `import_mode` and `skip_validations`, calls `create`, then yields to the caller's block.
- The block (`:226`) soft-deletes the batch of chat messages and updates the archive counter (`delete_message_batch`, `:357-366`).
- After the transaction closes, the method calls `pc.enqueue_jobs`.
- Comments in the file state the intent: "either the post is created and the messages are deleted or we roll back the whole thing" (`:101-102`) and "so we can also delete chat messages in the same transaction" (`:289`).
- `PostCreator` documents `skip_jobs` for callers that wrap it in a transaction and then call `enqueue_jobs` after commit (`lib/post_creator.rb:32-35`).

**Strongest case for the first pass (model).** The sample classifies each site by its referenced token, and the token is core's persisted model class, referenced directly by the plugin (Q3; pp. 128, 133). `transaction` is a generic persistence affordance and not business behavior of `Post`, and no rule about posts is evaluated on this line.

**Strongest case for the rulebook (functional).** The decision tree is first-match and reaches Q2 before Q3: the plugin enrolls a core write and its own write in one unit of work, which is the transactional degree (operations must commit or roll back together, pp. 125-126; the must-succeed-together case, pp. 144-145).

**Decisive question.** Is the site classified by the token it references or by the construct it takes part in? Observed: the token is a model class; the construct is a transaction that encloses a core write (post creation) and a plugin write (message deletion), with comments stating that both must succeed or fail together and with job enqueueing deferred until after commit.

**Effect.** T2. ISI stays 0.6316 under either choice.

## home-assistant (optional; ISI now 18/20 = 0.90)

### home-assistant S2 · rapt_ble → bluetooth · T1 · optional

- **Reference:** `homeassistant/components/rapt_ble/config_flow.py:8` (import), `:76` (`await bluetooth.async_request_active_scan(self.hass)`).
- **Target:** `homeassistant/components/bluetooth/api.py:304` (`async def async_request_active_scan(hass, duration=None) -> None`); re-exported at `homeassistant/components/bluetooth/__init__.py:75` and listed in `__all__` at `:136`.

**What the code does.**
- In the user step of the config flow, the integration awaits the helper, passing only the runtime handle; the helper returns `None`.
- On the next statement (`:78`) the flow reads discovered devices through a second public helper, `async_discovered_service_info(self.hass, False)`, and filters them with its own device library.
- The target's docstring names config-flow discovery as the intended use and says it awaits the scan duration so the caller can then read newly discovered advertisements; concurrent callers are deduplicated.
- The helper delegates to the bluetooth manager.

**Strongest case for the first pass (functional).** The site invokes the bluetooth integration's runtime scanning behavior, and the caller depends on order: the scan must complete before discovered devices are read. An ordering requirement between two modules' actions is the sequential degree of functional coupling (p. 125; delayed or ordered processing, pp. 145-146).

**Strongest case for the rulebook (contract).** Q1 no: the helper is a documented public function. Q2 no: this is invocation of upstream behavior and not shared business logic; functional coupling needs interrelated functionality with no upstream or downstream direction (p. 126) and a requirement change that must hit both modules (p. 128). Q3 no: only the runtime handle is passed. The Q4 plain-public-call leaf gives contract (pp. 134, 143).

**Decisive question.** Is the request-then-read order a rule both modules must maintain, or the documented usage of a public helper? Observed: the helper is in the public export list; its docstring describes the await-then-read sequence and names this use; the argument is the runtime handle and the return value is `None`; the results are read through a second public helper. The Q2 test is residue item 4.

**Effect.** T1. Keep first pass: 18/20 = 0.90. Accept rulebook: 19/20 = 0.95.

## kibana (optional; ISI now 17/20 = 0.85)

### kibana S4 · @kbn/security-solution-plugin → @kbn/inference-connectors · T1 · optional

- **Reference:** `x-pack/solutions/security/plugins/security_solution/public/onboarding/components/onboarding_body/cards/siem_migrations/ai_connector/types.ts:8` (type-only import), `:12` (use).
- **Target:** `x-pack/platform/packages/shared/kbn-inference-connectors/src/types.ts:11` (`export type AIConnector`); exported type-only at `index.ts:12`.

**What the code does.**
- The referencing file declares one interface whose field `connectors` is typed `AIConnector[]`. It reads no field of `AIConnector`.
- `AIConnector` is the intersection of `ActionConnector` (a connector type owned by a third package) with three optional fields: `apiProvider`, `isRecommended`, `isEis`.
- The upstream package converts the backend shape `ApiInferenceConnector` into `AIConnector` with a mapper (`src/load_connectors.ts:15`): it renames `connectorId` to `id` and `type` to `actionTypeId`, fills `secrets` and `isSystemAction` with constants, and derives `apiProvider`.
- The package's own loader functions and hooks return `AIConnector` (`src/load_connectors.ts:44`). The package manifest declares it shared, browser-side, with shared visibility.

**Strongest case for the first pass (contract).** The site is a type-only import of a type that a shared package publishes for consumers. The package produces that type from the backend shape through a mapper, so it is a model of a model that differs from the wire format (p. 134), and under Q4a it encapsulates knowledge (pp. 139-140).

**Strongest case for the rulebook (model).** `AIConnector` is a domain entity type describing how the upstream models a connector, reused verbatim to type downstream state (pp. 128, 129 Fig. 7.7, 133). The type abstracts nothing away from the model the package itself works with, the Q4a shallow-module case (pp. 139-140). The sample's sites 9 and 13 have the same shape and were scored model by the first pass; being a published type-only export is packaging, and packaging does not change shared knowledge (pp. 146-147).

**Decisive question.** Is `AIConnector` distinct from the model the upstream package uses internally? Observed: it differs from the backend wire shape through the mapper; it is also the type the package's own functions return and work with; and it carries the full field set of another package's connector type. Whether that makes it an integration model or an implementation model is residue item 6.

**Effect.** T1. Keep first pass: 17/20 = 0.85. Accept rulebook: 16/20 = 0.80, which equals the paper's default threshold of 0.8.

## mastodon (optional; ISI now 2/20 = 0.10)

### mastodon S11 · core → annual_report · T2 · optional

- **Reference:** `app/serializers/initial_state_serializer.rb:104` (inside the private method at `:98-106`; its result is stored in the meta hash at `:35`).
- **Target:** `app/lib/annual_report.rb:3` (class), `:26` (`initialize(account, year)`), `:37` (`state`).

**What the code does.**
- The serializer obtains the current campaign year (an integer or nil), constructs `AnnualReport` with core's account record and that year, and calls `state`.
- `state` returns one of four string literals: `available`, `generating`, `eligible`, `ineligible` (`:38-49`). To decide, it checks for a stored report, an in-progress refresh, the campaign window, and eligibility across four source classes on a read replica.
- The string is placed verbatim in the initial-state payload. Core's Ruby code does not branch on it; the web client types it as a union of the same four values (`app/javascript/mastodon/api/annual_report.ts:6-10`).
- Passed in: an account record (of which `state` itself uses the id, and the source classes use more) and an integer.

**Strongest case for the first pass (functional).** The call runs the module's business logic (eligibility rule, campaign window, database checks) synchronously inside core's serialization flow, through a plain class call. The sample's logged rule for this control repo scores invocation of another module's behavior as functional, and the four state values are a vocabulary that the module and its consumers must keep in step (Q2, p. 128; pp. 125-126).

**Strongest case for the rulebook (model).** Q2 does not fire: no shared rule, ordering, transaction or duplicated algorithm; a change in report rules does not force a core code change. Q3 fires in both directions: core passes its own account entity in and embeds the module's state value as is (pp. 128, 133 fn. 3, 143). No dedicated integration model exists, and a facade that returns the implementation model 1:1 encapsulates nothing (pp. 134, 139-140).

**Decisive question.** What crosses the boundary in each direction, and is it data or behavior? Observed: in, an account record and an integer year; out, one string from a fixed set of four, which core passes through without interpreting. Whether the returned value is an implementation model or an integration model is residue item 6.

**Effect.** T2. ISI stays 0.10 under either choice.

## plausible (optional; ISI now 8/20 = 0.40)

### plausible S6 · core → site · T1 · optional

- **Reference:** `lib/plausible/telemetry/plausible_metrics.ex:60` (`Plausible.Site.TrackerScriptIdCache.telemetry_event_refresh(:all)`, the enterprise branch; `:62` is the alternative branch).
- **Target:** module at `extra/lib/plausible/site/tracker_script_id_cache.ex:1`; the function is injected by `use Plausible.Cache` (`:11`) and defined once in the macro at `lib/plausible/cache.ex:204-207`.

**What the code does.**
- The metrics plugin calls the function with one atom and receives a list of atoms, `[:plausible, :cache, <cache name>, :refresh, :all]`, which it uses as the `event_name` of a distribution metric.
- The function is a one-line pure builder over the cache name and mode, guarded by `mode in @modes`.
- The cache's own refresh routine calls the same function (`lib/plausible/cache.ex:213`) when it emits the telemetry event, and it emits through `measure_duration`, which is defined in the referencing metrics module (`plausible_metrics.ex:273`).
- So the two modules agree on the event name through this function, and each calls into the other.

**Strongest case for the first pass (functional).** The sample's rule for this codebase scores a call into an internal, non-entry module of another context as functional, and the cache is such a submodule. The dependency also runs both ways (the cache emits through the metrics module, the metrics module asks the cache for the event name), and knowledge flowing in both directions is a mark of functional coupling (p. 126).

**Strongest case for the rulebook (contract).** Q1 no: a named public submodule, no private access. Q2 no: telemetry event naming is infrastructure and not a business rule, invariant or algorithm; a business-requirement change (p. 128) does not force a coordinated change in the reporter. Q3 no: no schema or struct crosses. Q4 falls through to a plain public call passing a primitive atom, contract (pp. 134, 143).

**Decisive question.** Is the invoked function a business rule of the site context or a domain-free naming helper? Observed: the body returns a list of atoms built from the cache name and mode; it is defined once in the generic cache macro and injected into every cache module; the argument is an atom and the result is a list of atoms. The Q2 test is residue item 4.

**Effect.** T1. Keep first pass: 8/20 = 0.40. Accept rulebook: 9/20 = 0.45.

## strapi (optional; ISI now 17/20 = 0.85)

### strapi S9 · content-manager → admin · T2 · optional

- **Reference:** `packages/core/content-manager/admin/src/components/Widgets.tsx:3` (import), `:398` (hook call), `:408` (destructuring of the result).
- **Target:** `packages/core/admin/admin/src/services/homepage.ts:16-20` (endpoint `getCountDocuments`), hook exported at `:39` and `:46`; barrel export at `packages/core/admin/admin/src/index.ts:78`.
- **Coverage:** referencing file read in part (lines 1-153 and 300-461).

**What the code does.**
- The widget calls `useGetCountDocumentsQuery()` with no arguments and receives a query result (`data`, `isLoading`, `error`); `data` has three numeric fields, `draft`, `published`, `modified`, which the widget sums and renders as a chart.
- The hook is generated from the admin package's query slice and requests the route `/content-manager/homepage/count-documents`, which is served by the content-manager's own server code (`packages/core/content-manager/server/src/homepage/routes/homepage.ts:20`).
- The response type `GetCountDocuments.Response` is declared twice with identical fields, once in each package's shared contracts (`packages/core/admin/shared/contracts/homepage.ts:50-62`, `packages/core/content-manager/shared/contracts/homepage.ts:31-43`).
- The admin package uses the hook itself (`packages/core/admin/admin/src/components/Widgets.tsx:101`, `pages/Home/HomePage.tsx:120`). The referencing file uses the content-manager's own query hook for its other widgets (`:21`, `:154`, `:186`).

**Strongest case for the first pass (functional).** The consumer executes the admin package's query service: request execution, caching and tag invalidation are behavior of admin's store that the widget takes part in. The same response contract is declared in two packages that must change together, which is the duplicated-and-must-change-together signature of the symmetric degree (pp. 126-127; behavior side of the p. 133 line).

**Strongest case for the rulebook (model).** Q1 no: the hook is deliberately barrel-exported, so the integration is acknowledged (pp. 123-124). Q2 no: the hook is data retrieval; no rule, invariant or algorithm is duplicated or must change simultaneously (pp. 125-126, 133). Q3 yes: what crosses is admin's homepage data-access layer, its model of a document count and the endpoint shape, an internal model exposed as public interface (pp. 128, 129 Fig. 7.7), at connascence of type.

**Decisive question.** Does the consumer depend on admin's behavior (query execution and cache) or on a data shape, and whose data shape is it? Observed: the hook takes no arguments and returns a query result whose data has three numeric fields; the data originates from a route in the consumer's own package; the response type is declared once per package with identical fields. Whether the barrel export signals integration intent is residue item 5.

**Effect.** T2. ISI stays 0.85 under either choice. Arithmetic note for the "other" box: the sample file's remark that a contract reading would give 0.85 predates the utility convention; with the current counts a contract label would give 18/20 = 0.90.
