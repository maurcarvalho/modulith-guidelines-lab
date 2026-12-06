# Smell Study Plan (pre-registered before any smell measurement)

Third version, written on 2026-12-05 before any detector below produced a number.
Earlier versions are commits `7a8b06e` and `3467f1e`. This version follows two
independent adversarial reviews of the second one; the changes and their reasons
are logged under Deviations.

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
distinct, and whether a smell observed today predicts coupling a year later.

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
- A detection that cannot be computed is `n/c` with a closed reason code. Two new
  codes are proposed: `no-table-ownership-map` and `no-composition-root`.
  `metric-degenerate` is reused for a map that covers too little of the code.
  New codes are added to `data/DICTIONARY.md` and `data/datapackage.json` in the
  commit that first uses them.
- Every smell value is produced by a deterministic script. An LLM never produces a
  value. It labels logged items under a written rulebook.
- The residual module is never a smell subject. Its size is reported as the core
  share already documented in the findings, and it is excluded from numerators
  and denominators unless a row below says otherwise.
- Every executed command is appended to `data/raw/<repo>/commands.sh`.
- Seed for every draw: 20261205.

## Eligibility gate (computed and committed before any intensity value)

A repository enters the denominator of a smell only if it passes that smell's
gate. The gate table, `data/derived/smells_eligibility.csv`, is computed first and
committed before any detector output is inspected, in the same way inclusion was
decided blind at screening.

| Gate | Applies to | Passes if | Otherwise |
|---|---|---|---|
| Map coverage | every smell | named-module coverage above 0.17, the floor below which the findings already treat CCI as vacuous | `metric-degenerate` |
| Public surface | BE1, SC2, EV2, EV3 | a public-surface convention exists (the 15 repositories where API boundary ratio is computable) | `no-public-surface-convention` |
| Table ownership | DC1, DC3, DC4, DC5, EV1 | a relational schema exists and at least half of its tables have a model in a named module | `no-table-ownership-map` |
| Call resolution | SC3, DC2 | on a seeded sample of 100 cross-module call sites in entry-point handlers, at least 70 resolve to a module | `tooling-failed` |
| Application shell | BE4 | a composition root exists apart from the framework | `no-composition-root` |

The enforced-versus-unenforced contrast is reported within ecosystem wherever the
eligible stratum is dominated by one or two ecosystems.

## Instruments

| ID | Instrument | What it extracts |
|---|---|---|
| I1 | Module graph | the frozen module-level edges (exists) |
| I2 | Symbol graph | syntax-tree extraction of exported symbols per module and cross-module references to symbols. On the four repositories sampled in the frozen graph, the same sampling frame applies |
| I3 | Wiring links | cross-module links made by explicit framework mechanisms: dependency-injection bindings and injections, service-container registrations, signal and event subscriptions. Autoloading and component scanning are excluded: they load the program and would flag every repository of some ecosystems by idiom |
| I4 | One-hop entry points | entry points (routes, controller actions, jobs, commands, message consumers) and the modules their handler unit references directly, each reference typed direct call or publish. No interprocedural call graph is built |
| I5 | Data ownership | table ownership map, database foreign keys, ORM association declarations, query and write targets including raw SQL table literals, transaction scopes, model columns |
| I6 | Clone index | token-based clone detection over named-module application code; tests, generated, and vendored code excluded; on sampled repositories, the frozen sampling frame |
| I7 | History | the frozen commit qualification rules, the release-tag series (up to the 12 most recent minor releases), and the checkout 12 months before the pinned SHA |

**Table ownership map (I5).** A table belongs to the named module that contains
its model or entity class. The owned-table share is the gate value above.

## Detections

Intensity is a rate with a stated denominator. A binary "occurs" view is reported
only as a secondary column and never as the claim.

### Boundary and encapsulation

| Smell | Detection | Intensity |
|---|---|---|
| BE1 Encapsulation Leakage | I2: cross-module references to symbols outside the target module's public surface | bypassing references over all cross-module references |
| BE2 Implicit Wiring | I3 minus I1: module pairs linked by an explicit framework mechanism with no declared or import-level edge | wiring-only pairs over all linked pairs |
| BE3 Shared Utility Creep | I2 on shared modules that are named modules (shared, common, core, lib, utils, support): exported symbols labeled domain-neutral or domain-specific | domain-specific symbols referenced by two or more modules over the shared surface; `metric-degenerate` where the only shared layer is the residual |
| BE4 App Logic Leakage | I2 on the application shell: branching units labeled domain logic or assembly | labeled domain-logic units over shell units; expected to be `n/c` for most repositories and reported as a case list |

