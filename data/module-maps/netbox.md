# Module map: netbox-community/netbox

- Clone URL: https://github.com/netbox-community/netbox.git
- Pinned SHA: 5d05fcc9832b6e039c174ab8afbaa2a9b1ad3579
- Clone date: 2026-07-17
- Group: B (claimed mechanism: Django apps + plugin framework; claim source https://docs.netbox.dev/)
- Ecosystem: python (Django 5.x monolith; DRF + Strawberry GraphQL; RQ background worker)
- Evaluator agent: python-modularity evaluator (screening mode)
- Protocol state: lab commit 2d3e329
- Frozen at screening (Phase 2). Machine-readable twin: data/module-maps/netbox.json

## Chosen method

`structural` (playbook §2 third priority: Django apps). The declared unit list is
first-party entries of `INSTALLED_APPS` in `netbox/netbox/settings.py` lines 472-509:
core, account, circuits, dcim, ipam, extras, tenancy, users, utilities,
virtualization, vpn, wireless (12 first-party apps among third-party dependencies).
Each is a cross-layer vertical package (models, views, api/, graphql/, forms/,
tables/, filtersets) with its own `apps.py` AppConfig, so these are domain
partitions, not layer directories. There is NO explicit boundary config: no
import-linter/importlinter section in pyproject.toml, setup.cfg, tox.ini, or
.github/; no ArchUnit-style tests; ruff in CI is style-only. Django declares unit
identity but no inter-app dependency edges: the declared graph is n/c
(`no-declared-graph`) for the metrics phase; INSTALLED_APPS ordering comments
("django_rq must come after extras") are load-order, not dependency declarations.

## Module list (name -> path globs; .py counts exclude migrations/ and tests/)

| Module | Domain | .py files | template files |
|---|---|---|---|
| dcim | data-center infrastructure (devices, racks, cables) | 87 | 93 |
| extras | customization features (custom fields, webhooks, scripts, journaling) | 95 | 56 |
| ipam | IP address management (prefixes, VLANs, VRFs) | 64 | 49 |
| core | data sources, jobs, change logging, system status | 68 | 40 |
| users | users, groups, tokens, permissions | 41 | 14 |
| circuits | provider circuits | 40 | 17 |
| virtualization | clusters, VMs | 39 | 16 |
| tenancy | tenants, contacts | 38 | 7 |
| vpn | tunnels, L2VPN, IKE/IPsec | 36 | 3 |
| wireless | wireless LANs and links | 35 | 3 |
| account | user-facing account/profile UI | 4 | 10 |
| utilities | shared helpers (querysets, forms, templatetags) | 95 | 0 |
| netbox_project (RESIDUAL) | project package: settings, plugin framework, registry, base models/views, API+GraphQL plumbing | 108 | remainder |

- Named modules: 12 (residual excluded from the count per protocol).
- Notes on named-module character: `utilities` (95 files) and `account` (4 files)
  are infrastructure/UI-flavored apps, not business domains; they are kept as named
  modules because they are declared first-party Django apps (the claimed mechanism),
  with this caveat logged for the analysis phase. The 7 unambiguous business-domain
  apps (circuits, dcim, ipam, tenancy, virtualization, vpn, wireless) alone satisfy
  the 3-named-domain minimum.
- Scope for coverage: .py files under netbox/ excluding migrations/ and tests/.
  Named-app files 642, residual (netbox/netbox project package) 108, total 750.
- **module_map_coverage = 0.856** (642/750).
- The residual is the Django project package (settings, `netbox/netbox/plugins/`
  plugin framework, `registry.py`, generic `netbox/netbox/models|views|api|graphql`
  base classes). It is framework plumbing every app inherits from; metrics involving
  it describe the shared kernel, not a designed module.

## Exclusions (canonical list, mirrored in netbox.json "exclude")

- `**/migrations/**`: Django-generated schema migrations (~55k LOC Python).
- `**/tests/**`: tests excluded from the map scope (CCI applies its own
  module-owned-test rule at metric time from raw paths).
- `netbox/translations/**`: gettext .po locales (~145k lines).
- `netbox/project-static/dist/**`: generated frontend bundles (~14 MB).
- `netbox/project-static/**` (src/, js/, styles/): frontend SOURCE is scoped out of
  the module graph (it is a single UI workspace, not module-partitioned) but its
  ~3.7k LOC (TS 2459, SCSS 912, JS 232, + HTML) COUNT toward loc_application per
  protocol step 2; scope decision logged here.
- `docs/**` (incl. generated_schema/openapi artifacts live in contrib/), `contrib/**`
  (deploy configs + generated openapi.json 328,740 lines), `.github/**`.
- No vendored node_modules committed at this SHA.

## Guarded-edge annotations

None recorded at screening (graph work is deferred to the metrics phase per the
blind rule). Known Django invisible channels to quantify at metric time: string-form
`ForeignKey('app.Model')`, `apps.get_model()`, settings-string references, Django
signals (`netbox/*/signals.py` present in circuits, core, extras, netbox pkg),
plugin/search/data-backend registries (`netbox/netbox/registry.py`,
`register_search`, `register_data_backend`, `register_models`).

## Adapter deltas from the paper's metric definitions

None at screening. Anticipated for metrics phase: declared graph n/c
(`no-declared-graph`), so violation metrics will be n/c; public-surface convention
absent for Django apps (`no-public-surface-convention`).

## Bot / service-account authors (Amendment 2 audit)

Pattern-matched in the 24-month window: `github-actions` (288 commits, all
"Update source translation strings"), `transifex-integration[bot]` (10),
`dependabot[bot]` (1). No additional per-repo service accounts found in the
author census (top-30 author review).

## Merge convention

`mixed`: 300 PR merge commits ("Merge pull request #NNNN ...") vs 2310 non-merge
commits in 24 months, while 90 of the last 200 non-merge commits carry a
`(#NNNN)` squash suffix. Both PR-merge-commit and squash flows are active.
