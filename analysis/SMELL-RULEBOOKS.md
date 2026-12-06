# Smell Study: Gate Procedure and Label Rulebooks

Written on 2026-12-05, before any smell detector produced a number and before any
item was labeled. Companion to `analysis/SMELL-STUDY-PLAN.md`. Changes after the
first label or the first gate value are numbered amendments at the end of this
file.

## Part 1. Eligibility gate procedure

The gate decides, per repository and smell, whether a detection has a defensible
denominator. It reads structure only: file locations, schema declarations, and
frozen values. It never reads a smell intensity.

Common rules:

- Checkout: the SHA pinned in `data/repos.csv`. The clone is read, never changed.
- Module assignment: `data/module-maps/<repo>.json`, first matching glob in listed
  order, `exclude` globs applied first, as in `scripts/git_cci.py`. Amended:
  see Amendment 1.
- Output per repository: `data/raw/<repo>/smells/gate.json`, produced by a
  script under `scripts/`, with every command appended to
  `data/raw/<repo>/commands.sh`.
- Aggregation: `scripts/smells_gate.py` writes
  `data/derived/smells_eligibility.csv`.

### G-1 Map coverage (every smell)

Value: `module_map_coverage` from the frozen `metrics.json`. Passes above 0.17.
Otherwise `metric-degenerate`.

### G-2 Public surface (BE1, SC2, EV2, EV3)

Passes where `api_boundary_ratio` is computable in the frozen
`study_b_long.csv`. Otherwise `no-public-surface-convention`.

### G-3 Table ownership (DC1, DC3, DC4, DC5, EV1)

1. **Relational schema.** The repository has a relational schema if it declares
   at least one relational table for application state, through a schema dump, a
   DDL or migration file, or an object-relational mapping. Search, index, cache,
   and document stores are not relational schemas. If none exists, the gate fails
   with `no-table-ownership-map` and `relational_schema` is false.
2. **Table list.** The set of tables at the pinned SHA, from the first source
   that exists, in this order: a schema dump kept in the repository; the mapping
   declarations (entities, models, schemas); the migrations replayed by name
   (create, rename, drop). Framework bookkeeping tables (migration history,
   sessions kept by the framework, job-queue internals of a third-party library)
   are excluded and listed.
3. **Owner.** A table belongs to the module that contains the file declaring its
   model, entity, or schema class (Amendment 3 covers a table reached through a
   resource class). A table with no such class (for example a pure
   join table) is `no-model`. A class in the residual module gives `residual`. A
   class in a file that no module glob matches gives `unmapped`.
4. **Values.** `tables_total`, `owned_named`, `residual`, `no_model`, `unmapped`,
   `owned_share` = `owned_named` / `tables_total`, and `owning_modules`, the
   number of distinct named modules that own at least one table.
5. **Pass.** `owned_share` is at least 0.5 and `owning_modules` is at least 2.
   A schema with fewer than two owning modules cannot show a cross-owner link, so
   it fails with `metric-degenerate`. A share below 0.5 fails with
   `no-table-ownership-map`.
6. On a repository whose frozen graph was sampled, the table list is still the
   full schema. Ownership needs only file locations.

### G-4 Application shell (BE4)

The application shell is first-party, non-test code at the pinned SHA that
assembles the modules into a running application and sits outside every named
module. It is looked for only at the locations the framework or build
designates for assembly:

| Ecosystem | Shell locations |
|---|---|
| Rails | `config/application.rb`, `config/routes.rb` and `config/routes/`, `config/initializers/`, `config/environments/`, and the same files of a host or dummy application kept outside test directories |
| Django and other Python | the settings module or package, the root URL configuration, `wsgi.py`, `asgi.py`, `manage.py`, and a top-level application factory |
| Laravel and Symfony | `bootstrap/`, `app/Providers/`, `routes/`, `src/Kernel.php`, `config/` files in PHP, `public/index.php` |
| Node and TypeScript | the server entry file and root application module of each deployable (`main.ts`, `server.ts`, `app.module.ts`, `index.ts` of the backend package), and a root router file |
| JVM | the class that holds the application entry point or bootstrap, and root configuration classes outside module packages |
| .NET | the host project: `Program.cs`, `Startup.cs`, and its extension classes |
| Elixir | `application.ex`, the endpoint, the root router, and `config/*.exs` |

