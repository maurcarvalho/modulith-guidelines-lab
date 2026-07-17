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
2. **Real LOC**: `cloc --json` (or `tokei --output json`); record total and per language.
3. **Module map** (MEASUREMENT_PLAYBOOK.md §2 priority: explicit boundary config >
   documented modules > structural convention). Log method, module list (name → path
   globs), and exclusions to `data/module-maps/<name>.md`. Minimum 3 modules to
   qualify; else report the repo as excluded. Layer directories (models/, controllers/,
   views/) are NOT modules; only domain-oriented partitions qualify.
4. **Study A adoption checklist** (playbook §3) → `data/raw/<name>/adoption.json`,
   with an evidence pointer per field.
5. **Declared graph** from the ground-truth artifact. Group C (no claim): skip;
   violations become n/c reason `no-declared-graph` (expected, not an error).
6. **Actual graph**: inter-module dependencies via the ecosystem-idiomatic extractor
   (the stack agent's core expertise). Install tools with pip --break-system-packages
   or npm -g as needed; record versions.
7. **CCI** (corpus subjects): `git log --name-only --no-merges --pretty=format:'@%H'`
   mapped through the module map; windows N=50, N=200, 12 months. Exclude lockfiles
   and generated dirs; log exclusions. Classify the dominant merge convention
   (squash / merge-commit / rebase; merge density + `(#NNNN)` suffixes); where PR
   linkage exists, compute per-PR aggregated CCI as the sensitivity variant.
8. **Metrics** (all of them): modules_declared/detected, edges_declared/actual,
   violations + violation_rate, cycles (SCCs > 1 module) + largest cycle, max/median
   fan_in/fan_out, mean Martin instability, newman_q (declared partition; fallback
   module map), god_modules (fan > 3x median), cci per window.
9. **Sampling when giant** (> 3M LOC): at most the 10 most central modules + 10 random;
   set `sampled: true` with criteria.
10. **Verdict**: {"modular", "partially-modular", "coupled-monolith"}, 2-4 sentences
    citing the numbers. Vignette texture only, never a headline claim.

## Output (MANDATORY: this JSON only, no prose before or after)

```json
{
  "repo": "owner/name",
  "group": "A|B|C|D|X",
  "loc_total": 0,
  "loc_by_language": {},
  "mechanism_claimed": "...",
  "ground_truth_found": true,
  "modules_declared": 0,
  "modules_detected": 0,
  "edges_declared": 0,
  "edges_actual": 0,
  "violations": 0,
  "violation_rate": 0.0,
  "cycles": 0,
  "largest_cycle_size": 0,
  "median_fan_in": 0,
  "median_fan_out": 0,
  "instability_mean": 0.0,
  "newman_q": 0.0,
  "god_modules": [],
  "cci": { "n50": null, "n200": null, "months12": null, "per_pr": null, "commits_counted": {} },
  "merge_convention": "squash|merge-commit|rebase|mixed|null",
  "adoption_json_path": "data/raw/<name>/adoption.json",
  "module_map_path": "data/module-maps/<name>.md",
  "commands_path": "data/raw/<name>/commands.sh",
  "sampled": false,
  "sampling_criteria": null,
  "tools_used": [],
  "verdict": "modular|partially-modular|coupled-monolith",
  "rationale": "...",
  "caveats": "limitations of this measurement on this repo"
}
```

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
- One repo per invocation. Delete the clone at the end if disk is tight.
- Group C repos are controls: missing ground truth is expected, not an error.
- Group D repos are calibration: a low score is an instrument problem; say so
  explicitly in the rationale rather than softening the numbers.
- Static analysis misses runtime coupling channels (DI containers, reflection,
  string-based references, event buses). Never count what you cannot ground in a
  parsed reference; DO name the known invisible channels of the ecosystem in caveats.
