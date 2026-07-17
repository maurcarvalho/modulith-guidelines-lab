# Module map: wagtail/wagtail

- Pinned SHA: `af68909d2ee1408c1035ac028e7d552d51a605fd` (cloned 2026-07-17)
- Group: B. Claimed mechanism: "app-modular Django CMS". Ground truth artifact: `wagtail/*` app packages.
- PILOT RUN (Phase 0): map produced to exercise the pipeline; will be re-derived in the real run.

## Chosen method

**Structural convention** (playbook §2 priority 3): Django app packages. No explicit
boundary config exists (checked: no `.importlinter`, no `importlinter`/`import-linter`
section in `pyproject.toml`, `setup.cfg`, `tox.ini`; no ArchUnit-equivalent). No
architecture doc maps bounded contexts to directories beyond the reference docs listing
the contrib apps. The marker for a module is a Django `apps.py` AppConfig, plus two
documented contrib packages that ship without an AppConfig but are separate
INSTALLED_APPS units (`typed_table_block`, `legacy`).

`find wagtail -name apps.py -maxdepth 3` yields 31 AppConfigs; 23 after excluding
`wagtail/test/*` (6) and `wagtail/project_template/*` (1) and `wagtail/test/apps.py` itself.

## Module list (24 modules, name -> path globs)

| Module | Paths |
|---|---|
| core | `wagtail/*` (everything directly under `wagtail/` not claimed by another module: `models/`, `blocks/`, `actions/`, `rich_text/`, `migrations/`, `permission_policies/`, `management/`, `templatetags/`, `templates/`, top-level `.py` files, `signals.py`, `hooks.py`, etc.) |
| admin | `wagtail/admin/**` |
| api | `wagtail/api/**` (v2 + v3 AppConfigs collapsed into one module; both are API surface versions of the same unit) |
| documents | `wagtail/documents/**` |
| embeds | `wagtail/embeds/**` |
| images | `wagtail/images/**` |
| locales | `wagtail/locales/**` |
| search | `wagtail/search/**` |
| sites | `wagtail/sites/**` |
| snippets | `wagtail/snippets/**` |
| users | `wagtail/users/**` |
| utils | `wagtail/utils/**` (has an AppConfig; utility-flavored but a declared Django app; retained, noted as a borderline layer-vs-domain call) |
| contrib.forms | `wagtail/contrib/forms/**` |
| contrib.frontend_cache | `wagtail/contrib/frontend_cache/**` |
| contrib.legacy | `wagtail/contrib/legacy/**` (no AppConfig; compat shims, documented as importable contrib namespace) |
| contrib.redirects | `wagtail/contrib/redirects/**` |
| contrib.routable_page | `wagtail/contrib/routable_page/**` |
| contrib.search_promotions | `wagtail/contrib/search_promotions/**` |
| contrib.settings | `wagtail/contrib/settings/**` |
| contrib.simple_translation | `wagtail/contrib/simple_translation/**` |
| contrib.sitemaps | `wagtail/contrib/sitemaps/**` |
| contrib.styleguide | `wagtail/contrib/styleguide/**` |
| contrib.table_block | `wagtail/contrib/table_block/**` |
| contrib.typed_table_block | `wagtail/contrib/typed_table_block/**` (no AppConfig; documented INSTALLED_APPS unit `wagtail.contrib.typed_table_block`) |

`modules_declared` = 23 (AppConfig declarations outside test/template code).
`modules_detected` = 24 (frozen map above; delta: api v2+v3 collapsed = -1, two
AppConfig-less contrib packages added = +2).

## Exclusions

- `wagtail/test/**` (test fixture apps, 7 AppConfigs) — tests policy: EXCLUDED from
  cross-module edges and LOC.
- `wagtail/project_template/**` — project scaffolding shipped as template text.
- `**/locale/**` — compiled/portable translation files (PO/MO), generated.
- `client/**` — the frontend TS/JS workspace; counted in LOC but OUTSIDE the Python
  module graph (no Python imports; its coupling to apps flows through Django templates
  and static bundles, named in caveats).
- `docs/`, `scripts/`, `node_modules/` — not application modules.
- In-module `tests.py` / `tests/` subpackages inside app dirs (e.g.,
  `wagtail/images/tests/`): excluded from the import graph (grimp
  exclude by name filter applied at collapse time), noted per the tests policy.
- CCI file-mapping exclusions: lockfiles (`package-lock.json`, `uv.lock`), `locale/`
  paths, `docs/`, `CHANGELOG.txt`.

## Adapter deltas from the paper's metric definitions

- Declared inter-module dependency graph: Django apps declare no dependency edges
  (INSTALLED_APPS is unordered w.r.t. dependencies, no manifest `depends`), so
  violations/violation_rate are n/c `no-declared-graph` even though the module LIST is
  declared. Newman Q uses the module-map partition (fallback path in the playbook).
- Public surface: Django apps have no public-API convention; `__init__.py` re-exports
  exist only sporadically. API Boundary Ratio / Complexity Concentration recorded n/c
  `no-public-surface-convention` (itself a Study A datum).
- String-reference channels (Django FKs by string, `apps.get_model`, signals) counted
  separately with ripgrep; NOT merged into the static edge set (rule logged in
  commands.sh and pilot-notes.md); reported in caveats.
