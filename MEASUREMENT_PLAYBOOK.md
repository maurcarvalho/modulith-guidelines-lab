# Measurement Playbook

Faithfulness rule: each operationalization below must match the paper's Section IV definition ("what it captures / how obtained"); any deviation forced by an ecosystem is recorded in the repo's module-map log as an adapter delta.

## 1. Repo intake

```bash
git clone <url> repos/<name> && cd repos/<name>
git rev-parse HEAD              # record SHA in data/repos.csv
git log --oneline | wc -l       # history depth
cloc --quiet src/ app/ lib/     # size gate
```
Record: name, url, SHA, clone date, ecosystem, LOC, commits-24mo, license, merge_convention.

**Reproducibility mechanics (non-negotiable):**
- Every command that produces a recorded value is persisted to `data/raw/<repo>/commands.sh` in execution order; a metric that cannot point to its command does not exist. As per-repo logic stabilizes, promote it into shared scripts under `scripts/` and have `commands.sh` call those.
- Tool versions are pinned in `scripts/ENVIRONMENT.md` (cloc/tokei, dependency-cruiser, madge, grimp, pydeps, import-linter, deptrac, jdeps/JDK, packwerk/packs, git itself); update it the moment any tool is first used or upgraded. Reproduction target: SHA + commands.sh + ENVIRONMENT.md, with no LLM in the loop.

## 2. Module mapping protocol (per repo, logged in data/module-maps/<repo>.md)

Priority order:
1. **Explicit boundary config**: `packwerk.yml`/`package.yml` set (Rails), `nx.json` + project graph (Nx), `.dependency-cruiser.js` rules, `importlinter` contracts, ArchUnit tests, Spring Modulith `@ApplicationModule`, `deptrac.yaml`.
2. **Documented modules**: architecture docs naming bounded contexts/modules mapped to directories.
3. **Structural convention**: top-level `packages/*`, `app/components/*`, `engines/*`, `apps/*`+`libs/*`, Django apps, PHP `src/<Domain>/`.
Header (mandatory, self-contained artifact): repo, clone URL, pinned SHA, clone date, evaluator agent, protocol state (lab commit).
Log: chosen method, module list (name → path globs), exclusions (vendored code, generated code, tests policy: EXCLUDE test dirs from cross-module edges but note the choice).
The map is ALSO written as machine-readable JSON (`data/module-maps/<repo>.json`: modules → globs, exclude globs, residual marker); LOC scoping, graph extraction, and CCI all consume this one JSON: one canonical exclusion list, three consumers, zero drift.
Minimum 3 NAMED modules to qualify; else exclude the repo. A residual module (unnamespaced remainder) is legal, marked `residual`, excluded from the 3-named minimum; report `module_map_coverage` = files in named modules / all mapped files.
**Reliability check (after screening freezes, before analysis)**: draw 5 included repos at random; a second independent pass re-derives each map from the same protocol without seeing the first. Report percent agreement on file-to-module assignment and Cohen's kappa over module labels in `analysis/FINDINGS.md`; disagreements are resolved by the protocol's priority order and logged. The first-pass map remains the frozen one used for metrics (the check measures reliability; it does not revise frozen decisions).

## 3. Study A checklist (per repo, data/raw/<repo>/adoption.json)

Grep/inspect for each item; record tool name + blocking-vs-advisory (is it wired in CI config: .github/workflows, .gitlab-ci.yml, etc.):
- boundary_decl: packwerk | nx-boundaries | dep-cruiser | import-linter | archunit | spring-modulith | eslint-boundaries | deptrac | none
- boundary_ci_blocking: true/false (job fails the pipeline?)
- codeowners_per_module, per-module lint budgets (G2 proxies)
- schema_separation: per-module DB schemas/databases/migration ownership (G3)
- versioned_contracts: event/schema version fields, protobuf/avro registries (G4)
- compensation_logic: saga/compensation/outbox patterns present (G4)
- ci_scope: affected-only (nx affected/turbo/bazel/path-filters) | whole-repo (G5)
- observability: otel | prometheus-client | statsd | none; module_attributed: true/false (G6)

## 4. Study B metrics

### Change Coupling Index (CCI) — priority 1, fully language-agnostic
Paper definition: commits touching >= 2 modules / total commits, last 50 commits, default <= 0.2.
```bash
git log --name-only --no-merges --pretty=format:'@%H' -n <N*6> -- <src paths>
# map each file to its module via the module map; a commit's span = distinct modules touched
```
Compute at N=50 (paper window), N=200, and 12-month window.
**Denominator rule (fixed by the pilot)**: a window counts the last N non-merge commits touching >= 1 mapped module file; **bot-authored commits excluded per Amendment 2 (standard pattern + per-repo service accounts, see scripts/git_cci.py);** commits touching only unmapped paths (docs, locales, out-of-map frontend, config) are skipped (over-fetch ~6x and trim to N). Module-owned test files count as module files (test co-change is co-change). Exclusions logged: merge commits, lockfiles, generated dirs. Output per window: cci, commits_counted, mean_span, span_histogram.
**Merge-convention control**: at screening, classify the repo's dominant landing style (squash-merge / merge-commit / rebase; inspect `git log --merges` density and PR references in subjects' recent history) and record it in `data/repos.csv` (`merge_convention`). Report CCI alongside it. Where commits carry PR linkage (GitHub squash subjects have `(#NNNN)` suffixes), also compute a per-PR aggregated CCI (group commits by PR before computing span) as the sensitivity variant; else n/c reason `no-pr-linkage`.

