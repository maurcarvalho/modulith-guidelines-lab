# Smell Study Plan (pre-registered before any smell measurement)

Written on 2026-12-05 and revised the same day, before any detector below produced
a number. The first version (commit `7a8b06e`) derived eight smells from frozen
values as proxies. This revision replaces those proxies with the detection each
smell is defined by; the change is logged under Deviations.

The 30-repo corpus at tag `data-freeze-v2` is not changed by anything in this plan:
its tables, figures, and verdicts stay as frozen. Every smell result lands in
separate files and is reported separately.

## Purpose

A companion literature review proposes a catalog of seventeen architectural smells
for modular monoliths in four families (boundary and encapsulation BE1-BE4,
structure and coupling SC1-SC5, data and communication DC1-DC5, evolution EV1-EV3),
each paired with a build-time detection. That review names prevalence measurement on
open-source systems as its first open direction. This study implements every
detection and measures it on the frozen corpus.

Questions:

- **SQ1.** For each smell, in how many repositories does it occur, and at what
  intensity?
- **SQ2.** For each smell and ecosystem, is the detection computable, and at what
  cost?
- **SQ3.** For each detector, what are its precision and its recall?
- **SQ4.** Do the prevalence results replicate on the 21 held-out repositories?

No compliance ranking, no causal claim, no inferential statistics. Population
statement: the repositories measured, nothing broader.

## What is already known (stated for honesty)

Frozen values exist for cycles, god modules, violations, and CCI, and were known to
the authors when this plan was written. They touch SC1, SC4, BE1, and SC2. For those
four smells the frozen value is reported next to the new detector's value, and the
pre-registration claim covers only the new detector.

## Rules that hold throughout

- Module maps are consumed as frozen (`data/module-maps/`) and never revised.
- Checkouts are the SHAs pinned in `data/repos.csv`.
- A detection that cannot be computed is `n/c` with a closed reason code. Two new
  codes are proposed: `no-table-ownership-map` and `no-composition-root`. They are
  added to `data/DICTIONARY.md` and `data/datapackage.json` in the commit that first
  uses them.
- Every smell value is produced by a deterministic script. An LLM never produces a
  value. It assigns semantic labels to logged items under a written rulebook, as
  described under Semantic labels.
- Every executed command is appended to `data/raw/<repo>/commands.sh`.
- Seed for every draw: 20261205.

## Sets

- **Corpus:** the 30 repositories. Primary results.
- **Held-out:** the 21 repositories of extension E1, same detectors, reported
  separately first, then pooled over 51 as a secondary view.
- **Calibration:** the group D references, plus mutated copies (see Recall).

## Instruments

Each instrument is built once per ecosystem and serves several smells.

| ID | Instrument | What it extracts |
|---|---|---|
| I1 | Module graph | the frozen module-level edges (exists) |
| I2 | Symbol graph | syntax-tree extraction of every exported symbol per module and every cross-module reference to a symbol, at the pinned SHA and at each release tag in the series |
| I3 | Wiring graph | cross-module links created by framework mechanisms and resolved to module pairs: dependency-injection registrations and injections, component scanning, autoloaded constants, signals, service containers, event publish and subscribe sites |
| I4 | Entry-point call graph | entry points (routes, controllers, jobs, commands, message consumers) and the static interprocedural call graph reachable from each, with every node attributed to a module and every edge typed direct or asynchronous |
| I5 | Data ownership | table ownership map, foreign keys, query and write targets including raw SQL table literals, transaction scopes, and the column set of each model |
| I6 | Clone index | token-based and syntax-tree clone detection over application code; tests, generated, and vendored code excluded |
| I7 | History | commit-level module spans and the release-tag series (minor releases, up to the 12 most recent) |

**Table ownership map (I5).** A table belongs to the module that contains its model
or entity class under the frozen module map. Tables whose model sits in the
residual module are unowned; they are excluded and their share is reported.

## Detections

Every smell is measured by the detection the catalog defines for it.

### Boundary and encapsulation

