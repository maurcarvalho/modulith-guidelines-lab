# Smell Study Plan (pre-registered before any smell detector output)

Fourth version, written on 2026-12-06. Earlier versions are commits `7a8b06e`,
`3467f1e`, and `ef93565`. This version follows three independent adversarial
reviews of the third one; the changes and their reasons are logged under
Deviations.

**State when this version was written.** The eligibility gate has been computed
on the 30 corpus repositories and on the calibration references, and its values
are known to the authors. No smell detector has run on any repository and no
item has been labeled.

**What the ordering claims rest on.** Versions one to three and the gate values
exist only as local commits, and several statements of the form "written before"
share a commit with the values they precede. Those statements are the authors'
report and cannot be checked from history. From this version on, a step counts
as registered only when its text is in a commit that has been pushed and
deposited with a public timestamp, and the next run starts after that deposit.
The deposit identifier is recorded under Deviations.

The 30-repo corpus at tag `data-freeze-v2` is not changed by anything in this plan:
its tables, figures, and verdicts stay as frozen. Every smell result lands in
separate files and is reported separately.

## Purpose

A companion literature review proposes a catalog of seventeen architectural smells
for modular monoliths in four families (boundary and encapsulation BE1-BE4,
structure and coupling SC1-SC5, data and communication DC1-DC5, evolution EV1-EV3),
each paired with a build-time detection, and claims that these smells erode
modularity while staying latent. This study asks how intense each smell is where
it can be measured, where it cannot be measured, whether the seventeen are
distinct, and whether a smell observed at one point predicts coupling in the
following year.

Questions:

- **SQ1 (computability).** For each smell and repository, can the detection be
  computed on a defensible denominator? The missingness matrix is a primary
  result.
- **SQ2 (intensity).** On the eligible stratum, what is the rate of each smell?
- **SQ3 (distinctness).** Which detections are redundant with each other or with
  the frozen Study B metrics?
- **SQ4 (consequence).** Do module pairs that carry a smell at one point in time
  co-change more in the following 12 months than comparable pairs that do not?
- **SQ5 (instrument quality).** How often is a flagged item confirmed, and how
  often is an unflagged item a miss?

No compliance ranking and no causal claim. Inferential statistics are used in one
place only: the single confirmatory test of SQ4. Everything else is descriptive.
Population statement: the repositories measured, nothing broader.

## What is not new (stated for honesty)

SC1, SC4, BE1, and SC2 are built on values frozen in Study B (cycles, god modules,
violations and API boundary ratio, CCI) and known to the authors when this plan
was written. They are restated here as rates so the catalog is complete, and they
are not presented as new findings. The new evidence is the data family, the wiring
and evolution smells, the clone analysis, and SQ3 to SQ5.

## Rules that hold throughout

- Module maps are consumed as frozen (`data/module-maps/`) and never revised.
- Checkouts are the SHAs pinned in `data/repos.csv`.
- A detection that cannot be computed is `n/c` with a closed reason code from
  `data/DICTIONARY.md`. New codes are added there and to
  `data/datapackage.json` in the commit that first uses them.
- Every smell value is computed by a deterministic script. Four values (BE3,
  BE4, the labeled share of SC5, DC3) also depend on labels. Labels are data:
  they are archived with the artifact, and those values are reproducible from
  the archived labels, not by asking a model again. The rule that combines
  labels is fixed under Labels and the oracle.
- No detector runs on any repository before its operational definition, per
  data layer or framework, is committed in Part 3 of
  `analysis/SMELL-RULEBOOKS.md`.
- The residual module is never a smell subject. Its size is reported as the core
  share already documented in the findings, and it is excluded from numerators
  and denominators unless a row below says otherwise.
- Every executed command is appended to `data/raw/<repo>/commands.sh`.
- Seed for every draw: 20261205.

## Eligibility gate

A repository enters the denominator of a smell only if it passes that smell's
gate. The procedure is Part 1 of `analysis/SMELL-RULEBOOKS.md` with its
amendments; the table is `data/derived/smells_eligibility.csv`.

