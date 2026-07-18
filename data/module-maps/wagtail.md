# Module map: wagtail/wagtail

- Clone URL: https://github.com/wagtail/wagtail.git
- Pinned SHA: af68909d2ee1408c1035ac028e7d552d51a605fd
- Clone date: 2026-07-17
- Group: B (claimed mechanism: app-modular Django CMS; ground truth: wagtail/* app packages)
- Status: FROZEN at screening (Phase 2). This repo was a Phase 0 pilot subject; those
  outputs were discarded and this map was re-derived from scratch from a fresh clone.

## Chosen method

**explicit-config** (playbook §2 top priority). The boundary artifact is the Django
app package: each module carries a declared `AppConfig` in `<pkg>/apps.py`
(`wagtail/apps.py`, `wagtail/admin/apps.py`, `wagtail/api/v2/apps.py`,
`wagtail/api/v3/apps.py`, `wagtail/documents/apps.py`, ..., `wagtail/contrib/*/apps.py`)
and the composition is declared in `wagtail/project_template/project_name/settings/base.py`
(INSTALLED_APPS) and in the installation docs. Django apps declare module IDENTITY
only, not dependencies: at measurement time `edges_declared` will be
`{"nc": "no-declared-graph"}` (normal for Django apps per protocol).

## Module list (22 named modules)

| Module | Path globs | AppConfig evidence |
|---|---|---|
| core | wagtail/*.py + wagtail/{actions,bin,blocks,management,migrations,models,permission_policies,rich_text,templates,templatetags}/** | wagtail/apps.py (WagtailAppConfig) |
| admin | wagtail/admin/** | wagtail/admin/apps.py |
| api | wagtail/api/** | wagtail/api/v2/apps.py + wagtail/api/v3/apps.py (one package, two versioned AppConfigs) |
| documents | wagtail/documents/** | wagtail/documents/apps.py |
| embeds | wagtail/embeds/** | wagtail/embeds/apps.py |
| images | wagtail/images/** | wagtail/images/apps.py |
| locales | wagtail/locales/** | wagtail/locales/apps.py (locale-management app; NOT translation data) |
| search | wagtail/search/** | wagtail/search/apps.py |
| sites | wagtail/sites/** | wagtail/sites/apps.py |
| snippets | wagtail/snippets/** | wagtail/snippets/apps.py |
| users | wagtail/users/** | wagtail/users/apps.py |
| contrib_forms | wagtail/contrib/forms/** | apps.py |
| contrib_frontend_cache | wagtail/contrib/frontend_cache/** | apps.py |
| contrib_redirects | wagtail/contrib/redirects/** | apps.py |
| contrib_routable_page | wagtail/contrib/routable_page/** | apps.py |
| contrib_search_promotions | wagtail/contrib/search_promotions/** | apps.py |
| contrib_settings | wagtail/contrib/settings/** | apps.py |
| contrib_simple_translation | wagtail/contrib/simple_translation/** | apps.py |
| contrib_sitemaps | wagtail/contrib/sitemaps/** | apps.py |
| contrib_styleguide | wagtail/contrib/styleguide/** | apps.py |
| contrib_table_block | wagtail/contrib/table_block/** | apps.py |
| contrib_typed_table_block | wagtail/contrib/typed_table_block/** | no apps.py (Django default AppConfig); documented installable app in docs/reference/contrib |

Layer directories inside `core` (models/, blocks/, actions/) are subpackages of the
declared `wagtail` app, not modules of their own; the protocol's layers-are-not-modules
rule applies below the app boundary, and core is a NAMED declared app, not a residual.

## Residual

`shared` = `wagtail/utils/**` (15 files): helper library (registry, decorators,
deprecation, sendfile). Its `apps.py` contains helper functions, not an AppConfig; it
is not an installable app. Marked residual; does not count toward the named minimum.

**module_map_coverage = 0.9752** (589 named-module Python files / 604 mapped Python
files after exclusions; counter in data/raw/wagtail/commands.sh).

## Exclusions (canonical list, reused by LOC / graph / CCI)

- `docs/**` (Sphinx docs), `scripts/**` (repo tooling)
- `client/**`: frontend workspace (JS/TS/SCSS, ~37k LOC source). SCOPE DECISION: it
  is admin-UI code compiled into the shipped package, so it COUNTS toward
  loc_application (protocol step 2) but is scoped OUT of the Python module graph.
- `wagtail/test/**` + `wagtail/tests/**`: the test project/app and core test suite
- `wagtail/project_template/**`: `wagtail start` scaffolding, not application code
- `wagtail/contrib/legacy/**`: deprecated shim package (1 mapped file, no AppConfig);
  excluded rather than named, logged here
- `**/locale/**` (gettext .po trees, 183k LOC of PO), `**/migrations/**` (generated),
  `**/fixtures/**`, per-module test files (`tests/`, `tests.py`, `test_*.py`,
  `*.test.{js,ts,tsx}`, `*.stories.*`)
- `node_modules/**`, `package-lock.json`, `uv.lock`
- CCI note: module-owned test files are re-admitted for CCI per protocol step 7 (test
  co-change is co-change); locale/migrations/fixtures stay excluded there too.

## Guarded / optional edges

Annotated at measurement (2026-07-18): 14 `except ImportError` sites in the mapped
scope, ALL wrapping optional EXTERNAL dependencies (embeds finder backends,
frontend_cache backends, images heif support); none guards a cross-module wagtail
import, so there are no guarded cross-module edges. Violations themselves are n/c
`no-declared-graph` (Django apps declare identity, not edges).

## Measurement-time annotations (Phase 3, 2026-07-18)

- **Glob precedence rule** (consumers of this JSON): exclude globs first, then the
  LONGEST matching module/residual glob wins. Needed because fnmatch `*` crosses
  `/`, so core's `wagtail/*.py` catch-all would otherwise absorb every .py file.
  Implemented in scripts/wagtail_graph.py and the contract-stability classifier.
- **CCI map derivation**: scripts/git_cci.py is first-match, so
  data/raw/wagtail/cci_map.json is derived mechanically from this JSON (specific
  modules first, core last; test files re-admitted per the cci note below;
  wagtail/utils/** added to excludes so the catch-all cannot absorb the residual;
  wagtail/test/** and wagtail/tests/** fall to core, the owning root app).
  Derivation script verbatim in data/raw/wagtail/commands.sh. git_cci.py gained an
  OPT-IN `--apply-excludes` flag for this (default behavior unchanged; logged in
  scripts/ENVIRONMENT.md).
- **Channel merge rule**: NONE of the counted string-reference channels (hooks
  registry, signals, apps.get_model/resolve_model_string, swappable-model settings,
  import_string, telepath) are merged into graph edges; counts live in
  data/raw/wagtail/metrics.json `string_reference_channels`.
- **Adapter deltas at measurement**: complexity_concentration and
  contract_stability use the path-derived public defined-symbol surface proxy (no
  Django export convention); api_boundary_ratio n/c `no-public-surface-convention`.

## Known invisible channels (named, to be COUNTED at measurement, not merged into edges)

- `wagtail.hooks` registry: every app ships `wagtail_hooks.py` discovered via
  `wagtail/utils/apps.py::get_app_submodules` — the dominant intra-platform plugin
  channel.
- Django string references: `ForeignKey("app.Model")`, `apps.get_model(...)`,
  settings-string backends (`WAGTAILSEARCH_BACKENDS`, `WAGTAILDOCS_DOCUMENT_MODEL`,
  custom image/document model swapping).
- Django signals (`wagtail/signals.py`, per-app `signal_handlers.py`).
- Frontend controller/entrypoint string registry in `client/`.

## Adapter deltas from the paper's metric definitions

None at screening. Django apps yield units without a declared dependency graph, so
violation metrics will be n/c `no-declared-graph`.