| Smell | Detection | Occurs if | Intensity |
|---|---|---|---|
| BE1 Encapsulation Leakage | I2: cross-module references to symbols outside the target module's public surface. The surface is the declared one where a convention exists; elsewhere `n/c` (`no-public-surface-convention`) | at least one such reference | share of cross-module references that bypass the surface; frozen violation rate alongside |
| BE2 Implicit Wiring | I3 minus I1: module pairs linked through a framework mechanism with no declared or import-level edge | at least one such pair | count of wiring-only pairs and their share of all module pairs linked |
| BE3 Shared Utility Creep | I2 on each shared module (the residual module or a module named shared, common, core, lib, utils, or support): every exported symbol labeled domain-neutral or domain-specific; fan-in rank from I1 | at least one domain-specific symbol referenced by two or more modules | share of the shared surface that is domain-specific; fan-in rank |
| BE4 App Logic Leakage | I2 and I4 on the application shell where one exists apart from the framework: imports of module internals, and branching units in the shell labeled domain logic or assembly | at least one domain-logic unit | count; else `no-composition-root` |

### Structure and coupling

| Smell | Detection | Occurs if | Intensity |
|---|---|---|---|
| SC1 Cyclic Module Dependency | cycle check over I1, recomputed over I1 plus I3 | at least one cycle | cycle count and largest cycle, with and without wiring edges |
| SC2 Modular Monolith in Name Only | boundary references from BE1 and change coupling from I7 across declared modules | BE1 occurs and CCI (12 months) > 0.2 | the pair; `no-declared-graph` in group C |
| SC3 Over-Fragmentation | I4: number of modules reached per entry point | median modules per entry point >= 4 | distribution of modules per entry point; module size distribution |
| SC4 God Module | I1 fan-in, module size, and I7 change breadth (share of commits touching the module) | the frozen `god_modules` rule holds, or one module is touched by more than half of the commits | per-module fan-in, size share, change breadth |
| SC5 Duplicated Domain Rule | I6: clone pairs whose two sides sit in different named modules, each pair labeled domain rule or boilerplate | at least one pair labeled domain rule | domain-rule pairs per KLOC; all cross-module pairs per KLOC |

The SC2 cut uses the 0.2 default that predates the corpus. The SC3 cut of four
modules is fixed here, before any entry-point distribution has been computed.

### Data and communication

| Smell | Detection | Occurs if | Intensity |
|---|---|---|---|
| DC1 Cross-Module Schema Access | I5: query targets owned by another module, through the ORM or a raw SQL literal | at least one | count; share of cross-module edges that target persistence |
| DC2 Synchronous Call Chain | I4: per entry point, the longest chain of direct cross-module calls and the ratio of direct to asynchronous cross-module edges | an entry point with a direct chain through three or more modules | chain-length distribution; direct-call share per entry point |
| DC3 Cross-Module Transaction Entanglement | I5 transaction scopes followed through I4: tables written inside one transactional scope, with owners | a scope writing tables of two or more owners | count of such scopes; share of all transactional scopes; presence of a compensation handler |
| DC4 Cross-Boundary Referential Constraint | I5: foreign keys whose two tables have different owners | at least one | count; share of all foreign keys |
| DC5 Multi-Owner Table | I5 write sites followed through I4: tables, and columns where resolvable, written from two or more modules | at least one | count; share of owned tables |

### Evolution

| Smell | Detection | Occurs if | Intensity |
|---|---|---|---|
| EV1 Leaky Public Contract | I5 and I2: for every declared serializer, DTO, or event payload, fields that match a column of the owning model by name and type | more than half of a contract's fields match | matched-field share per contract and per repository |
| EV2 Public Surface Bloat | I2 over the I7 release series: exported-symbol count per release | the count never decreases across the series and grows overall | growth per release; removed-symbol share |
| EV3 Dead Public Surface | I2: exported symbols with zero inbound cross-module references | at least one | share of the public surface; external consumers are invisible and that is stated |

## Semantic labels

Four detections need a label a script cannot assign: BE3 (domain-neutral or
domain-specific), BE4 (domain logic or assembly), SC5 (domain rule or boilerplate),
and the compensation-handler judgment in DC3.

- A written rulebook per label, committed before labeling, in the style of
  `analysis/ISI_Classification_Rulebook.md`.
- The full population is labeled where it has at most 500 items per repository;
  above that, a seeded sample of 500.