| Gate | Applies to | Passes if | Otherwise |
|---|---|---|---|
| G-1 Map coverage | every smell | named-module coverage above 0.17 | `metric-degenerate` |
| G-2 Public surface | BE1, SC2, EV2, EV3 | API boundary ratio is computable in the frozen table | `no-public-surface-convention` |
| G-3 Table ownership | DC1, DC3, DC4, DC5, EV1 | a relational schema exists and at least half of its tables have an owner in a named module under the ownership chain | `no-table-ownership-map` |
| G-3 Two owners | DC1, DC3, DC4, DC5 | at least two named modules own a table | `metric-degenerate` |
| G-4 Application shell | BE4 | a shell code file exists at a designated assembly location | `no-composition-root` |
| G-5 Call resolution | SC3, DC2 | 70 of 100 sampled call sites resolve; computed after the entry-point instrument passes calibration | `tooling-failed` |
| G-6 Lagged-test preconditions | A3 | 24 months of history, coverage drift at most 0.10, at least 20 linked pairs | not in A3 |
| G-7 God-module rule | SC4 | the frozen `god_modules` value is computable | `metric-degenerate` |

**Ownership chain (G-3).** A table belongs to the first named module found in
this order: (1) the module that contains its entity, model, or resource class;
(2) the module that contains the mapping declaration binding the table to a
class; (3) the module that contains the file declaring the table (a declarative
schema file, the migration that creates it, a per-table script), or the one
named module whose name is the table's database schema. Steps 1 and 2 are the
narrow reading; all three are the full reading. The gate is decided on the full
reading. Every data-family result is reported under both, and the repositories
that pass only under the full reading are named. The chain is Amendment 8 of the
rulebook; it replaces the special cases of Amendments 3 and 5. It has not been
run when this version is written. The gate is re-run on all 30 repositories and
every reference state after this version is deposited, and the eligibility
counts before and after are logged under Deviations.

**Dominant owner.** A named module that owns more than half of the owned tables
of a repository is recorded as its dominant owner (the case of a persistence
package). Data-family results are reported with and without the tables of a
dominant owner. No judgment about the role of the module is made.

**The gate is a selection.** Data-family rates describe repositories whose
persistence layer is already located in modules. They are not rates for
modular monoliths in general, and the write-up says so wherever a rate is
quoted. The floors (0.17, 0.5, two owners, 70 of 100) are reported with a
sweep: the eligible count and each rate at floors one step lower and higher.

Eligible repositories when this version is written (before Amendment 8 runs):
27 for BE2, BE3, SC1, SC5; 21 for SC4; 15 for BE1, SC2, EV2, EV3; 13 for DC1,
DC3, DC4, DC5; 17 for EV1; 24 for BE4; SC3 and DC2 pending.

The enforced-versus-unenforced contrast is reported within ecosystem wherever the
eligible stratum is dominated by one or two ecosystems.

## Instruments

| ID | Instrument | What it extracts |
|---|---|---|
| I1 | Module graph | the frozen module-level edges (exists) |
| I2 | Symbol graph | syntax-tree extraction of exported symbols per module and cross-module references to symbols. On the four repositories sampled in the frozen graph, the same sampling frame applies |
| I3 | Wiring links | cross-module links made by explicit framework mechanisms: dependency-injection bindings and injections, service-container registrations, signal and event subscriptions. Autoloading and component scanning are excluded: they load the program and would flag every repository of some ecosystems by idiom |
| I4 | One-hop entry points | entry points (routes, controller actions, jobs, commands, message consumers) and the modules their handler unit references directly, each reference typed direct call or publish. No interprocedural call graph is built |
| I5 | Data ownership | table ownership map, database foreign keys, ORM association declarations, query and write sites including raw SQL table literals, transaction scopes, model columns |
| I6 | Clone index | token-based clone detection over named-module application code; tests, generated, and vendored code excluded; on sampled repositories, the frozen sampling frame |
| I7 | History | the frozen commit qualification rules, the release-tag series (up to the 12 most recent minor releases), and the checkout 12 months before the pinned SHA |

Each instrument is defined per data layer or framework in Part 3 of the
rulebook. Part 3 holds I5 and the data family when this version is written. The
section for each other instrument is committed before that instrument runs.

## Detections

