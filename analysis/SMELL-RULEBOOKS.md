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
   that exists (Amendment 6 fixes three readings), in this order: a schema dump kept in the repository; the mapping
   declarations (entities, models, schemas); the migrations replayed by name
   (create, rename, drop). Framework bookkeeping tables (migration history,
   sessions kept by the framework, job-queue internals of a third-party library)
   are excluded and listed.
3. **Owner.** A table belongs to the module that contains the file declaring its
   model, entity, or schema class (Amendment 3 covers a table reached through a
   resource class; Amendment 5 covers a class outside every named module that
   is bound by a mapping declaration inside one). A table with no such class (for example a pure
   join table) is `no-model`. A class in the residual module gives `residual`. A
   class in a file that no module glob matches gives `unmapped`.
4. **Values.** `tables_total`, `owned_named`, `residual`, `no_model`, `unmapped`,
   `owned_share` = `owned_named` / `tables_total`, and `owning_modules`, the
   number of distinct named modules that own at least one table.
5. **Pass.** (Amendment 7 lifts the two-owner condition for EV1; Amendment 8
   replaces step 3 with an ownership chain.) `owned_share` is at least 0.5 and `owning_modules` is at least 2.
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

Amendments 1 to 4 are dated 2026-12-05 and Amendments 5 to 8 are dated
2026-12-06. All were made after the first gate values were computed and before
any smell detector produced a number. Part 3, the detector definitions, follows
the amendments.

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

### Amendment 5. A mapping declaration inside a module owns the table (2026-12-06)

Dated 2026-12-06, after the gate was run on the group D calibration references
(`analysis/CALIBRATION.md`) and before any smell detector produced a number.

Where the entity class of a table sits outside every named module, and a
separate object-relational mapping declaration that binds the table to that
class sits inside a named module, the table belongs to the module of the
mapping declaration. The row records `owner_basis: mapping-declaration` and the
entity class file. A mapping declaration here is a declaration that names the
table and its class: an entity type configuration or a table call in the
persistence context of a module, or a mapping file. A schema file that declares
tables without binding a class is not one (the declarative schema files of
magento2 stay under Amendment 3). A table with no class at all stays
`no-model`.

Reason. The gate failed the canonical modular reference,
`modular-monolith-with-ddd`: 17 of 44 tables owned (0.3864). Nine of its tables
(the outbox and internal-command tables, one copy per module) are bound by a
mapping class inside the module to one shared entity class outside every
module. The rule as written saw the shared class and not the binding. This is
an instrument fault, and it would undercount the same pattern in the corpus.

Effect, after re-running the whole gate (30 corpus repositories and every
reference state):

- `modular-monolith-with-ddd`: 26 of 44 (0.5909), five owning modules; passes.
  The 18 tables with no class (event-sourced tables and tables read through SQL
  text) stay `no-model`.
- `dotnet-starter-kit`: 45 of 45 (before: 42 of 45).
- Corpus: no value changes. The rule can apply only where a reader separates
  the mapping declaration from the class. In the corpus that is sylius (mapping
  files), where no table has a class outside a named module. Both derived
  eligibility tables are byte-identical.

### Amendment 6. Three readings of the table list (2026-12-06)

Fixed by the same reference run; no corpus value changes.

- **Several schema dumps.** Where a repository keeps more than one schema dump
  (one per database), the table list is their union. In the corpus only
  gitlabhq keeps more than one dump file; its extra files are links to the
  primary dump or its historical baseline, as its adapter already records.
- **Model snapshots.** A model snapshot that an object-relational mapper writes
  next to its migrations is part of the migrations (third source), not a schema
  dump.
- **A project of table scripts.** A database project that keeps one table
  creation script per table, in its declared state, is a schema dump.

### Amendment 7. SC4 and EV1 eligibility corrected (2026-12-06)

Two errors in how the gates were applied, found by review. Both read values
that already existed; no new measurement.

- **G-7 God-module rule (SC4).** SC4 applies the frozen `god_modules` rule. A
  repository where that frozen value is `n/c` fails SC4 with the frozen reason
  code. This removes home-assistant, magento2, orchardcore, solidus, spree, and
  vendure (all `metric-degenerate`). SC4: 27 eligible before, 21 after.
- **EV1 needs one owner.** EV1 compares a contract with the columns of the
  model of its own module, so the two-owner condition of G-3 step 5 does not
  apply to it. This adds documenso, home-assistant, keycloak, and vendure.
  EV1: 13 before, 17 after.

