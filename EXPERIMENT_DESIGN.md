# Experiment Design

This is the canonical protocol. It merges the Study A/B design with the group
structure and graph-health metrics of the earlier roster (`repos.json`, README).
Where any other document disagrees with this one, this one governs.

## Research questions

- **RQ1 (adoption / Study A):** To what extent do active open-source monolithic codebases adopt the practices the guidelines prescribe: declared and CI-enforced module boundaries (G1), boundary-health tracking (G2), staged scalability mechanisms (G3), migration preparation (G4), module-aware pipelines (G5), and module-scoped observability (G6)?
- **RQ2 (distributions / Study B):** What values do the guidelines' statically computable metrics take across real codebases, and where do the paper's proposed default thresholds fall within those distributions?
- **RQ3 (discrimination / Study B):** Do the metrics separate repositories with enforced boundaries from repositories without them (the Enforcement Gap made measurable at population scale)?
- **RQ4 (sensitivity):** How do gate outcomes (b_m-style and g_m-style pass/fail) change as thresholds vary around the proposed defaults?

## Corpus structure: groups and roles

The sampling frame is `repos.json` (machine-readable, absorbs the REPO_CANDIDATES.md seeds); REPO_CANDIDATES.md keeps the per-ecosystem rationale. Screening consumes the frame and produces `data/repos.csv`.

| Group | Role | Counts toward the 30? |
|---|---|---|
| **A** — GitLab-scale claimants | Primary subjects: strongest claims at largest scale | Yes, when criteria pass; time-boxed or sampled |
| **B** — Large production claimants | Primary subjects | Yes |
| **C** — No-claim / majestic monolith | **Control group** (the unenforced arm RQ3 needs) | Yes |
| **D** — Designed references | **Instrument calibration**, outside the corpus | No; measured first, reported separately |
| **X** — Annex giants (kernel, IDE, browser, orchestrator) | Optional stress-test annex | No; fails criterion 1, reported separately if done at all |
| **TOOL** | Instruments (packwerk, packs, pack_stats, spring-modulith) | Never measured |

**Calibration contract (precondition to all measurement, pre-registered here):** the pass criteria are orderings and monotonicity, never absolute values ("score high" invites tuning the instrument to the references, which would reproduce the exact circularity this lab exists to fix).

- *Monotonicity check* (`evolutionary-architecture-by-example`, chapters in increasing designed modularity): violation_rate non-increasing, cycle count non-increasing, Newman Q non-decreasing across chapters. Exempt from the monotonicity gate, with reasons: CCI (chapters share one git history), Contract Stability (no per-chapter releases), Dependency Attraction (module counts too small for the ratio to be meaningful), ISI (per-chapter samples too small; report, do not gate).
- *Ordering check* (on metrics computable for both groups, i.e., not requiring a declared graph): the group D median must beat the group C median on Newman Q (module-map partition), cycle count per module, and mean instability. Additionally, D repos that ship executable architecture tests (kgrzybek, xsreality) must pass their own declared gates when we run them.
- *Amendment rule*: any instrument change made after seeing the first D results is logged as a numbered, dated amendment in `analysis/CALIBRATION.md` (what changed, why); after any amendment the entire D set re-runs; per-repo tuning is prohibited. The amendment log is the audit trail that calibration was not fitted.

If calibration fails after honest amendment attempts, the instrument is wrong: fix it before touching any subject. Group D is exempt from the inclusion criteria below (size, activity, production signal); its job is validation, not evidence.

*Post-calibration note (2026-07-17): the check ran; violation_rate and cycles passed, newman_q was falsified as a boundary-quality signal and demoted to a descriptive companion metric by Amendment 1 in analysis/CALIBRATION.md. Amendment 2 (bot-author exclusion from CCI) was also adopted. Both amendments were approved by the researcher on 2026-07-17; calibration PASSED and Phase 2 was authorized. The registered text above is unchanged; the amendment log is the record of what the calibration taught.*

