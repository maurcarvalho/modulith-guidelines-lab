# Module map: odoo/odoo

- Repo: odoo/odoo
- Clone URL: https://github.com/odoo/odoo.git
- Pinned SHA: 76573511fd58dac5bc0bcb0944c8ae809e82ea3c
- Clone date: 2026-07-17
- Evaluator agent: python-modularity-evaluator (Phase 2 screening, group A)
- Protocol state: lab tree at screening time (EVALUATION-PROTOCOL.md + MEASUREMENT_PLAYBOOK.md as of 2026-07-17)
- Frozen at screening (blind rule respected: no Study B metric computed; no
  dependency graph, no co-change, no ISI; manifest `depends` fields NOT
  extracted at screening, only module identity)

## Chosen method

Explicit boundary config (playbook §2 priority 1). Odoo's own boundary
mechanism is the addon: every module is a directory carrying an
`__manifest__.py` that declares `name`, `category`, `installable`, and
`depends` (the declared dependency edges; deferred to Phase 3 per the blind
rule). This matches the repos.json ground-truth claim
("addons/*/__manifest__.py (depends field)"). The map is derived
MECHANICALLY, not hand-enumerated: enumerate every `__manifest__.py` under
`addons/*/` and `odoo/addons/*/`, parse with `ast.literal_eval` (654
manifests, zero parse failures), then filter as below. Command sequence in
`data/raw/odoo/commands.sh`; full parsed manifest inventory in
`data/raw/odoo/manifests_all.json`.

## Module list (counts + mechanical rule, per protocol for giant enumerations)

- Total `__manifest__.py` at the pinned SHA: **654** (630 under `addons/`,
  24 under `odoo/addons/`)
- Excluded from the named map: **43** =
  - 41 test-only addons (17 `addons/test_*`, 23 `odoo/addons/test_*`,
    1 `addons/l10n_test_pos_qr_payment`): test fixtures for the framework and
    lint suites, not domain modules (tests policy)
  - 2 addons with `installable: False` (`iot_box_image`, `iot_drivers`):
    they build/run on the separate IoT box device image, not in the server
    deployable
- **Named modules: 611**, keyed by addon directory name, one glob each
  (`addons/<name>/**`; `base` is `odoo/addons/base/**`). Machine-readable
  full list: `data/module-maps/odoo.json`
- Composition notes: 222 of the 611 are `l10n_*` country-localization addons
  (charts of accounts, fiscal/EDI rules); they are real installable domain
  modules and stay in the map, but Phase 3 sampling should stratify them.
  Category distribution (top): Accounting/Localizations/Account Charts 121,
  Sales/Sales 37, Website/Website 37, Accounting/Localizations/EDI 34,
  Accounting/Accounting 28, Sales/Point of Sale 28, Hidden 27 (+24
  Hidden/Tools glue addons)
- The >= 3 named DOMAIN modules gate is satisfied overwhelmingly (crm, sale,
  stock, account, mrp, hr, project, website, point_of_sale, ...)

## Residual module

`odoo-framework-core` = `odoo/**` except `odoo/addons/**`, plus root files
(`odoo-bin`, `setup.py`): the ORM (`odoo/orm`, `odoo/fields`, `odoo/models`),
HTTP layer (`odoo/http.py`), module loader (`odoo/modules`), CLI, service,
and tools. It is shared framework infrastructure, not a designed domain
module; marked `residual`, does not count toward the 3-named minimum.

- module_map_coverage = files in named modules / all mapped files
  = 19,595 / (19,595 + 210) = **0.989** (git-tracked files after the
  canonical exclusions)

## Exclusions (canonical list, one list for LOC, graph, and CCI)

- `**/tests/**` (tests policy: excluded from cross-module edges; module-owned
  tests still count for CCI per protocol step 7, applied at Phase 3)
- `**/i18n/**` (20,287 .po/.pot locale files, 9.77M lines: dominant repo mass)
- `**/demo/**` (demo/fixture data)
- `**/static/lib/**` (vendored frontend libraries)
- `doc/**`, `debian/**`, `setup/**`, `.github/**`, `.tx/**` (docs, packaging,
  platform config)
- `addons/test_*/**`, `odoo/addons/test_*/**`,
  `addons/l10n_test_pos_qr_payment/**` (test addons)
- `addons/iot_box_image/**`, `addons/iot_drivers/**` (non-installable,
  separate-device deployable)

## LOC scope decision (gate d)

`loc_application` = code lines of the application-source languages after
the canonical exclusions: Python (430,092) + XML (429,261) + JavaScript
(413,886) + SCSS (50,251) + CSS (4,841) + TypeScript (2,523) + HTML (857) +
Sass (463) + XSLT (260) + SQL (498) = **1,332,932**. Shell/make build
tooling (755 lines total) is excluded as non-application. Odoo XML is
application code (views, actions, security rules, workflow data), not a data
asset; CSV (111,090; mostly `ir.model.access.csv` ACL tables), JSON, SVG,
Markdown, Text, XSD, reST, TOML, YAML are excluded as data/doc assets.
`loc_total` = 12,300,950 (cloc SUM over the repo minus `static/lib`
vendored; 9,768,404 of it is .po locale content). Frontend application code
(addons' `static/src` JS/SCSS) is inside the deployable and counts.

## Merge convention and bot/service accounts (Amendment 2 audit)

- Merge convention: **rebase**. All landing goes through Odoo's mergebot
  (robodoo): 168 merge commits in 24 months, every one authored by
  `Odoo's Mergebot <robodoo@odoo.com>` (staging-batch merges), vs 20,300
  non-merge commits; 0 of the non-merge subjects carry GitHub squash
  `(#NNNN)` suffixes. Developer commits land rebased/fast-forwarded with
  original authorship preserved.
- Bot/service authors found in the 24-month window (excluded from CCI
  windows at Phase 3):
  - `Odoo Translation Bot <c3p@odoo.com>` (201 commits, translation sync)
  - `Odoo's Mergebot <robodoo@odoo.com>` (1 non-merge + all 168 merges)
  - `26houseRobot <56382927+26houseRobot@users.noreply.github.com>` (1)

## Guarded-edge annotations

n/a at screening (no graph extracted). Phase 3 note: Odoo's idiomatic
guarded-edge forms are `auto_install` glue addons (27 Hidden + 24
Hidden/Tools categories) and conditional `if "module" in
self.env["ir.module.module"]...`-style checks; annotate then.

## Known invisible channels (named for Phase 3, NOT counted at screening)

- Registry/string references: `self.env["other.model"]` reaches models owned
  by other addons without a Python import
- `_inherit` model extension (Odoo's core extension mechanism) couples addons
  through the shared registry
- XML external IDs (`ref="other_module.record_id"`) in view/data files
- `super()` delegation across addons via the registry MRO
- `auto_install` addons wiring pairs of modules together implicitly

## Adapter deltas from the paper's metric definitions

None at screening. Phase 3 will need: (1) actual-graph extraction must merge
Python-import edges with registry/string-reference channels per the counting
rules above (channels counted separately, never silently merged); (2)
giant-sampling (611 modules) per protocol step 10.