### Amendment 8. Table ownership is a chain of three steps (2026-12-06)

Written on 2026-12-06 and not yet run. The gate is re-run on the 30 corpus
repositories and every reference state after the plan version that carries
this amendment is deposited.

G-3 step 3 is replaced. A table belongs to the first named module found in
this order. The step that decided is recorded per table in `owner_basis`.

1. `entity-class`: the module that contains the file declaring the table's
   model, entity, or schema class, or its resource class as in Amendment 3.
2. `mapping-declaration`: the module that contains a declaration binding the
   table to a class, as in Amendment 5.
3. `schema-declaration`: the module that contains the file declaring the table
   itself, taken from the first of these that exists: a declarative schema
   file; the migration or script that creates the table (the creating one, not
   a later alteration); or, where the database places tables in named schemas
   and exactly one named module has the schema's name compared in lowercase
   with separators removed, that module.

A step is skipped when it finds no file or finds one outside every named
module. A table that no step assigns keeps the status of the earliest step
that found a file (`residual` or `unmapped`), or `no-model` when none did.

- **Readings.** The narrow reading is steps 1 and 2. The full reading is all
  three. `owned_share` and `owning_modules` are recorded under both. The gate
  is decided on the full reading.
- **Conflict.** Where a later step would name a different named module than
  the step that decided, the table is counted in `owner_conflicts` and listed.
  The earlier step stands.
- **Dominant owner.** A named module that owns more than half of the owned
  tables under the full reading is recorded as `dominant_owner`.
- Amendments 3 and 5 remain as the definitions of steps 1 and 2. The flag of
  Amendment 4 on magento2 is replaced by the narrow and full values.

Reason. The class-based rule ignored where a table is declared. On magento2
every table sits in the schema file of a module, and 179 of 332 counted. On
the canonical reference every table sits in a per-module database schema, and
18 of 44 stayed unowned. The unowned tables are the ones reached through SQL
text, which are the targets the raw SQL arm of DC1 and DC5 needs.

### Amendment 9. Readings of the ownership chain fixed after its first run (2026-12-07)

Written after the first run of Amendment 8 on the references and the corpus
(commit `b32eae9`) and before any data-family detector output. The first run
was done per ecosystem and the same sentences were read in different ways. One
reading failed on the canonical reference. The readings below are now the
rule, and every gate script is re-run under them, references first.

1. **Sources of step 3 are tried in order.** A source that finds no file, or
   finds a file outside every named module, is passed over and the next source
   is tried. The first run read "the first of these that exists" as stopping
   at the first source with a file. On the canonical reference every table has
   a creation script outside every module, so the per-module database schema
   was never consulted and the 18 tables the amendment was written for stayed
   without an owner. This is the instrument fault of the first run.
2. **A link table declared by an association.** A table with no class of its
   own that exists because of an association or collection declaration (a
   many-to-many join table, a collection or secondary table, a derived
   translation or component table) has that declaration's file as its
   declarative schema file. It is the first source of step 3. The first run
   applied this in one ecosystem and not in the others.
3. **A schema dump is not a declarative schema file.** A dump is generated
   output. A declarative schema file is one a developer writes and the
   framework turns into tables.
4. **The creating migration** is the first one that creates the table since
   its last drop, followed through renames. Where a script does not replay
   renames, its output says so.
5. **Files the frozen map excludes** are outside every named module, as for
   any other file. Where a map excludes its migration directories, step 3
   finds no module through a migration there.
6. **Status of a table without an owner** stays as Amendment 8 words it: the
   status of the earliest step that found a file.

### Amendment 10. Readings made while building the data-ownership instrument (2026-12-13)

Written after the nine data-layer extractors passed calibration and ran on the
corpus, and before the write-up. The extractors were built per data layer. The
readings below were made on references, on synthetic tests, or from the syntax
of a data layer, and none after a corpus rate was seen. They apply to every
row of the I5 table. Each extractor lists its own readings in the `caveats` of
its output.

1. **A row for knex.** Plain knex was missing from the I5 table (backstage).
   Foreign keys: `references(...).inTable(...)`, `references('t.c')`,
   `foreign(...)`, and `REFERENCES` in raw migration text, replayed over all
   migrations of a plugin. No association level. Query sites: a handle called
   with a table literal (`knex('t')`, `db('t')`, a transaction handle),
   `from`, `table`, and the join family. Write sites: the same call when its
   chain holds `insert`, `update`, `delete`, `del`, `truncate`, or
   `onConflict` with `merge`; `into`; `batchInsert`. Raw: the first argument
   of `raw` and of methods ending in `Raw`.
