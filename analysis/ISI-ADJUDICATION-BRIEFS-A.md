# ISI adjudication evidence briefs, part A

Evidence briefs for the 13 disputed sites in section A of `analysis/ISI-ADJUDICATION-CHECKLIST.md` that belong to canvas-lms, documenso, elasticsearch, forem, gitlabhq, keycloak, and magento2. Each brief was written after reading the whole referencing file and the definition of the referenced target in the pinned clone under `workdir/<repo>` (clone HEAD checked against the SHA in `data/repos.csv` for all seven).

These briefs decide nothing. No label, no `metrics.json`, and no `isi.verified_share` was changed. Each brief gives the facts, the strongest case for each of the two labels with the rule cited from `analysis/ISI_Classification_Rulebook.md`, and the one question that settles the site. There is no recommendation.

Conventions used below:

- Source paths inside a repo section are relative to `workdir/<repo>/`.
- "Rulebook" is `analysis/ISI_Classification_Rulebook.md`; Q1 to Q4a are the branches of its decision tree (section 2); page numbers are the ones the rulebook cites.
- ISI is the contract share over 20 sites, so a T1 site moves the value by 0.05 and a T2 site moves only the level counts. ISI effects are stated per site with every other site held at its current label.

## ISI effect at a glance

| Repo | Site | Tier | First pass | Rulebook | ISI if first pass kept | ISI if rulebook accepted |
|---|---|---|---|---|---|---|
| canvas-lms | S4 | T2 | functional | model | 0.70 (14/20) | 0.70 (14/20) |
| canvas-lms | S5 | T2 | functional | model | 0.70 (14/20) | 0.70 (14/20) |
| documenso | S4 | T1 | functional | contract | 0.25 (5/20) | 0.30 (6/20) |
| documenso | S11 | T1 | contract | model | 0.25 (5/20) | 0.20 (4/20) |
| elasticsearch | S1 | T1 | contract | model | 0.45 (9/20) | 0.40 (8/20) |
| elasticsearch | S10 | T1 | functional | contract | 0.45 (9/20) | 0.50 (10/20) |
| elasticsearch | S15 | T1 | functional | contract | 0.45 (9/20) | 0.50 (10/20) |
| elasticsearch | S18 | T1 | model | contract | 0.45 (9/20) | 0.50 (10/20) |
| forem | S11 | T1 | functional | contract | 0.05 (1/20) | 0.10 (2/20) |
| gitlabhq | S14 | T2 | model | functional | 0.50 (10/20) | 0.50 (10/20) |
| keycloak | S7 | T1 | model | contract | 0.45 (9/20) | 0.50 (10/20) |
| magento2 | S3 | T2 | functional | model | 0.50 (10/20) | 0.50 (10/20) |
| magento2 | S6 | T2 | functional | model | 0.50 (10/20) | 0.50 (10/20) |

Combined ranges where a repo has more than one T1 site: documenso 0.20 to 0.30 (0.25 if both rulebook labels are accepted); elasticsearch 0.40 to 0.60 (0.55 if all four rulebook labels are accepted). No combination in this file reaches the 0.8 default for any of the seven repos.

---

## canvas-lms

Pinned SHA `1c9f0bb8013ed69c4f2efe11fd483025469b7e6c`. Current ISI 0.70 (contract 14, model 2, functional 3, intrusive 1).

### S4 [canvas-core -> event_stream], T2

- **Reference:** `app/models/auditors/grade_change.rb:434`
- **Target definition:** `gems/event_stream/lib/event_stream/index_strategy/active_record.rb:42` (class method `for_ar_scope`; class opens at line 21)
- **Labels:** first pass functional; rulebook model (Q3; pp. 128, 133)

**What the code does**

- `Auditors::GradeChange.for_scope_conditions(conditions, options)` (lines 432 to 435) builds an ActiveRecord relation over the host's own `Auditors::ActiveRecord::GradeChangeRecord`, passes it through the host's `filter_by_assignment` (line 217, swaps a placeholder assignment id for an `IS NULL` check), then calls the gem's class method with three arguments: the host record class, the host relation, and an options hash.
- The callee reads `options[:oldest]`, `options[:newest]`, and `options[:just_ids]` (lines 43 to 45), then returns a paginated collection built with a second gem (`BookmarkedCollection`), ordered by `created_at desc, id desc` with a `[timestamp, id]` bookmark (lines 46 to 76).
- The caller must know the nested class name, the positional signature, the three option keys, and that whatever relation it passes exposes `created_at` and `id`. The callee contains no grade-change logic.
- The gem's own facade reaches the same class method by another route: `Stream#add_index` defines `for_<name>` (`gems/event_stream/lib/event_stream/stream.rb:64` onward), which goes through `Backend::ActiveRecord#find_with_index`, `Index#find_with`, and the instance `for_ar_scope` (strategy file lines 36 to 40). The host uses that facade route for the 11 named indexes declared in the same file (lines 231 to 298) and the direct route only at line 434. The direct route has two host callers (`app/controllers/grade_change_audit_api_controller.rb:282` and `:322`).
- The gem carries no `private_constant`, no `:nodoc:`, and no README; nothing in the gem marks the strategy class as internal or as public.

**Strongest case for the first pass (functional)**

The rulebook's model versus functional border (section 4; p. 133) puts shared data on the model side and shared behavior on the functional side. What the host takes from the gem here is an algorithm (time-window filter, id projection, keyset pagination), not a data structure. Under the Q2 thought experiment (p. 128), a requirement change to how audit-log queries are windowed or paged has to hold both for the 11 facade-routed indexes and for this ad hoc path, and the host's ad hoc query entry point exists only because it reuses the gem's behavior underneath the facade. The first-pass rule logged in `data/raw/canvas-lms/isi-sample.md` matches: invocation of the counterpart's behavior outside a designed facade.

