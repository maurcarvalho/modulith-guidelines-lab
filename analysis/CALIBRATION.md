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