### Structure and coupling

| Smell | Detection | Intensity |
|---|---|---|
| SC1 Cyclic Module Dependency | cycle check over I1, and over I1 plus I3 | share of named modules inside a strongly connected component, with and without wiring links |
| SC2 Modular Monolith in Name Only | BE1 rate and CCI (12 months) across declared modules | the pair, reported without a cut; excluded from SQ4 because it is defined by co-change |
| SC3 Over-Fragmentation | I4: distinct modules referenced per entry point | the distribution, with module size distribution alongside |
| SC4 God Module | the frozen `god_modules` rule on named modules | share of named modules flagged; per-module fan-in and size share |
| SC5 Duplicated Domain Rule | I6: clone pairs with sides in different named modules; a seeded sample of up to 100 pairs per repository labeled domain rule or boilerplate | cross-module pairs per mapped KLOC, and the labeled domain-rule share |

### Data and communication

| Smell | Detection | Intensity |
|---|---|---|
| DC1 Cross-Module Schema Access | I5: query targets owned by another module, through the ORM or a raw SQL literal | module pairs with such access over linked pairs |
| DC2 Synchronous Call Chain | I4: per entry point, direct cross-module references versus publish sites | direct share per entry point, as a distribution |
| DC3 Cross-Module Transaction Entanglement | I5: transactional scopes whose body, and the units it calls one hop away, write tables of two or more owners | such scopes over all transactional scopes; under-approximation stated |
| DC4 Cross-Boundary Referential Constraint | I5: links between tables of different owners, counted separately at two levels: database foreign keys, and ORM association declarations with no constraint | cross-owner links over all links between owned tables, per level |
| DC5 Multi-Owner Table | I5: owned tables with write sites in two or more modules (lexical, plus one hop) | such tables over owned tables; over-approximation stated |

### Evolution

| Smell | Detection | Intensity |
|---|---|---|
| EV1 Leaky Public Contract | I5 and I2: for each declared serializer, DTO, or event payload, fields that match a column of the owning model by name and type. Identifiers, timestamps, and status or type discriminators are excluded by a list fixed in the rulebook before any run | matched-field share per contract, as a distribution |
| EV2 Public Surface Bloat | I2 over the I7 release series | net surface growth per release and removed-symbol share |
| EV3 Dead Public Surface | I2: exported symbols with no inbound cross-module reference, excluding symbols reachable through an I3 registration | share of the public surface; an upper bound, since external consumers are invisible. Repositories that publish a plugin API are marked |

No cut is fixed for SC3, DC2, or EV1. Where a cut is useful for reading a
distribution, a sweep is reported, as in the frozen sensitivity analysis.

## Analyses

**A1. Computability and intensity (SQ1, SQ2).** The eligibility matrix (smell by
repository, with reason codes) and the intensity distributions on the eligible
stratum, by ecosystem.

**A2. Redundancy (SQ3).** Spearman correlation among smell intensities and
against the frozen Study B metrics, with the number of repositories behind each
pair stated. Pairs at |rho| >= 0.7 are reported as candidates to merge in the
catalog. Same stance as the metric-agreement analysis in the findings.

**A3. Prospective test (SQ4), the one confirmatory hypothesis.**

- *Time points.* T0 is the checkout 12 months before the pinned SHA. The frozen
  map is applied to the T0 tree. A repository is excluded if its named-module
  coverage at T0 differs from the pinned value by more than 10 points.
- *Unit.* An unordered pair of named modules with at least one dependency edge at
  T0 (a linked pair).
- *Exposure.* The pair carries at T0 at least one pair-level smell among BE1,
  BE2, SC1 (both modules in one cycle), SC5 (unlabeled cross-module clone), DC1,
  and DC4, each only where the repository passes that smell's gate.
- *Outcome.* Co-change of the pair in the 12 months after T0: commits touching
  both modules over commits touching either, under the frozen commit
  qualification rules.
- *Controls.* Co-change of the same pair in the 12 months before T0, the sizes of
  the two modules, and the repository's merge convention. Comparison is within
  repository.
