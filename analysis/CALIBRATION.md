# Instrument Calibration

**Status: COMPLETE and PASSED. Amendments 1 and 2 approved by the researcher on
2026-07-17.** Pass criteria were
pre-registered in EXPERIMENT_DESIGN.md before any measurement; this file reports the
outcome against them without alteration, and every proposed change to the instrument
is a numbered amendment here.

## Monotonicity check (evolutionary-architecture-by-example, 4 stages at one SHA)

The reference turned out to have four stages, not three; stages 3 and 4 extract a
service over RabbitMQ and are distributed systems, measured for the series but flagged
out of monolith scope. The in-scope monolithic progression is stage 1 (namespace
modules) to stage 2 (compiler-enforced csproj modules).

| Stage | Scope | violation_rate | cycles | newman_q |
|---|---|---|---|---|
| 1 namespace modules | monolith | 0.0 | 0 | 0.6026 |
| 2 csproj modules | monolith | 0.0 | 0 | 0.5758 |
| 3 + extracted service | distributed (out of scope) | 0.1 * | 0 | 0.6273 |
| 4 + tactical DDD | distributed (out of scope) | 0.1 * | 0 | 0.4073 |

\* the single stage-3/4 violation is Host using Common namespaces via transitive
NuGet flow: .NET does not enforce the direct declared graph for package references
(a packaging-semantics artifact, documented in the module maps).

- **violation_rate: PASS** (non-increasing across in-scope stages; the out-of-scope rise is the packaging artifact above).
- **cycles: PASS** (0 throughout).
- **newman_q: FAIL** (0.6026 to 0.5758 across the in-scope transition; further falsified below).

## Group D results (frozen; stage 2 stands for the staged reference)

| Repo | Violations/edges | Cycles | ISI | ABR | Attraction | Q | CCI n50 | Precision |
|---|---|---|---|---|---|---|---|---|
| modular-monolith-with-ddd | 0/10 | 1 (contract-event) | 0.90 | 0.905 | 0.60 | 0.697 | 0.48 | scan-verified |
| abp | 0/15 | 0 | 0.40 | 0.065 | 0.22 | 0.727 | 0.24 (0.14 post-A2) | tool-resolved |
| dotnet-starter-kit | 0/10 | 2 (contract-mediated) | 1.00 | 1.000 | 0.20 | 0.823 | 0.36 | scan-verified |
| booking-modular-monolith | 1/12 | 0 | 1.00 | 1.000 | 0.75 | 0.212 | 0.74 | scan-verified |
| modular-monolith-nodejs | 0/13 | 0 | 0.50 | 1.000 | 0.67 | 0.492 | 0.74 | tool-resolved |
| modular-monolith-laravel | 1/6 | 1 (contract-event) | 0.875 | 0.875 | 0.40 | 0.514 | 0.48 | scan-verified |
| spring-modulith-with-ddd | 0/2 | 0 | 0.75 | 1.000 | 0.33 | 0.450 | n/c | tool-resolved |
| evolutionary-arch (stage 2) | 0/11 | 0 | 1.00 | 1.000 | 0.83 | 0.576 | n/c | scan-verified |

Boundary-plane summary: 8/8 references read as designed (violations 0-1, every
violation individually explained and real; the two "cycles" entries are contract-level
event pub/sub, not call cycles). Two independent tool-resolved cross-validations:
Spring Modulith's Documenter resolved exactly the graph our import scan found, and
abp's [DependsOn] graph coincided 15/15 with the compiler-enforced project graph.

## Frozen D medians (for the ordering check against group C at Phase 4)

| Metric | D median (n=8) | Expected vs C |
|---|---|---|
| newman_q (module-map partition) | 0.545 | D > C (descriptive only after Amendment 1) |
| cycles per module | 0.0 | D < C |
| instability_mean | 0.510 | D < C |

The C medians arrive with subject measurement; the ordering check is finalized in
Phase 4 against these frozen values, per the pre-registered design.

## Architecture self-tests (calibration contract, third clause)

