# Module map: frappe/erpnext

- Clone URL: https://github.com/frappe/erpnext.git
- Pinned SHA: ca5bec2b77b34c92f48eaa89ab258806c952dd3b
- Clone date: 2026-07-17
- Group: B (claimed mechanism: apps on Frappe)
- Frozen at screening (Phase 2, blind: no Study B metrics computed)

## Chosen method

Explicit boundary config (playbook §2 priority 1): `erpnext/modules.txt` is the
Frappe framework's module registry for this app; it declares 21 named modules at
HEAD. Module identity is enforced structurally by the framework's convention: every
DocType JSON carries a `"module"` field (verified, e.g.
`erpnext/accounts/doctype/journal_entry/journal_entry.json` -> `"module": "Accounts"`)
and lives under the directory whose scrubbed name matches
(`Accounts` -> `erpnext/accounts/`, `Quality Management` ->
`erpnext/quality_management/`, `ERPNext Integrations` ->
`erpnext/erpnext_integrations/`, `Bulk Transaction` -> `erpnext/bulk_transaction/`,
`EDI` -> `erpnext/edi/`). All 21 registry entries map 1:1 to existing directories
(verified at HEAD). The ground-truth artifact from repos.json ("modules per doctype;
hooks.py") was found exactly as claimed. modules.txt declares module IDENTITY only,
not inter-module dependencies: expect `edges_declared = {"nc": "no-declared-graph"}`
at measurement time.

## Unit-of-analysis decision (the key judgment for this repo)

ERPNext is an application that runs ON the Frappe framework, which lives in a
separate repository (`pyproject.toml` `[tool.bench.frappe-dependencies]` pins
`frappe = ">=17.0.0-dev,<18.0.0"`). Decision: the unit of analysis is the erpnext
app alone, and it satisfies the monolith criterion. Reasoning: erpnext at HEAD is
one Python package (`erpnext/`) with one app manifest (`erpnext/hooks.py`), one
`pyproject.toml`, and one release pipeline (`.github/workflows/docker-release.yml`
dispatches the `frappe/frappe_docker` image build); it installs and deploys as a
single unit into a Frappe bench site, exactly as a Django project's apps require
Django. The framework is a dependency, not a second deployable of this repo.
Consequence for measurement: imports into `frappe.*` are framework calls, not
inter-module edges; only `erpnext.*`-internal references count for the module graph.

## Module list (name -> path globs)

21 named modules, one per `modules.txt` entry, each `erpnext/<dir>/**`:
accounts, assets, bulk_transaction, buying, communication, crm, edi,
erpnext_integrations, maintenance, manufacturing, portal, projects,
quality_management, regional, selling, setup, stock, subcontracting, support,
telephony, utilities.

Source-file counts under the canonical exclusions (extensions
.py/.js/.ts/.vue/.html/.scss/.css): accounts 808, stock 435, manufacturing 238,
selling 160, setup 143, crm 114, buying 110, assets 89, projects 76, regional 60,
support 51, quality_management 48, subcontracting 41, utilities 29, maintenance 17,
telephony 16, edi 12, bulk_transaction 8, portal 7, erpnext_integrations 7,
communication 6.

## Residual module `core`

Everything in the repo outside the 21 named directories and the exclusions:

- `erpnext/controllers/**`: shared transaction controllers
  (accounts_controller, stock_controller, ...). This is a shared kernel that the
  domain modules subclass; expect it to be the dominant coupling hub. It is NOT a
  designed domain module; metrics involving it describe the remainder.
- `erpnext/patches/**`: hand-written data-migration patches run at upgrade;
  application code, kept in scope (residual), analogous decision logged for other
  repos where migrations were excluded: here patches routinely touch domain logic
  and are hand-maintained, so they stay countable but unmapped.
- `erpnext/public/**` (source JS/SCSS bundles), `erpnext/templates/**`,
  `erpnext/www/**` (web views), `erpnext/config/**`, `erpnext/commands/**`,
  `erpnext/startup/**`, `erpnext/domains/**`, `erpnext/desktop_icon/**`,
  `erpnext/shopping_cart/**` (deprecated remnant; its doctype dir is empty),
  `erpnext/report_center/**`, `erpnext/workspace_sidebar/**` (JSON UI config),
  top-level `erpnext/*.py` (hooks.py, exceptions.py, deprecation_dumpster.py).
- `banking/**`: a Vite/Vue frontend workspace built into
  `erpnext/public/banking` per `pyproject.toml` `[tool.bench.assets]`; frontend
  application code inside the deployable, counts toward loc_application, mapped to
  the residual (not in modules.txt).

- module_map_coverage = 2475 / 3168 mapped source files = **0.7812**.

## Exclusions (canonical list, reused by LOC, graph, and CCI)

`**/tests/**`, `**/test_*.py` (Frappe convention: test files sit inside doctype
dirs), `erpnext/locale/**` (PO files, 793k lines), `erpnext/gettext/**`,
`erpnext/change_log/**`, `**/fixtures/**`, `**/demo_data/**`, `**/node_modules/**`,
`**/dist/**`, `.github/**`, `semgrep/**` (CI lint rules, tooling not app code),
lockfiles. Note protocol reminder: module-owned test files DO count for CCI at
measurement time; the tests exclusion above scopes LOC/graph, and the CCI run must
re-include module-owned tests per protocol step 7.

## Boundary declaration / enforcement (stratification facts)

- boundary_decl: `manifest` (modules.txt + per-doctype `module` field + hooks.py
  app manifest). Identity only; no dependency edges declared anywhere.
- boundary_enforcement: `none`. No import-linter/grimp contract, no boundary
  checker in CI. `.github/workflows/linters.yml` runs pre-commit (ruff etc.) and
  semgrep, but the semgrep rules (`semgrep/test-correctness.yml`) are test-hygiene
  rules (no frappe.db.commit in tests), not boundary rules. The framework validates
  doctype-module-folder consistency at export/migrate time, but nothing in this
  repo's CI checks cross-module imports.
- boundary_ci_blocking: null (no boundary enforcement to block).

## Bot / service-account audit (Amendment 2)

Standard pattern hits in 24 months: dependabot[bot] (3), mergify[bot] (16).
Per-repo service accounts found by audit (log for CCI):
- `Frappe PR Bot <developers@erpnext.com>` (425) and `frappe-pr-bot` (13): backport
  and translation automation.
- `MochaMind <developers@erpnext.com>` (532): crowdin translation-sync service
  account (all commits are "sync translations from crowdin" / "update POT file").

## Known invisible channels (to COUNT at measurement time, screening names only)

- hooks.py registries: `doc_events`, `scheduler_events`, `override_doctype_class`,
  `doctype_js`, fixtures hooks: string-based cross-module wiring.
- `frappe.get_doc("<DocType>")`, `frappe.get_all`, `frappe.db.get_value` etc.:
  DocType-name string references crossing module boundaries everywhere.
- DocType schema JSON `"options": "<DocType>"` on Link/Table fields: string foreign
  keys across modules (the schema-level coupling channel).
- `frappe.whitelist`ed method paths called from JS by dotted string.
- Workspace/dashboard/report JSON linking doctypes across modules.
