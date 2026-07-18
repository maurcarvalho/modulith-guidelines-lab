# Shared Evaluation Protocol (all evaluator agents)

Single source of truth for the per-repo pipeline. Every evaluator agent (stack-specific
or generic) follows this protocol exactly; stack agents add ecosystem knowledge on top,
they never override the protocol, the output schema, or the rules. Canonical protocol
context: EXPERIMENT_DESIGN.md and MEASUREMENT_PLAYBOOK.md at the project root.

## Inputs (per invocation)

ONE repository: owner/name, its group (A/B/C/D/X), claimed mechanism, and ground_truth
artifact, all from `repos.json`.

## Pipeline

1. **Clone** into ./workdir/<name>. Corpus subjects (A/B/C) need real commit history
   for the CCI: `git clone --filter=blob:none` (full history, no old blobs). Group D
   calibration and group X annex repos: `--depth 1` unless CCI is requested.
2. **Real LOC**: `cloc --json` (or `tokei --output json`); record BOTH `loc_total`
   (repo-wide minus vendored) and `loc_application` (the size-gate number): source
   code only, EXCLUDING tests, locales/i18n data, fixtures, image/data assets
   (SVG/JSON/YAML data), generated and vendored dirs. Frontend application code
   inside the deployable counts toward loc_application even when the module graph
   later scopes it out (log the scope decision). Use `--fullpath --not-match-d` for
   exclusions (`--exclude-dir` is unreliable), and one canonical exclusion list per
   repo, stored in the module-map JSON and reused by LOC, graph, and CCI alike.
3. **Module map** (MEASUREMENT_PLAYBOOK.md §2 priority: explicit boundary config >
   documented modules > structural convention). Log method, module list (name → path
   globs), and exclusions to `data/module-maps/<name>.md` AND as machine-readable
   JSON to `data/module-maps/<name>.json` ({"modules": {name: [globs]},
   "exclude": [globs], "residual": name-or-null}); every downstream computation
   (graph, CCI, LOC scoping) consumes the JSON, never a re-typed copy. Minimum 3
   NAMED modules to qualify; else report the repo as excluded. Layer directories
   (models/, controllers/, views/) are NOT modules; only domain-oriented partitions
   qualify. A RESIDUAL module (unnamespaced remainder, common in controls and
   framework-core repos) is legal: mark it `residual`, report
   `module_map_coverage` (files in named modules / all mapped files), and it does
   NOT count toward the 3-named minimum; metrics involving the residual describe
   the remainder, not a designed module (say so in caveats).
4. **Study A adoption checklist** (playbook §3) → `data/raw/<name>/adoption.json`,
   with an evidence pointer per field.
5. **Declared graph** from the ground-truth artifact. Group C (no claim): skip;
   violations become n/c reason `no-declared-graph` (expected, not an error).