Values: the matched paths, the number of shell code files, and their lines of
code. A file inside a named module is not shell. A file inside the residual
module counts as shell only when it is at one of the locations above. Amended:
see Amendment 2.

Pass: at least one shell code file exists in the repository. A repository that
ships only modules or a library, with the host application left to the adopter,
fails with `no-composition-root`.

### G-5 Call resolution (SC3, DC2)

This gate measures the entry-point instrument (I4) and is computed when that
instrument has passed calibration, before any SC3 or DC2 value is inspected. The
sample is 100 call sites drawn with the study seed from entry-point handler units
in named modules. A site is a call expression whose callee is not defined in the
same file. A site resolves when the script assigns the callee's defining file to
a named module, to the residual, or to a third-party or standard library.
Passes at 70 resolved sites or more. Otherwise `tooling-failed`. A repository
with fewer than 100 such sites uses all of them and the same 0.7 share.

### G-6 Preconditions of the prospective test (A3)

Computed from history and structure only, with no detector output:

- `t0_sha`: the last commit on the first-parent history of the pinned SHA dated
  at least 12 months before the pinned commit date.
- `history_24mo`: the first-parent history reaches back at least 24 months from
  the pinned commit date.
- `coverage_pin` and `coverage_t0`: files in named modules over files in any
  module, under the frozen map and its exclusions, on the file lists of the two
  trees. The same computation is used at both points so the comparison is like
  for like. Passes when the absolute difference is at most 0.10.
- `linked_named_pairs`: unordered pairs of named modules joined by at least one
  edge of the frozen graph. Fewer than 20 means the repository cannot reach 10
  exposed and 10 unexposed pairs and is marked as unable to enter A3.

The recomputed coverage is a stability check. It can differ from the frozen
`module_map_coverage`, which was computed on a per-repository basis recorded in
each module map. Where a map names a residual module without globs, the residual
is every other non-excluded file whose extension occurs in a named module at the
pinned SHA (`coverage_basis` = `extension-scope`).

A repository enters the prospective test structurally (`a3_structural`) when it
passes G-1 and all three conditions above. When the local clone is shallow, the
history values are recorded as unknown, not as false, until the history is
fetched.

Exposure counts are not part of the gate. They exist only after the detectors
run at T0.

## Part 2. Label rulebooks

Common rules for every label:

- A rater sees the logged snippet, its file path, and the module names involved.
  A rater does not see the repository group, the enforcement arm, any smell
  value, or the other rater's label.
- Every rulebook has a third label, `unclear`. An `unclear` item is never in a
  numerator. Its share is reported.
- Decision rules are applied in the listed order. The first rule that fits
  decides.
- Each label is recorded with one sentence of reason.
- Two LLM raters label every item. The author adjudicates as described in the
  plan. A rulebook change after the first label is an amendment, and items
  labeled under the earlier text are relabeled.

### R-BE3 Shared Utility Creep

Unit: one exported symbol (class, function, constant, type) of a named shared
module, shown with its declaration, its first 40 lines of body, and the list of
modules that reference it.

Labels: `domain-specific`, `domain-neutral`, `unclear`.

1. The name or body refers to a business entity, business term, or business
   process of this product (an order, an invoice, a course, a subscription, a
   patient): `domain-specific`.
2. The body encodes a business policy: a price or tax calculation, an
   eligibility or permission decision over a business entity, a state
   transition, a validation of business data: `domain-specific`.