2. **A candidate site needs a data-layer receiver.** A listed method name on
   a receiver that is not a repository, manager, model, or connection by the
   resolution rules is no site and is not counted as unresolved.
3. **A table outside the table list.** A site that names a table or entity not
   in the gate's table list is not emitted. Two extractors count it as
   unresolved and the others count it apart; the count is in each output.
4. **One step of name binding inside the unit.** A name assigned once to a
   string literal or to a repository in the same unit is read as that literal
   or repository. An upper-case constant holding a table or entity name is
   read as the literal. This is wider than "a string literal passed to the
   call" and is applied everywhere.
5. **SQL text.** `FROM` and `JOIN` give query sites; `INTO`, `UPDATE`, and
   `DELETE FROM` give write sites. One site per call and table. Only the first
   table of a comma-separated list is read.
6. **`kind`.** `raw` is an SQL literal passed to an execution call. A query
   builder called with a table literal is `orm`.
7. **Level of a link.** `fk` where a kept schema, dump, snapshot, or migration
   declares the constraint; where a mapper is documented to generate the
   constraint and no schema is kept, the row of the data layer decides
   (Doctrine and TypeORM: `fk` unless disabled). Through associations link
   the two entity tables and are `association-only`.
8. **Unresolved counts** cover sites in named modules only.
9. **One hop** is implemented for write sites in two extractors (ActiveRecord,
   TypeORM and MikroORM) and not in the others. DC5 is lexical elsewhere.
10. **Write lists are literal.** Forms that a row does not list are not write
    sites even where they write (`destroy!` in ActiveRecord, repository `add`
    in Doctrine, entity-auto services in OFBiz, async variants are the
    exception and are read as their listed form). The affected calls are
    counted in the outputs. DC5 is an under-approximation for this reason.
11. **Seed, fixture, and sample-data code inside a named module is read.** It
    is not test code under the frozen map. Where one such file dominates the
    counts, the write-up reports the value with and without it.
12. **A table name declared in several schemas of one repository** is keyed by
    its schema; a link that names such a table is dropped and counted.

### Amendment 11. Readings of the symbol graph fixed after its first run (2026-12-13)

Written after the five symbol-graph scripts ran on the corpus and before the
write-up. They were built per ecosystem and read three sentences of the I2
section differently. The uniform values are computed by
`scripts/smells_symbols.py` from the recorded counts; no repository was
parsed again.

1. **A reference is one pair of referencing file and symbol.** Three readers
   counted pairs, one counted bound names per statement, and one counted every
   occurrence of the name. The value of record uses pairs; the occurrence
   counts stay in the note.
2. **Re-exports are followed to the declaration.** The I2 section says one
   level. On repositories that chain entry files, one level leaves most
   references unresolved (75 percent in backstage, 59 percent in the kibana
   frame), which is a reader that does not read. One script had applied one
   level and the other the whole chain. The value of record follows the
   chain. The one-level values are kept in the note where they were computed
   (documenso, ghost, backstage, kibana). This changes a registered rule after
   values existed; the reason is the unresolved share, and both readings are
   published.
3. **kibana is assigned by the rule of its frozen graph**, the deepest module
   directory, as in Amendment 1. The generic matcher gives the files of 256
   nested modules to one enclosing module.
4. **`sampled`.** Where `metrics.json` marks a repository as sampled but the
   frozen graph and ratio cover every module (elasticsearch, magento2,
   backstage), the symbol graph covers every module. kibana uses its frozen
   frame of 20 modules.
5. **A symbol** is a public top-level declaration; where a language has no
   re-export, the rule on re-exports does not apply. Imports that bind a name
   never used in code count as a reference in the JVM and TypeScript readers
   and not in the PHP reader, where the alternative is recorded in the output.
6. One reader was changed after a corpus run because of an unresolved count
   (PHP, namespace rule). BE1 and EV3 were identical before and after.

## Part 3. Detector definitions

No detector runs before its section here is committed. A change after a
detector's first corpus run is a numbered amendment.

### Common terms

- **Unit.** A function, method, or top-level block.
- **Module of a site.** The module of the file that contains it, by the frozen
  matcher (Amendment 1). Sites in the residual, in tests, in generated or
  vendored code, and in migrations are not counted.