**Strongest case for the rulebook label (model)**

Q2 requires shared business logic: a rule, invariant, or algorithm of the business domain (pp. 125 to 126, 128). Paging an arbitrary relation by timestamp is not a grade-change rule, and the callee has no knowledge of the host domain, so Q2 does not fire. What crosses the boundary is types: the host binds to a nested strategy type of the gem and exchanges ActiveRecord class and relation objects with it, an exposed internal entity under Q3 (pp. 128, 133), at connascence of type (pp. 131 to 132). The rulebook flags residue item 6 (implementation model versus integration model is intent).

**The decisive question**

Is the windowing and pagination logic inside `for_ar_scope` a business rule that host and gem hold jointly (Q2), or generic behavior applied to types the host supplies (Q3)?

Observed: the callee body (lines 42 to 53) filters on `created_at`, optionally projects `id` and `created_at`, and paginates; it names no host concept. All grade-change conditions, including the placeholder-assignment rule, are built on the host side before the call. The same callee serves the facade route, so both routes change together if the callee changes.

**Tier and ISI effect:** T2. ISI stays 0.70 (14/20) under either label. Accepting the rulebook moves one site from functional to model (functional 3 to 2, model 2 to 3).

### S5 [account_reports -> canvas-core], T2

- **Reference:** `gems/plugins/account_reports/lib/account_reports/developer_key_reports.rb:94`
- **Target definition:** `Account.site_admin`, generated by `define_special_account(:site_admin)` at `app/models/account.rb:2080` (generator at lines 2053 to 2061)
- **Labels:** first pass functional; rulebook model (Q3; pp. 128, 133)

**What the code does**

- The private method `visible_site_admin_keys` (lines 93 to 97) calls `Account.site_admin`, takes that account's `shard`, and runs `shard.activate` around a block. Nothing is passed to `site_admin`; the block returns a `DeveloperKey` relation (`nondeleted`, preloaded, `visible`, `site_admin`) evaluated with the site-admin shard active.
- The caller must know that a special site-admin account exists, that accounts live on shards, that site-admin developer keys must be queried with that shard active, and the host scopes `DeveloperKey.nondeleted`, `.visible`, and `.site_admin` (`app/models/developer_key.rb:107` to `:110`).
- The same expression exists in the host: `app/controllers/developer_keys_controller.rb:392` to `:394` runs `Account.site_admin.shard.activate` around `DeveloperKey.visible.site_admin` to list site-admin keys made visible to inheriting accounts. The host exposes no single method that wraps this query; the plugin and the controller each compose it from the same parts.
- A comment in the plugin file (lines 86 to 88, attached to `account_dev_keys`) states that the report is meant to behave the same way as the API.
- Elsewhere in the same file the plugin reads further host entities directly: `key.lti_registration`, `key.account_binding_for(account)`, `account.root_account.feature_enabled?`, `account.account_chain(...)`.

**Strongest case for the first pass (functional)**

Q2 fires when a change in a shared business rule forces coordinated change in both modules, whether or not they reference each other (pp. 126, 128), and the symmetric degree covers the same functionality implemented twice (pp. 126 to 127). The rule "keys inherited from site admin are the visible site-admin keys, read on the site-admin shard" is implemented once in the host controller and once in the plugin, and the plugin's own comment states the intent to mirror the API. A change to that visibility rule has to be made in both places. The first-pass rule matches: a plugin gem executing host domain operations.

**Strongest case for the rulebook label (model)**

The sampled constant is `Account`, a core host entity. The plugin navigates that entity and its shard association, which is the Q3 case of an upstream internal domain model exposed and reused downstream (pp. 128 to 129, 133). Calling an upstream accessor is not behavior sharing (p. 133), and duplicated logic is symmetric functional coupling only when it must change simultaneously, which the rulebook lists as a judgment (section 6, item 3; p. 126). Degree is connascence of type. The rulebook flags residue item 4.

**The decisive question**

Is the site-admin key visibility query a business rule that plugin and host must keep identical (Q2, symmetric), or is the sampled reference only navigation of the host's entity model (Q3)?

Observed: the identical expression is present on both sides of the boundary at the lines given. The call on the sampled constant itself (`site_admin.shard.activate`) is entity lookup plus a shard switch; the visibility scopes are applied to `DeveloperKey` inside the block.

**Tier and ISI effect:** T2. ISI stays 0.70 (14/20) under either label. Accepting the rulebook moves one site from functional to model.

---

## documenso

Pinned SHA `40472bc26c1a78f4c77507e967253a0b2a68d3e7`. Current ISI 0.25 (contract 5, model 8, functional 6, intrusive 1).

### S4 [lib -> email], T1

- **Reference:** `packages/lib/jobs/definitions/emails/send-rejection-emails.handler.ts:1` (import), used at line 133
- **Target definition:** `packages/email/mailer.ts:108` (`export const mailer = getTransport()`; `getTransport` at lines 53 to 106)
- **Labels:** first pass functional; rulebook contract (Q4; pp. 134, 137, 138)

**What the code does**

- The job handler loads an envelope and the rejecting recipient, renders two email templates to HTML and text, and sends two messages. The recipient confirmation goes through `emailTransport.sendMail` (line 100), a transport resolved per team by `getEmailContext`. The owner notification goes through the imported `mailer.sendMail` (line 133) with the internal sender address; an inline comment at line 138 says the internal address is used on purpose.
- Passed to `mailer.sendMail`: a plain object with `to` (name, address), `from`, `subject`, `html`, `text`. The returned promise is awaited and its value is not used.
- `mailer` is the object returned by a third-party library's `createTransport`, typed with that library's `Transporter` type (`mailer.ts:3` to `:4`, `:53`). `getTransport` picks one of four transports (MailChannels, Resend, SMTP with API key, SMTP with auth) from environment variables. The email package defines no message type of its own; the caller uses the third-party `sendMail` option shape.
- `packages/email/index.ts` is an empty barrel (`export {}`); `packages/email/package.json` lists `mailer.ts` under `files` and has no `exports` map. `getEmailContext` falls back to the same `mailer` as its default transport (`packages/lib/server-only/email/get-email-context.ts:165`).

