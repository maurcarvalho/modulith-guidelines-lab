# Module map: avosalmon/modular-monolith-laravel

- URL: https://github.com/avosalmon/modular-monolith-laravel.git
- SHA: 10fa9e08c58468e5b0edb38a44b175cb542e5e46
- Clone date: 2026-07-17
- Group: D (calibration; expected high score)

## Chosen method

**explicit-config.** The repo ships its own `deptrac.yaml` (root), whose layers name
the four domain modules (`Inventory`, `Order`, `Payment`, `Shipping`) as directory
collectors over `src/<Module>/`, a `Contracts` layer (`*/Contracts/*`), and a
`Common` layer over `app/`. The module map is read directly from that config plus the
composer PSR-4 autoload (`Laracon\` -> `src/`, `App\` -> `app/`).

Note: `repos.json` lists ground_truth as `app-modules/*`; the actual boundary
artifact at the pinned SHA is `deptrac.yaml` + `src/<Module>/`. There is no
`app-modules/` directory. Recorded as a ground-truth-locator correction, the
mechanism claim ("Laravel modules" with a declared boundary config) holds.

## Module list

| Module | Globs | Non-test PHP files |
|---|---|---|
| Inventory | `src/Inventory/**` | 17 |
| Order | `src/Order/**` | 36 |
| Payment | `src/Payment/**` | 7 |
| Shipping | `src/Shipping/**` | 8 |
| Common (residual) | `app/**` | 18 |

4 named modules + 1 residual. `module_map_coverage` = 68/86 = 0.7907.
The residual `Common` is Laravel scaffolding (base Controller, User model,
kernel/providers); deptrac's own ruleset treats it as a shared lower layer that may
depend on nothing internal. Metrics involving Common describe the framework
remainder, not a designed module.

## Exclusions (canonical list, reused by LOC, graph, and CCI)

`vendor/`, `node_modules/`, `storage/`, `public/`, `bootstrap/`, `config/`,
`database/` (framework-level migrations/seeders; module migrations live inside
`src/<M>/Infrastructure/Database/Migrations` and stay in scope), `resources/`,
`routes/`, top-level `tests/`, `docker/`, `.github/`, `composer.lock`.

Tests policy: top-level `tests/` and `src/<M>/Tests/` excluded from
`loc_application` and from the reference graph; `src/<M>/Tests/**` counts as module
files for CCI (test co-change is co-change).

## Declared graph (repo's own deptrac.yaml, folded to module level)

Ruleset as written (layer level): `Common -> Vendor`; `Contracts -> Vendor, Common`;
each module `-> Contracts, Vendor, Common`. All four modules' `Contracts/` dirs form
ONE deptrac layer, so any module may reference any other module's contracts.

Folding `Contracts` into its owning module gives the module-level declared graph
used for `edges_declared`: all 12 ordered named-module pairs (allowed only when the
reference lands in the target's `Contracts/`) + 4 `module -> Common` edges = **16
declared edges**. Adapter delta: because declared pair-edges are conditional
(contracts-only), violations are evaluated at reference-site level, deptrac-style: a
cross-module reference to a non-`Contracts` class violates; the layer-as-written
count (9 layer edges) is recorded here for completeness.

## Violations and guarded edges

One violating edge, one site: `src/Order/Domain/Models/CartItem.php:10` imports
`Laracon\Inventory\Domain\Models\Product` (Eloquent `belongsTo` relation to another
module's internal domain model, bypassing Inventory's contracts). Not guarded by any
`class_exists`/`interface_exists` idiom (`guarded_violations` = 0). The repo's own
deptrac would flag this today; CI runs deptrac only on pull requests, and most
history landed as direct pushes, which is how the leak survives on main.

`declared_unused_edges` = 10: 8 of the 12 contract-pair permissions plus 2 of the 4
`module -> Common` permissions are never referenced.

Cycle: `Order <-> Shipping` (each listens to the other's contract events:
`ParcelShipped`, `OrderFulfilled`). Both directions are contract-level and
ruleset-legal; recorded as 1 cycle of size 2 in the actual graph.

## Channel-merging rules

None. DI-container wiring, config provider registration, event-listener wiring, and
string class literals are counted in `string_reference_channels` and NOT merged into
graph edges. Cross-module event-listener wiring (2 sites) is already visible to the
graph via `use` statements on the contract event classes.