- *Model.* A mixed-effects regression of future co-change on exposure and the
  controls, with a random intercept per repository.
- *Hypothesis H1.* Exposed linked pairs have higher future co-change than
  unexposed linked pairs, after the controls. One two-sided test at 0.05.
- *Inclusion.* Repositories with at least 10 exposed and 10 unexposed linked
  pairs and 24 months of qualifying history. The number included is stated.
- *Secondary, descriptive.* The same contrast per smell, as Cliff's delta per
  repository, without tests.

A null or reversed result is reported with the same prominence as a positive one.
The test shows prediction, not cause.

**A4. Trajectories (descriptive).** The pair-level detectors of A3 are run at
each release in the I7 series. Reported per smell: rate per release, and for
smelly pairs, whether the smell is still present at later releases. Map drift per
release is reported and a release that fails the A3 coverage rule is dropped.

**A5. Module-map sensitivity.** The pair-level detectors are rerun under one
alternative decomposition that needs no judgment: the top-level directory
partition of the application code. Reported: rank agreement of each smell's
intensity across repositories between the two maps, and which smells change most.

**A6. Comparison with checkers already in place.** For repositories whose CI
runs a dedicated boundary checker (from the frozen adoption table), the checker's
own output at the pinned SHA is compared with the BE1 and SC1 flags. One
established architectural-smell detector is also run on the JVM and .NET subset;
it is chosen after a literature check and named in an amendment before it runs.
Only overlap is claimed, since those tools implement other catalogs.

## Labels and the oracle (SQ5)

Semantic labels are needed for BE3, BE4, SC5, and the compensation-handler
judgment in DC3.

- A written rulebook per label, committed before labeling.
- Two independent LLM raters label every item from its logged snippet. Raw
  agreement and Cohen's kappa are reported as rater consistency, not as validity.
- **Oracle.** For each detector and label, three seeded strata: items the raters
  disagree on, items both flag, and candidate items neither flags. An author
  adjudicates the disagreements first, then samples of the other two strata. The
  total author budget is 300 items for the whole study, spent in this order: data
  family, BE2, SC5, BE3, the rest. The adjudicated set is published with the
  artifact as a labeled benchmark.
- Confirmed share (precision) comes from the flagged strata. Miss rate comes from
  the unflagged stratum and is reported as a bound, with cell sizes.
- `verified_share` is recorded; unverified labels are provisional.

## Calibration (precondition for the corpus run)

1. Every detector runs first on the group D references covered by the calibration
   contract. Each reported occurrence is individually explained in
   `analysis/CALIBRATION.md`.
2. A scripted mutator injects known violations into copies of those references.
   Each detector must flag them. This is an instrument check, not a recall
   estimate, and it exists only for the ecosystems that have a reference.
3. An instrument change after seeing calibration output is a numbered amendment
   and re-runs the whole group D set. The instrument is fixed, never the data.
4. Each detector is piloted on two corpus repositories per ecosystem. Pilot
   output is discarded and recomputed in the full run.

**Runtime case study (optional).** On at most two repositories whose test suite
runs in under one hour, the suite is executed with SQL statements and call stacks
recorded, and observed cross-module table access is compared with DC1 and DC5. It
is reported as a case study. It does not estimate recall for the corpus.

## Held-out set

The 21 held-out repositories are not a random sample and are not used to
replicate prevalence. Where an instrument exists for the ecosystem and the
repository passes the gates, they are used for two things: the direction of H1,
and the within-ecosystem contrasts. The number that remains is stated.

## Predictions stated in advance

| Contrast | Prediction |
|---|---|
| H1: future co-change, exposed versus unexposed linked pairs | higher for exposed pairs |
| DC1 and DC4 intensity where `schema_separation` is recorded, within the Rails stratum and within the Django stratum | lower where recorded; small strata, reported descriptively |
| Every smell, enforced versus unenforced arm, within ecosystem | no prediction; reported |
| Direction of H1 on the held-out set | same sign |

## Order of execution

Eligibility gate, committed. Then I5 and DC4, DC1, DC5, DC3; I2 and BE1, EV3, EV2,
BE3, EV1, BE4; I6 and SC5; I3 and BE2, SC1 with wiring; I4 and SC3, DC2; SC4 and
SC2. Then A3 at T0, A4, A5, A6, the oracle, and the held-out set. A detector that
is not executed is reported as not attempted, not as absent.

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
