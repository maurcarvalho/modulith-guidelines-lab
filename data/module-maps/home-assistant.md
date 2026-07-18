# Module map: home-assistant/core

- Repo: home-assistant/core
- Clone URL: https://github.com/home-assistant/core.git
- Pinned SHA: 57c3b9fc31a609ae1d4028f412b127fd492d6e49
- Clone date: 2026-07-17
- Evaluator agent: python-modularity-evaluator (Phase 2 screening, group A)
- Protocol state: lab tree at screening time (EVALUATION-PROTOCOL.md + MEASUREMENT_PLAYBOOK.md as of 2026-07-17)
- Frozen at screening (blind rule respected: no Study B metric computed; no
  dependency graph, no co-change, no ISI)

## Chosen method

Explicit boundary config (playbook §2 priority 1). Home Assistant's own boundary
mechanism is the per-integration manifest: every directory under
`homeassistant/components/<domain>/` carries a `manifest.json` declaring `domain`,
`name`, `integration_type`, `codeowners`, `quality_scale`, and (when present)
`dependencies` / `after_dependencies` lists (declared edges; NOT extracted at
screening, blind rule). This matches the repos.json ground-truth claim
(`homeassistant/components/*/manifest.json`). The manifest schema and the
cross-integration import rules are validated by the in-repo `hassfest` tool
(`script/hassfest/`), which includes an AST-based validator
(`script/hassfest/dependencies.py`) that flags imports of other integrations not
declared in the manifest.

The map is derived MECHANICALLY, not hand-enumerated: enumerate all
`homeassistant/components/*/manifest.json` files (1,481 dirs, 1,480 manifests,
the one extra entry being `components/__init__.py`; zero JSON parse failures),
keep every manifest whose `integration_type` is not `virtual`. Command sequence
in `data/raw/home-assistant/commands.sh`.

## Module list (counts + method, per protocol for giant enumerations)

- Total `manifest.json` manifests at the pinned SHA: **1,480** (zero parse failures)
- Excluded from the map: **125** manifests with `integration_type: virtual`.
  Virtual integrations are brand aliases (`supported_by` / `iot_standards`
  pointers to a real integration) with no functional code: 24 contain only the
  manifest, 101 contain a docstring-only `__init__.py` (verified, e.g.
  `homeassistant/components/acomax/__init__.py` is a single docstring line).
- **Named modules: 1,355**, keyed by manifest `domain`, one glob each
  (`homeassistant/components/<domain>/**`). Machine-readable full list:
  `data/module-maps/home-assistant.json`
- `integration_type` distribution over all 1,480: unset 361, device 287,
  hub 278, service 263, virtual 125, system 86, entity 46, helper 28, hardware 6
- `quality_scale` distribution: unset 709, legacy 305, internal 181, bronze 109,
  platinum 93, silver 71, gold 12
- Manifests with a non-empty `dependencies` list: 352; with
  `after_dependencies`: 95 (prevalence counts only; the edge list itself is a
  Phase 3 extraction)

The >= 3 named DOMAIN modules gate is satisfied overwhelmingly: integrations are
domain-oriented feature units (zwave_js, mqtt, hue, met, recorder, ...), each
with declared codeowners in its manifest.

## Residual module

`core`: files under `homeassistant/` not owned by any named integration
directory. Content is the runtime kernel: `homeassistant/core.py`,
`bootstrap.py`, `loader.py`, `config_entries.py`, `helpers/**`, `util/**`,
`auth/**`, `backports/**`, `scripts/**`, plus `components/__init__.py`. This is
Home Assistant's documented "core" architectural layer, but its identity is not
declared by the manifest mechanism, so per protocol it is marked `residual` and
does not count toward the 3-named minimum. Coverage over the mapped source scope
(Python files under `homeassistant/`, `generated/` and virtual-integration dirs
excluded): **9,485 files in named modules / 9,683 mapped = 0.980**.