**Strongest case for the first pass (functional)**

Sending is behavior, and the rulebook's border puts shared behavior on the functional side (p. 133). Under the Q2 thought experiment (p. 128), email delivery in this codebase is implemented across both packages: `lib` decides which message goes through the per-team transport and which through the instance default with the internal sender, while `email` decides what the instance default is. A requirement change to what the default transport means (for example, which messages may bypass a team's own transport) touches the sender policy in `lib` and the transport selection in `email` together. The first-pass rule in `data/raw/documenso/isi-sample.md` names the mailer explicitly as a behavioral helper.

**Strongest case for the rulebook label (contract)**

Q2 does not fire: no business rule executes inside the call, and the caller implements none of the transport logic. The mailer is a facade over a standard mail protocol, which the rulebook's evidence catalog lists as contract (p. 137), and a public entry point that forwards to private selection logic is an integration boundary (p. 138). The payload is plain values, the data-coupling analog (pp. 134, 143). The deep import path is a hygiene matter, not intrusive intent, since the file is listed in the package's `files`. Degree is connascence of type. The rulebook flags residue item 5.

**The decisive question**

Does a business rule span the caller and `mailer` (Q2), or does the caller only hand a rendered message to a transport facade that hides its implementation (Q4)?

Observed: the transport choice is fully hidden behind environment configuration in `mailer.ts`; the call passes only rendered strings and addresses; no template, retry, or sender-policy logic runs inside `mailer`. The choice of which message uses `mailer` rather than the per-team transport is made in the caller. The exported object is the third-party transporter itself, with no wrapper type owned by the email package.

**Tier and ISI effect:** T1. Keep first pass: ISI 0.25 (5/20). Accept rulebook: ISI 0.30 (6/20).

### S11 [remix -> ui], T1

- **Reference:** `apps/remix/app/components/general/document/document-edit-form.tsx:12` (type-only import), used at lines 285, 296, 320
- **Target definition:** `packages/ui/primitives/document-flow/add-fields.types.ts:23` (`TAddFieldsFormSchema`, inferred from the zod schema at lines 5 to 21)
- **Labels:** first pass contract; rulebook model (Q4a; pp. 139, 140)

**What the code does**

- The app component passes `onSubmit` and `onAutoSave` callbacks to the `ui` component `AddFieldsFormPartial`; both callbacks receive a `TAddFieldsFormSchema`. The consumer maps `data.fields`, spreads each field, renames `nativeId` to `id`, adds `envelopeItemId`, and sends the result to the `field.setFieldsForDocument` mutation (lines 285 to 294).
- The type is an object with one array `fields`; each element has `formId`, optional `nativeId`, `type`, `signerEmail`, `recipientId`, `pageNumber`, `pageX`, `pageY`, `pageWidth`, `pageHeight`, `fieldMeta`. It embeds `ZFieldMetaSchema` from the `lib` package and the ORM's `FieldType` enum.
- Inside the `ui` component the same alias is the generic parameter of the form hook (`packages/ui/primitives/document-flow/add-fields.tsx:104`), the resolver schema (line 120), and the element type of two internal state slots (lines 160 to 161). `form.handleSubmit(onSubmit)` (line 127) and `form.getValues()` passed to the auto-save scheduler (lines 547 to 549) hand the form state to the callbacks unchanged.
- The component receives persisted `Field` records as a prop and maps them into this shape on the way in (lines 104 to 118): `id` to `nativeId`, `page` to `pageNumber`, `positionX` to `pageX`, `width` to `pageWidth`, plus a generated `formId` and a looked-up `signerEmail`.
- `formId` is a client-side key (generated with a random id for new fields); the consumer does not read it but forwards it through the spread.

**Strongest case for the first pass (contract)**

Q4 asks for a dedicated integration model that abstracts away the implementation model (p. 134), and Q4a keeps it at contract when it differs from that model (p. 139). The type is the declared callback payload of a published component (`AddFieldsFormProps`, lines 69 to 79), imported type-only, and it differs from the persisted `Field` entity: fields are renamed, coordinates are converted to numbers, and two fields are added. The consumer has to translate back (`nativeId` to `id`) before calling the API, which is what a boundary model implies. The first-pass rule treats the component library's prop and type schemas as integration DTOs.

**Strongest case for the rulebook label (model)**

Q4a demotes a "contract" that mirrors the implementation object 1:1 to model coupling, as a shallow module (pp. 139 to 140). Here the published type is not a copy of the component's internal form state; it is the same alias, and the form values are handed out without any mapping. Nothing is encapsulated: a change to the component's internal form shape is a change to the consumer's input. The payload also carries a field the consumer does not need (`formId`), the stamp-coupling signature of model coupling (p. 133 fn. 3, p. 143). Degree is connascence of type. The rulebook flags residue item 2 (contract depth has no numeric threshold).

**The decisive question**

Against which implementation model is the Q4a test "does the contract differ from the implementation model" applied: the component's internal form state, or the persisted `Field` entity?

Observed: measured against the component's internal form state the type is identical (one alias used for both, values passed through unchanged). Measured against the persisted `Field` record the type differs (four renamed fields, two added fields, numeric conversion), and the mapping in each direction is visible at `add-fields.tsx:104` to `:118` and `document-edit-form.tsx:288` to `:292`.

**Tier and ISI effect:** T1. Keep first pass: ISI 0.25 (5/20). Accept rulebook: ISI 0.20 (4/20).

---

## elasticsearch