Intensity is a rate with a stated denominator. A binary "occurs" view is reported
only as a secondary column and never as the claim.

### Boundary and encapsulation

| Smell | Detection | Intensity |
|---|---|---|
| BE1 Encapsulation Leakage | I2: cross-module references to symbols outside the target module's public surface | bypassing references over all cross-module references |
| BE2 Implicit Wiring | I3 minus I1: module pairs linked by an explicit framework mechanism with no declared or import-level edge | wiring-only pairs over all linked pairs |
| BE3 Shared Utility Creep | I2 on shared modules that are named modules (shared, common, core, lib, utils, support): exported symbols labeled domain-neutral or domain-specific | domain-specific symbols referenced by two or more modules over the shared surface; `metric-degenerate` where the only shared layer is the residual |
| BE4 App Logic Leakage | I2 on the application shell: branching units labeled domain logic or assembly | labeled domain-logic units over shell units; reported as a case list |

### Structure and coupling

| Smell | Detection | Intensity |
|---|---|---|
| SC1 Cyclic Module Dependency | cycle check over I1, and over I1 plus I3 | share of named modules inside a strongly connected component, with and without wiring links |
| SC2 Modular Monolith in Name Only | BE1 rate and CCI (12 months) across declared modules | the pair, reported without a cut; excluded from SQ4 because it is defined by co-change |
| SC3 Over-Fragmentation | I4: distinct modules referenced per entry point | the distribution, with module size distribution alongside |
| SC4 God Module | the frozen `god_modules` rule on named modules, only where the frozen rule is computable | share of named modules flagged; per-module fan-in and size share |
| SC5 Duplicated Domain Rule | I6: clone pairs with sides in different named modules; a seeded sample of up to 100 pairs per repository labeled domain rule or boilerplate | cross-module pairs per mapped KLOC, and the labeled domain-rule share |

### Data and communication

| Smell | Detection | Intensity |
|---|---|---|
| DC1 Cross-Module Schema Access | I5: query sites whose target table is owned by another module, through the data layer or a raw SQL literal | module pairs with such access over linked pairs; the resolved share of query sites is reported next to it |
| DC2 Synchronous Call Chain | I4: per entry point, direct cross-module references versus publish sites | direct share per entry point, as a distribution |
| DC3 Cross-Module Transaction Entanglement | I5: transactional scopes whose body, and the units it calls one hop away, write tables of two or more owners | such scopes over all transactional scopes; under-approximation stated |
| DC4 Cross-Boundary Referential Constraint | I5: links between tables of different owners, counted separately at two levels: database foreign keys, and association declarations with no constraint | cross-owner links over all links between owned tables, per level |
| DC5 Multi-Owner Table | I5: owned tables with write sites in two or more modules (lexical, plus one hop) | such tables over owned tables; over-approximation stated |

### Evolution

| Smell | Detection | Intensity |
|---|---|---|
| EV1 Leaky Public Contract | I5 and I2: for each declared serializer, DTO, or event payload, fields that match a column of the owning model by name and type, after the exclusion list of the rulebook | matched-field share per contract, as a distribution |
| EV2 Public Surface Bloat | I2 over the I7 release series | net surface growth per release and removed-symbol share |
| EV3 Dead Public Surface | I2: exported symbols with no inbound cross-module reference, excluding symbols reachable through an I3 registration | share of the public surface; an upper bound, since external consumers are invisible. Repositories that publish a plugin API are marked |

No cut is fixed for SC3, DC2, or EV1. Where a cut is useful for reading a
distribution, a sweep is reported, as in the frozen sensitivity analysis.

## Analyses

**A1. Computability and intensity (SQ1, SQ2).** The eligibility matrix (smell by
repository, with reason codes) and the intensity distributions on the eligible
stratum, by ecosystem.

**A2. Redundancy (SQ3).** Spearman correlation among smell intensities and
against the frozen Study B metrics. A pair of measures is correlated only when
at least 10 repositories carry both; below that the cell is left empty. Each
coefficient is reported with its count and a bootstrap interval. Pairs at
|rho| >= 0.7 are reported as candidates to merge in the catalog, without a test.