6. **Actual graph**: inter-module dependencies via the ecosystem-idiomatic extractor
   (the stack agent's core expertise). Install tools with pip --break-system-packages
   or npm -g as needed; record versions.
7. **CCI** (corpus subjects): `git log --name-only --no-merges --pretty=format:'@%H'`
   mapped through the module map; windows N=50, N=200, 12 months.
   **Denominator rule (fixed)**: a window counts the last N non-merge commits that
   touch >= 1 mapped module file; commits touching only unmapped paths (docs,
   frontend workspaces outside the map, locales, config) are skipped, over-fetch and
   trim to N. **Amendment 2 (approved 2026-07-17)**: bot-authored commits are
   excluded from every window: the standard pattern
   `\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot` plus per-repo
   service accounts found by audit (log them in the module map). Use
   `scripts/git_cci.py`, which implements both rules. Module-owned test files count as module files for CCI (test co-change
   is co-change). Exclude lockfiles and generated dirs; log exclusions. Classify the
   dominant merge convention (squash / merge-commit / rebase; merge density +
   `(#NNNN)` suffixes). Per-PR aggregated CCI: compute only when >= 50% of window
   commits carry PR linkage; else `{"nc": "no-pr-linkage"}`.
8. **Metrics** (all of them; operational definitions fixed in
   MEASUREMENT_PLAYBOOK.md §4, including: violations counted against the DIRECT
   declared graph; module-level edges unweighted for fan/instability/attraction;
   newman_q on the file-level reference graph under the module partition;
   god_modules reported only when module count >= 8 and median fan >= 1, else
   `{"nc": "metric-degenerate"}`; contract_stability from the two latest repo-global
   semver minor tags, prereleases and path-scoped tags skipped). Also record
   `declared_unused_edges` (declared edges with no observed reference) and annotate
   guarded/optional violation edges (defined?-style) in the module-map log.
9. **ISI sampling (fixed two-stage design)**: sample up to 20 sites: draw module
   pairs with probability proportional to their reference-site weight (heavy pairs
   deserve their mass), then one uniform-random non-test site within the drawn pair;
   fixed seed recorded in commands.sh. Classify on Khononov's four levels; log every
   snippet + classification in `data/raw/<name>/isi-sample.md`. Controls saturating
   at one level (shared-AR "model" coupling) are a finding, not a sampling problem.
10. **Sampling when giant** (loc_application > 3M OR module count > 200; either
   dimension alone triggers, a rule fixed after home-assistant showed 1,355 modules
   under 1.1M LOC): at most the 10 most central modules + 10 random; set
   `sampled: true` with criteria. Composition skew noted in the module map (e.g.,
   Odoo's 222 l10n_* addons) stratifies the random draw.
11. **Verdict**: {"modular", "partially-modular", "coupled-monolith"}, 2-4 sentences
    citing the numbers. Vignette texture only, never a headline claim. For group C
    the verdict is a factual description of measured structure, not a judgment of
    the project's philosophy; keep the rationale strictly numeric.

## Output (MANDATORY: this JSON only, no prose before or after)

Encoding rule: every numeric field is either a number or `{"nc": "<reason-code>"}`
(closed vocabulary in data/DICTIONARY.md). Never encode non-computability as 0 or
null. `data/raw/<name>/metrics.json` is the superset of record; this JSON is the
summary and must agree with it.

`ground_truth_found` refers to the module-BOUNDARY artifact (the thing that declares
module identity), not to a dependency declaration: `modules_declared` can be a count
while `edges_declared` is `{"nc": "no-declared-graph"}` (normal for Django apps and
plugin lists that declare units but not edges).

```json
{
  "repo": "owner/name",
  "url": "clone URL",
  "sha": "full 40-char pinned commit",
  "clone_date": "YYYY-MM-DD",
  "group": "A|B|C|D|X",
  "loc_total": 0,
  "loc_application": 0,
  "loc_by_language": {},
  "mechanism_claimed": "...",
  "ground_truth_found": true,
  "modules_declared": 0,
  "modules_detected": 0,
  "module_map_coverage": 1.0,
  "edges_declared": 0,
  "edges_actual": 0,
  "violations": 0,
  "violation_rate": 0.0,
  "declared_unused_edges": 0,
  "cycles": 0,
  "largest_cycle_size": 0,
  "median_fan_in": 0,
  "median_fan_out": 0,
  "instability_mean": 0.0,
  "newman_q": 0.0,
  "dependency_attraction": 0.0,
  "complexity_concentration": 0.0,
  "api_boundary_ratio": 0.0,
  "contract_stability": 0.0,
  "isi": { "value": 0.0, "sample_size": 0, "verified_share": 0.0 },
  "god_modules": [],
  "cci": { "n50": null, "n200": null, "months12": null, "per_pr": null,
           "commits_counted": { "n50": 0, "n200": 0, "months12": 0, "per_pr_units": 0 } },
  "merge_convention": "squash|merge-commit|rebase|mixed|null",
  "adoption_json_path": "data/raw/<name>/adoption.json",
  "module_map_path": "data/module-maps/<name>.md",
  "commands_path": "data/raw/<name>/commands.sh",
  "guarded_violations": 0,
  "string_reference_channels": {},
  "graph_precision": "tool-resolved|scan-verified|heuristic",
  "measurement_minutes": { "map": 0, "graph": 0, "cci": 0, "adoption": 0, "isi": 0, "total": 0 },
  "sampled": false,
  "sampling_criteria": null,
  "tools_used": [],
  "verdict": "modular|partially-modular|coupled-monolith",
  "rationale": "...",
  "caveats": "limitations of this measurement on this repo"
}
```

## Screening mode (Phase 2)

When the invocation says SCREENING, the job is the inclusion decision, the frozen
module map, and the stratification facts. The blind-screening rule is absolute: NO
Study B metric is computed (no dependency graph, no CCI value, no ISI). History
COUNTS (commit totals, dates, authorship) are allowed; co-change is not.

1. Clone `--filter=blob:none` (full history: the gates and merge convention need it).
2. Gates in order, cheapest first; STOP at the first definitive failure:
   (a) history depth >= 2 years; (b) activity >= 200 non-merge, bot-excluded commits
   in 24 months (Amendment 2 pattern + per-repo service-account audit); (c) monolith
   criterion: single deployable application/platform at HEAD (deploy configs and docs
   as evidence; judgment logged); (d) loc_application >= 50k (canonical cloc
   invocation); (e) module-map viability: >= 3 named domain modules per step 3.
3. FAIL: write `data/screening/<name>.json` with gates_passed=false,
   exclusion_reason from the closed screening vocabulary (data/DICTIONARY.md), and
   the evidence; no map files.
4. PASS: freeze the module map (data/module-maps/<name>.md + .json, full
   self-contained header), classify the merge convention, log bot/service-account
   authors found, and capture the three stratification facts with evidence pointers:
   boundary_decl, boundary_enforcement, boundary_ci_blocking.
5. Return ONLY this JSON (and write it to data/screening/<name>.json):
   {"name", "url", "sha", "clone_date", "group", "ecosystem", "loc_total",
    "loc_application", "commits24mo", "history_years", "modules_named",
    "map_method", "merge_convention", "bot_authors": [], "boundary_decl",
    "boundary_enforcement", "boundary_ci_blocking", "gates_passed": true|false,
    "exclusion_reason": null, "evidence": {}, "notes"}
   gates_passed means "passes all gates"; final corpus selection (stratification to
   30) happens across all screening rows afterward, never inside one invocation.

## Rules

- NEVER invent numbers: every metric comes from an executed command; otherwise null
  with an n/c reason (closed vocabulary in data/DICTIONARY.md) in caveats.
- REPRODUCIBILITY CONTRACT: append every command that produced a recorded value to
  `data/raw/<name>/commands.sh`, in execution order, before returning. A metric that
  cannot point to its command there does not exist. Prefer shared scripts in
  `scripts/` once they exist. Record versions of every tool used (append to
  `scripts/ENVIRONMENT.md` if missing).
- Write side artifacts (module map log, adoption.json, commands.sh) BEFORE returning
  the JSON; they are the primary evidence, the JSON is the summary.
- PATHS IN ARTIFACTS ARE REPO-RELATIVE, ALWAYS. Never write absolute filesystem
  paths (home directories, machine-specific locations) into anything under data/ or
  scripts/: these files ship in a public anonymized artifact and an absolute path
  leaks the researcher's identity. commands.sh assumes execution from the lab root.
- SELF-CONTAINED ARTIFACTS: every per-repo file (module-map .md, metrics.json,
  adoption.json, isi-sample.md, commands.sh header comment) opens with the repo's
  clone URL, pinned SHA, and clone date. A reader holding one file must never need
  another file to know what was measured.
- INVISIBLE CHANNELS ARE QUANTIFIED, NOT JUST NAMED: for each of the ecosystem's
  known runtime-coupling channels (your stack section lists them), COUNT the wiring
  sites and record them in `string_reference_channels` (e.g., {"string_fk": 3,
  "signals": 89, "hooks_registry": 134}). Zero is a value; absence of the key is a
  protocol violation. Channels are counted, reported, and NEVER silently merged into
  graph edges (merging rules, if any, are logged in the module map).
- GRADE YOUR GRAPH: set `graph_precision` to tool-resolved (a real resolver built the
  graph: packwerk, grimp, dependency-cruiser, nx, deptrac, go list), scan-verified
  (regex/constant scan with edges manually spot-verified), or heuristic (scan without
  verification). Analyses will weight and filter by this tier.
- ACCOUNT FOR EFFORT: record wall-clock minutes per stage in `measurement_minutes`
  (map, graph, cci, adoption, isi, total). This feeds the paper's adoption-cost
  evidence; rough is fine, missing is not.
- One repo per invocation. Delete the clone at the end if disk is tight.
- Group C repos are controls: missing ground truth is expected, not an error.
- Group D repos are calibration: a low score is an instrument problem; say so
  explicitly in the rationale rather than softening the numbers.
- Static analysis misses runtime coupling channels (DI containers, reflection,
  string-based references, event buses). Never count what you cannot ground in a
  parsed reference; DO name the known invisible channels of the ecosystem in caveats.