| Repo | Suite | Result |
|---|---|---|
| spring-modulith-with-ddd | Spring Modulith ApplicationModules.verify() | **EXECUTED, GREEN** (Maven 3.9.16, JDK 25; framework graph matches ours) |
| modular-monolith-with-ddd | 118 NetArchTest rules, CI-blocking | present, read, NOT executed (no dotnet SDK on measurement host) |
| dotnet-starter-kit | 16 architecture-test classes, CI-blocking | present, NOT executed (same reason) |
| evolutionary-architecture | NetArchTest per stage | present, NOT executed (same reason) |
| modular-monolith-laravel | deptrac, CI-blocking (pull_request only) | config parsed; tool not executable (no PHP runtime/Docker) |
| booking-modular-monolith / abp / nodejs | none exist | a Study A datum, not a gap |

Researcher decision 2026-07-17: read-level evidence accepted for the .NET/PHP
self-tests (no SDK install for now); upgradeable later without re-measurement.

## Amendment log (numbered, dated, append-only)

| # | Date | What | Why | D set re-run? |
|---|---|---|---|---|
| 1 (APPROVED by researcher 2026-07-17) | 2026-07-17 | Demote newman_q from gate-bearing metric to descriptive companion (reported, never thresholded, interpreted jointly with violations/cycles) | Calibration falsified Q as a boundary-quality signal on three independent observations: (a) non-monotone across the in-scope staged transition (0.603 to 0.576); (b) stage-4 drop 0.627 to 0.407 caused entirely by intra-module edge concentration from the tactical-DDD refactor while cross-module coupling was unchanged; (c) Q = 0.212 on booking-modular-monolith's flawless designed hub-and-spoke (star topologies score low by construction). Q measures community balance of edge mass, not boundary separation. | Not required: the amendment changes gating interpretation, no computation; all recorded values stand |
| 2 (APPROVED by researcher 2026-07-17; EXECUTED) | 2026-07-17 | Exclude bot-authored commits from CCI windows, uniformly: standard pattern `\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot` PLUS per-repo service accounts discovered by audit and logged in the module map. Implemented as the default in scripts/git_cci.py | abp's CCI 0.24 falls to 0.14 when the automated Update_NPM_Packages author is excluded; bot noise will exist across the corpus and is not team co-change | DONE: abp recomputed (n50 0.24 -> 0.14, n200 0.245 -> 0.17, months12 0.222 -> 0.164; record in data/raw/abp/cci-amendment2.json). Operationalization note: the sweeps were authored by the `voloagent` service account, not a `[bot]` author, hence the per-repo audit requirement. No other D repo has bot/service authors; their values stand |

## Calibration observations (not amendments; carried to the threshold rationale)