*Post-freeze note (2026-12-05): one more designed reference, `railswhey/app` (one Rails application at 28 staged branches), was measured after the calibration verdict and the data freeze and recorded as a supplementary group D staged reference. It is reported under the same gates for information in analysis/CALIBRATION.md; it is outside the registered contract above, does not change the verdict or the frozen group D medians, and is not a corpus subject (it fails inclusion criteria 2 to 5). The corpus remains 30 repositories.*

**Control expectation:** if any group C repo outscores the A/B median, that is a headline finding, not an error.

**Annex tier X:** roster entries that are not single-deployable applications (Linux, Chromium, Kubernetes, IntelliJ, NetBeans, Eclipse Platform, LibreOffice, VS Code) leave the corpus at screening but may be analyzed later as a separately reported annex; their declared-boundary tooling (checkdeps, OSGi manifests) is excellent ground truth even though they are out of population.

## Two studies over one corpus

### Study A — Guideline adoption census (all 30 repos)
Binary/ordinal facts per repo, collected from configuration and code presence, no thresholds involved:
- G1: boundary declaration mechanism present? (Nx enforce-module-boundaries, dependency-cruiser rules, packwerk, import-linter, ArchUnit, Spring Modulith, eslint boundaries, deptrac, or none) | enforced in CI (blocking) or advisory?
- G2: any boundary-health trend tracked? (code-owners per module, danger rules, custom lint budgets)
- G3: evidence of staged scaling (per-module schema separation, cache tier, worker extraction) vs monolithic-only
- G4: versioned contracts/events? compensation logic present where cross-module workflows exist?
- G5: module-aware CI (affected-only builds: nx affected, turborepo, bazel, path filters) vs whole-repo pipelines
- G6: instrumentation presence (OpenTelemetry/StatsD/Prometheus clients), module-attributed or global
Output: prevalence table = the paper's "how the field actually behaves" evidence.

### Study B — Metric distributions and threshold placement (computable subset)
Per-repo values for every metric computable in that ecosystem (see MEASUREMENT_PLAYBOOK.md for the computability matrix). Core set expected computable almost everywhere:
- **Change Coupling Index** (language-agnostic: git history + module map) — the single most important distribution, tests the 0.2 default
- **Dependency Attraction** and **Complexity Concentration** (import graph per ecosystem)
- **API Boundary Ratio / Encapsulation Leakage proxies** (public-surface conventions per ecosystem)
- **Contract Stability** (export/API diff between two release tags)
- **ISI** on a stratified sample of cross-module dependencies (LLM-assisted classification with logged verification sample)
- **Graph health family** (merged in from the roster design; computable wherever a declared graph exists): declared-vs-actual **violations** and violation rate (actual edges absent from the declared graph: the Enforcement Gap measured directly), cycles (SCCs with >1 module), max/median fan-in and fan-out, mean Martin instability, Newman Q modularity on the declared partition, god modules (fan > 3x median). Group C repos have no declared graph: graph-health metrics still compute on the inferred module map; violations are `n/c` with reason `no-declared-graph`, and that absence is itself a Study A datum.
Every repo also records **module count** as a first-class covariate: several metrics scale with granularity (see threats), and the metric-vs-module-count view is a pre-registered analysis, not an afterthought.
Plus RQ3 grouping: repos WITH enforcement tooling (from Study A) vs WITHOUT. The per-repo verdict label (modular / partially-modular / coupled-monolith) from the evaluator agent survives only as case-vignette texture, never as a headline claim.

## Unit of analysis and module mapping

Unit = repository at a pinned SHA. Every metric needs a module map; the inference protocol (MEASUREMENT_PLAYBOOK.md §2) uses, in priority order: (1) explicit boundary config (packwerk packages, Nx projects, import-linter contracts); (2) documented architecture (README/docs module list); (3) dominant source-tree convention (top-level packages/apps/engines/components). Repos where no defensible module map exists are excluded at screening (that exclusion count is itself a finding).

## Sampling frame and inclusion criteria

