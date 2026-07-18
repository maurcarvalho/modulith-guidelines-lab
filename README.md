# Replication Package: Guideline Metrics in Open-Source Monoliths

This repository is the replication package for the empirical study accompanying the paper
*Architectural Guidelines for Preserving Modularity in Evolving Monolithic Applications*
(under review; author identities withheld). The study measures, across 30 active
open-source monolithic codebases, (a) how far the practices the paper's six guidelines
(G1-G6) prescribe are already adopted, and (b) where the paper's proposed metric
thresholds fall within real-world distributions.

## Research questions

- **RQ1 (adoption):** To what extent do active open-source monoliths adopt the practices the guidelines prescribe (declared and CI-enforced boundaries, health tracking, staged scalability, migration preparation, module-aware pipelines, module-scoped observability)?
- **RQ2 (distributions):** What values do the guidelines' computable metrics take across real codebases, and where do the proposed defaults sit?
- **RQ3 (discrimination):** Do the metrics separate repositories with enforced boundaries from repositories without them?
- **RQ4 (sensitivity):** How do gate outcomes change as thresholds vary around the proposed defaults?

## Findings at a glance (data-freeze-v1; full write-up in analysis/FINDINGS.md)

- **Corpus**: 59 candidates screened blind, 51 passed all gates, 30 selected by
  pre-registered stratification (17 with blocking boundary enforcement, 13 without;
  8 ruby-rails, 8 ts-js, 5 python, 4 php, 3 jvm, 1 dotnet, 1 elixir).
- **Adoption (RQ1)**: 45 of 51 gates-passed repos declare module boundaries in a
  machine-readable form; 28 of 51 verify them as a blocking CI check. Observability
  is present in 23 of 30 corpus repos but module-attributed in only 6. Enforcement
  comes in six recurring shapes (full-graph checker, ratchet, directional, structural,
  identity-only, institutionally waived).
- **The Enforcement Gap measured (RQ1/RQ3)**: among the 19 corpus repos with a
  measurable declared graph, 14 show actual edges beyond their declarations
  (violation rates up to 0.925); one subject keeps explicitly forbidden edges alive
  behind inline lint suppressions.
- **Discrimination (RQ3)**: contract-level metrics separate the enforced from the
  unenforced arm (ISI Cliff's delta +0.80, provisional pending author verification;
  +1.00 on the verified 12-repo subset; Newman Q +0.62; violation rate -0.33), and
  the separation survives arm-reassignment sensitivity checks. Change coupling (CCI)
  does not separate the arms pooled and carries three documented applicability
  conditions (active multi-stream history, map coverage of the changed code,
  partition granularity).
- **Thresholds (RQ4)**: of the six proposed defaults, two are consistent with
  practice where computable (dependency attraction <= 0.8, API boundary ratio
  >= 0.95), two need reframing (CCI <= 0.2 with applicability conditions; ISI >= 0.8
  as an aspirational target, enforced-arm median 0.65), and two need revision
  (complexity concentration <= 3.0 admits 1 of 30; contract stability >= 0.9 admits
  28 of 28 and separates nothing).
- **Metric dissociation**: the largest pairwise Spearman correlation among the
  threshold metrics is 0.42; the dimensions measure different things, consistent
  with the composite-gate design.
- **Reliability**: metric regeneration is byte-identical on a 3-repo random
  spot-check; independent module-map re-derivation agrees at kappa 0.94-1.00 on a
  5-repo sample; the pre-registered calibration ordering check passes. ISI author
  verification is complete on 12 of 30 repos and pending on 18.

## Package layout

```
EXPERIMENT_DESIGN.md      Canonical protocol: RQs, corpus groups, inclusion criteria,
                          pre-registered calibration and blind-screening rules, threats
MEASUREMENT_PLAYBOOK.md   Per-metric operationalization, commands, output schemas
ANALYSIS_PLAN.md          Analysis sequence, sensitivity design, success criteria
REPO_CANDIDATES.md        Per-ecosystem rationale for the candidate seeds
repos.json                Machine-readable sampling frame (group-tagged, 79 entries)
docs/HOWTO-REPLICATE.md   Step-by-step replication guide
docs/STANDARDS-CHECKLIST.md  Self-assessment against the SIGSOFT Empirical Standards
docs/FIGURE-SPEC.md       Publication figure spec (grayscale-safe, vector, column width)
data/DICTIONARY.md        Data dictionary: every column, every reason code
data/datapackage.json     Enforced machine-readable schema (Frictionless) for the tables
data/                     repos.csv, module maps, raw per-repo outputs, derived tables
scripts/                  Measurement scripts + pinned tool versions (ENVIRONMENT.md)
analysis/                 CALIBRATION.md, FINDINGS.md, figures
agents/                   LLM evaluator agents (disclosed AI-assisted step): a shared
                          EVALUATION-PROTOCOL.md plus one stack-expert agent per
                          ecosystem (ruby-rails, ts-js, python, php, jvm, dotnet) and
                          a generic fallback; dispatch by the repo's ecosystem field
Makefile                  Entry points for each pipeline stage
```