3. The symbol would work unchanged in an unrelated product: string, date,
   collection, and number helpers; logging; configuration access; HTTP, cache,
   queue, and storage clients; generic base classes; error types with no
   business noun; generic validation primitives: `domain-neutral`.
4. Framework extension points with no business noun (a base controller, a
   generic serializer, a middleware): `domain-neutral`.
5. Otherwise `unclear`.

A user, account, or tenant concept used only for authentication, authorization
plumbing, or multi-tenancy is `domain-neutral`. The same concept with product
rules attached (plan limits, roles specific to the product) is
`domain-specific`.

### R-BE4 App Logic Leakage

Unit: one function, method, or top-level block in an application-shell file
(gate G-4) that contains at least one branch or loop.

Labels: `domain-logic`, `assembly`, `unclear`.

1. The branch selects wiring by environment, feature flag, configuration value,
   or platform; registers or orders modules, routes, middleware, providers, or
   handlers; or installs error handling, logging, or instrumentation:
   `assembly`.
2. The unit decides a business outcome: it computes a business value, checks a
   permission over a business entity, changes the state of a business entity,
   validates business data, or reads or writes a business table: `domain-logic`.
3. The unit transforms or filters business entities for presentation or
   transport: `domain-logic`.
4. Otherwise `unclear`.

Route constraints that only match formats or identifiers are `assembly`. A
route constraint or middleware that checks a business rule is `domain-logic`.

### R-SC5 Duplicated Domain Rule

Unit: one clone pair reported by the clone index whose two sides are in
different named modules, shown as both fragments with paths. Clone settings are
fixed here: a fragment is at least 50 tokens and at least 6 lines; identifiers
and literals are compared as written.

Labels: `domain-rule`, `boilerplate`, `unclear`.

1. Either side is generated, vendored, a test, a fixture, a migration, or a
   configuration or translation file: `boilerplate`.
2. Both sides are framework scaffolding: imports, dependency registration,
   constructor plumbing, create-read-update-delete handlers with no condition on
   business data, field lists of serializers or transfer objects, interface
   layout: `boilerplate`.
3. Both sides decide or compute the same business fact: a validation of a
   business value, a calculation, an eligibility or permission decision, a state
   transition, a formatting rule with business meaning (how an order number or
   a price is rendered): `domain-rule`.
4. Both sides are the same technical helper with no business noun (retry,
   pagination, parsing): `boilerplate`. It is reported separately as a
   candidate for a shared module, not as this smell.
5. Otherwise `unclear`.

### R-DC3 Second-owner write in a transaction

Unit: one transactional scope flagged for writing tables of two or more owners,
shown with the scope body and the write sites.

Labels: `entangled`, `record-keeping`, `unclear`.

1. Every write to a table of another owner is to an outbox, event, audit,
   activity-log, or search-index table: `record-keeping`.
2. At least one write to a table of another owner changes that owner's business
   data: `entangled`.
3. Otherwise `unclear`.

Only `entangled` scopes are in the DC3 numerator. `record-keeping` scopes are
reported alongside.

### R-EV1 Field exclusion list (no rater)

EV1 is computed by script. A contract field matches a column when the
normalized names are equal (lowercase, with underscores and hyphens removed)
and the coarse types agree (string, integer, decimal, boolean, date or time,
structured, binary). A field with no declared type is matched by name only and
counted in a separate column.

The following are removed from both the numerator and the denominator before
matching, by normalized name:

- identifiers: `id`, `uuid`, `guid`, `ulid`, and any name ending in `id`,
  `ids`, `uuid`, or `key` when the column is a primary or foreign key;
- audit timestamps: `createdat`, `updatedat`, `deletedat`, `modifiedat`,
  `createdon`, `updatedon`, `modifiedon`, `created`, `updated`, `modified`,
  `insertedat`;
- discriminators: `status`, `state`, `type`, `kind`, and any name ending in
  `type` that pairs with a polymorphic identifier;