Target: **30 repos** from the merged frame (`repos.json` groups A, B, C). The criteria apply to subjects only; group D (calibration) and group X (annex) are outside them. Include if ALL hold:
1. Self-described or structurally evident monolith/modular monolith (single deployable web application or platform; not a library, not a microservices constellation)
2. Real production usage signal (adoption, hosted product, or plugin ecosystem)
3. Active: >= 200 commits in the last 24 months
4. History depth: >= 2 years of commit history (CCI needs it)
5. Size: >= 50k LOC of application code (excludes toys)
6. A defensible module map per the protocol
Stratify the final 30 across ecosystems (target: ~8 Ruby/Rails, ~8 TS/JS, ~5 Python, ~4 PHP, ~3 JVM, ~2 other) and across enforcement status: **at least 8 repos with blocking enforcement tooling and at least 8 without**, or RQ3 dies quietly. Within the Rails stratum, deliberately seek both packwerk adopters and non-adopters: Rails-with vs Rails-without packwerk is the one clean within-ecosystem contrast available for RQ3.

**Blind screening rule (pre-registered):** the inclusion decision and the module map for a repo are finalized and logged before any Study B metric is computed on it, and are not revisited afterward. Exclusions discovered mid-measurement (clone failure, tooling cannot parse the source) are logged with a dated reason; no exclusion may cite a metric value. Screening for Study A facts (enforcement presence) is allowed pre-inclusion since RQ3 stratification needs it; Study B values are the ones screening must stay blind to. Apply the criteria mechanically to controls too: group C anchors that fall below the size gate (e.g., basecamp/once-campfire at ~20k LOC) are excluded and logged; their anti-modularization philosophy remains citable context but not corpus data. The measurable controls are the C repos that pass (mastodon, chatwoot, forem class).

## Threats to validity (pre-registered, organized by the standard taxonomy)

### Construct validity (do the measurements capture what the paper defines?)
- Metric operationalizations approximate the paper's reference-implementation originals → each adapter documents its deltas from the paper definition in the module-map log
- Module-map subjectivity: the "module" construct itself is inferred → priority protocol + per-repo log + **quantified agreement**: for 5 randomly drawn included repos, a second independent pass re-derives the map; report percent agreement on file-to-module assignment and Cohen's kappa over module labels
- CCI vs commit conventions → a squash-merge repo lands one wide commit per PR, a merge-commit repo lands many narrow ones, so raw CCI partly measures git culture; log each repo's dominant merge convention at screening, report it alongside CCI, and compute a per-PR aggregated CCI as a sensitivity variant where PR linkage exists
- Module granularity confound → the thresholds were set on a 4-module system; the corpus spans ~4 to thousands of modules, and Dependency Attraction (max inbound / module count) shrinks mechanically as module count grows; record module count as a first-class covariate and pre-register a metric-vs-module-count plot per threshold-bearing metric (a granularity-dependent default is a finding, not a nuisance)
- ISI classification is LLM-assisted → every classification logged with its snippet; researcher verifies a 10% sample; report human-LLM agreement (percent + kappa) on that sample

### Internal validity (could something else explain the observed differences?)
- Enforcement-ecosystem confound (RQ3) → enforced repos cluster in Rails/packwerk and Nx/TS, so the raw enforced-vs-unenforced contrast partly measures ecosystem; report the within-Rails contrast (packwerk vs none) alongside the pooled one, and state the confound explicitly
- Post-hoc exclusion risk → the blind screening rule above; the dated screening log and the git history are the evidence
- Calibration circularity → orderings instead of absolute pass values, plus the numbered amendment log in analysis/CALIBRATION.md

### External validity (whom do the results speak for?)
- OSS != the paper's target context (startups) → framed as ecosystem evidence, not target-population sampling; the population statement stays "30 active open-source monolithic codebases meeting the stated criteria"
- Selection bias toward famous repos → criteria applied mechanically; candidate list includes non-famous entries; every exclusion logged with a closed-vocabulary reason; selection flow reported as a figure

### Conclusion validity (are the analytic conclusions sound?)
- CCI window (last 50 commits in the paper) vs repo scale → compute at 50, 200, and 12-month windows; report all three (this is itself sensitivity evidence)
- Small strata (n around 8-15 per comparison group) → descriptive stance only: rank-based effect sizes (Cliff's delta) with overlap description, no hypothesis tests, no generalization language
- Silent-cap and n/c handling errors → closed reason-code vocabulary, schema validation (make validate), and prevalence of n/c reported per metric