- **Resolution.** A site resolves when the script can name its table from the
  text of the unit alone, by one of: a class or entity name written at the
  site; a receiver whose type is declared in the same unit or as a typed
  property or constructor parameter of the same class; a repository or manager
  class bound to one entity by its declaration; a table name inside a string
  literal. No data flow is followed beyond that. A site that does not resolve
  is `unresolved`, is in no numerator, and its share is reported per repository.
- **Raw SQL literal.** A string literal passed to an execution call of the
  data layer. Table names are the identifiers after `FROM`, `JOIN`, `INTO`,
  `UPDATE`, and `DELETE FROM`, matched against the table list, with quoting and
  a configured prefix removed. A literal built by concatenation is read piece
  by piece; an interpolated table name is `unresolved`.
- **One hop.** The body of a unit plus the bodies of the units it calls
  directly, where the callee resolves by the same rules as a receiver.
- **Owner.** The owner of a table under Amendment 8. Every data-family value is
  computed under the narrow and the full reading.

### I5 by data layer

Each row lists the forms the script matches. A data layer that is not in the
table has no I5 and its repository is `n/c` (`tooling-failed`) for the data
family until a row is added by amendment.

| Data layer | Association (no constraint needed) | Database foreign key | Query site | Write site | Transaction scope |
|---|---|---|---|---|---|
| ActiveRecord | `belongs_to`, `has_one`, `has_many`, `has_and_belongs_to_many`; target from `class_name:` or the inflected name | `add_foreign_key`, `foreign_key: true` in the schema dump or migrations | a model constant followed by a finder or relation method (`where`, `find`, `find_by`, `joins`, `includes`, `pluck`, `exists?`, `count`, scopes are not followed) | `create`, `create!`, `update`, `update!`, `save`, `save!`, `destroy`, `delete`, `insert_all`, `upsert_all`, `update_all`, `delete_all`, `destroy_all`, `touch`, `increment!` on a model constant or a typed receiver | the block of `transaction`, `with_lock` |
| Django ORM | `ForeignKey`, `OneToOneField`, `ManyToManyField`; target from the class or the `"app.Model"` string | the same fields unless `db_constraint=False` | `Model.objects`, `Model._default_manager`, or a custom manager attribute, followed by any queryset method | `save`, `delete` on a typed instance; `create`, `bulk_create`, `bulk_update`, `update`, `delete`, `get_or_create`, `update_or_create` on a manager or queryset | `transaction.atomic` as decorator or context manager; every view when `ATOMIC_REQUESTS` is set, counted separately |
| Doctrine ORM | `many-to-one`, `one-to-many`, `one-to-one`, `many-to-many` in mapping files or attributes; a target that is an interface is resolved through the configured target-entity map | the same, as Doctrine generates the constraint; plus constraints in migrations | `getRepository(X::class)`, a repository class bound to X, `createQueryBuilder` in such a class, a DQL string naming X | `persist`, `remove` with a typed argument; DQL `UPDATE` and `DELETE` | `transactional`, `wrapInTransaction`, and the span from `beginTransaction` to `commit` inside one unit |
| Shopware data abstraction layer | `FkField`, `ManyToOneAssociationField`, `OneToManyAssociationField`, `OneToOneAssociationField`, `ManyToManyAssociationField` in an entity definition | constraints in migrations | `search`, `searchIds`, `aggregate` on a repository injected under an entity name; criteria associations are not followed | `create`, `update`, `upsert`, `delete` on such a repository | `transactional`, `RetryableTransaction::retryable`, `beginTransaction` to `commit` |
| Magento resource models | none declared; reported as not applicable | `constraint` of type foreign in declarative schema files | a collection or resource model bound to a table; `select()->from(...)` with `getTable` or `getTableName` | `save`, `delete` on a typed model; `insert`, `insertOnDuplicate`, `insertMultiple`, `update`, `delete` on the connection with a table argument | `beginTransaction` to `commit` on a connection or resource model; the transaction object of the framework |
| Doctrine DBAL and other SQL builders (any PHP row) | none | as above | `from`, `join` with a table literal; execution calls with a raw SQL literal | `insert`, `update`, `delete` with a table literal; raw SQL literal | as the row of the host layer |
| Eloquent | `belongsTo`, `hasOne`, `hasMany`, `belongsToMany`, `morphTo` and its family (counted, target unresolved) | `foreign`, `foreignId(...)->constrained` in migrations | a model class followed by a static or builder method; `DB::table('t')` | `create`, `update`, `save`, `delete`, `insert`, `upsert`, `updateOrCreate`, `firstOrCreate` | the closure of `DB::transaction`; `beginTransaction` to `commit` |
| TypeORM and MikroORM | `ManyToOne`, `OneToMany`, `OneToOne`, `ManyToMany` decorators; target from the arrow function or the string | the same unless the decorator disables the constraint; plus constraints in migrations | a repository bound to an entity (injected, `getRepository(X)`, a class extending the repository of X); `find*`, `count`, `createQueryBuilder`; `manager.find(X, ...)` | `save`, `insert`, `update`, `upsert`, `delete`, `remove`, `softDelete`, `persist`, `nativeInsert`, `nativeUpdate`, `nativeDelete` with a bound repository or an entity argument | the callback of `transaction` or `transactional`; `startTransaction` to `commitTransaction`; a transactional decorator |
| Strapi | attributes of `type: relation` with a `target` in a content-type schema | none declared; reported as not applicable | `strapi.db.query(uid)`, `strapi.entityService` and `strapi.documents(uid)` read methods; `strapi.query(uid)` | the create, update, delete, and publish methods of the same interfaces | the callback of `strapi.db.transaction` |
| JPA and Hibernate | `ManyToOne`, `OneToMany`, `OneToOne`, `ManyToMany` | the same unless the constraint mode is disabled; plus DDL files | a repository interface bound to an entity; `find`, `createQuery` with a JPQL string naming the entity; named queries | `persist`, `merge`, `remove` with a typed argument; `save`, `delete` on a bound repository; JPQL `UPDATE` and `DELETE` | a method or class annotated transactional; a transaction template callback |
| OFBiz entity engine | `relation` elements in entity model files | `relation` elements of type `one` that carry a foreign-key name | `EntityQuery...from("E")`, `delegator.find*("E", ...)`, `from("E")` in Groovy, `entity-one`, `entity-and`, `entity-condition` in XML actions | `delegator.create`, `store`, `remove*`, `makeValue("E")` followed by a store in the same unit; `create-value`, `store-value`, `remove-value` in XML | `TransactionUtil.begin` to `commit`; a service definition, which is transactional unless it says otherwise, counted separately as idiom |
| Entity Framework Core | navigation properties and `HasOne`, `HasMany`, `WithOne`, `WithMany` | the same as generated; migrations and snapshots | a `DbSet<X>` member access followed by a query operator; `Set<X>()` | `Add`, `AddRange`, `Update`, `Remove`, `RemoveRange`, `ExecuteUpdate`, `ExecuteDelete` on a `DbSet<X>` or with a typed argument | `BeginTransaction` to `Commit`; an execution-strategy callback; a unit-of-work call is one scope per handler, counted separately as idiom |
| YesSql index tables | none | none | `Query<T, TIndex>`, `QueryIndex<TIndex>` | the `Map` of an index provider for `TIndex` | a session scope, counted separately as idiom |
| Ecto | `belongs_to`, `has_one`, `has_many`, `many_to_many` | `references(:t)` in migrations, or constraints in the structure dump | `from x in Schema`, `from(x in "t")`, `Repo.get`, `get_by`, `all`, `one`, `exists?`, `aggregate` with a schema argument or a query built in the same unit | `Repo.insert`, `update`, `delete`, `insert_all`, `update_all`, `delete_all`, `insert_or_update` where the struct, changeset module, or schema is named in the same unit | the function of `Repo.transaction`; an `Ecto.Multi` pipeline run in the same unit |