Pinned SHA `1ced785cfb634fcaa70eaf653b82b380a70fd837`. Current ISI 0.45 (contract 9, model 8, functional 3, intrusive 0). The sampled unit is a (pair, file, import) triple recorded in `data/raw/elasticsearch/sampling.json`; line numbers below were located in source for that import.

### S1 [xpack:watcher -> server], T1

- **Reference:** `x-pack/plugin/watcher/src/main/java/org/elasticsearch/xpack/watcher/Watcher.java:15` (sampled import `org.elasticsearch.action.bulk.BulkResponse`), used at line 432 inside the listener created at line 427
- **Target definition:** `server/src/main/java/org/elasticsearch/action/bulk/BulkResponse.java:29`; listener interface at `server/src/main/java/org/elasticsearch/action/bulk/BulkProcessor2.java:49` to `:68`
- **Labels:** first pass contract; rulebook model (Q3; pp. 128, 133)

**What the code does**

- Watcher builds a `BulkProcessor2` from a bulk-sending function and an anonymous `BulkProcessor2.Listener`. The server calls the listener's `afterBulk(long, BulkRequest, BulkResponse)` after each bulk execution.
- In the callback Watcher calls `response.hasFailures()` and `response.getItems()`, then on each `BulkItemResponse` calls `isFailed`, `getIndex`, `getId`, `getFailureMessage`, and `getVersion`, to log failed deletions of triggered watches and failed or overwritten history writes (lines 432 to 473). It returns nothing.
- `BulkResponse` extends `ActionResponse` and implements `Iterable<BulkItemResponse>` and `ChunkedToXContentObject`. It has a stream-input constructor and `writeTo` (wire format), renders the REST response body, and is constructed by the server's own bulk machinery (for example `TransportAbstractBulkAction`, `BulkOperation`, `Retry2` under `server/src/main/java/org/elasticsearch/action/bulk/`).
- The package is JPMS-exported (`server/src/main/java/module-info.java:134`). There is no separate, narrower plugin-facing response type.

**Strongest case for the first pass (contract)**

Q4 covers a dedicated integration model such as a versioned message schema or published language (pp. 134, 135 to 136). `BulkResponse` is the response message of the bulk API: it has an explicit wire serialization and is what every client of that API receives, and Watcher receives it through a listener interface designed for callers to implement. Watcher reads only the response's public accessors about item outcomes. The first-pass convention in `data/raw/elasticsearch/isi-sample.md` classifies listener interfaces and action-framework signature types as designed extension points.

**Strongest case for the rulebook label (model)**

Q3 covers a type that reflects how the upstream models its domain and that the upstream exposes as its public interface (pp. 128, 129, 133). `BulkRequest` and `BulkResponse` are the server's own models: the server builds, combines, and retries on these same classes to implement bulk execution, so the type is used to implement upstream functionality, which the contract definition excludes (p. 134). Even read as a contract, there is no distinct integration type, so Q4a would demote it (pp. 139 to 140). Degree is connascence of type. The rulebook flags residue item 6.

**The decisive question**

Is `BulkResponse` used to implement the server's own functionality (p. 134 test, pointing to Q3), or is it an integration-specific message of the bulk API (Q4)?

Observed: one class serves three roles at once: the in-process result the server's bulk code constructs and manipulates, the transport wire format, and the REST response renderer. The consumer touches only its read accessors.

**Tier and ISI effect:** T1. Keep first pass: ISI 0.45 (9/20). Accept rulebook: ISI 0.40 (8/20).

### S10 [modules:lang-mustache -> server], T1

- **Reference:** `modules/lang-mustache/src/main/java/org/elasticsearch/script/mustache/TransportMultiSearchTemplateAction.java:30` (import), constructor parameter at line 53, forwarded to `super(...)` at line 64
- **Target definition:** `server/src/main/java/org/elasticsearch/transport/TransportService.java:78`; the parameter is consumed at `server/src/main/java/org/elasticsearch/action/support/HandledTransportAction.java:36` to `:53`
- **Labels:** first pass functional; rulebook contract (Q4a; pp. 134, 139)

**What the code does**

- The action class receives a `TransportService` by constructor injection and forwards it to the superclass constructor together with the action name, action filters, a request reader, and an executor. The class calls no method on the `TransportService` object.
- The server-owned superclass calls `transportService.getTaskManager()` and `transportService.registerRequestHandler(...)` with a handler that routes incoming requests to the action.
- The action's own logic (`doExecute`, lines 80 to 134) converts template requests into search requests and calls `client.multiSearch`; it does not touch transport.
- `TransportService` is a concrete class of 1,874 lines extending `AbstractLifecycleComponent`, not an interface. Its package is JPMS-exported (`module-info.java:394`).

**Strongest case for the first pass (functional)**

The first-pass convention classifies sites that invoke or extend another module's behavior, services included, as functional, and the rulebook's border puts behavior on the functional side (p. 133). The injected object is the server's transport service itself, the concrete behavior-bearing class and not an abstraction made for integration (p. 134). The action becomes reachable over transport only through the combination of what the plugin supplies (name, reader, executor) and what the server does with it at construction, so the two modules implement that capability together. In the same sample, site 6 (`ClusterService` constructor-injected and used as a service) is functional under both ratings.

**Strongest case for the rulebook label (contract)**

Q2 requires shared business logic (pp. 125 to 126, 128); a transport service is domain-free infrastructure that abstracts the network layer, with no business rule and no mutable domain state shared with the plugin. The plugin binds to it by name and type only, the weakest static connascence (p. 139), and the knowledge of how requests are registered and dispatched stays inside the server (Q4a, encapsulates knowledge; p. 134). In the same sample, site 3 (the injection annotation) and site 20 (the `Task` type in the `doExecute` override) are contract under both ratings. The rulebook flags residue item 4.

**The decisive question**

What knowledge about `TransportService` does the referencing file hold, and does a concrete service class count as an integration surface under Q4?