**A3. Lagged co-change test (SQ4), the one confirmatory hypothesis.** The
outcome window is the 12 months before the pinned SHA, which is already in the
frozen history. The test is lagged, not prospective: exposure is measured at
the start of that window.

- *Time points.* T0 is `t0_sha` of gate G-6. The frozen map is applied to the T0
  tree.
- *Unit.* An unordered pair of named modules with at least one dependency edge at
  T0 (a linked pair).
- *Outcome.* For each pair, over the first-parent commits after T0 up to the
  pinned SHA that qualify under the frozen rules: `both`, the commits touching
  both modules, and `either`, the commits touching at least one. A pair with
  `either` equal to zero has no outcome; it is left out and counted.
- *Exposure.* The pair carries at T0 at least one pair-level smell among BE1,
  BE2, SC1 (both modules in one cycle), SC5 (unlabeled cross-module clone), DC1,
  and DC4. The set used is the pair-level detectors that passed calibration when
  A3 starts, fixed in a Deviations entry before any T0 run. In a repository, a
  smell counts only where the repository passes that smell's gate, and the
  smells applicable per repository are tabulated.
- *Per-repository estimate.* In each included repository, a binomial logistic
  regression of `both` out of `either` on: exposure (0 or 1); prior co-change,
  the logit of (`both` + 0.5) / (`either` + 1) over the 12 months before T0;
  the log file counts of the smaller and of the larger module at T0; and
  coupling strength, the log of one plus the number of file-level dependency
  edges between the two modules at T0. The estimate is the exposure
  coefficient. The merge convention is constant within a repository and is not
  a term. A repository whose model does not converge or whose exposure
  coefficient is not finite is dropped and named.
- *Inclusion.* Repositories that pass G-6 and have at least 10 exposed and 10
  unexposed pairs with an outcome.
- *Hypothesis H1 and test.* The per-repository exposure coefficients are
  centered above zero. One two-sided Wilcoxon signed-rank test at 0.05 across
  the included repositories. The repository is the unit of inference, so pairs
  that share a module inside one repository, and a repository with many pairs,
  do not add weight.
- *Floor.* The test runs only if at least 8 repositories are included.
  Otherwise H1 is reported as not tested, with the per-repository estimates.
- *Secondary, descriptive, no tests.* (a) The same estimate with exposure
  limited to the smells every included repository can carry (BE2, SC1, SC5).
  (b) A pooled model over all pairs with a random intercept per repository,
  with and without the two largest repositories. (c) The contrast per smell,
  as Cliff's delta per repository. (d) The coefficient of prior co-change next
  to the exposure coefficient.

A null or reversed result is reported with the same prominence as a positive one.
The test shows prediction, not cause.

**A4. Trajectories (descriptive).** The pair-level detectors of A3 are run at
each release in the I7 series. Reported per smell: rate per release, and for
smelly pairs, whether the smell is still present at later releases. Map drift per
release is reported and a release that fails the G-6 coverage rule is dropped.

**A5. Module-map sensitivity.** The pair-level detectors are rerun under one
alternative decomposition that needs no judgment: the top-level directory
partition of the application code. Reported: rank agreement of each smell's
intensity across repositories between the two maps, and which smells change most.

**A6. Comparison with checkers already in place.** For repositories whose CI
runs a dedicated boundary checker (from the frozen adoption table), the checker's
own output at the pinned SHA is compared with the BE1 and SC1 flags. One
established architectural-smell detector is also run on the JVM and .NET subset;
it is named in a Deviations entry before it runs. Only overlap is claimed, since
those tools implement other catalogs.

## Labels and the oracle (SQ5)

Semantic labels are needed for BE3, BE4, SC5, and DC3.

- A written rulebook per label, committed before labeling.
- **Raters.** Two LLM raters from two different providers label every item
  from its logged snippet. Before the first label, `scripts/ENVIRONMENT.md`
  records for each rater the exact model identifier, the sampling settings
  (temperature 0 where the provider allows it), and the prompt, which is the
  rulebook text verbatim plus the item. Every response is archived.
- **Combination rule.** An item is positive when both raters give the positive
  label. Every label-dependent value is reported as a band: the lower end counts
  items both raters flag, the upper end counts items at least one rater flags.
  `unclear` from either rater keeps an item out of the lower end. Where an
  author label exists it replaces the rater labels, and `verified_share` states
  how much of the value rests on author labels.