## Exclusions (one canonical list, in home-assistant.json `exclude`)

- `homeassistant/generated/**`: generated registries (config_flows,
  integrations.json, dhcp, zeroconf, ...), produced by hassfest; generated code.
- `homeassistant/components/*/translations/**`: locale data (JSON).
- The 125 virtual-integration directories (enumerated as globs in the JSON):
  brand-alias metadata, no functional code.
- `tests/**`: test tree (~1.56M LOC of Python). Policy: excluded from the map
  scope at screening; the CCI stage will re-include module-owned test files
  (`tests/components/<domain>/**` maps to integration `<domain>`) per protocol
  step 7 (test co-change is co-change).
- `script/**`: developer tooling (hassfest itself, scaffolding, translations
  tooling); not part of the shipped `homeassistant` distribution (pyproject
  packages only `homeassistant*`).
- `docs/**`, `.github/**`, `machine/**`, `rootfs/**`: docs, CI, image-build
  scaffolding.

## Scope decisions

- loc_application = Python only under `homeassistant/` with `generated/` and
  `translations/` excluded: **1,100,324** (cloc 2.10). JSON (179,245: brands,
  icons, strings/services metadata) and YAML (50,235: services.yaml et al.) in
  the same tree are data assets, excluded. The docstring-only virtual stubs are
  inside this figure (101 files, ~101 lines; negligible, not re-subtracted).
- loc_total = repo-wide code at the pinned SHA (nothing vendored in-tree):
  **3,608,435**, of which Python 2,661,041 (the delta vs application scope is
  the `tests/` tree, `script/` tooling, and `homeassistant/generated/`), JSON
  876,869, YAML 56,338.
- The frontend (web UI) lives in a separate repo (home-assistant/frontend) and
  is consumed as a pinned pip dependency of this deployable; it is outside this
  repo's tree and outside the measured scope (logged per protocol step 2).
- Single deployable: one Python distribution `homeassistant`
  (pyproject.toml `[project] name = "homeassistant"`, version 2026.8.0.dev0),
  one Docker image (Dockerfile installs `./homeassistant`, entrypoint
  `python -m homeassistant`). Integrations are not separately deployable.
- License: Apache-2.0 (pyproject + LICENSE.md); no license gate issue.

## Guarded-edge annotations (for the later Study B stage)

- Manifests distinguish `dependencies` (hard, awaited at setup) from
  `after_dependencies` (soft ordering hints, optional at runtime):
  after-dependency references are the ecosystem's guarded/optional edge idiom
  and must be annotated as such when the graph is extracted (95 manifests carry
  the key).
- hassfest's dependency validator (`script/hassfest/dependencies.py`) maintains
  explicit allow-lists (`ALLOWED_USED_COMPONENTS`, `IGNORE_VIOLATIONS`) that
  grandfather specific cross-integration imports; these are enforcement
  downgrades to annotate at graph time.
- Known invisible channels to count in Phase 3 (named here, not counted, blind
  rule does not cover them but graph work does): `hass.data[...]` cross-domain
  registry access, event-bus (`hass.bus`) string-typed events, service calls by
  `"domain.service"` string, `async_forward_entry_setups` platform loading,
  `importlib`/`async_get_integration` dynamic loading.

## Adapter deltas from the paper's metric definitions

None frozen at screening. Notes for Study B: (1) the declared graph should be
read from manifest `dependencies` (hard edges) with `after_dependencies` kept
as annotated optional edges; (2) with 1,355 named modules the giant-repo
sampling rule (protocol step 10) applies to ISI/complexity work even though
loc_application (1.10M) is under the 3M LOC trigger: sampling by module count
is the practical reading, log criteria at measurement time; (3) hassfest's own
violation notion (undeclared import) coincides with the paper's undeclared-edge
violation, making this repo the cleanest declared-vs-actual comparison in the
Python stratum.