Observed: the file holds the type name in one import and one constructor parameter, and passes the object straight to a server-owned constructor; there are zero method calls on it in the file. The type is the same concrete class the server uses to implement transport; no narrower interface sits in front of it.

**Tier and ISI effect:** T1. Keep first pass: ISI 0.45 (9/20). Accept rulebook: ISI 0.50 (10/20).

### S15 [xpack:stateless -> server], T1

- **Reference:** `x-pack/plugin/stateless/src/main/java/org/elasticsearch/xpack/stateless/recovery/TransportRegisterCommitForRecoveryAction.java:14` (import), `extends` at line 33
- **Target definition:** `server/src/main/java/org/elasticsearch/action/support/HandledTransportAction.java:21` (constructor at lines 36 to 53); parent `server/src/main/java/org/elasticsearch/action/support/TransportAction.java:28`
- **Labels:** first pass functional; rulebook contract (Q4a; pp. 134, 139)

**What the code does**

- The plugin class extends the server's abstract `HandledTransportAction<RegisterCommitRequest, RegisterCommitResponse>`. Its constructor passes the action name, the flag `canTripCircuitBreaker = false`, the transport service, action filters, a request reader, and a generic-pool executor to the superclass (lines 49 to 56).
- It overrides `doExecute(Task, RegisterCommitRequest, ActionListener<RegisterCommitResponse>)` (line 63) and uses the inherited protected `logger` field (line 65; declared at `TransportAction.java:38`). Request and response types are the plugin's own.
- From the two base classes it inherits handler registration under the action name, the final `execute` method, task registration, and the action filter chain. The base classes are 54 and 186 lines and contain no domain logic.
- The plugin's own logic waits for a cluster state version, checks the routing table, and registers a commit with the plugin's commit service.

**Strongest case for the first pass (functional)**

This is implementation inheritance: the subclass takes on server behavior (registration, task handling, filtering) and server state (protected fields), so a change in base-class behavior reaches the subclass without any interface change. The rulebook places shared behavior at the functional level (p. 133) and maps the functional level to common, external, and control coupling (p. 143); the constructor passes a boolean that switches the base class's behavior, which is the control-coupling pattern. The first-pass convention lists behavior base classes under functional.

**Strongest case for the rulebook label (contract)**

Q2 does not fire: the inherited behavior is framework plumbing, not a business rule shared between server and plugin (pp. 125 to 126, 128). The base class is an abstract extension point with a protected constructor and one abstract method, built to be subclassed, and it encapsulates how registration and task handling work (Q4a, encapsulates knowledge; pp. 134, 139; a public entry point forwarding to private internals is an integration boundary, p. 138). In the same sample, site 20 (the `doExecute` override signature of this same framework) is contract under both ratings. The rulebook flags residue item 6.

**The decisive question**

Does extending the framework base class share logic that both modules must change together (Q2), or does it consume a designed extension surface that hides the framework's implementation (Q4a)?

Observed: the subclass touches three inherited members (one constructor, the abstract `doExecute`, the `logger` field) and passes one behavior flag. The base class's own documentation describes it as a transport action that registers a handler for its action name on creation. The business logic in the file is entirely the plugin's.

**Tier and ISI effect:** T1. Keep first pass: ISI 0.45 (9/20). Accept rulebook: ISI 0.50 (10/20).

### S18 [xpack:inference -> server], T1

- **Reference:** `x-pack/plugin/inference/src/main/java/org/elasticsearch/xpack/inference/services/huggingface/rerank/HuggingFaceRerankTaskSettings.java:11` (import), constructed at line 40, thrown through line 54
- **Target definition:** `server/src/main/java/org/elasticsearch/common/ValidationException.java:18`
- **Labels:** first pass model; rulebook contract (Q4; pp. 134, 143)

**What the code does**

- `fromMap` creates an empty `ValidationException` (line 40), passes it to two plugin-local static helpers that read settings from a map and append string messages on failure (lines 46 to 52), then calls `throwIfValidationErrorsExist()` (line 54), which throws the object if any message was added.
- Passed to the server type: nothing at construction; strings via `addValidationError` inside the plugin's helpers. Returned: nothing; the exception propagates.
- `ValidationException` is 72 lines, extends `IllegalArgumentException`, holds a `List<String>`, and formats its message as a numbered list. It has no domain fields.
- The server uses the same class for its own validation through two subclasses (`ActionRequestValidationException`, `QueryValidationException`) and maps any `IllegalArgumentException` to HTTP 400 (`server/src/main/java/org/elasticsearch/ExceptionsHelper.java:84` to `:85`). The package is JPMS-exported (`module-info.java:179`).

**Strongest case for the first pass (model)**

Model coupling is the same model used by multiple modules (p. 128). The plugin does not just name an error type; it uses the server's class as a stateful accumulator inside its own validation logic and depends on the accumulate-then-throw protocol and on how the server later treats the type (status mapping, message format). The class is one the server uses to implement its own request validation, not a type created for integration, which is the p. 134 test for contract. The first-pass convention classifies consuming another module's types for the consumer's own logic as model.

**Strongest case for the rulebook label (contract)**

Q3 requires a type that reflects how the upstream models the business domain (pp. 128, 133). A list of error strings models no business domain. The rulebook's utility convention (section 4) lists a generic error type among the domain-free helpers that classify as contract at connascence of name or type, as the data-coupling analog (pp. 134, 143), and what crosses the boundary here is a type name plus primitive strings. The rulebook flags residue item 6.

**The decisive question**

Does `ValidationException` model the upstream's business domain (Q3), or is it a domain-free error type whose use passes only primitive values (section 4 convention, Q4)?

Observed: the class has no domain content (a string list and a message formatter). The consumer uses four of its members (constructor, the append method through helpers, the throw-if-any method, and implicitly its exception supertype). The server's handling of the type is by supertype, not by anything specific to this class.