- Raw agreement and Cohen's kappa are reported as rater consistency, not as
  validity.
- **Oracle.** One author adjudicates 300 items in total, drawn with the study
  seed, in the cells below. For a labeled detector the flagged draw takes
  disagreements first. For a script detector the unflagged draw comes from the
  candidate universe named in the table, so that a miss can be observed.

| Cell | Flagged | Unflagged candidates | Candidate universe of the unflagged draw |
|---|---|---|---|
| DC1 | 30 | 15 | query sites the script resolved to the same owner, and unresolved query sites |
| DC4 | 15 | 5 | association and foreign-key links the script placed inside one owner |
| DC5 | 30 | 15 | owned tables with write sites in one module only |
| DC3 | 20 | 10 | transactional scopes the script found writing one owner |
| BE2 | 30 | 15 | wiring links between pairs that also have an import-level edge, and module pairs with no link at all |
| SC5 | 30 | 10 | pairs both raters label boilerplate |
| BE3 | 30 | 10 | symbols both raters label domain-neutral |
| BE4 | 20 | 5 | units both raters label assembly |
| Reserve | 10 | | |

- Confirmed share comes from the flagged column and miss rate from the unflagged
  column. Both are reported as Wilson intervals with the cell size, never as
  points. Thirty items bound a share to about 0.17 either way, and the write-up
  claims no more than that. A cell cut short is reported with its real size.
- BE1, SC1, SC2, SC3, SC4, DC2, EV1, EV2, and EV3 have no oracle cell. Their
  support is calibration and the mutation check only, and the write-up says so.
- The adjudicated set is published with the artifact as a labeled benchmark.

## Calibration (precondition for the corpus run)

1. Every detector runs first on the group D references covered by the calibration
   contract. Each reported occurrence is individually explained in
   `analysis/CALIBRATION.md`.
2. A scripted mutator injects known violations into copies of those references.
   Each detector must flag them. This is an instrument check, not a recall
   estimate.
3. The references do not cover every data layer or ecosystem of the corpus
   (there is no Python and no Elixir reference). For each ecosystem, the mutator
   also runs on a copy of one corpus repository: the first one eligible for the
   detector in alphabetical order. Only the injected sites are compared between
   the mutated and the unmutated run; the rest of the output is not opened.
4. An instrument change after seeing calibration output is a numbered amendment
   and re-runs the whole group D set. The instrument is fixed, never the data.
5. A pilot on corpus repositories checks completion only: exit status and
   runtime. Its output files are not opened and are recomputed in the full run.

The gate itself was run on the corpus before it was run on the references,
against rule 1. This is logged under Deviations.

**Runtime case study (optional).** On at most two repositories whose test suite
runs in under one hour, the suite is executed with SQL statements and call stacks
recorded, and observed cross-module table access is compared with DC1 and DC5. It
is reported as a case study. It does not estimate recall for the corpus.

## Held-out set

The 21 held-out repositories are not a random sample and are not used to
replicate prevalence. Where an instrument exists for the ecosystem and the
repository passes the gates, the per-repository estimate of A3 is computed on
them. Decision rule, stated in advance: the held-out set agrees with the corpus
when the median of its per-repository exposure coefficients has the sign of the
corpus median; it is reported as agree, disagree, or too few (under 5
repositories). No test is run on it.

## Predictions stated in advance

| Contrast | Prediction |
|---|---|
| H1: per-repository exposure coefficient of the lagged test | above zero |
| Median exposure coefficient on the held-out set | same sign as the corpus |
| Every smell, enforced versus unenforced arm, within ecosystem | no prediction; reported |

The earlier prediction on `schema_separation` is withdrawn: among eligible
repositories the contrast is one against one in the Rails stratum and does not
exist in the Django stratum, so it cannot be estimated.

## Scope tiers and cut order

One author verifies every instrument and adjudicates every label, so not
everything may be finished. The tiers are fixed here, before any detector
output. A cut is decided by calendar and effort at the end of a tier, never by
what a detector returned, and a cut item is reported as not attempted.

