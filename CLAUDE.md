# Modulith Guidelines Lab — Operating Instructions

You are working in the **modulith-guidelines-lab**: an empirical study that measures how 30 open-source monolithic/modular-monolith projects approach the six architectural guidelines (G1-G6) of the IEEE Access paper "Architectural Guidelines for Preserving Modularity in Evolving Monolithic Applications" (Carvalho, Bezerra, Fook).

## Why this lab exists (read HISTORIC_CONTEXT.md for the full story)

A simulated 5-reviewer IEEE peer review of the paper converged (4/5 reviewers, high severity) on one decisive weakness: the guideline thresholds are called "proposed defaults" but were set on a single author-built reference implementation (Tiny Store) that passes every gate by construction. Prof. Otávio Lemos (external examiner, UNIFESP) recommended exactly this study at the master's defense: apply the metric suite to real open-source repositories. This lab produces the empirical grounding that converts the paper's weakest claim into its strongest addition.

## Ground rules

1. **Never modify the paper repo** (`../6a56b63d94cfaa9ac5870676/`). This lab only produces data and analysis; paper edits happen in the paper session after results exist.
2. **Reproducibility is non-negotiable**: pin every repo to a commit SHA at clone time, record it in `data/repos.csv`; every metric value must be recomputable from SHA + script + version, with no LLM in the loop. Every executed measurement command is persisted to `data/raw/<repo>/commands.sh`; tool versions are pinned in `scripts/ENVIRONMENT.md`. Scripts live in `scripts/`, raw outputs in `data/raw/`, derived tables in `data/derived/`.
3. **Honest scoping**: not every metric is computable on every ecosystem. A metric that cannot be computed for a repo is recorded as `n/c` with a reason code, never silently dropped or guessed.
4. **Module mapping is a recorded decision**: for each repo, the module inference (what counts as a "module") follows the protocol in MEASUREMENT_PLAYBOOK.md §2 and is logged per repo in `data/module-maps/<repo>.md`. This is the study's most attackable judgment; document it like you will be cross-examined.
5. **LLM-assisted classification** (e.g., ISI levels on sampled dependencies) follows the dissertation's AI-use controls: first pass automated, author-verifiable sample logged, disclosed in the write-up.
6. **Budget compute**: clone shallow (`--filter=blob:none` where possible, full history ONLY for the git-log metrics which need it: use `--filter=tree:0` alternatives carefully; CCI needs real commit history, so clone with full history but no checkout of old trees).
7. **Calibrate before measuring**: run the metric suite on the group D references first, against the pre-registered pass criteria in EXPERIMENT_DESIGN.md (monotonicity + orderings, never absolute "high" values); instrument changes after seeing D results are numbered amendments in `analysis/CALIBRATION.md` and re-run the whole D set. If calibration fails, fix the instrument, not the data. Group C repos are controls: a missing declared graph there is expected data, not an error.
8. **Screen blind**: inclusion decisions and module maps are finalized and logged before any Study B metric is computed for that repo, and never revisited afterward; no exclusion may cite a metric value.
9. **Public/internal split (the repo becomes the anonymized IEEE artifact)**: identifying content (names, institutions, personal URLs, the dissertation, prior venues, the reference implementation's repo name, paths to sibling paper dirs) may exist ONLY in CLAUDE.md, HISTORIC_CONTEXT.md, PAPER_INTEGRATION.md, `.claude/`, and `.anonblocklist`. Every other file is artifact-public and must stay anonymization-clean, written in the artifact voice (American English, no em-dashes, "the paper" / "the authors"). Run `make check-anon` before committing changes to public files; build the submission snapshot with `make artifact` (exports a whitelisted fresh tree, no git history, into `dist/`). Keep the whitelist in `scripts/build_artifact.sh` and the PUBLIC_PATHS list in `scripts/check_anonymization.sh` in sync.

## File map

- `HISTORIC_CONTEXT.md` — project history, who is who, why this experiment, the peer-review findings driving it
- `PAPER_INTEGRATION.md` — what the analysis is FOR: the four jobs (ground thresholds, test discrimination, measure the Enforcement Gap, position vs practice), what we do NOT claim, and the handoff contract back to the paper session
- `EXPERIMENT_DESIGN.md` — **canonical protocol**: research questions, group structure (A/B/C corpus, D calibration, X annex), studies A/B, unit of analysis, sampling, inclusion criteria
- `MEASUREMENT_PLAYBOOK.md` — per-metric operationalization across ecosystems (incl. the declared-vs-actual graph-health family), commands, output schemas
- `repos.json` — machine-readable sampling frame, group-tagged; screening consumes it
- `REPO_CANDIDATES.md` — per-ecosystem rationale for the seeds (merged into repos.json)
- `ANALYSIS_PLAN.md` — calibration precondition, distributions, threshold sensitivity, how results land in the paper
- `README.md` — the public artifact README (artifact voice; keep it anonymization-clean)
- `docs/HOWTO-REPLICATE.md` — step-by-step replication guide (public)
- `docs/STANDARDS-CHECKLIST.md` — self-assessment vs the SIGSOFT Empirical Standards; update statuses (planned → met) as execution delivers them (public)
- `docs/FIGURE-SPEC.md` + `scripts/ieee-access.mplstyle` — figures are generated publication-ready, grayscale-safe, vector, column-width; no separate paper-formatting step (public)
- `analysis/FINDINGS.md` — pre-committed skeleton with figure/table inventory (F1-F5, T1-T6); numbers replace placeholders only after data freeze (public)
- `analysis/CALIBRATION.md` — calibration results + numbered amendment log (public)
- `data/DICTIONARY.md` — schemas + the closed vocabularies (screening exclusions, metric n/c codes); public; new codes require editing it in the same commit
- `data/datapackage.json` — the enforced Frictionless schema for the flat tables; MUST change in the same commit as DICTIONARY.md; `make validate` (scripts/validate.py, stdlib-only) enforces it and runs after screen and aggregate
- `LICENSE`, `Makefile` — public; Makefile targets map to pipeline stages
- `.claude/agents/` — per-repo evaluator subagents: one stack expert per ecosystem (`ruby-rails-evaluator`, `ts-js-evaluator`, `python-evaluator`, `php-evaluator`, `jvm-evaluator`, `dotnet-evaluator`) plus `modularity-evaluator` as the long-tail fallback (Go, Elixir, C/C++, Clojure, mixed). Dispatch by the repo's ecosystem; all follow `agents/EVALUATION-PROTOCOL.md` (single source of truth for pipeline, JSON schema, rules; protocol changes happen THERE, never per-agent). Mirror to the shipping copy with `make sync-agents` after any agent edit
- `scripts/` — measurement scripts + `ENVIRONMENT.md` (pinned tool versions, public) + maintainer-only `build_artifact.sh` / `check_anonymization.sh` (internal)
- `data/`, `analysis/` — created as work proceeds

## Definition of done for the lab

1. Calibration report: metric suite run on the group D references, all scoring high, with the `evolutionary-architecture-by-example` chapter monotonicity check passing (precondition to everything below).
2. `data/repos.csv`: 30 repos (groups A/B/C), SHA-pinned, with group, ecosystem, module-mapping method, inclusion rationale; exclusions logged with reasons.
3. Study A table: guideline-adoption prevalence (which enforcement/observability/CI practices each repo actually uses).
4. Study B distributions: every computable metric's per-repo values, including the graph-health family (violation rate, cycles, instability, Newman Q) where a declared graph exists, plus the threshold sensitivity analysis against the paper's proposed defaults (CCI 0.2, Sync Ratio 30%, Dependency Attraction 0.8, ISI 0.8 where computable).
5. `analysis/FINDINGS.md`: the write-up that the paper session will distill into the manuscript (expected: a new results subsection + revised threshold rationale + updated threats).
6. Everything above reproducible by re-running `scripts/` against the pinned SHAs. (Annex X analysis is optional and reported separately; it is not part of done.)
7. `make artifact` builds the anonymized submission snapshot cleanly and `make check-anon` passes; the Makefile pipeline targets (calibrate, screen, measure, aggregate, figures) all run against the shipped scripts.
