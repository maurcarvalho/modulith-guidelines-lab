# Smell Study Plan (pre-registered before any smell measurement)

Written on 2026-12-05, before any detector below produced a number. The 30-repo
corpus at tag `data-freeze-v2` is not changed by anything in this plan: its tables,
figures, and verdicts stay as frozen. Every smell result lands in separate files and
is reported separately.

## Purpose

A companion literature review proposes a catalog of seventeen architectural smells
for modular monoliths in four families (boundary and encapsulation BE1-BE4,
structure and coupling SC1-SC5, data and communication DC1-DC5, evolution EV1-EV3),
each paired with a build-time detection. That review names prevalence measurement on
open-source systems as its first open direction. This study measures, on the frozen
corpus, how often each smell occurs and how well each detection can be computed per
ecosystem.

Questions:

- **SQ1.** For each smell, in how many of the 30 repositories does it occur, and at
  what intensity?
- **SQ2.** For each smell and ecosystem, is the detection computable from a pinned
  checkout without building or running the system?
- **SQ3.** For the detectors new to this study, what share of flagged occurrences is
  confirmed on manual inspection?

No compliance ranking, no causal claim, no inferential statistics. Population
statement: the same 30 repositories, nothing broader.

## What is already known (stated for honesty)

Four smells are read from values frozen before this plan existed. Their numbers were
known to the authors when the plan was written, so pre-registration does not apply
to them. It applies in full to tiers B, C, and D.

## Rules that hold for every tier

- Module maps are consumed as frozen (`data/module-maps/`) and never revised.
- Checkouts are the SHAs pinned in `data/repos.csv`.
- A detection that cannot be computed is `n/c` with a closed reason code. Existing
  codes are reused. Two new codes are proposed: `no-table-ownership-map` (tables
  cannot be attributed to modules from the checkout) and `no-composition-root` (the
  application shell is the framework itself). They are added to
  `data/DICTIONARY.md` and `data/datapackage.json` in the commit that first uses
  them.
- Detectors are deterministic scripts. An LLM is used only where a sampled item
  needs a semantic label; every sampled item and label is logged, and labels are a
  first pass until an author verifies them.
- Every executed command is appended to `data/raw/<repo>/commands.sh`.

## Tier A. Read from frozen values (no new computation)

| Smell | Occurrence rule | Reported intensity | Coverage |
|---|---|---|---|
| SC1 Cyclic Module Dependency | `cycles` >= 1 | cycle count, largest cycle size | 30/30 |
| SC4 God Module | `god_modules` >= 1 under the frozen rule | count, dependency attraction, maximum fan-in | 30/30, `metric-degenerate` where recorded |
| BE1 Encapsulation Leakage | `violations` >= 1 | violation rate, API boundary ratio where computable | 19/30 with a declared graph |
| SC2 Modular Monolith in Name Only | `violations` >= 1 and CCI (12 months) > 0.2 | the pair (violation rate, CCI) | repositories with both values |

The SC2 cut uses the 0.2 default that predates the corpus, so no cut is chosen
after seeing the data. Group C repositories declare no boundaries; SC2 is `n/c`
(`no-declared-graph`) there and that is expected data.

## Tier B. Derived from frozen raw files (new scripts, no new extraction)

| Smell | Proxy and rule | Limit stated in the write-up |
|---|---|---|
| BE2 Implicit Wiring | counts in `string_reference_channels`; occurs if at least one cross-module site is recorded | channel keys differ per ecosystem; where only totals exist, the cross-module share is reported as unknown |
| SC3 Over-Fragmentation | from the frozen CCI span histogram: mean module span per commit and share of qualified commits spanning three or more modules, next to module count | change span stands in for calls per workflow; reported as a continuous value, no binary flag |
| EV2 Public Surface Bloat | from `contract_stability_detail`: net surface growth between the two frozen release tags and share of symbols removed; occurs if the surface grew and nothing was removed | two points are not a trend; 28/30 computable |
| BE3 Shared Utility Creep (structure part) | fan-in rank of the shared module, identified from the frozen map as the residual module or a module named shared, common, core, lib, utils, or support | fan-in shows a shared layer is central, not that it holds domain logic; the content part is in tier C |

## Tier C. New measurement on the pinned checkouts

