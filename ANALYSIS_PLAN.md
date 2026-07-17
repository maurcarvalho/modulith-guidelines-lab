# Analysis Plan — From Data to the Paper

## Descriptive stance (inherited, non-negotiable)

The paper's validation chapter commits to descriptive claims only; the lab keeps that register. Distributions, percentiles, prevalence counts, and rank-based effect sizes (Cliff's delta) are in; hypothesis tests and generalization language ("most software", "typical systems") are out. The population statement is: "30 active open-source monolithic codebases meeting the stated criteria".

## Analyses, in order

0. **Instrument calibration** (precondition, reported but outside the corpus): run the full metric suite on the group D references first, against the pre-registered pass criteria in EXPERIMENT_DESIGN.md (monotonicity on violation_rate/cycles/Newman Q across the evolutionary-architecture chapters; D-beats-C orderings; architecture tests of kgrzybek and xsreality pass). Results, checks, and any numbered instrument amendments live in `analysis/CALIBRATION.md`. If calibration fails after honest amendments, stop and fix the instrument; no subject data is collected against a broken instrument. The calibration table itself goes in the write-up (it is the answer to "why should we trust these operationalizations").
1. **Corpus table + selection flow** (RQ criteria audit): 30 repos, group and ecosystem spread, size, history, module counts, map method, plus the selection flow figure (roster → screened → excluded by reason → included), generated mechanically from data/repos.csv. First deliverables of the write-up; also the reviewers' first credibility check.
2. **Study A prevalence** (RQ1): per-guideline adoption counts with the enforcement split (declared+blocking / declared+advisory / structural-only / absent). Headline expected: the Enforcement Gap quantified in the wild: how many structurally modular repos verify nothing.
3. **Study B distributions** (RQ2): per metric: n computable, median, IQR, 5th-95th percentiles, plus the proposed default marked on each distribution. One compact figure per core metric (CCI is the flagship: three windows, reported with each repo's merge convention; the per-PR aggregated variant is the sensitivity companion).
3b. **Granularity view** (pre-registered): each threshold-bearing metric plotted against module count. If a default only holds in a granularity band (likely for Dependency Attraction, whose denominator is module count), that band becomes part of the revised threshold rationale rather than a hidden confound.
4. **Discrimination** (RQ3): each metric's distribution split by enforcement group; Cliff's delta + overlap description. The paper's claim to test: metrics like CCI surface degradation that structure alone hides. Report TWO contrasts: the pooled enforced-vs-unenforced one AND the within-Rails contrast (packwerk adopters vs non-adopters), because enforcement clusters by ecosystem and the pooled delta partly measures ecosystem. Secondary split by roster group: if any group C control outscores the A/B median, report it prominently (headline finding, not an error). Violation rate and the graph-health family join this comparison wherever a declared graph exists.
5. **Sensitivity** (RQ4): threshold sweeps; report where the proposed defaults sit (e.g., "CCI <= 0.2 admits X/30 repos; the enforced-group median is Y"). Three possible verdicts per threshold, all publishable: (a) default sits at a meaningful break; (b) default is stricter than practice: reframe as aspirational target with the observed medians as adoption-entry values; (c) default is meaningless in the wild: revise it.
6. **Case vignettes** (2-3 repos): one enforced exemplar, one unenforced with high CCI, one surprise. Concrete texture for the paper.
7. **Reliability report**: module-map second-pass agreement (percent + kappa on 5 repos) and ISI human-LLM agreement on the verified sample, as pre-registered in the construct-validity threats. Reported in FINDINGS.md §9 regardless of how the numbers come out.
8. **Metric agreement analysis** (pre-registered; motivated by the pilot): Spearman correlations among the threshold-bearing metrics across the corpus. The pilot showed the dimensions dissociating (wagtail: CCI under the default while the structural metrics fail their gates; solidus: the reverse pattern on violations). Low inter-metric correlation is direct evidence FOR the paper's composite-gate design (one metric cannot proxy the others); high correlation would argue for gate simplification. Either way it is reportable.
9. **Operationalization matrix**: one table, metric x ecosystem, stating the extraction method and its graph_precision tier, aggregated from the adapter deltas in the module-map logs. This is the honest summary of how comparable cross-ecosystem values are; reviewers will ask exactly this.
10. **Invisible-channel quantification**: per-repo counted runtime-coupling channels (string_reference_channels) summarized by ecosystem; turns the static-analysis limitation from a stated threat into measured data.
11. **Repo cards**: one auto-generated page per corpus repo (metrics, adoption row, verdict, caveats, effort), produced by script from data/ at aggregation time; the case vignettes draw from these, and they ship as artifact appendix material.

Reproducibility spot-check: `make reproduce REPO=<name>` re-executes a repo's
commands.sh against its pinned SHA and diffs the regenerated metrics against the
committed ones; run it on >= 3 randomly drawn repos before the data freeze and report
the outcome in FINDINGS.md §10.

The report skeleton, figure/table inventory, and draft captions are pre-committed in
`analysis/FINDINGS.md`; figures follow `docs/FIGURE-SPEC.md` and are generated
publication-ready (no separate paper-formatting step).

## How results land in the paper (the paper session executes this, not the lab)

- **Section IV**: threshold prose gains one sentence per threshold-bearing metric citing the observed distribution ("across 30 open-source monoliths, the median X was ...; the default sits at ..."). The "proposed defaults" wording stays; the footing changes.
- **New subsection** (likely VI-G "Repository Evidence" or a new Section: editor's call in the paper session): corpus table + prevalence + flagship distributions, ~1.5 pp budget: page headroom must come from the standing cut menu.
- **Section VII**: the circularity threat gains its mitigation sentence; new threats added (module-map judgment, OSS-vs-target-context).
- **Section VIII**: repository mining moves from future work to delivered; the coding-agent experiment stays future.
- **Abstract + contributions**: add the corpus evidence claim, keeping the descriptive register.
- **Cover letter**: this study is the pre-emptive answer to the predicted C1 objection.

## Timeline sketch (effort planning)

- Screening + module maps: the long pole (judgment work), ~30-60 min/repo
- Study A collection: mostly mechanical after maps
- Study B: CCI cheap; import graphs medium (per-ecosystem tooling setup); ISI sampling is the manual-verification bottleneck
- Analysis + figures + FINDINGS.md: after data freeze
Suggested execution shape for the Claude Code session: pipeline per repo (screen → map → collect A → collect B), parallel across repos, with the module-map log as the reviewed artifact per repo.

## Success criteria (honest)

The experiment succeeds if it produces defensible distributions and an honest sensitivity story: whether the defaults are confirmed, reframed, or revised. It fails only if the data cannot be trusted (sloppy module maps, silent n/c handling). Protect the maps and the reason codes above all.
