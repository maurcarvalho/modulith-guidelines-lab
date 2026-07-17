# Monotonicity check — evolutionary-architecture/evolutionary-architecture-by-example

- Clone URL: https://github.com/evolutionary-architecture/evolutionary-architecture-by-example.git
- Pinned SHA: 04c3f717d96f505d8355fac517c780904982d5bd
- Clone date: 2026-07-17
- Contract (EXPERIMENT_DESIGN.md, pre-registered): across chapters of increasing
  designed modularity, violation_rate non-increasing, cycle count non-increasing,
  Newman Q non-decreasing. Exempt (report, do not gate): CCI, Contract Stability,
  Dependency Attraction, ISI.
- Stage ordering as designed by the repo: Ch1 (namespace folders + NetArchTest) →
  Ch2 (compiler-enforced project modules) → Ch3 (Contracts extracted to a service) →
  Ch4 (Ch3 topology + tactical DDD inside Contracts). Ch3 and Ch4 are DISTRIBUTED
  systems: out-of-monolith-scope, measured for this series and flagged. Note also
  that Ch4's designed change is intra-module (tactical DDD), not an increase in
  module separation: designed modularity Ch3→Ch4 is at best equal, not greater.

## Gated metrics by chapter

| Metric | Ch1 | Ch2 | Ch3* | Ch4* | Gate | Result |
|---|---|---|---|---|---|---|
| violation_rate | 0.0 (0/10) | 0.0 (0/11) | 0.10 (1/10) | 0.10 (1/10) | non-increasing | **FAIL at Ch2→Ch3** (see below) |
| cycles (SCC > 1) | 0 | 0 | 0 | 0 | non-increasing | **PASS** |
| newman_q (file graph, module partition) | 0.6026 | 0.5758 | 0.6273 | 0.4073 | non-decreasing | **FAIL at Ch1→Ch2 and Ch3→Ch4** (see below) |

\* out-of-monolith-scope stages (distributed). Monolith-scope series (Ch1→Ch2):
violation_rate PASS (0→0), cycles PASS (0→0), newman_q FAIL (0.6026→0.5758).

## Exempt metrics (reported, not gated)

| Metric | Ch1 | Ch2 | Ch3* | Ch4* |
|---|---|---|---|---|
| dependency_attraction | 0.6667 | 0.8333 | 0.8333 | 0.8333 |
| contract_stability (v1.1.0→v1.2.0) | 1.0 | 1.0 | 1.0 | n/c no-release-tags |
| ISI (contract share) | 1.0 (17) | 1.0 (18) | 1.0 (11) | 0.90 (20) |
| CCI | n/c metric-degenerate (shared history across chapters) | — | — | — |
| instability_mean | 0.4167 | 0.5000 | 0.5278 | 0.5278 |
| api_boundary_ratio (domain pairs) | 1.0 | 1.0 | 1.0 | 1.0 |
| cross-domain-module reference sites | 2 | 2 | 2 | 2 |

## Reading of the two failures (instrument findings, per the group D contract)

**violation_rate Ch2→Ch3.** The single Ch3/Ch4 violation is the monolith Host
(`Fitnet/Src/Fitnet/Program.cs`) using `Common.Api`/`Common.Infrastructure`
namespaces with no direct package reference in `Fitnet.csproj`: it compiles only
because NuGet flows transitive dependencies. This is a real direct-graph gap in the
reference implementation (the .NET transitive-flow trap), located in the composition
root, not between domain modules; domain-module violations are 0 in all four
chapters, and the events-only refinement of Ch1's architecture tests shows 0
breaches. Both affected stages are out-of-monolith-scope. Verdict: the gate fails on
a letter-of-the-rule reading; the failure is informative about .NET direct-graph
semantics (direct vs transitive package references), not about the instrument
mis-ranking modularity of domain boundaries. If the gate is restricted to
domain-module edges (Host residual excluded), violation_rate is 0, 0, 0, 0: PASS.

**newman_q.** Both dips are edge-mass balance effects of the modularity measure, not
cross-boundary coupling growth: cross-domain-module sites are flat at 2 across all
four stages. Ch1→Ch2 (-0.027): layer-splitting each module into projects multiplies
intra-Contracts/Common files and shifts edge mass toward the two largest communities.
Ch3→Ch4 (-0.22): tactical DDD concentrates 96 of 178 file-graph edges inside
Contracts (66 of 133 files) and adds 26 Contracts→Common shared-kernel base-type
sites (Entity, IDomainEvent, BusinessRuleError). Newman Q penalizes a dominant
community (Q ≈ Σ e_ii − a_i² falls as one community's edge share a_i grows) even
when inter-module edges do not grow. The domain-only sensitivity variant
(Common/Host excluded: 0.7033, 0.6309, 0.6464, 0.4866) fails the same way, for the
same reason.

**Calibration statement (explicit, per protocol):** this group D reference is
expected to score high, and on the direct coupling evidence it does (0 domain-module
violations, 0 cycles, ABR 1.0, ISI 0.9-1.0, contract stability 1.0). The two gate
failures are INSTRUMENT PROBLEMS, not evidence against the reference: (1) Newman Q
on a file-level graph conflates community-size balance with boundary separation and
is unsafe as a monotonicity gate at this scale (5-6 modules, 78-133 files); any
gating use should be replaced or accompanied by a size-invariant quantity (e.g.,
inter-module edge fraction, or per-pair cross-module site counts, both flat-or-
decreasing here). (2) violation_rate at whole-system scope is sensitive to
composition-root idioms (transitive NuGet flow); scoping violations to domain-module
pairs makes the gate pass at 0 across all stages. Per the amendment rule, any
instrument change (adopting the domain-scoped violation gate and/or replacing the Q
gate) must be logged as a numbered amendment in analysis/CALIBRATION.md, and the
whole group D set re-run; this file records the evidence, it does not enact the
amendment.

Not run: the Ch1 NetArchTest suite (no dotnet SDK on the measurement host); the
self-test item of the calibration contract is pending a dotnet-equipped run
(read-verified: rules match the measured declared graph, and the scan found 0
breaches of them).