- Two independent LLM raters label every item from the logged snippet. Agreement is
  reported (raw and Cohen's kappa). Disagreements are adjudicated by a third pass
  that sees both rationales, and both original labels stay in the log.
- An author verifies a seeded sample of 60 items per label, stratified by
  ecosystem. `verified_share` is recorded, and unverified labels are provisional.

## Calibration (precondition for the corpus run)

1. Every detector runs first on the group D references. Each reported occurrence
   is individually explained in `analysis/CALIBRATION.md`.
2. An instrument change after seeing calibration output is a numbered amendment in
   `analysis/CALIBRATION.md` and re-runs the whole group D set. The instrument is
   fixed, never the data.
3. Each detector is piloted on two corpus repositories per ecosystem before the
   full run. Pilot output is discarded and recomputed in the full run.

## Precision (SQ3)

For each detector, a seeded sample of 60 flagged occurrences across the corpus,
stratified by ecosystem, is checked against the source. Two LLM raters check all
60; an author checks all 60 for the data-family detectors and 30 for the others.
Reported: confirmed share per detector and rater agreement.

## Recall (SQ3)

Two independent estimates.

**Seeded mutations.** For each smell and ecosystem, 10 violations are injected into
copies of the group D references by a scripted mutator (for example, a foreign key
across two modules, a write to another module's table, a deep import, a copied
validation). The mutator's design is committed before the detector is run on its
output. Reported: share of injected violations flagged.

**Runtime validation.** On one repository per ecosystem, chosen as the first in
seeded order whose test suite runs inside a 6-hour budget, the suite is executed
with SQL statements, transaction boundaries, and call stacks recorded. Each
statement is attributed to the calling module. Observed cross-module table access,
multi-owner writes, and multi-module transactions are compared with what the static
detectors of DC1, DC3, DC5, and BE2 reported. Reported per detector: observed at
runtime and found statically, observed only at runtime, found only statically. A
repository whose suite cannot be run is `tooling-failed` and the next in order is
tried. This is a validation of the detectors, not a second prevalence estimate:
test suites exercise only part of the system.

## Cross-checks

- The symbol graph (I2) is compared with the frozen graph on module-level edges,
  as extension E2 did.
- For SC1, SC4, BE1, and SC2, the new value is reported next to the frozen value.
- The first version's proxies (string-reference counts for BE2, commit span for
  SC3) are reported next to the literal detection as convergent evidence.

## Predictions stated in advance

| Contrast | Prediction |
|---|---|
| DC1 and DC4 intensity, repositories with `schema_separation` true versus false in the frozen adoption table (15 versus 15) | lower where schema separation is recorded |
| BE2 wiring-only pairs, enforced versus unenforced arm | no prediction; reported |
| DC1, DC3, DC4, DC5 intensity, enforced versus unenforced arm | no prediction; reported |
| SC5 domain-rule pairs per KLOC, enforced versus unenforced arm | no prediction; reported |
| Direction of each corpus contrast on the held-out set | same sign |

A prediction that fails is reported with the same prominence as one that holds.

## Order of execution

I5 and DC4, then DC1, DC5, DC3; I2 and BE1, EV3, EV2, BE3, BE4, EV1; I6 and SC5; I3
and BE2, SC1 with wiring; I4 and SC3, DC2, with DC3 and DC5 re-run through the call
graph; SC4 and SC2; recall estimates; held-out set. A detector that is not executed
is reported as not attempted, not as absent.

## Reporting

- Per repository and smell: `data/derived/smells_long.csv` (occurs, intensity,
  computable, reason code, instrument). Its schema is added to
  `data/datapackage.json` and `data/DICTIONARY.md` in the commit that creates it.
- Raw detector output: `data/raw/<repo>/smells/`.
- Write-up: `analysis/SMELL-FINDINGS.md`, with a prevalence matrix (smell by
  repository), a computability and cost matrix (smell by ecosystem), precision and
  recall per detector, label agreement, and the held-out replication.

## Deviations

Append-only. Any departure from this plan is logged here with date and reason.

- 2026-12-05, before any measurement. The first version (commit `7a8b06e`) read
  four smells from frozen values and derived four more from frozen raw files as
  proxies. This revision implements the catalog's own detection for all seventeen,
  adds recall estimates (seeded mutations and runtime validation), full-population
  double-rated labels, and the held-out set. Reason: the proxies were chosen to
  limit effort, not for validity.