- concurrency and versioning: `version`, `lockversion`, `rowversion`, `etag`,
  `revision`;
- ordering: `position`, `sortorder`, `ordinal`.

A contract with fewer than three remaining fields is not scored.

## Amendments

All four amendments are dated 2026-12-05. They were made after the first gate
values were computed and before any smell detector produced a number. The gate
was recomputed for all 30 repositories under the amended text.

### Amendment 1. Module assignment uses the matcher of the frozen map

The common rule fixed one matcher for every repository: exclude globs, then the
first `fnmatch` glob in listed order. Three frozen maps were measured with
another matcher, recorded in their module-map log and graph script, and the
generic matcher does not reproduce them:

| Repository | Matcher of the frozen map | Source |
|---|---|---|
| datatracker | path-aware globs: `*` stays inside one path segment, `**/` spans zero or more directories; first match in listed order | `scripts/datatracker_graph.py` |
| wagtail | exclude globs, then the longest matching glob | `scripts/wagtail_graph.py` |
| gitlabhq | first path segment under `app/<layer>/` or `lib/`, matched against the registry of bounded contexts | `scripts/gitlabhq_graph.py` |

Module assignment is now `frozen_matcher` in `scripts/smells_gate.py`: the
matcher above for these three, the generic matcher for every other repository.
Check: the generic and the path-aware reading were compared file by file on
all 30 pinned trees. They assign the same module to every file on 23
repositories. On three more (koel, ofbiz-framework, posthog) they differ only
on files that are in no named module under either reading. On kibana they
differ on 255 files that only the generic reading excludes; kibana has no relational schema
and the difference moves no gate value. The remaining three are the table
above. Effect on the gate: datatracker passes table ownership (196 of 245
tables in 21 modules; before, every model file fell in the residual), wagtail
passes it (41 of 44 tables in 11 modules; before, one module), gitlabhq is
unchanged (270 of 1417).

### Amendment 2. A file at a designated location is shell wherever it sits

The sentence "A file inside a named module is not shell" is withdrawn. A
non-test code file at a location of the G-4 table is shell whether it sits in a
named module, in the residual, or in no module. Its module is recorded in
`app_shell.note`. Files under paths that the frozen map excludes as examples or
development-only hosts stay uncounted. Reason: where the map has no residual,
the bootstrap of a runnable application is necessarily inside a named module,
and the withdrawn sentence failed runnable applications with a code that
describes a library.

One row is added to the location table:

| Ecosystem | Shell locations |
|---|---|
| Magento | `app/bootstrap.php`, `app/autoload.php`, `app/etc/*.php`, the entry points under `pub/`, `setup/index.php` |

Effect on the gate: backstage, documenso, elasticsearch, keycloak, magento2,
n8n, strapi, and vendure now have a shell. solidus, spree, and wagtail ship no
host application and still fail with `no-composition-root`. The shell of
kibana grows from 4 to 7 files and the shell of posthog from 1 to 43 (its
settings package), which changes the denominator of BE4 for those two.

### Amendment 3. A resource class counts as the declaring class

Where a table has no entity class of its own and is reached through a resource
class that names it as its main table, the table belongs to the module of the
model class bound to that resource class, or to the module of the resource
class when no model class is bound. This is the reading already applied to
magento2 (owned share 0.5392). Without the second clause its share is 0.470 and
it fails. No value changes.

### Amendment 4. Passes reported with a flag

Four repositories pass table ownership on ground that a reader may contest.
They stay eligible, and every table or model that uses the data-coupling smells
(DC1, DC3, DC4, DC5, EV1) is reported with and without them:

- magento2: 0.5392 under Amendment 3, 0.470 without its second clause.
- spree: two owning modules, and the second one owns one table.
- orchardcore: the tables are index projections of a document store.
- plausible: the table list comes from structure dumps older than the
  migrations at the pinned SHA. Read from the mapping declarations, the share
  is 0.94 with 15 owning modules.