- **Core.** The eligibility matrix (A1); the data family DC4, DC1, DC5 with
  their oracle cells; BE1, SC1 on the frozen graph, SC2, SC4, EV3; A2 on
  whatever exists.
- **Second.** SC5; BE2 and SC1 with wiring; DC3; EV1; the lagged test A3.
- **Third.** BE3, BE4, EV2, SC3, DC2, A4, A5, A6, the held-out set, the runtime
  case study.

Cuts start at the end of the third tier and move upward in the listed order.
The write-up is publishable on the core tier alone.

## Order of execution

1. This version is committed, pushed, and deposited.
2. Amendment 8 gate re-run on the corpus and the references; eligibility
   committed.
3. Core tier: I5 with DC4, DC1, DC5, each through calibration steps 1 to 5 and
   then the corpus; then I2 with BE1 and EV3; SC1, SC2, SC4.
4. Second tier, then third tier, in the order listed above.
5. The oracle cells of a detector are drawn when its corpus run is committed.

## Reporting

- `data/derived/smells_eligibility.csv` and `data/derived/smells_long.csv`
  (repository, smell, intensity, denominator, eligible, reason code, instrument).
  Schemas are added to `data/datapackage.json` and `data/DICTIONARY.md` in the
  commit that creates each file.
- Pair-level table for A3 and A4: `data/derived/smells_pairs.csv`.
- Raw detector output: `data/raw/<repo>/smells/`.
- Write-up: `analysis/SMELL-FINDINGS.md`.

## Deviations

Append-only. Any departure from this plan is logged here with date and reason.

- 2026-12-05, before any measurement. The first version (commit `7a8b06e`) read
  four smells from frozen values and derived four more as proxies. The second
  (commit `3467f1e`) implemented the catalog's own detection for all seventeen.
  Reason: the proxies were chosen to limit effort, not for validity.
- 2026-12-05, before any measurement. Two independent adversarial reviews of the
  second version, by two different model families, were read. A third did not
  run. Changes made for the reasons they gave:
  1. The claim changed from binary occurrence to rates on an eligible stratum,
     behind a gate committed first. Binary occurrence would saturate or be `n/c`.
  2. The residual module is excluded as a smell subject, and table ownership
     needs half of the tables in named modules. On low-coverage maps the data
     family would have described a small part of the system.
  3. The whole-program call graph was replaced by one-hop entry points, and
     autoloading was removed from wiring.
  4. Mutations are an instrument check, not recall. Recall is bounded from the
     unflagged oracle stratum. Runtime validation is an optional case study.
  5. The schema-separation prediction is restated within Rails and within Django.
     The earlier 15-versus-15 contrast mixed in repositories with no SQL schema.
  6. Added: the prospective test (A3) with one confirmatory hypothesis, which
     lifts the rule against inferential statistics for that test only; redundancy
     analysis (A2); trajectories (A4); map sensitivity (A5); comparison with
     checkers in place (A6); a published oracle with a fixed author budget.
  7. The held-out set no longer claims to replicate prevalence.
  8. Fixed cuts for SC3, DC2, and EV1 and the extra SC4 commit rule were removed.
- 2026-12-05, before any measurement. Gate procedure and label rulebooks written
  (`analysis/SMELL-RULEBOOKS.md`), and the structural gates computed. Changes to
  the gate as first worded, made while writing the procedure and before any
  value was seen:
  9. Table ownership also needs at least two owning modules. A schema owned by
     one module cannot show a cross-owner link (`metric-degenerate`).
  10. The call-resolution gate is computed after the entry-point instrument (I4)
      passes calibration, and before any SC3 or DC2 value is inspected. Running
      an uncalibrated instrument on the corpus for the gate would break the
      calibrate-first rule. Its sample is call sites whose callee is defined in
      another file: a site cannot be known to be cross-module before it is
      resolved. SC3 and DC2 are `pending` in the eligibility table until then.
  11. The coverage comparison of A3 uses one computation at both time points
      (procedure G-6), not the frozen coverage value, so the two are like for
      like. A structural precondition is added: at least 20 linked named-module
      pairs, the minimum that can hold 10 exposed and 10 unexposed pairs.
