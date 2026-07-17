# Modulith Guidelines Lab — Entry Point

Empirical study measuring how real open-source monoliths approach the six guidelines
(G1-G6) of the IEEE Access paper, and how modular the codebases that **claim**
modularity actually are. **The canonical protocol is `EXPERIMENT_DESIGN.md`**; this
README is the orientation page plus practical cloning/tooling notes.

Reading order: `HISTORIC_CONTEXT.md` (why this exists) → `EXPERIMENT_DESIGN.md`
(RQs, groups, criteria) → `MEASUREMENT_PLAYBOOK.md` (per-metric how) →
`ANALYSIS_PLAN.md` (how results land in the paper). Sampling frame: `repos.json`
(machine-readable, group-tagged); rationale per ecosystem: `REPO_CANDIDATES.md`.

## Group structure (defined in EXPERIMENT_DESIGN.md; summary here)

| Group | Role | In the 30-repo corpus? |
|---|---|---|
| **A** — GitLab-scale claimants | Primary subjects, strongest claims at largest scale | Yes (criteria pass; time-boxed) |
| **B** — Large production claimants (100k-2M) | Primary subjects | Yes |
| **C** — Majestic monolith / no claim | **Control group** | Yes (criteria still apply) |
| **D** — Designed references | **Instrument calibration** | No; measured first, separately |
| **X** — Annex giants (kernel, IDE, browser, orchestrator) | Optional stress-test annex | No |
| **TOOL** | Instruments | Never measured |

Calibration contract: group D must score HIGH, and `evolutionary-architecture-by-example`
must score monotonically better chapter over chapter, or the instrument is wrong.
Control expectation: any C repo beating the A/B median is a headline finding.

## Ground truth per repo

The `ground_truth` column in `repos.json` points to the **machine-readable** artifact that
declares the boundaries each project claims to have. The five most valuable:

1. **GitLab**: `config/bounded_contexts.yml` (official bounded-context registry) + the `Gitlab/BoundedContexts` RuboCop cop. Caveat: packwerk was proposed but NOT adopted; the application layer (controllers/views) is exempt from the cop.
2. **Chromium** (annex tier): `DEPS` files with `include_rules` (the `checkdeps` tool) + `BUILD.gn` targets. Declared, verifiable boundaries per component.
3. **Kibana**: `kibana.jsonc` per plugin/package.
4. **Odoo**: `__manifest__.py` with `depends` per addon — a complete declared graph.
5. **Home Assistant**: `manifest.json` per integration.

Core Study B additions from these artifacts: **violations = edges in the ACTUAL
dependency graph that are absent from the DECLARED graph** (+ cycles, fan-in/fan-out,
Martin instability, Newman Q, co-change via `git log`). Full operationalizations in
MEASUREMENT_PLAYBOOK.md §4.

## Cloning — commands by size

```bash
# Normal size (Tiers B, C, D)
git clone --depth 1 https://github.com/<owner>/<repo>.git

# Giants (GitLab, Kibana, Elasticsearch, and annex-tier entries)
git clone --depth 1 --filter=blob:none https://github.com/<owner>/<repo>.git

# Chromium (annex only) — do NOT clone the whole thing:
git clone --depth 1 --filter=blob:none --sparse https://github.com/chromium/chromium.git
cd chromium && git sparse-checkout set components content chrome base

# CCI needs real history: for corpus repos, clone full history with
# --filter=blob:none (no old trees), or deepen (--depth 5000) before git-log metrics.
```

## Pipeline (per repo; detail in MEASUREMENT_PLAYBOOK.md)

1. `cloc`/`tokei` → real LOC (replaces the approximate tiers in repos.json); pin SHA into `data/repos.csv`.
2. Module map per the protocol (playbook §2), logged in `data/module-maps/<repo>.md`.
3. Study A adoption checklist → `data/raw/<repo>/adoption.json`.
4. Declared graph from the ground-truth artifact; actual graph via the per-language tool:
   - Ruby: `packwerk check` / `packs check` (if package.yml exists), else constant analysis
   - Python: `pydeps` / `grimp` / `import-linter`
   - Java: `jdeps`, ArchUnit
   - C#: NetArchTest, Roslyn
   - TypeScript: `dependency-cruiser`, `madge`
   - C/C++: `#include` parsing + checkdeps (annex tier)
   - PHP: `deptrac` (built exactly for this)
   - Go: `go list -deps`
5. Study B metrics (playbook §4) → `data/raw/<repo>/metrics.json`; n/c with reason codes, never guesses.
6. Normalize by LOC and language before comparing across groups.

## Evaluator agents

- `.claude/agents/modularity-evaluator.md` — per-repo evaluator subagent (one repo per invocation).
- Orchestration: one agent per repo in parallel; each returns the JSON in the agent's
  schema; aggregate into `data/derived/` at the end.
- Order: **D (calibration) first** → C (control) → B → A → annex X last, if at all.

## Industry context (for the paper/report)

Companies with PRIVATE monoliths that publish the practice (not measurable, but citable):
Shopify (packwerk), Gusto (packs), Pennylane, Wealthsimple, Doximity, Global App Testing —
links in `private_writeups_context` inside repos.json. GitLab is the only case where the claim,
the enforcement mechanism, and the code are all public and verifiable.
