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