- 2026-12-05, before any measurement. Literature check for A3 and A6.
  12. Position of H1. File-level studies of Java systems already report that
      file pairs affected by architectural smells co-change more than clean
      pairs (Sas et al., SN Computer Science, 2020, 14 systems; Bochicchio et
      al., Information and Software Technology, 2025). The first also reports
      that most co-changes are observed before the smell appears. H1 is
      therefore not claimed as a new association. What this study adds is the
      module-pair unit, ecosystems beyond Java, a catalog specific to modular
      monoliths, and a forward window with prior co-change as a control. Given
      the ordering result above, the prior co-change control is the central
      term of the model and its coefficient is reported next to the exposure
      coefficient.
  13. Candidate external detector for A6: Arcan 2, the tool behind both studies
      above, reported to analyze Java and C#. It is not yet confirmed: its
      license terms and whether it runs on the four JVM and .NET repositories
      are checked first, and the choice is fixed by a further entry here before
      it runs. If it cannot be used, the comparison is limited to the checkers
      the repositories already run.
  14. Gate rules amended after the first gate values and before any detector
      output (Amendments 1 to 4 of `analysis/SMELL-RULEBOOKS.md`): module
      assignment uses the matcher each frozen map was measured with; a file at
      a designated assembly location is shell wherever it sits; a resource
      class counts as a table's declaring class; four contestable passes
      (magento2, spree, orchardcore, plausible) are flagged. The gate was
      recomputed on all 30 repositories. Eligible repositories after the
      change: 27 for BE2, BE3, SC1, SC4, SC5; 15 for BE1, SC2, EV2, EV3; 13 for
      DC1, DC3, DC4, DC5, EV1 (before: 11); 24 for BE4 (before: 16). Results on
      the data-coupling smells are reported with and without the four flagged
      repositories.
  15. Gate run on the group D calibration references on 2026-12-06, before any
      detector output (`analysis/CALIBRATION.md`). One expectation failed: the
      canonical modular reference failed table ownership because nine tables
      are bound inside a module to a shared class outside every module.
      Amendment 5 of `analysis/SMELL-RULEBOOKS.md` assigns such a table to the
      module of the mapping declaration; Amendment 6 fixes three readings of
      the table list. The whole gate was re-run on the 30 repositories and on
      every reference state. No corpus value and no eligibility row changed.
- 2026-12-06, fourth version, after the gate values and before any detector
  output. Three independent adversarial reviews of the third version were
  read. Changes made for the reasons they gave:
  16. Ordering evidence. Entries 9 to 11 and 14 to 15 say a rule was written
      before a value was seen. Entries 9 to 11 share commit `a7568a6` with the
      gate values, and entry 15 shares an uncommitted change with the reference
      values, so that order is the authors' report and cannot be checked from
      history. No commit of this study was on a remote when this entry was
      written. From this version on, registration needs a pushed commit and a
      public timestamp deposit. Deposit identifier: to be recorded here.
  17. Calibrate-first was not followed for the gate. The gate ran on the 30
      corpus repositories on 2026-12-05 and on the references on 2026-12-06.
      The reference run then changed the instrument (Amendments 5 and 6). No
      corpus value changed, but the order was wrong and is stated.
  18. SC4 eligibility corrected (Amendment 7): the frozen `god_modules` rule is
      not computable on six repositories that the gate had marked eligible.
      SC4: 27 to 21.
  19. EV1 no longer needs two owning modules (Amendment 7): it compares a
      contract with the columns of its own model. EV1: 13 to 17.
  20. Table ownership becomes a recorded chain of three steps, with a narrow
      and a full reading and a dominant-owner flag (Amendment 8). Reason: the
      class-based rule dropped the strongest ownership evidence where tables
      are declared in schema files or reached through SQL text, which tied
      eligibility to the style of the data layer and left the raw SQL arm of
      DC1 and DC5 without targets. Not yet run. Eligibility before and after:
      to be recorded here.
  21. H1 fully specified: outcome counts, pairs without commits, a
      per-repository binomial model with a coupling-strength term, the
      repository as the unit of inference, a signed-rank test, and a floor of
      8 repositories. The merge-convention control is dropped because it is
      constant within a repository. The test is renamed lagged, since its
      outcome window is the frozen 12-month window. Reason: the third version
      named a mixed-effects regression without family, link, or test; pairs
      share modules; two repositories hold 77 percent of the linked pairs.
  22. Detector definitions per data layer are required before any run
      (rulebook Part 3). Reason: the gate alone needed six amendments for
      terms that had one generic sentence each.
  23. Pilots on the corpus check completion only, and the mutator also runs on
      one corpus copy per ecosystem with only the injected sites compared.
      Reason: a pilot on two repositories per ecosystem was most of each
      data-family stratum, and the references miss corpus data layers.
  24. Labels: a combination rule (both raters, reported as a band), pinned
      raters, archived responses. The sentence "An LLM never produces a value"
      is withdrawn: four values depend on labels.
  25. Oracle: fixed cells with sizes and a candidate universe for each
      unflagged draw; interval claims only; detectors with no cell are named.
  26. Scope tiers and a cut order fixed before any output. The
      `schema_separation` prediction is withdrawn as not estimable. A2 gets a
      minimum of 10 repositories per pair. The held-out set gets a decision
      rule. The gate is stated as a selection, with a floor sweep.