All data-family detectors depend on a **table ownership map**: a table belongs to
the module that contains its model or entity class under the frozen module map.
Tables whose model sits in the residual module are unowned; they are excluded and
their share is reported.

| Smell | Detector | Known bias |
|---|---|---|
| DC4 Cross-Boundary Referential Constraint | foreign keys (schema dump, migrations, or ORM association declarations) whose two tables have different owners; count and share of all foreign keys | none expected beyond ownership-map coverage |
| DC1 Cross-Module Schema Access | references from one module to a persistence model or table literal owned by another; count and share of cross-module edges | misses string-built queries |
| SC5 Duplicated Domain Rule | token-based clone detection, minimum 50 tokens, pairs whose two sides sit in different named modules; tests, generated, and vendored code excluded; pairs per KLOC. Up to 10 pairs per repository (seeded draw) labeled domain rule or boilerplate | clone presence over-reports; the labeled sample bounds it |
| DC5 Multi-Owner Table | tables with lexical write sites (create, update, save, delete, insert) in two or more modules | over-approximation: dynamic dispatch and shared base classes inflate it |
| EV3 Dead Public Surface | exported symbols with zero inbound cross-module references, as a share of the public surface | only where a public-surface convention exists (15 repositories); external consumers are invisible |
| DC2 Synchronous Call Chain | share of cross-module edges that are direct calls versus publish or subscribe sites, and the longest direct-call path in the module graph | graph-level proxy; per-workflow ratios are not attempted |
| BE3 Shared Utility Creep (content part) | up to 20 symbols per shared module (seeded draw) labeled domain-neutral or domain-specific | sampled, LLM first pass |

Seed for every draw in this study: 20261205.

**Order of execution.** DC4, DC1, SC5, DC5, EV3, DC2, BE3 content. Each detector is
piloted on two repositories per ecosystem before the corpus run. A detector that is
not executed is reported as not attempted, not as absent.

## Tier D. Attempted, expected to be partial

| Smell | Detector | Expected coverage |
|---|---|---|
| DC3 Cross-Module Transaction Entanglement | transaction blocks whose body lexically names models of two or more owners | under-approximation: writes reached through calls are not followed |
| EV1 Leaky Public Contract | where a serializer or DTO layer is declared: share of contract fields that match a column of the owning model by name and type | seeded subset of 10 repositories, 5 per arm |
| BE4 App Logic Leakage | where an application shell distinct from the framework exists: imports of module internals from the shell | `no-composition-root` expected for most framework-centered repositories |

## Calibration (precondition for tier C and D corpus runs)

1. On the group D references, every tier C and D detector runs first. Each reported
   occurrence is individually explained in `analysis/CALIBRATION.md`.
2. On the authors' reference implementation with its three seeded violations (BE1,
   SC1, DC1), each seeded violation must be flagged.
3. An instrument change after seeing calibration output is a numbered amendment in
   `analysis/CALIBRATION.md` and re-runs the whole group D set. The instrument is
   fixed, never the data.

## Precision check (SQ3)

For each tier C and D detector, a seeded sample of up to 30 flagged occurrences
across the corpus, stratified by ecosystem, is checked against the source by an
author. Reported: confirmed share per detector. Recall is not estimated, except on
the seeded calibration cases.

## Predictions stated in advance

| Contrast | Prediction |
|---|---|
| DC4 and DC1 intensity, repositories with `schema_separation` true versus false in the frozen adoption table (15 versus 15) | lower where schema separation is recorded |
| DC1, DC4, DC5 intensity, enforced versus unenforced arm | no prediction; reported |
| SC5 pairs per KLOC, enforced versus unenforced arm | no prediction; reported |

A prediction that fails is reported with the same prominence as one that holds.

## Reporting

- Per repository and smell: `data/derived/smells_long.csv` (occurs, intensity,
  computable, reason code, tier). Its schema is added to `data/datapackage.json`
  and `data/DICTIONARY.md` in the commit that creates it.
- Raw detector output: `data/raw/<repo>/smells/`.
- Write-up: `analysis/SMELL-FINDINGS.md`, with a prevalence matrix (smell by
  repository), a computability matrix (smell by ecosystem), and the precision
  table.
- Tier is shown next to every number so a proxy is never read as a direct
  detection.

## Deviations

Append-only. Any departure from this plan is logged here with date and reason.
