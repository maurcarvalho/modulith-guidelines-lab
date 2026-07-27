# Empirical Standards Checklist

Self-assessment against the ACM SIGSOFT Empirical Standards, "Repository Mining"
standard (essential attributes), with the cross-cutting General standard items that
apply. Status legend: **met** (in place now), **partially met** (part of the
attribute is evidenced now, the remainder named), **planned** (protocol commits to
it; produced during execution). Nothing is claimed beyond what a file in this
package shows.

## Repository Mining: essential attributes

| Attribute | Status | Where |
|---|---|---|
| Explains why repository mining is appropriate for the research problem | met | README (RQs); EXPERIMENT_DESIGN.md (RQ1-RQ4: population-scale adoption and distributions cannot come from a reference implementation) |
| Defines unit(s) of analysis | met | EXPERIMENT_DESIGN.md: repository at a pinned SHA; module as mapped unit |
| Justifies repository selection with explicit criteria | met | EXPERIMENT_DESIGN.md inclusion criteria; repos.json group-tagged frame; closed exclusion vocabulary in data/DICTIONARY.md |
| Reports how many repositories were considered vs selected, with reasons | met | data/repos.csv (59 rows, every candidate keeps its reason); analysis/SELECTION.md; analysis/FINDINGS.md §1 (59 -> 51 -> 30) |
| Describes and justifies data extraction procedures | met | MEASUREMENT_PLAYBOOK.md per metric; adapter deltas logged per repo; operationalization matrix in analysis/FINDINGS.md §4b |
| Data extraction is reliable (tooling described, versions pinned) | met | scripts/ENVIRONMENT.md (pins), data/raw/<repo>/commands.sh (per-value provenance), make validate (schema enforcement); clean-environment reproduce spot-check executed, 3/3 byte-identical (keycloak, canvas-lms, wagtail; data/derived/reproduce-*.log) |
| Human judgments checked for reliability | partially met | met for module maps (kappa 0.94-1.00 across the 5 second-pass repos, data/derived/map_agreement.json), mechanical reproduction (3/3 spot-checks byte-identical) and ISI classification (independent rulebook second rating over all 604 sites: kappa 0.847 plain / 0.795 ordinal-weighted / 0.833 contract-binary on the 12 author-verified repos, analysis/isi_reliability.json); ISI author verification still pending on 18 of 30 repos, now reduced to a 42-site adjudication list (analysis/ISI-ADJUDICATION-WORKLIST.md, analysis/FINDINGS.md §9) |
| Distinguishes evidence from interpretation | met | ANALYSIS_PLAN.md descriptive stance; verdict labels demoted to vignette texture |
| Discusses threats: construct, internal, external, conclusion | met | EXPERIMENT_DESIGN.md "Threats to validity" (four categories) |
| Provides replication package | met | this repository is the package; docs/HOWTO-REPLICATE.md; anonymized export |

## General standard: items with non-obvious handling here

| Item | Handling |
|---|---|
| Pre-registration | The protocol, calibration pass criteria, blind-screening rule, and analysis plan are committed before data collection; the git history is the pre-registration trail |
| Researcher bias | Both confirmation and revision of the paper's thresholds are declared publishable outcomes; calibration uses orderings, not tunable absolutes |
| Data availability | Archived deposit with DOI at submission (see README, Data availability) |
| AI assistance | Disclosed in README: LLM agents orchestrated measurement and wrote extraction code; every recorded value comes from an executed, persisted command and re-executes without an LLM (3/3 spot-checks byte-identical); ISI is LLM-first-pass with author verification complete on 12 of 30 repos; an LLM second rating of all 604 ISI sites was run for reliability only and is reported as such (kappa 0.847) — it sets no verified_share and substitutes for no author judgment |

## Known deviations (stated, not hidden)

- Single-team judgment: the second-pass agreement checks measure internal consistency, not fully independent inter-rater reliability across research groups.
- The corpus is open-source software; the paper's target context is startup product teams. Framed as ecosystem evidence (external validity threat, stated).
- ISI sampling covers up to 20 sites per repo, not the full cross-module dependency population; reported with sampling uncertainty.