## Corpus structure

| Group | Role | In the 30-repo corpus? |
|---|---|---|
| **A** | Very large codebases with explicit modularity claims | Yes (time-boxed) |
| **B** | Large production applications with modularity claims | Yes |
| **C** | Monoliths with no modularity claim | Yes (control group) |
| **D** | Designed reference modular monoliths | No: instrument calibration |
| **X** | Non-application giants (kernel, IDE, browser) | No: optional annex |
| **TOOL** | Boundary-enforcement instruments | Never measured |

Calibration is pre-registered (EXPERIMENT_DESIGN.md): group D must satisfy ordering
checks against group C, and a staged reference system must score monotonically better
at each designed modularity level, before any subject is measured. Screening is blind:
inclusion decisions and module maps are frozen before any Study B metric is computed.

## Requirements

- git >= 2.40, Python >= 3.9, a POSIX shell
- `cloc` (or `tokei`) for size gates
- Per-ecosystem dependency extractors, installed only as needed: `dependency-cruiser`/`madge` (TS/JS), `grimp`/`pydeps`/`import-linter` (Python), `packwerk`/`packs` (Ruby), `deptrac` (PHP), `jdeps` (JVM), `go list` (Go)
- Exact versions used for the published numbers are pinned in `scripts/ENVIRONMENT.md`
- Disk: full-history clones of the corpus require roughly 40-80 GB in `workdir/` (never committed)

## Quick start

```bash
make env-check     # verify required tooling is present
make calibrate     # run the metric suite on the group D references (precondition)
make screen        # screen candidates, pin SHAs, write data/repos.csv + module maps
make measure       # per-repo Study A + Study B collection into data/raw/
make aggregate     # build data/derived/study_a.csv and study_b_long.csv
make figures       # regenerate analysis figures from derived tables
```

The full step-by-step guide, including expected outputs and per-stage runtimes, is in
`docs/HOWTO-REPLICATE.md`.

## Reproducibility contract

1. Every analyzed repository is pinned to a commit SHA in `data/repos.csv`; all metrics are recomputable from SHA + script + pinned tool version. Re-execution requires no LLM; see the AI-assistance section for the role LLM agents played in producing the recorded values.
2. Every command that produced a recorded value is persisted, in order, in `data/raw/<repo>/commands.sh`.
3. A metric that cannot be computed for a repository is recorded as `n/c` with a reason code from the closed vocabulary in `data/DICTIONARY.md`, never silently dropped.
4. All flat tables conform to the machine-readable schema in `data/datapackage.json`; `make validate` (a stdlib-only validator, also runnable with any Frictionless tool) enforces types, enums, keys, and the cross-field rules, and runs automatically after the screen and aggregate stages.
5. Module mapping is a logged decision per repository (`data/module-maps/<repo>.md`), following the priority protocol in MEASUREMENT_PLAYBOOK.md §2.
6. Instrument changes after first calibration results are numbered, dated amendments in `analysis/CALIBRATION.md`; the git history of this package is the pre-registration trail.

## Use of AI assistance (disclosed)

The role of LLM agents in this package is larger than a single step and is stated
precisely here, mirroring the AI-use controls declared in the paper.

LLM evaluator agents (`agents/`) orchestrated the measurement and wrote the
per-repo extraction code: one stack-expert agent per ecosystem (e.g., Ruby
constant resolution vs Python import graphs), all bound to the same shared
protocol (`agents/EVALUATION-PROTOCOL.md`) and output schema. Every recorded
metric value originates from an executed command persisted, in order, in
`data/raw/<repo>/commands.sh`, and is reproducible without an LLM by replaying
those commands against the pinned SHA. This was demonstrated on a random
spot-check of three repos (keycloak, canvas-lms, wagtail): all three regenerated
metric sets are byte-identical to the committed snapshots
(`data/derived/reproduce-*.log`). "Scan-verified" in the operationalization
matrix means site inspection performed inside this agent-orchestrated pipeline,
not independent human inspection.

Integration Strength Index (ISI) classification of sampled cross-module
dependencies is an LLM first pass, with every classification logged alongside its
code snippet and rationale in `data/raw/<repo>/isi-sample.md`. Author
verification is per-repo and full-sample (not a percentage sample): it is
complete on 12 of the 30 corpus repos (`verified_share` 1.0 in the repo's
`metrics.json`) and pending on the other 18 (`verified_share` 0.0). ISI-based
results are marked provisional in `analysis/FINDINGS.md` until verification
completes.

## Data availability

This package is archived as an immutable deposit with a DOI at submission time:
**DOI: [to be minted at deposit]**. The paper's Data Availability statement references
that DOI. Until then, this repository tree is the authoritative version; the deposit
is produced by the maintainers from the same tree.

## License

See `LICENSE`. Code is released under the MIT license; derived data tables under
CC BY 4.0. The copyright holder line is withheld during anonymous review and will be
completed upon acceptance.