- 2026-12-07, before the Amendment 8 gate run and before any detector output.
  27. Registration by public push. Commit `995247d` (this plan, version four,
      with Amendments 7 and 8 and Part 3 of the rulebook) was pushed to the
      public repository of the study on 2026-12-07 at 13:41 UTC. The runs that
      follow start after that push. The timestamp deposit that version four
      asks for is not made yet; until it is, the public push is the only
      ordering evidence, and it is weaker than a deposit because the host can
      rewrite history. The deposit identifier is added here when it exists.
  28. Frozen-based detections defined (rulebook Part 3). While checking that
      the frozen graph files can be read, named-only cycle counts for the 30
      repositories were printed before this section was committed. They are
      SC1 inputs that Study B had already frozen in another form. The rule in
      the section was not changed after seeing them.
  29. First run of Amendment 8 (commit `b32eae9`). Narrow values reproduce
      the earlier gate on every repository and reference state. Eligibility
      after the first run: the data family 13 to 14 and EV1 17 to 18, both by
      one repository (backstage) whose tables are all created by migrations
      inside modules. The run exposed an instrument fault on the canonical
      reference and uneven readings across ecosystems; Amendment 9 fixes the
      readings and the gate is re-run. Counts after that re-run are recorded
      in the next entry.
  30. Second run of the gate, under Amendment 9, references first. The
      canonical reference now has 40 of 44 tables owned (26 in the first run);
      the four left sit in database schemas whose names match no module. No
      eligibility row differs from the first run. Final eligibility: 27 for
      BE2, BE3, SC1, SC5; 21 for SC4; 15 for BE1, SC2, EV2, EV3; 14 for DC1,
      DC3, DC4, DC5; 18 for EV1; 24 for BE4; SC3 and DC2 pending. Under the
      narrow reading the data family has 13 repositories; the one that enters
      only under the full reading is backstage. Dominant owners among the 14:
      n8n, ofbiz-framework, solidus, spree, wagtail.
- 2026-12-13, after the data-ownership instrument ran and before the write-up.
  31. Data family (DC4, DC1, DC5) measured on the 14 eligible repositories.
      Calibration and the mutation check are in `analysis/CALIBRATION.md`; the
      readings made while building the nine extractors are Amendment 10 of
      the rulebook. Departures from this plan: (a) the extractor agents'
      work was interrupted once by a usage limit and resumed; steps 1 to 3
      were repeated where outputs had been lost; (b) one hop for DC5 exists
      in two extractors only; (c) the transaction scopes of DC3 were not
      extracted; (d) the public timestamp deposit is still not made, so the
      ordering evidence for this run is the local commit history after the
      public push of `995247d`.
  32. Symbol graph (I2) run on the 15 repositories with a public surface:
      EV3 and the symbol reading of BE1. EV3 is reported without the wiring
      exclusion the plan asks for, because the wiring instrument has not run;
      it is an upper bound and labeled as such. Amendment 11 records the
      readings fixed after the run, including one that departs from the
      registered text (re-exports followed to the declaration).