## Phase 3 annotations (2026-07-18, full evaluation; map itself unchanged)

- **Residual scope in graph metrics**: the named module graph (violations, fans,
  instability, attraction, cycles, god rule) is computed over the 1,355 named
  integrations only. Edges touching the residual `core` kernel are recorded as
  annotation, not graph edges: every named module imports core (1,355 named->core
  edges) and core imports 52 named integrations (bootstrap pre-imports et al.);
  including the kernel would make attraction = 1.0 by construction and describe
  the framework, not the designed module system.
- **Declared-graph reading**: manifest `dependencies` = hard declared edges (503 pairs),
  `after_dependencies` = declared-but-guarded ordering edges (138 pairs,
  disjoint; union 641). 99 actual import edges are covered ONLY by an
  after_dependencies entry (guarded declared edges, annotated in
  metrics_graph.json). hassfest enforces acyclicity of the declared graph
  (verified: 0 SCCs) while the actual import graph has SCCs [70, 4, 2].
- **Violations and the grandfather annotation**: violations = actual named->named
  import edges absent from the declared union = 4,022 of 4,484 (rate 0.897).
  Every one is sanctioned by hassfest's own rules (breakdown:
  ALLOWED_USED_COMPONENTS blanket allow-list of 75 domains 3,655; platform-file
  idiom 301; bluetooth_adapters wrapper 52; IGNORE_VIOLATIONS grandfather list
  13; discovery-key rule 1; residue hassfest would flag: 0, consistent with the
  repo's green hassfest CI). These are recorded as guarded_violations = 4,022;
  the ecosystem's guarded idiom is the enforcement tool's allow-list, not
  defined?()-style code guards. TYPE_CHECKING-only module edges: 0 (every edge
  with typechecking sites also has >= 1 runtime site).
- **CCI-stage map**: data/raw/home-assistant/cci_map.json, derived mechanically
  from this map (per-domain globs + tests/components/<domain>/**; residual core
  = homeassistant/** + tests/** ordered last; excludes: generated/**,
  */translations/** (Lokalise sync commits), 125 virtual dirs, tooling test
  dirs). git_cci.py --apply-excludes consumes it.
- **Giant sampling (protocol step 10)**: 1,355 modules > 200 -> sampled = true.
  10 most central by unweighted degree in the actual named graph (sensor,
  binary_sensor, switch, diagnostics, button, light, climate, media_player,
  select, number: all platform/base components) + 10 random stratified by
  manifest integration_type proportional to composition (unset 3, device 2,
  hub 2, service 2, system 1; largest-remainder), seed 20260718
  (data/raw/home-assistant/sampled.json). Sampled scope: complexity
  concentration, contract stability, ISI frame. Full-graph scope: edges,
  violations, fans, SCCs, instability, attraction, newman_q (cheap under grimp).
- **Adapter delta (public surface)**: HA integrations have no public-API export
  convention (`__init__.py` carries setup code, no `__all__` curation; hassfest
  permits deep submodule imports). api_boundary_ratio therefore n/c
  `no-public-surface-convention` (a Study A enforcement-gap datum).
  complexity_concentration and contract_stability use the path-derived
  defined-symbol proxy allowed by playbook §4: top-level non-underscore
  def/class/assign names per module file.
- **god_modules**: n/c `metric-degenerate`: median fan-in = 0 (most of the 1,355
  integrations are leaves nobody imports), so the 3x-median rule is structurally
  inert on the fan-in side; for transparency, 267 modules exceed 3x median
  fan-out (6) or have fan-in > 0; detail in metrics_graph.json.
- **contract_stability tags**: repo-global CalVer tags parse as semver;
  2026.6.0 vs 2026.7.0 (latest two minors, patch tags skipped). Sampled module
  `llm` does not exist at either tag (added in the 2026.8 dev cycle) -> module
  n/c, aggregate over the remaining 19.