- **O1 (CCI applicability condition, 5/5 where computable):** greenfield, dormant, or single-author histories put CCI at 0.24-0.74 regardless of structural quality; multi-module commits are scaffolding, template sweeps, or platform maintenance. CCI presumes active multi-stream development (the paper's target context); the corpus activity gate is the mitigation, and the paper's threshold prose should state the condition explicitly.
- **O2 (convention-dependence of surface metrics):** abp fails ISI/ABR gates because its documented convention publishes every project as public API; contracts-only surface definitions under-read such ecosystems. Lands in the operationalization matrix and threshold prose.
- **O3 (designed hubs):** the god-module rule correctly fires on designed composition roots and shared kernels (booking); corpus interpretation must use the module-map role labels to separate designed from accidental hubs.
- **O4 (roster corrections found at measurement):** modular-monolith-laravel ground truth is deptrac.yaml + src/<Module> (not app-modules/*); dotnet-starter-kit modules moved to src/Modules/*; spring-modulith-with-ddd is ~0.6k application LOC (not ~10k); the staged reference has four stages with 3-4 distributed. repos.json notes updated.

## Final verdict

**Boundary-plane instrument: VALIDATED** (violations, cycles, ISI, ABR, attraction
behave as designed on 8/8 references; two tool-resolved cross-validations; one
executed framework self-test, green). **Pre-registered monotonicity: 2 of 3 metrics
pass; newman_q falsified and demoted by Amendment 1.** Amendments 1 and 2 approved
by the researcher on 2026-07-17; Amendment 2 executed (abp recomputed). **CALIBRATION
PASSED; Phase 2 screening authorized.** Instrument state: the lab commit at which
this approval lands.

## Supplementary staged reference: railswhey/app (added 2026-12-05, after the verdict)

**Status of this section.** Everything above is the calibration record as approved on
2026-07-17 and is unchanged. This section adds one more designed reference, measured
after the verdict and after the data freeze. It is reported under the same gates for
information. It is not an instrument amendment (no computation or gating rule
changed, so the D set did not re-run), it does not enter the frozen D medians, and it
cannot alter the verdict. Record: `data/raw/railswhey-app/monotonicity.md`; maps and
placement rationale: `data/module-maps/railswhey-app.md` (frozen and committed before
any metric was computed).

The reference is one Rails application published as 28 branches of increasing
structure, about 3.3k to 4.1k application LOC per stage (Ruby, templates, JavaScript),
one commit per branch. It fails corpus criteria 2 to 5 and matches the group D
staged-reference definition. It is the second staged reference, the first on Ruby,
and the only one whose stages start below the point where a module map exists.

| Stages | Named modules | Coverage | Violations/edges | Cycles | Domain edges | ISI | Q |
|---|---|---|---|---|---|---|---|
| 1A to 2B (4 stages) | 0 | n/a | n/c (no module map) | n/c | n/c | n/c | n/c |
| 3A to 3G (7) | 3 | 0.44-0.52 | n/c (nothing declared) | 0 | 0 | not sampled | -0.13 to -0.10 |
| 4A to 5B (4) | 4 | 0.69-0.70 | n/c (nothing declared) | 0, 0, 0, 1 | 0 | not sampled | 0.14 to 0.21 |
| 5C to 6G (9) | 5 | 0.84-0.86 | n/c (nothing declared) | 1 | 4 (13-22 sites) | 0.05 at 6G | 0.16 to 0.22 |
| 7A to 7C (3) | 6, 6, 7 | 0.87 | 0/21, 0/21, 0/23 | 1 (via residual) | 0 | not sampled | 0.17 to 0.18 |
| 7D (representative) | 7 | 0.92 | 0/18 | 0 | 0 | 0.10 | 0.285 |

Row in the format of the group D table above (7D stands for the reference):

| Repo | Violations/edges | Cycles | ISI | ABR | Attraction | Q | CCI n50 | Precision |
|---|---|---|---|---|---|---|---|---|
| railswhey-app (stage 7D) | 0/18 | 0 | 0.10 | n/c | 0.63 | 0.285 | n/c | scan-verified |

Gates, applied for information:

- **violation_rate: PASS** (0.0 at every declared stage, 7A to 7D; undefined before
  7A because nothing is declared).
- **cycles: FAIL on the whole series, PASS in the comparable window.** The count goes
  0 to 1 at 5B and back to 0 at 7D. The rise is a coverage artifact: map coverage
  grows from 0.44 to 0.92 as the reference namespaces one layer per family, so
  coupling that was inside the residual becomes visible. From 5C on, where coverage
  is stable, the series is non-increasing.
- **newman_q: FAIL** (descriptive since Amendment 1). Q drops at the exact stage that
  removes all cross-domain coupling (6G to 7A, 0.222 to 0.171).

What it adds to the record:

- **Boundary plane, ninth reference, read as designed.** The reference locates its
  boundary rule at stage 7A. The instrument finds the transition at that stage and
  at no other: edges among domain namespaces 4 to 0, cross-module association
  strings 15 to 0, the domain cycle gone, 0 violations thereafter, confirmed by an
  independent grep.
- **O5 (coverage dependence of staged comparisons).** Graph metrics over maps of
  different coverage are not comparable; a rising cycle count can mean rising
  visibility. `module_map_coverage` must be read with every graph metric, and
  within-repository trend claims need stable coverage.
- **Amendment 1 corroborated on a second ecosystem.** A fourth observation of Q
  moving against boundary quality, this time on Ruby: same mechanism (edge-mass
  balance), no new amendment needed.
- **O2 corroborated (convention dependence of ISI).** ISI contract share is 0.10 on
  a reference with zero boundary violations, because its design deliberately has
  no integration-contract layer and consumes persisted classes directly: 15 of 20
  sites are model-level and none is intrusive. As with abp, this is an instrument
  convention finding, not evidence against the reference, and it supports reading
  the ISI default as an aspirational target.
- **Study A datum.** At its most structured stage the reference declares boundaries
  (engine gemspecs, a documented prohibition) and separates databases per context,
  but nothing checks the boundary: no boundary tool, no CI step that would fail on
  a prohibited reference. Declared, isolated at the data layer, unenforced at the
  reference layer.

Sensitivity of the D-versus-C ordering check to including it (frozen values stand):

| Metric | D median, frozen (n=8) | D median with railswhey 7D (n=9) | C median | Ordering |
|---|---|---|---|---|
| newman_q | 0.545 | 0.514 | 0.126 | D > C either way |
| cycles per module | 0.0 | 0.0 | 0.0435 | D < C either way |
| instability_mean | 0.510 | 0.500 | 0.533 | D < C either way |

Limits: constant-reference scan with path-based resolution and line-level lexical
nesting, not an autoloader run (a syntax-tree cross-check of all 24 mapped stages
returns identical edges, site counts, and metrics: `data/raw/railswhey-app/ast-crosscheck.json`); templates outside the map; the declaration is
documentary and prohibition-style; CCI, contract stability, and ABR are not
computable; ISI classified at two stages (40 sites), first pass only, not yet
researcher-verified and not part of the independent second rating.

## Smell study eligibility gate on the references (added 2026-12-06)

**Status of this section.** The smell study (`analysis/SMELL-STUDY-PLAN.md`) applies
an eligibility gate before any detector runs. The gate was computed on the 30 corpus
repositories first. This section runs the same gate scripts on the group D
references as an instrument check. It changes nothing above: no frozen metric is
recomputed, and the references stay outside the corpus and outside the eligibility
tables in `data/derived/`.

**Scope.** Two gates are computed by new code and are checked here: table ownership
and application shell (`analysis/SMELL-RULEBOOKS.md`, Part 1, with Amendments 1 to
4). Map coverage and public surface read frozen values and are not recomputed. The
history preconditions of the prospective test are not run: the references are not
part of that test.

**Expectations, written before any reference run.**

1. Application shell: every reference that ships a runnable application has a
   shell. The framework reference (`abp`) carries no expectation, because a
   framework may ship no host application.
2. Table ownership: where a relational schema exists and the design assigns data to
   modules, the owned share is at least 0.5 and at least two modules own tables.
   This is expected for `modular-monolith-with-ddd`, `booking-modular-monolith`,
   `dotnet-starter-kit`, `modular-monolith-laravel`, `modular-monolith-nodejs`,
   `spring-modulith-with-ddd`, and the last stage of each staged reference.
3. Staged references: the number of modules that own tables does not decrease from
   the first to the last stage.
4. The module assignment used by the gate reproduces the module assignment of the
   frozen map of each reference.

A reference that fails an expectation is explained individually below. If the cause
is the instrument, the fix is a numbered amendment in the rulebook and the whole
gate is re-run on the references and on the corpus. The rules are not tuned to make
a reference pass, and no gate value of a corpus repository is edited by hand.

**Results (2026-12-06).** Values are in `data/raw/<reference>/smells/gate.json`
(per stage for the two staged references); commands are in each `commands.sh`.

| Reference | Table source | Tables | Owned share | Owning modules | Table ownership | Shell files | Shell |
|---|---|---|---|---|---|---|---|
| `modular-monolith-with-ddd` | schema dump (SQL database project) | 44 | 0.3864 | 4 | **fail** | 3 | pass |
| `booking-modular-monolith` | mapping declarations | 13 | 1.0 | 4 | pass | 2 | pass |
| `dotnet-starter-kit` | mapping declarations | 45 | 0.9333 | 10 | pass | 1 | pass |
| `abp` | mapping declarations | 87 | 1.0 | 13 | pass | 0 | fail |
| `evolutionary-architecture` stages 1 to 4 | mapping declarations | 3, 3, 3, 5 | 1.0 at each | 3 at each | pass at each | 29, 2, 2, 2 | pass at each |
| `modular-monolith-laravel` | mapping declarations | 10 | 0.9 | 3 | pass | 26 | pass |
| `modular-monolith-nodejs` | mapping declarations | 9 | 1.0 | 4 | pass | 3 | pass |
| `spring-modulith-with-ddd` | mapping declarations | 3 | 1.0 | 2 | pass | 2 | pass |
| `railswhey-app` stages 1A to 5B | schema dump | 10 | 0.0 | 0 | fail | 11 to 12 | pass |
| `railswhey-app` stages 5C to 7D | schema dump (three files on 7C, 7D) | 10 to 13 | 1.0 | 3 | pass | 12 | pass |

**Against the expectations.**

1. Application shell: met. Every runnable reference has a shell. `abp` has none
   that counts: its runnable hosts sit under paths that its frozen map excludes as
   harness trees and templates. No expectation was stated for it.
2. Table ownership: met for six of the seven named references and for the last
   stage of both staged references. **Not met for `modular-monolith-with-ddd`**
   (owned share 0.3864, below the 0.5 floor). Explained below.
3. Staged references: met. Owning modules are 3 at all four stages of
   `evolutionary-architecture`, and 0 then 3 along the 28 stages of
   `railswhey-app`. The early `railswhey-app` stages fail table ownership because
   their models are flat files outside every named module, which is the state
   those stages are built to show.
4. Module assignment: met for named modules on every reference (no file receives
   a different named module than under the reference's own frozen rule). Not met
   for the residual of `railswhey-app`: the frozen maps place every other in-scope
   file in a residual, and the gate places those files in no module, because the
   map lists no residual glob. No gate value depends on it (table ownership is
   identical under both readings at all 28 stages).

**The one failed expectation: `modular-monolith-with-ddd`.** The rule assigns a
table to the named module that contains its entity class. Of 44 tables in the
schema dump, 17 have an entity class in a named module. The other 27 fall in two
groups, and in both the data does belong to one module by design (every table
sits in a per-module database schema):

- 18 tables have no entity class. They are read and written through SQL text:
  the event-sourced payment tables, the inbox tables, and four lookup tables.
- 9 tables (internal commands and outbox, one copy per module schema) are bound
  to one shared entity class outside every named module, by a mapping class that
  is inside the module.

The cause is the instrument, not the reference: the ownership rule sees only
ownership that is expressed through an entity class in the module. Two other
readings were computed and not used: owner taken from the module of the mapping
declaration gives 26 of 44 (0.5909, five owning modules); the table list taken
from the mapping declarations and not from the dump gives 17 of 26 (0.6538).
**Instrument fix (Amendment 5 of the rulebook, 2026-12-06).** Where the entity
class sits outside every named module and a mapping declaration that binds the
table sits inside one, the table belongs to the module of the mapping
declaration. The whole gate was re-run on the 30 corpus repositories and on every
reference state. After the fix `modular-monolith-with-ddd` has 26 of 44 tables
owned (0.5909, five owning modules) and passes; its 18 tables with no class stay
unowned. `dotnet-starter-kit` moves from 42 to 45 of 45. No other reference value
and no corpus value changes; both derived eligibility tables are byte-identical.
The table above shows the values before the fix.

**Readings fixed by this run (Amendment 6 of the rulebook).**

- Several schema dumps in one repository: the table list is their union. Reading
  only the primary dump would leave the last two `railswhey-app` stages with one
  owning module. In the corpus, only one repository keeps more than one dump
  file, and its extra files are links to, or the historical baseline of, the
  primary dump, so no corpus value depends on this.
- An object-relational model snapshot kept next to migrations counts as part of
  the migrations, not as a schema dump.
- A database project that keeps one creation script per table, in its declared
  state, counts as a schema dump.

**Effect of an existing reading (Amendment 2, not a new one).** At stage 1 of
`evolutionary-architecture` the host project is the whole application, so the
shell is 29 files, 28 of them inside named modules. The drop to 2 files at
stage 2 follows from that.

**Ownership chain on the references (added 2026-12-07, Amendments 8 and 9).**
The gate was re-run twice on every reference state, each time before the
corpus. Under the narrow reading every state reproduces the values in the
table above after Amendment 5.

- First run (Amendment 8 as first worded): no reference changed under the
  full reading. `modular-monolith-with-ddd` stayed at 26 of 44. Each of its
  18 unowned tables has a creation script outside every module, and the rule
  stopped there without reading the per-module database schema. The
  expectation that the chain would give these tables an owner failed. Cause:
  the wording of step 3, an instrument fault.
- Second run (Amendment 9, sources tried in order): 40 of 44 (0.9091), five
  owning modules, no dominant owner. The four tables left are in schemas
  `app` and `users`, which match no module name (`users` against
  `UserAccess`). No other reference state changes.
- A fault in one reader was found on `railswhey-app` and fixed before the
  corpus run: migrations of several databases were replayed as one database.
- Limits: the Rails, Laravel, and Spring references keep migrations outside
  every module or have none, so step 3 assigns owners there only in the
  self-tests and on the corpus.

**Data-ownership instrument on the references (added 2026-12-13).** Nine
extractors (`scripts/smells_data_<layer>.py`) were run on the references
before the corpus. Every flagged item was opened in the source.

| Reference | Data layer | DC4 fk | DC4 association-only | DC1 sites | DC5 tables | Reading of the flagged items |
|---|---|---|---|---|---|---|
| `modular-monolith-with-ddd` | Entity Framework Core, SQL text | 0 | 0 | 0 of 53 | 0 | none flagged |
| `booking-modular-monolith` | Entity Framework Core | 0 | 0 | 0 of 14 | 0 | none flagged |
| `dotnet-starter-kit` | Entity Framework Core | 0 | 0 | 0 of 222 | 0 | none flagged |
| `evolutionary-architecture`, chapter 4 | Entity Framework Core | 0 | 0 | 0 of 5 | 0 | none flagged |
| `spring-modulith-with-ddd` | JPA | 0 of 0 | 0 of 0 | 0 of 9 | 0 of 3 | none flagged; every emitted site checked by hand |
| `modular-monolith-nodejs` | MikroORM | 0 of 3 | 0 of 0 | 0 of 14 | 0 of 9 | none flagged |
| `modular-monolith-laravel` | Eloquent | 0 of 4 | 1 of 1 | 0 of 10 | 0 of 9 | true: a cart item of the order module declares an association to the product of the inventory module, with no constraint |
| `railswhey-app` 5C | ActiveRecord | 7 of 13 | 2 of 2 | 11 of 14 | 3 of 10 | all true: associations, finder calls, and saves across account, task, and user |
| `railswhey-app` 6G | ActiveRecord | 7 of 13 | 3 of 3 | 11 of 14 | 1 of 10 | all true; the one table is written through one hop |
| `railswhey-app` 7D | ActiveRecord | 0 of 14 | 0 of 2 | 21 of 31 | 6 of 13 | all true under the definition; no link crosses a context after the database split |

- The staged reference moves as its own history says: cross-context links
  are present while the contexts share a schema and are zero after the split
  into one database per context. Cross-context reads remain, made by process
  classes and controllers.
- Five of the six tables flagged at stage 7D are written by a sign-up process
  that calls the setup class of each context, one hop away. The rule counts
  them. Whether an orchestrating process should count as a second writer is a
  question about the smell definition and is reported with the result.
- Reader errors found on the references and fixed before the corpus run: a
  class method whose name starts with `find` read as a finder (ActiveRecord);
  a file filter that missed persistence classes not named as contexts, and
  static members read as navigations (Entity Framework Core).
- Mutation check: each extractor injects one cross-owner association or
  foreign key, one ORM query, one raw SQL query, and one write into a copy of
  a reference, and for data layers with no reference into a copy of one
  corpus repository, comparing only the injected sites. All injected sites
  were detected: 69 of 69 across 16 copies. Two readers failed the check
  first and were fixed before the corpus run (Ecto).
- Two extractors were repaired after a first corpus attempt that produced no
  output (a crash in the ActiveRecord reader; a counter in the knex reader).
  Reference outputs were byte-identical before and after.
- Limits. Django, Doctrine, the Shopware and Magento layers, TypeORM, Strapi,
  knex, the OFBiz entity engine, YesSql, and Ecto have no reference; their
  support is the synthetic tests and the mutation check. No recall was
  measured anywhere.

**Instrument changes made for the references.** New readers for two data layers
that no corpus repository of the same ecosystem uses (an Entity Framework mapping
reader and a MikroORM reader), a staged adapter for `railswhey-app`, a pin
fallback for references that are not rows of `data/repos.csv`, and one test-path
pattern in the JVM script. After every change the corpus adapters of the edited
script were re-run and their `gate.json` files are byte-identical; the derived
eligibility tables are unchanged.

**Limits.** No reference was built or run: table lists are what the declarations
state. The .NET sources are read with regular expressions, without a compiler.
The 87 owner rows of `abp` were not cross-checked against a model snapshot.

## Post-verdict additions log (append-only; not instrument amendments)

| Date | What | Effect on the calibration record |
|---|---|---|
| 2026-12-05 | railswhey/app added as a supplementary group D staged reference (28 stages, per-stage pins) | None on the verdict, the amendment log, or the frozen medians; adds observation O5 and corroborates Amendment 1 and O2 |
| 2026-12-06 | Smell study eligibility gate (table ownership, application shell) run on the group D references | None on the verdict, the amendment log, or the frozen medians; one failed expectation (`modular-monolith-with-ddd`, table ownership) recorded with its cause and fixed by Amendment 5 of the smell rulebook, with a full gate re-run |