**Tier and ISI effect:** T1. Keep first pass: ISI 0.45 (9/20). Accept rulebook: ISI 0.50 (10/20).

---

## forem

Pinned SHA `37f7fa603dbf924ccdadc5862f4c46f4090ebf6e`. Current ISI 0.05 (contract 1, model 17, functional 1, intrusive 1).

### S11 [articles -> core], T1

- **Reference:** `app/services/articles/page_view_updater.rb:32`
- **Target definition:** `app/workers/update_user_interest_embedding_worker.rb:5` (`perform(user_id, article_id, blend_factor = 0.2)`; class opens at line 1)
- **Labels:** first pass functional; rulebook contract (Q4; pp. 134, 143)

**What the code does**

- `Articles::PageViewUpdater.call` adds 15 seconds to a page view's tracked time. When the total equals exactly 60 seconds (`EXTENDED_PAGEVIEW_NUMBER`, line 7) it records a feed event and, if a user id is present, enqueues the worker with three positional arguments: `user_id`, `article_id`, and the literal `0.05`.
- The worker clamps the third argument to the range 0 to 1, loads the article's 768-dimension embedding, and under a row lock blends it into the user's stored interest embedding as an exponential moving average with that argument as the weight (lines 6 to 30). The enqueue call's return value is not used.
- The caller must know the class name, the argument order, and that the third argument is a weight between 0 and 1 where a larger value pulls the user's profile harder toward the article.
- Five places enqueue this worker, each with its own weight: 0.05 here (extended page view), 0.2 (`app/models/reaction.rb:218`), 0.3 (`app/models/comment.rb:256`), the default 0.2 (`app/workers/generate_article_embedding_worker.rb:21`), and 0.025 (`app/controllers/ahoy/email_clicks_controller.rb:3` and `:92`). The worker holds no table of per-signal weights.
- The first-pass rule in `data/raw/forem/isi-sample.md` states that forem has no published integration surface, so no site could be labeled contract under that rule.

**Strongest case for the first pass (functional)**

Under the Q2 thought experiment (p. 128), the interest-profile rule has three parts: which events count, how much each counts, and how they are blended. The blend lives in the worker; the event trigger (60 seconds) and the weight (0.05) live in the caller. A requirement change such as rebalancing the signals or changing the scale of the weight has to be made in the callers and the worker together, which is shared business logic across the boundary (pp. 125 to 126). The first-pass rule classifies a worker enqueue as invocation of another module's business operation, and the rulebook says asynchrony earns no discount (pp. 146 to 147).

**Strongest case for the rulebook label (contract)**

The Q4 NO branch covers a plain public call passing primitive data, the data-coupling analog (pp. 134, 143). The call passes two integer ids and one float to the worker's public entry point; no model object crosses, and the caller implements no part of the blending algorithm. Asynchrony does not raise strength (pp. 146 to 147). Degree is connascence of position. The rulebook's own note records that the weight-constant question is debatable and flags residue item 4.

**The decisive question**

Is the third argument a primitive datum handed to a self-contained operation (Q4), or is it the caller's share of a weighting rule that caller and worker hold jointly (Q2)?

Observed: the weight values are distributed across five call sites and differ by signal; the worker defines the scale (clamp to 0 to 1) and the formula but no signal weights. The caller's literal has no name or comment tying it to the other four values.

**Tier and ISI effect:** T1. Keep first pass: ISI 0.05 (1/20). Accept rulebook: ISI 0.10 (2/20).

---

## gitlabhq

Pinned SHA `a0e6525514ac63625589a3f8aa84d2c35a4b25d6`. Current ISI 0.50 (contract 10, model 7, functional 3, intrusive 0).

### S14 [AppResidual -> Gitlab], T2

- **Reference:** `app/models/alert_management/alert.rb:171`
- **Target definition:** `lib/gitlab/alert_management/payload.rb:20` (`Payload.parse`; module at line 5); returned object's base class at `lib/gitlab/alert_management/payload/base.rb:9`
- **Labels:** first pass model; rulebook functional (Q2; pp. 126, 127)

**What the code does**

- `Alert#parsed_payload` (lines 169 to 173) passes the alert's `project`, its stored `payload` hash, and its `monitoring_tool` string to `Payload.parse`, which picks `Payload::Prometheus` or `Payload::Generic` by the tool name and returns an instance. The result is memoized.
- The returned object exposes attribute readers derived from the raw hash. Its consumers through the model are in `app/presenters/alert_management/alert_presenter.rb:13` and `:59` (`runbook`, `alert_markdown`, `full_query`).
- The model references the same module a second time: `prometheus?` compares against `Payload::MONITORING_TOOLS[:prometheus]` (line 147).
- References also run in the opposite direction. The payload base class reads five length constants of the model (`::AlertManagement::Alert::DESCRIPTION_MAX_LENGTH`, `TOOL_MAX_LENGTH`, `SERVICE_MAX_LENGTH`, `TITLE_MAX_LENGTH`, `HOSTS_MAX_LENGTH`; `base.rb:103` to `:114`, `:168` to `:171`), and its `alert_params` (line 101) returns a hash keyed by the model's column names that `app/services/concerns/alert_management/alert_processing.rb:106` feeds into `AlertManagement::Alert.new`.
- The severity vocabulary appears on both sides: `SEVERITY_MAPPING` in `base.rb:52` to `:58` maps to symbols that are keys of the model's `severity` enum (`alert.rb:63` to `:70`).

**Strongest case for the first pass (model)**

The sampled line asks a parser for a typed representation of stored data and reads attributes from it. That is use of another module's domain class as a data model, with no shared rule executed at the call: three values in, one read model out (Q3; pp. 128, 133; the border in p. 133 puts shared data on the model side). The first-pass note already describes it as one domain model split across two modules. A new payload attribute changes the payload classes and the presenter that reads it, not this line.

