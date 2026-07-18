# Empirical Standards Checklist

Self-assessment against the ACM SIGSOFT Empirical Standards, "Repository Mining"
standard (essential attributes), with the cross-cutting General standard items that
apply. Status legend: **met** (in place now), **planned** (protocol commits to it;
produced during execution). Nothing is claimed beyond what a file in this package
shows.

## Repository Mining: essential attributes

| Attribute | Status | Where |
|---|---|---|
| Explains why repository mining is appropriate for the research problem | met | README (RQs); EXPERIMENT_DESIGN.md (RQ1-RQ4: population-scale adoption and distributions cannot come from a reference implementation) |
| Defines unit(s) of analysis | met | EXPERIMENT_DESIGN.md: repository at a pinned SHA; module as mapped unit |
| Justifies repository selection with explicit criteria | met | EXPERIMENT_DESIGN.md inclusion criteria; repos.json group-tagged frame; closed exclusion vocabulary in data/DICTIONARY.md |
| Reports how many repositories were considered vs selected, with reasons | met | data/repos.csv (59 rows, every candidate keeps its reason); analysis/SELECTION.md; analysis/FINDINGS.md §1 (59 -> 51 -> 30) |
| Describes and justifies data extraction procedures | met | MEASUREMENT_PLAYBOOK.md per metric; adapter deltas logged per repo; operationalization matrix in analysis/FINDINGS.md §4b |
| Data extraction is reliable (tooling described, versions pinned) | met | scripts/ENVIRONMENT.md (pins), data/raw/<repo>/commands.sh (per-value provenance), make validate (schema enforcement); the clean-environment reproduce spot-check is an open obligation (analysis/FINDINGS.md §9) |
| Human judgments checked for reliability | planned | ISI verification complete on 12 of 30 repos; remaining 18, module-map second-pass agreement (percent + kappa, 5 repos), and the agreement rates are open obligations before data freeze (analysis/FINDINGS.md §9) |
| Distinguishes evidence from interpretation | met | ANALYSIS_PLAN.md descriptive stance; verdict labels demoted to vignette texture |
| Discusses threats: construct, internal, external, conclusion | met | EXPERIMENT_DESIGN.md "Threats to validity" (four categories) |
| Provides replication package | met | this repository is the package; docs/HOWTO-REPLICATE.md; anonymized export |

## General standard: items with non-obvious handling here

| Item | Handling |
|---|---|
| Pre-registration | The protocol, calibration pass criteria, blind-screening rule, and analysis plan are committed before data collection; the git history is the pre-registration trail |
| Researcher bias | Both confirmation and revision of the paper's thresholds are declared publishable outcomes; calibration uses orderings, not tunable absolutes |
| Data availability | Archived deposit with DOI at submission (see README, Data availability) |
| AI assistance | Disclosed in README; no metric value is LLM-generated; agent-executed commands persisted per repo |

## Known deviations (stated, not hidden)

- Single-team judgment: the second-pass agreement checks measure internal consistency, not fully independent inter-rater reliability across research groups.
- The corpus is open-source software; the paper's target context is startup product teams. Framed as ecosystem evidence (external validity threat, stated).
- ISI sampling covers up to 20 sites per repo, not the full cross-module dependency population; reported with sampling uncertainty.
