# Module map — solidusio/solidus (PILOT)

- Pinned SHA: `d4463ad0109036caf507624ad521dd9879406bd9` (clone 2026-07-17, HEAD of main, last commit 2026-07-17)
- Group: B. Claimed mechanism: gems in a monorepo. Ground truth: gemspecs.

## Chosen method

**Explicit boundary config** (playbook §2 priority 1): the monorepo contains seven
`*.gemspec` files, one per engine directory. Each gemspec declares its dependencies on
sibling gems via `add_dependency "solidus_*"`. The gem boundary is the module boundary;
the gemspec dependency list is the declared graph.

## Module list (name -> path glob)

| Module | Gem | Paths |
|---|---|---|
| core | solidus_core | `core/**` |
| api | solidus_api | `api/**` |
| backend | solidus_backend | `backend/**` |
| admin | solidus_admin | `admin/**` |
| promotions | solidus_promotions | `promotions/**` |
| legacy_promotions | solidus_legacy_promotions | `legacy_promotions/**` |
| sample | solidus_sample | `sample/**` |

modules_declared = modules_detected = 7.

## Exclusions (logged decisions)

1. **Meta-gem `solidus`** (top-level `solidus.gemspec` + `lib/`): umbrella gem that only
   bundles core, api, backend, legacy_promotions, sample; defines no domain code. Excluded
   from the module list; its dependency list is not counted in the declared graph (it would
   add 5 trivially-true edges).
2. **`storefront/`**: no gemspec at the pinned SHA (starter-app template, recently renamed
   from the legacy starter frontend); not a gem, excluded.
3. **Vendored code**: `*/vendor/**` excluded from LOC, definitions, and reference scanning.
4. **Tests policy**: `*/spec/**` and fixtures EXCLUDED from cross-module edge extraction
   (playbook policy). For CCI, spec files inside a module directory ARE counted as that
   module's files (module-owned test co-change is treated as real co-change); logged as a
   pilot decision the protocol should fix (see pilot-notes).
5. **Non-module files** (top-level docs, `.github/`, `bin/`, `storefront/`, top `lib/`):
   commits touching only these are excluded from the CCI denominator.
6. **Lockfiles** (`*.lock`) excluded from CCI.

## Declared graph (from gemspecs, internal solidus_* deps only)

- api -> core
- backend -> api, core
- admin -> backend, core
- promotions -> core (also external `solidus_support`, out of scope)
- legacy_promotions -> api, core (also external `solidus_support`)
- sample -> core

edges_declared = 9. Note: `backend -> api` is declared but produced no observed actual
reference edge (declared-but-unused edge).

## Actual-graph method and adapter deltas

No packwerk. Actual graph extracted by `scripts/solidus_graph.py`:
Zeitwerk path->constant camelization builds the defined-constant index per module
(app/*/ layer + concerns stripping, lib/ prefix stripping); a regex scan over each
module's `app/` + `lib/` sources (`.rb` and `.erb`) finds qualified references to
`Spree::*`, `SolidusAdmin::*`, `SolidusPromotions::*`, `SolidusLegacyPromotions::*`
(including string-embedded ones, so `class_name: "Spree::X"` AR associations ARE
captured); each reference resolves to its defining module by longest-prefix match
against the index, with namespace-ownership fallback (`Spree::Api::* -> api`,
`Spree::Admin|Backend::* -> backend`, bare `Spree::* -> core`, etc.). 4396/5245
resolutions via exact index, 849 via namespace fallback, 0 unresolved.

**Precision limits (declared):** metaprogramming (`const_get`, `constantize`),
unqualified relative constant references inside reopened namespaces, monkey patches via
`prepend`/`class_eval`, Rails string-based routing references, and omnes event-bus
subscriptions are invisible or only partially visible. Regex also matches constants in
comments (spot-check showed a minority of sites, e.g. core->backend includes doc
comments). All 7 engines share one database; AR associations crossing gems captured via
`class_name:` strings, but plain same-namespace associations are not.

**Adapter deltas from the paper's metric definitions:**
- Public surface: Ruby gems have no packwerk `public/` convention; every constant a gem
  defines is loadable by any co-bundled gem. Complexity Concentration and Contract
  Stability are computed over the **defined-constant surface** (path-derived) as the
  public-surface proxy; API Boundary Ratio is n/c `no-public-surface-convention`.
- Violations counted strictly against direct gemspec edges. Sensitivity: counting
  against the transitive closure of declared deps yields the SAME 12 violations (all
  violating targets are outside the closure of their source).