Raw SQL literals are read in every row through the execution calls of that
layer (for example `execute`, `exec_query`, `find_by_sql`, `cursor.execute`,
`raw`, `executeStatement`, `fetchAllAssociative`, `query`, `Repo.query`,
`FromSqlRaw`, `ExecuteSqlRaw`, a Dapper `Query` or `Execute` call).

### DC4 Cross-Boundary Referential Constraint

- Link: one association declaration or one database foreign key between two
  tables that both have an owner. A link declared from both sides is one link.
  A polymorphic association has no single target and is counted separately.
- Levels: `fk` (a database constraint exists) and `association-only` (declared
  with no constraint). A link is counted at one level.
- Flag: the two tables have different owners.
- Value per level: flagged links over links. Join tables of a many-to-many
  link take the owner of the declaring side when they have none.

### DC1 Cross-Module Schema Access

- Site: a resolved query site in a named module, through the data layer or a
  raw SQL literal, each tagged `orm` or `raw`.
- Flag: the target table has an owner other than the module of the site.
- Value: unordered module pairs with at least one flagged site, over linked
  pairs of the frozen graph. Reported next to it: flagged sites over resolved
  sites, the resolved share, and the `raw` share of flagged sites.
- Reading a table through an association traversal (`order.customer`) is not a
  site. This is an under-approximation and is stated.