**Strongest case for the rulebook label (functional)**

Q2 fires when a business-requirement change forces coordinated change in both modules, and functional coupling has no upstream or downstream direction (pp. 126, 128). Here one alert domain is implemented across both modules with knowledge flowing both ways: the model defines the length limits and the severity set, the payload classes enforce and map to them, and the payload produces the exact attribute hash the model is built from. A change to an alert payload requirement (a new severity level, a changed limit, a new stored attribute) has to be made in both. The rulebook records the degree as symmetric (pp. 126 to 127) and flags residue item 4.

**The decisive question**

Would a change in alert payload requirements force edits on both sides of this boundary (Q2), or does the model at this reference only consume a parsed data representation (Q3)?

Observed: the two modules reference each other in both directions (constants and vocabulary, at the lines given), and the payload's output hash is shaped to the model's columns. The sampled line itself only instantiates the parser and exposes the result for attribute reads.

**Tier and ISI effect:** T2. ISI stays 0.50 (10/20) under either label. Accepting the rulebook moves one site from model to functional (model 7 to 6, functional 3 to 4).

---

## keycloak

Pinned SHA `33695405ea86a5741dbe07f406b10a02aacb5a4b`. Current ISI 0.45 (contract 9, model 11, functional 0, intrusive 0).

### S7 [federation -> server-spi], T1

- **Reference:** `federation/ldap/src/main/java/org/keycloak/storage/ldap/mappers/membership/role/RoleMapperConfig.java:24` (import), thrown at line 65
- **Target definition:** `server-spi/src/main/java/org/keycloak/models/ModelException.java:25`
- **Labels:** first pass model; rulebook contract (Q4 NO branch; pp. 134, 143; degree p. 139)

**What the code does**

- `getRolesDn()` (lines 62 to 68) reads the `roles.dn` value from the mapper's configuration and, if it is null, throws `new ModelException(...)` with one fixed English message string. Otherwise it returns the string.
- Passed to the upstream type: one `String`. Nothing is returned; the unchecked exception propagates to whoever called the mapper.
- `ModelException` is a 57-line `RuntimeException` subclass with an optional `Object[] parameters` and one helper (`isCausedBy`). It has no domain fields. It is the base class of several more specific exceptions in the same module (for example `ModelDuplicateException`, `ModelValidationException`, `ModelIllegalStateException`).
- Server code handles the type specifically: `services/src/main/java/org/keycloak/services/error/KeycloakErrorHandler.java:84` puts the message into the error response when the cause is a `ModelException`, and `services/src/main/java/org/keycloak/services/ErrorResponse.java:57` treats `getMessage()` as a message key to localize with `getParameters()`.
- The LDAP federation main sources construct `ModelException` 50 times and catch it at five places (for example `federation/ldap/src/main/java/org/keycloak/storage/ldap/LDAPStorageProvider.java:905`).

**Strongest case for the first pass (model)**

Model coupling is the same model used by multiple modules (p. 128). The type sits in the upstream's model package, is the root of the upstream's model-failure hierarchy, and is used by the upstream to implement its own behavior, so it is not an integration-specific model under the p. 134 test. The downstream also depends on what the upstream does with the type: the thrown message can surface in a client response or be looked up as a localization key, which is agreement on meaning, not just on a name (pp. 131 to 132). The first-pass rule in `data/raw/keycloak/isi-sample.md` names this type explicitly as a shared domain-model abstraction and draws the line on the role of the type.

**Strongest case for the rulebook label (contract)**

Strength follows the knowledge that crosses the boundary, not the package a type lives in (pp. 121, 143). Q3 asks whether the type reflects how the upstream models the business (pp. 128, 133); an exception with a message string reflects no business structure, so Q3 fails. The site then falls to the Q4 NO branch: a plain call passing primitive data, the data-coupling analog (pp. 134, 143), at connascence of name (p. 139). The rulebook's section 4 convention lists a generic error type among domain-free helpers. The rulebook flags residue item 6.

**The decisive question**

Does `ModelException` reflect how the upstream models the business domain (Q3), or is it a generic error type that carries a string (Q4 NO branch)?

Observed: the class body holds no domain structure. At this site the consumer uses one constructor with one string. Upstream handling keys on the type and gives the message string two possible meanings (literal text or localization key); the string passed here is literal English text.

**Tier and ISI effect:** T1. Keep first pass: ISI 0.45 (9/20). Accept rulebook: ISI 0.50 (10/20).

---

## magento2

Pinned SHA `515d3dd3f21d961885d965a4dbea36c818ef0779`. Current ISI 0.50 (contract 10, model 5, functional 2, intrusive 3).

### S3 [Magento_EncryptionKey -> Magento_Config], T2

- **Reference:** `app/code/Magento/EncryptionKey/Model/ResourceModel/Key/Change.php:10` (import), constructor injection at line 86, call at lines 163 to 166
- **Target definition:** `app/code/Magento/Config/Model/Config/Structure.php:47` (class, annotated `@api`); method `getFieldPathsByAttribute` at line 283
- **Labels:** first pass functional; rulebook model (Q3; pp. 126, 128, 131 to 132, 133)

**What the code does**