### Dependency Attraction & Complexity Concentration — import graph
Per-ecosystem graph extraction:
- TS/JS: `dependency-cruiser --output-type json` (or `nx graph --file` when Nx)
- Python: `pydeps --show-deps` or `grimp` (import-linter's engine)
- Ruby: `packwerk` graph when present; else constant-resolution via `rubrowser` or a ripgrep-based require/constant scan (document precision limits)
- PHP: `deptrac` analysis or `composer` autoload scan
- JVM: `jdeps` / ArchUnit programmatic
Collapse file graph → module graph via the map. Dependency Attraction = max inbound module edges / module count (<= 0.8). Complexity Concentration = largest module public surface / average (<= 3.0; public surface per ecosystem convention: exported symbols, public API dirs, packwerk public/).

### Declared-vs-actual violations & graph health — same module graph, one extra input
Where the repo has a **declared graph** (the `ground_truth` artifact in repos.json: `config/bounded_contexts.yml`, `__manifest__.py` depends, `kibana.jsonc`, `manifest.json`, packwerk `package.yml`, `deptrac.yaml`, OSGi manifests, `DEPS` include_rules):
- `violations` = actual module edges absent from the DIRECT declared graph (not its transitive closure; report the transitive variant in caveats when it differs); `violation_rate` = violations / edges_actual. This is the Enforcement Gap measured directly. Also record `declared_unused_edges` (declared, never referenced) and annotate guarded/optional violation edges (`defined?()`-style idioms) in the module-map log: they count as violations but the annotation prevents over-reading engine-style optional integrations.
- `cycles` = SCCs with >1 module in the actual graph; record the largest cycle.
- `fan_in`/`fan_out` (max and median), mean Martin instability (I = Ce / (Ca+Ce)): computed on UNWEIGHTED module-level edges (a module importing another counts 1 regardless of site count); weighted variants may be recorded in metrics.json but the unweighted number is canonical.
- `newman_q` = modularity computed on the FILE-level reference graph (nodes = files, undirected, file-pair edges deduped) under the module partition; the module-level graph is degenerate as its own partition.
- `god_modules` = modules with fan-in or fan-out > 3x the median; REPORT ONLY when module count >= 8 AND median fan >= 1, else n/c reason `metric-degenerate` (below that the rule is structurally inert or flags half the corpus).
- `contract_stability` tag rule: semver-parse repo-global tags, skip prereleases and path/component-scoped tags, compare the two latest MINOR releases (patch releases skipped).
- Public-surface proxy split (no-convention ecosystems): the path-derived defined-symbol surface MAY proxy complexity_concentration and contract_stability (adapter delta logged); api_boundary_ratio REQUIRES a real convention (packwerk public/, exports field, @internal, Api/ dirs), else n/c `no-public-surface-convention`.
Group C (no declared graph): compute graph health on the inferred map; `violations` = n/c reason `no-declared-graph` (log the absence as Study A evidence). All values land in `data/raw/<repo>/metrics.json` with the same field names the evaluator agent's output schema uses.

### API Boundary Ratio / Encapsulation Leakage — proxies where declarable
Only computable where a public-surface convention exists (packwerk `public/`, Nx entrypoints, `__init__.py` exports, package-info). Ratio = cross-module references hitting the public surface / all cross-module references. Where no convention exists: record n/c AND note that this absence is itself an Enforcement Gap datum for Study A.

### Contract Stability — release diff
Two latest minor release tags: diff of the public surface per module (exported symbol lists). Stability = retained exports / previous exports (>= 0.9). Computable wherever the public surface is (see above); else n/c.

### Integration Strength Index (ISI) — sampled + assisted
Stratified sample: up to 20 cross-module dependency sites per repo (random by module pair). Classify on Khononov's four levels (contract / model / functional / intrusive) with an LLM first pass; log every classification with the code snippet; the researchers verify a 10% sample and the human-LLM agreement on it (percent + Cohen's kappa) is reported in FINDINGS.md. ISI = contract-level / total (>= 0.8). Report with its sampling CI.

### Sync Ratio, Data Ownership, Abstraction Coverage — targeted subset only
Honest scoping: compute only where the ecosystem makes classification defensible (e.g., Data Ownership via per-module schema/migration ownership in Rails engines and Django apps). Elsewhere: n/c with reason. Expect these to be Study A presence-signals more than Study B distributions.

## 5. Sensitivity analysis (RQ4)

For each threshold-bearing metric: sweep the threshold across its observed distribution (5th-95th percentile grid); at each point compute the pass-rate across repos and, for RQ3, the separation (difference in pass-rate between enforced and unenforced groups; report a rank-based effect size, e.g., Cliff's delta: descriptive, consistent with the paper's no-inferential-claims stance). Deliver: one figure per metric (distribution + default marker) + one sensitivity table.

## 6. Output schemas

- `data/repos.csv`: name,url,sha,group,ecosystem,loc,commits24mo,modules,map_method,merge_convention,included,exclusion_reason (group = A/B/C/D/X per repos.json; modules doubles as the granularity covariate)
- `data/raw/<repo>/commands.sh`: every executed measurement command, in order (reproducibility contract)
- `scripts/ENVIRONMENT.md`: pinned tool versions
- `analysis/CALIBRATION.md`: group D results, monotonicity/ordering checks, numbered instrument amendments
- `data/raw/<repo>/adoption.json`, `metrics.json` (all values + n/c reason codes)
- `data/derived/study_a.csv`, `study_b_long.csv` (repo,metric,window,value,computable)
- `analysis/FINDINGS.md` + figures (grayscale, dataviz conventions of the paper's figure system)