### DC5 Multi-Owner Table

- Site: a resolved write site in a named module, lexical plus one hop.
- Flag: an owned table with write sites in two or more named modules.
- Value: flagged tables over owned tables. A write by the owner alone never
  flags. Callback and hook writes are attributed to the module of the file
  that declares the hook.

### DC3 Cross-Module Transaction Entanglement

- Scope: one transaction scope of the table above in a named module. Scopes
  that the framework opens by idiom (the columns marked "counted separately")
  are a separate denominator.
- Flag: the write sites in the scope body plus one hop touch tables of two or
  more owners. A flagged scope is then labeled under R-DC3.
- Value: scopes labeled `entangled` over explicit scopes.

### Detections built on frozen values (SC1, SC4, BE1, SC2)

These restate values frozen in Study B as rates. They read
`data/raw/<repo>/graph.json`, `metrics.json`, the frozen map, and
`data/derived/study_b_long.csv`. No repository is parsed again.

- **Named modules.** The keys of `modules` in the frozen map, without the
  residual.
- **SC1, frozen graph.** Directed edges are read from the frozen graph file as
  the eligibility gate reads them. Edges that touch the residual and self-edges
  are dropped. Value: named modules inside a strongly connected component of
  two or more modules, over named modules. The frozen `cycles` and
  `largest_cycle_size`, which may include the residual, are recorded next to
  it; a difference between the two is expected where a residual exists and is
  otherwise listed as a discrepancy. The reading with wiring links is a
  separate value that waits for the wiring instrument.
- **SC4.** Named modules in the frozen `god_modules` list, over named modules.
  The residual is removed from the list when it is there.
- **BE1, frozen reading.** One minus the frozen `api_boundary_ratio`: the share
  of cross-module reference sites that bypass the public surface, as each
  repository's frozen convention defines it. Counts are not carried, so the
  numerator and denominator are empty. A symbol-graph reading is a separate
  value that waits for that instrument.
- **SC2.** The pair of the BE1 frozen reading and the frozen 12-month CCI,
  with no cut.

### I2 Symbol graph, BE1 (symbol reading), and EV3

Written on 2026-12-07 before the symbol graph ran on any repository.

- **Public surface.** The surface of a named module is what the repository's
  own convention exposes, the same convention the frozen `api_boundary_ratio`
  was measured with and that the module-map log of the repository records
  (package exports and entry files, an API or contracts namespace or
  directory, public visibility in a module system, a declared plugin
  contract). The script names the convention it applied in its output.
- **Symbol.** A named top-level declaration (class, interface, trait, enum,
  function, constant, type alias) reachable through the surface, identified by
  module, file, and name. A file that re-exports is followed one level. Where
  the convention exposes files and not names, each top-level declaration of
  an exposed file is a symbol.
- **Reference.** A use of a symbol's name in a file of another module,
  resolved through the import, use, alias, or require statement of that file
  that binds the name, or through a fully qualified name. A namespace or
  wildcard import counts for the members accessed through it by name. No type
  inference and no data flow. References from tests, generated, and vendored
  files are not counted. A reference from the residual counts as a consumer.
- **BE1, symbol reading.** Cross-module references that resolve to a
  declaration of a named module outside its surface, over all cross-module
  references that resolve to a declaration of a named module.
- **EV3.** Surface symbols of named modules with no reference from another
  module, over surface symbols. The plan excludes symbols reached through a
  wiring registration; the wiring instrument is in the second tier, so the
  value is reported with the reading `no-wiring-exclusion` and is an upper
  bound on two counts: consumers outside the repository are invisible, and
  symbols used only through registration are counted as dead. Repositories
  that publish a plugin or extension API are marked.
- **Sampled graphs.** On the repositories whose frozen graph was sampled, the
  same sampling frame applies.
- A repository whose surface convention the script cannot read is `n/c`
  (`tooling-failed`) for both values.