- `_reEncryptSystemConfigurationValues()` (lines 158 to 186) asks Config's `Structure` for the paths of every configuration field whose `backend_model` attribute equals the class name of Config's `Encrypted` backend. Passed: the attribute-name string `'backend_model'` and a class-name string. Returned: an array of path strings.
- It then selects the rows with those paths from table `core_config_data` and rewrites each value as `encrypt(decrypt(value))` using an encryptor that has been given the new key.
- The caller must know that configuration fields carry a `backend_model` attribute, that the `Encrypted` backend marks the encrypted ones, that the returned paths match the `path` column of `core_config_data`, and that stored values were produced by the framework encryptor. Config's `Encrypted::beforeSave` encrypts with that same encryptor interface (`app/code/Magento/Config/Model/Config/Backend/Encrypted.php:89` to `:97`).
- `core_config_data` is declared by the Config module (`app/code/Magento/Config/etc/db_schema.xml`); the consumer binds its resource model to that table (line 107) and updates it directly (lines 170 to 184).
- The class documentation states that the operation must run in one transaction, and `changeEncryptionKey` wraps both re-encryption steps and the key write between begin and commit (lines 138 to 148). The class is marked deprecated in favor of a newer re-encryption mechanism. The dependency is declared (`app/code/Magento/EncryptionKey/composer.json:11`).

**Strongest case for the first pass (functional)**

Q2 asks whether a change in shared business logic forces coordinated change in both modules (pp. 126, 128). The rule "which configuration values are stored encrypted, and how" is applied by Config on save and reversed and reapplied here on key change, against the same table. The evidence catalog lists two modules that read and write the same table and must enforce the same rules as functional (p. 128, Fig. 7.6), and work that must commit or roll back as one unit as the transactional degree (pp. 125 to 126). If Config changed how encrypted values are marked or stored, this routine would have to change with it. The first-pass rubric in `data/raw/magento2/isi-sample.md` classifies invoking another module's business logic implementation as functional.

**Strongest case for the rulebook label (model)**

Functional coupling has no upstream or downstream direction (p. 126); this dependency is one-way, and the consumer implements none of Config's rules, so Q2 fails, and calling an upstream method is not behavior sharing (p. 133). Q3 fires: `Structure` is Config's internal model of the configuration tree, annotated `@api` so Q1 is no, and the consumer navigates it with a magic attribute string whose meaning both sides must agree on, static connascence of meaning (pp. 131 to 132). The rulebook notes that the first-pass rubric is broader than the book's functional level and flags residue item 4.

**The decisive question**

Is the site judged on the `Structure` query alone, or on the re-encryption routine that the query serves; put differently, does the consumer share with Config a rule that must change together (Q2), or only read Config's structure model (Q3)?

Observed: the sampled call is a read-only query that takes two strings and returns strings. The method it sits in reads and writes Config's table and reverses and reapplies the encryption that Config's `Encrypted` backend applies on save, inside a transaction opened by the calling method.

**Tier and ISI effect:** T2. ISI stays 0.50 (10/20) under either label. Accepting the rulebook moves one site from functional to model (functional 2 to 1, model 5 to 6).

### S6 [Magento_Customer -> Magento_Newsletter], T2

- **Reference:** `app/code/Magento/Customer/Controller/Adminhtml/Index/Cart.php:37` (import), constructor parameter at line 107, forwarded to the parent constructor at line 136
- **Target definition:** the framework-generated factory for `Magento\Newsletter\Model\Subscriber` (`app/code/Magento/Newsletter/Model/Subscriber.php:54`, annotated `@api`); no `SubscriberFactory.php` exists in source. The parent that stores the factory is `app/code/Magento/Customer/Controller/Adminhtml/Index.php:210` and `:235`
- **Labels:** first pass functional; rulebook model (Q3; pp. 126, 128 to 129, 133)

**What the code does**

- The controller's constructor takes 27 dependencies and forwards 25 of them, the subscriber factory included, to the parent controller's constructor (lines 100 to 158).
- The controller's `execute()` (lines 165 to 195) removes one item from a customer's quote and renders the cart grid layout. It does not use the subscriber factory.
- The parent class assigns the factory to a protected property (`Index.php:235`) and calls no method on it. A search of the Customer module for a method call on the factory finds none under `Controller/Adminhtml/`; the calls are in three block classes (`Block/Account/Dashboard.php:234`, `Block/Account/Dashboard/Info.php:153`, `Block/Adminhtml/Edit/Tab/Newsletter.php:342` and `:420`).
- If invoked, the factory's `create()` returns the concrete `Subscriber` model, which exposes both state accessors and operations (`subscribe`, `unsubscribe`, `confirm`, `loadByCustomer`, and others). The Newsletter module has no `Api` directory.
- The first-pass snippet note for this site (lines 77 to 107 of the file) describes the controller as triggering Newsletter subscription behavior through the concrete model. The dependency is declared (`app/code/Magento/Customer/composer.json:19`).

**Strongest case for the first pass (functional)**

The first-pass rubric classifies factories used to trigger behavior as functional, and the target here is the factory of a behavior-bearing model whose operations enact Newsletter's subscription rules; the rulebook's border puts shared behavior on the functional side (p. 133). Customer and Newsletter functionality are interrelated around a customer's subscription state (p. 125), the Customer module does drive the subscriber model elsewhere, and the controller hierarchy carries the factory so that controllers in it can act on subscriptions.

**Strongest case for the rulebook label (model)**

Q2 fails: the coupling is directional, the subscription rules live wholly inside Newsletter and are not duplicated in Customer, and none of the three functional degrees (sequential, transactional, symmetric) is evidenced (pp. 125 to 127). Q1 is no because the factory targets an `@api` model, an acknowledged path (pp. 123 to 124). Q3 fires: the consumer binds to Newsletter's concrete model type through its factory, knowledge of the upstream's internal domain model shape and not of a contract (pp. 128 to 129, 133), at connascence of type. The first-pass rubric's own definition of model includes concrete classes used as parameters and inheritance scaffolding. The rulebook flags residue item 4.

**The decisive question**

What does the referencing file do with the factory: does it invoke Newsletter behavior through it, or only name the type?

Observed: in this file the factory appears in one import, one constructor parameter, and one argument to the parent constructor. Neither this file nor its parent class calls a method on it.

**Tier and ISI effect:** T2. ISI stays 0.50 (10/20) under either label. Accepting the rulebook moves one site from functional to model (functional 2 to 1, model 5 to 6).
