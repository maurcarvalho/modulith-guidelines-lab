# Smell Study Findings (core tier)

State on 2026-12-13. This file reports what has been measured under
`analysis/SMELL-STUDY-PLAN.md` (version four) and names what has not. All
values are in `data/derived/smells_long.csv`; eligibility is in
`data/derived/smells_eligibility.csv`. Nothing here ranks repositories and
nothing here is a causal claim. The population is the 30 repositories
measured.

## What was run and what was not

| Smell | Status | Eligible repositories |
|---|---|---|
| DC4 Cross-Boundary Referential Constraint | measured | 14 |
| DC1 Cross-Module Schema Access | measured | 14 |
| DC5 Multi-Owner Table | measured, lexical; one hop in two data layers only | 14 |
| SC1 Cyclic Module Dependency | restated from the frozen graph; reading with wiring links not attempted | 27 |
| SC4 God Module | restated from the frozen rule | 21 |
| BE1 Encapsulation Leakage | restated from the frozen ratio, and measured on the symbol graph | 15 |
| SC2 Modular Monolith in Name Only | restated (BE1 and 12-month CCI) | 15 |
| EV3 Dead Public Surface | measured, without the wiring exclusion (upper bound) | 15 |
| DC3, SC5, BE2, EV1 (second tier) | not attempted | |
| BE3, BE4, EV2, SC3, DC2 (third tier) | not attempted | |
| A2 redundancy | computed on the measures that exist | |
| A3 lagged test, A4, A5, A6, held-out set | not attempted | |
| Oracle | worksheet drawn for DC1, DC4, DC5 (110 items); not adjudicated | |

A detection that was not attempted is not evidence of absence.

## SQ1. Where the smells can be measured

The eligibility gate is a result of its own. Of 30 repositories, 28 declare a
relational schema, and 14 pass table ownership: at least half of the tables
have an owner in a named module and at least two modules own a table. Thirteen
pass under the narrow reading (entity class or mapping declaration); one more
(backstage) passes only when the migration that creates a table counts as
ownership evidence. The 14 that fail do so because the schema belongs to the
residual core (for example gitlabhq 0.19, discourse 0.36, mastodon 0.07 owned
share) or to a single module (documenso, keycloak, vendure, home-assistant).

The data-family rates below therefore describe repositories whose persistence
layer is already located in modules. They are not rates for modular monoliths
in general. Where the schema lives in a shared core, cross-module data access
cannot be counted by this instrument at all, which is the stronger form of the
smell and not its absence.

Five of the 14 have a dominant owner, one module that owns more than half of
the owned tables: n8n, ofbiz-framework, solidus, spree, wagtail.

## SQ2. Data family on the 14 eligible repositories

Full ownership reading. Each cell is the rate with its counts.

| Repository | Ecosystem | Enforced | DC4 foreign keys | DC4 association only | DC1 sites | DC1 linked pairs | DC5 tables | Resolved query sites |
|---|---|---|---|---|---|---|---|---|
| analytics | elixir | no | 0.56 (14 of 25) | 1.00 (1 of 1) | 0.36 (36 of 101) | 0.21 (16 of 76) | 0.06 (2 of 34) | 0.39 (117 of 299) |
| backstage | ts-js | yes | 0.00 (0 of 11) | 0 of 0 | 0.02 (4 of 162) | 0.00 (0 of 1567) | 0.03 (1 of 32) | 0.95 (162 of 171) |
| datatracker | python | no | 0.65 (182 of 280) | 0 of 0 | 0.21 (1044 of 5016) | 0.57 (97 of 169) | 0.10 (25 of 245) | 0.99 (5016 of 5057) |
| magento2 | php | no | 0.52 (193 of 370) | 0 of 0 | 0.34 (872 of 2593) | 0.17 (148 of 878) | 0.11 (37 of 332) | 0.70 (2625 of 3726) |
| n8n | ts-js | yes | 0.21 (32 of 156) | 0 of 0 | 0.51 (555 of 1087) | 0.01 (1 of 172) | 0.25 (28 of 114) | 0.95 (1087 of 1143) |
| ofbiz-framework | jvm | no | 0.18 (302 of 1649) | 0.04 (12 of 314) | 0.97 (4559 of 4680) | 0.28 (37 of 134) | 0.05 (39 of 841) | 0.84 (4680 of 5549) |
| OrchardCore | dotnet | yes | 0 of 0 | 0 of 0 | 0.10 (13 of 125) | 0.01 (4 of 505) | 0.00 (0 of 41) | 0.97 (151 of 156) |
| posthog | python | yes | 0.61 (482 of 793) | 0.94 (66 of 70) | 0.39 (2240 of 5744) | 0.66 (165 of 249) | 0.20 (85 of 427) | 0.95 (5744 of 6033) |
| shopware | php | yes | 0.39 (159 of 406) | 0.47 (7 of 15) | 0.42 (452 of 1088) | 0.58 (25 of 43) | 0.08 (18 of 231) | 0.91 (1088 of 1193) |
| solidus | ruby-rails | yes | 0.16 (7 of 43) | 0.09 (13 of 138) | 0.58 (210 of 362) | 0.54 (7 of 13) | 0.16 (17 of 105) | 0.92 (362 of 393) |
| spree | ruby-rails | yes | 0.00 (0 of 8) | 0.00 (0 of 227) | 0.18 (59 of 325) | 0.50 (3 of 6) | 0.02 (2 of 130) | 0.89 (325 of 364) |
| strapi | ts-js | yes | 0 of 0 | 0.14 (2 of 14) | 0.11 (21 of 196) | 0.05 (5 of 95) | 0.12 (5 of 40) | 0.64 (196 of 307) |
| Sylius | php | yes | 0.38 (34 of 89) | 0 of 0 | 0.92 (470 of 509) | 0.31 (47 of 154) | 0.02 (2 of 90) | 0.91 (509 of 561) |
| wagtail | python | no | 0.19 (6 of 31) | 0.00 (0 of 3) | 0.54 (143 of 264) | 0.20 (11 of 54) | 0.07 (3 of 44) | 0.62 (264 of 426) |

Columns: DC4, links between tables of different owners over links between
owned tables, at the level of database foreign keys and at the level of
associations with no constraint. DC1 sites, query sites whose table belongs to
another module over resolved query sites. DC1 linked pairs, module pairs with
such a site over the linked pairs of the frozen graph. DC5, owned tables with
write sites in two or more modules over owned tables. `n/a`: the data layer
has no such level, or no link of that level exists between owned tables.

Distribution over repositories (full reading):

| Measure | n | Minimum | First quartile | Median | Third quartile | Maximum |
|---|---|---|---|---|---|---|
| DC4 foreign keys | 12 | 0.00 | 0.17 | 0.29 | 0.55 | 0.65 |
| DC4 association only | 8 | 0.00 | 0.01 | 0.12 | 0.82 | 1.00 |
| DC1 sites | 14 | 0.02 | 0.16 | 0.37 | 0.55 | 0.97 |
| DC1 linked pairs | 14 | 0.00 | 0.04 | 0.24 | 0.55 | 0.66 |
| DC5 tables | 14 | 0.00 | 0.03 | 0.07 | 0.13 | 0.25 |

What the numbers show, without ranking:

- **Cross-owner data access is the common case, not the exception.** Every one
  of the 14 repositories has cross-owner query sites, and in half of them more
  than a third of the resolved query sites read a table of another module.
- **Cross-owner foreign keys are present in 10 of the 12 repositories that
  declare foreign keys between owned tables**, with a median of 0.29.
- **Tables written from two or more modules are rare by comparison**: a median
  of 0.07, and at most a quarter of the owned tables. DC5 is an
  under-approximation (see Limits).
- **The narrow reading barely moves the rates** where both exist: medians of
  0.38 (DC4 foreign keys), 0.39 (DC1 sites), and 0.08 (DC5) on 11 to 13
  repositories. The reading of ownership decides who is eligible more than it
  decides the rate.
- **Enforced and unenforced arms.** DC1 sites: median 0.39 on the 9 enforced
  repositories and 0.36 on the 5 unenforced. DC4 foreign keys: 0.21 on 7 and
  0.52 on 5. DC5: 0.08 and 0.07. The strata are small and mix ecosystems, and
  no test is run. The one visible difference, on foreign keys, is confounded
  with ecosystem: the unenforced arm is mostly Django and Rails.

### Sensitivity to a dominant owner

Where one module owns most tables, the rates are mostly statements about that
module. Each cell gives the full reading, then the value without the tables of
the dominant owner.

| Repository | Dominant owner | DC4 foreign keys | DC1 sites | DC5 tables |
|---|---|---|---|---|
| n8n | `n8n` | 0.21 (32 of 156) to 0.00 (0 of 65) | 0.51 (555 of 1087) to 0.72 (555 of 769) | 0.25 (28 of 114) to 0.54 (28 of 52) |
| ofbiz-framework | `datamodel` | 0.18 (302 of 1649) to 0.10 (8 of 84) | 0.97 (4559 of 4680) to 0.77 (399 of 520) | 0.05 (39 of 841) to 0.06 (6 of 109) |
| solidus | `core` | 0.16 (7 of 43) to 0.00 (0 of 15) | 0.58 (210 of 362) to 0.06 (2 of 36) | 0.16 (17 of 105) to 0.00 (0 of 23) |
| spree | `core` | 0.00 (0 of 8) to 0 of 0 | 0.18 (59 of 325) to 0 of 0 | 0.02 (2 of 130) to 0.00 (0 of 1) |
| wagtail | `core` | 0.19 (6 of 31) to 0.00 (0 of 4) | 0.54 (143 of 264) to 0.06 (1 of 18) | 0.07 (3 of 44) to 0.00 (0 of 16) |

In solidus, spree, and wagtail almost all cross-owner access is access to the
tables of `core`; without them next to nothing is left to measure. In n8n the
opposite holds: the application package reads the tables of the persistence
package, and without the application package's own tables every remaining
flagged site is still there. These five repositories carry the structure
"one module holds the data", which the catalog would name differently from
"modules reach into each other's data".

### Sensitivity to one file

In datatracker one management command that builds sample data holds 2,996 of
the 5,016 resolved query sites, almost all on tables of its own module. With
it the DC1 site rate is 0.21 (1,044 of 5,016); without it, 0.50 (1,004 of
2,020). The file is application code under the frozen map, so the first value
stands and the second is reported next to it.

### Structural cases

- **sylius** (DC1 sites 0.92). The frozen map follows the repository's split
  into component and bundle packages. Entities sit in components and their
  repositories and queries in bundles, so most access crosses a module
  boundary by construction. The rate measures the layering of the map more
  than data coupling between business areas.
- **ofbiz-framework** (DC1 sites 0.97). The entity definitions of the business
  applications live in one `datamodel` component, and every application
  reads them.
- **orchardcore**. The relational tables are index projections of a document
  store; no association or foreign key exists between them.

## Symbol graph: EV3 and BE1 on the 15 repositories with a public surface

EV3 is the share of surface symbols of named modules that no other module
references. BE1, symbol reading, is the share of cross-module references that
resolve to a declaration outside the surface of its module. A reference is one
pair of referencing file and symbol, and re-exports are followed to the
declaration (rulebook Amendment 11).

| Repository | Ecosystem | EV3 dead public surface | BE1 symbol reading | BE1 frozen | Publishes a plugin API |
|---|---|---|---|---|---|
| analytics | elixir | 0.05 (1 of 21) | 0.629 (638 of 1015) | 0.689 | no |
| backstage | ts-js | 0.60 (2608 of 4331) | 0.005 (57 of 10916) | 0.025 | yes |
| documenso | ts-js | 0.43 (3 of 7) | 0.947 (7035 of 7427) | 0.926 | no |
| elasticsearch | jvm | 0.59 (5254 of 8951) | 0.010 (696 of 70435) | 0.009 | yes |
| Ghost | ts-js | 0.55 (926 of 1679) | 0.000 (0 of 3637) | 0.002 | yes |
| keycloak | jvm | 0.28 (418 of 1517) | 0.027 (517 of 19153) | 0.027 | yes |
| kibana | ts-js | 0.56 (605 of 1088) | 0.007 (179 of 23736) | 0.106 | yes |
| magento2 | php | 0.52 (271 of 518) | 0.842 (9156 of 10870) | 0.781 | yes |
| n8n | ts-js | 0.43 (2329 of 5379) | 0.004 (134 of 32512) | 0.013 | yes |
| OrchardCore | dotnet | 0.52 (306 of 585) | 0.225 (537 of 2391) | 0.404 | yes |
| posthog | python | 0.69 (905 of 1307) | 0.639 (1615 of 2527) | 0.710 | no |
| shopware | php | 0.65 (2466 of 3799) | 0.274 (5123 of 18684) | 0.260 | yes |
| strapi | ts-js | 0.69 (1040 of 1515) | 0.000 (0 of 2680) | 0.001 | yes |
| Sylius | php | 0.29 (153 of 526) | 0.254 (750 of 2951) | 0.229 | yes |
| vendure | ts-js | 0.96 (2631 of 2745) | 0.000 (0 of 817) | 0.002 | yes |

| Measure | n | Minimum | First quartile | Median | Third quartile | Maximum |
|---|---|---|---|---|---|---|
| EV3 dead public surface | 15 | 0.05 | 0.43 | 0.55 | 0.65 | 0.96 |
| BE1, symbol reading | 15 | 0.00 | 0.00 | 0.03 | 0.63 | 0.95 |

- **About half of the declared public surface has no consumer in another
  module** (median 0.55). The value is an upper bound for three reasons that
  the data make concrete. Consumers outside the repository are invisible, and
  12 of the 15 repositories publish a plugin or extension API. Use through a
  registration or a container is not seen, since the wiring instrument has not
  run. And a symbol consumed only by code outside the frozen map counts as
  dead: on the canonical reference, 4 of the 34 dead symbols are the module
  facades, which only the API layer outside the map calls.
- **Much of the unused surface is exposed by a convention, not chosen symbol
  by symbol.** In ghost one package with a wildcard export holds 262 of the
  dead symbols; in elasticsearch the server module exports nearly all of its
  packages and holds 2,207; on the canonical reference 25 of 34 are the same
  five base types repeated in each module and used only inside it.
- **vendure** (0.96) is dominated by two user-interface packages that no
  package of the repository consumes; they are products for adopters.
- **The symbol reading of BE1 agrees with the frozen ratio** (Spearman 0.96
  over the 15 repositories; largest absolute difference 0.18, on
  orchardcore). The two were measured by different scripts under different
  units, so the agreement supports both. Where they differ, the cause was
  read in code: in orchardcore the frozen ratio counted name matches between
  modules that do not reference each other; in magento2 it counted import
  statements only, and names written fully qualified bypass the service
  contracts more often (0.93 against 0.78).
- **BE1 is bimodal**: near zero where a package manager or a module system
  enforces the entry points (ghost, strapi, vendure, n8n, backstage, kibana,
  elasticsearch, keycloak), and above 0.6 where the surface is a convention
  with nothing behind it (documenso, magento2, posthog, plausible).
- kibana is measured on the frozen frame of 20 modules; its value is not
  comparable with the frozen ratio, which covers the whole population.
- EV3 and BE1 are not redundant (Spearman -0.38).

Calibration: the four references with a readable convention were read item
by item (JVM: no dead symbol, no bypass; Node: 19 dead of 57, all true, no
bypass; Laravel: 5 dead of 10 and one bypass, all true; the canonical
reference: 34 dead of 42 as described above, and the two bypasses the frozen
study had found). The mutation check (a dead surface symbol, a used one, a
bypassing reference) passed on 7 copies.

## Frozen-based detections

Restated from values frozen in Study B and not new findings.

| Repository | Ecosystem | Enforced | SC1 modules in a cycle | SC4 god modules | BE1 bypass share | SC2 12-month CCI |
|---|---|---|---|---|---|---|
| analytics | elixir | no | 0.67 (16 of 24) | 0.17 (4 of 24) | 0.69 | 0.43 |
| backstage | ts-js | yes | 0.31 (71 of 229) | 0.21 (49 of 229) | 0.02 | 0.21 |
| core | python | yes | 0.06 (76 of 1355) | n/a | n/a | n/a |
| datatracker | python | no | 0.70 (23 of 33) | 0.24 (8 of 33) | n/a | n/a |
| discourse | ruby-rails | no | 0.16 (7 of 44) | 0.09 (4 of 44) | n/a | n/a |
| documenso | ts-js | no | 0.91 (10 of 11) | 0.00 (0 of 11) | 0.93 | 0.39 |
| elasticsearch | jvm | yes | 0.00 (0 of 182) | 0.03 (5 of 182) | 0.01 | 0.26 |
| forem | ruby-rails | no | 0.00 (0 of 26) | 0.08 (2 of 26) | n/a | n/a |
| Ghost | ts-js | yes | 0.00 (0 of 33) | 0.12 (4 of 33) | 0.00 | 0.22 |
| gitlabhq | ruby-rails | yes | 0.85 (45 of 53) | 0.08 (4 of 53) | n/a | n/a |
| keycloak | jvm | yes | 0.21 (4 of 19) | 0.32 (6 of 19) | 0.03 | 0.35 |
| kibana | ts-js | yes | 0.30 (373 of 1230) | 0.40 (491 of 1230) | 0.11 | 0.37 |
| koel | php | no | 0.00 (0 of 8) | 0.12 (1 of 8) | n/a | n/a |
| magento2 | php | no | 0.23 (50 of 222) | n/a | 0.78 | 0.19 |
| mastodon | ruby-rails | no | 0.43 (3 of 7) | 0.00 (0 of 7) | n/a | n/a |
| n8n | ts-js | yes | 0.04 (2 of 56) | 0.41 (23 of 56) | 0.01 | 0.39 |
| ofbiz-framework | jvm | no | 0.44 (14 of 32) | 0.09 (3 of 32) | n/a | n/a |
| openproject | ruby-rails | no | 0.30 (9 of 30) | 0.17 (5 of 30) | n/a | n/a |
| OrchardCore | dotnet | yes | 0.38 (36 of 95) | n/a | 0.40 | 0.35 |
| posthog | python | yes | 0.76 (56 of 74) | 0.23 (17 of 74) | 0.71 | 0.26 |
| shopware | php | yes | 0.92 (11 of 12) | 0.00 (0 of 12) | 0.26 | 0.25 |
| solidus | ruby-rails | yes | 0.71 (5 of 7) | n/a | n/a | n/a |
| spree | ruby-rails | yes | 0.80 (4 of 5) | n/a | n/a | n/a |
| strapi | ts-js | yes | 0.00 (0 of 37) | 0.22 (8 of 37) | 0.00 | 0.38 |
| Sylius | php | yes | 0.10 (4 of 41) | 0.15 (6 of 41) | 0.23 | 0.25 |
| vendure | ts-js | yes | 0.00 (0 of 11) | n/a | 0.00 | 0.11 |
| wagtail | python | no | 0.45 (10 of 22) | 0.14 (3 of 22) | n/a | n/a |

- SC1: 21 of 27 repositories have at least one cycle among named modules; the
  median share of named modules inside a cycle is 0.30 and the third quartile
  0.70. The frozen cycle counts include the residual and are larger where a
  residual exists. One repository with no residual (backstage) differs from
  its frozen count (2 cycles, largest 74, against 3 and 67 recomputed); the
  cause was not investigated.
- SC4: median 0.14 of named modules flagged, on 21 repositories.
- BE1: median 0.11, with a wide spread (0.00 to 0.93), on 15 repositories.

## SQ3. Redundancy among the measures that exist

Spearman rank correlation, only where at least 10 repositories carry both
measures. No test.

| Pair | n | rho |
|---|---|---|
| SC1 and BE1 | 15 | 0.83 |
| SC4 and DC5 | 10 | 0.62 |
| SC4 and DC1 sites | 10 | -0.48 |
| DC4 foreign keys and DC5 | 12 | 0.46 |
| SC4 and 12-month CCI | 12 | 0.31 |
| DC1 sites and DC5 | 14 | 0.23 |
| SC1 and 12-month CCI | 15 | 0.18 |
| BE1 and 12-month CCI | 15 | 0.15 |
| SC1 and DC1 sites | 14 | 0.09 |
| SC1 and DC4 foreign keys | 12 | 0.08 |
| DC4 foreign keys and DC1 sites | 12 | -0.07 |
| SC1 and DC5 | 14 | -0.05 |
| SC1 and SC4 | 21 | -0.16 |
| SC4 and BE1 | 12 | -0.22 |

One pair passes the 0.7 mark set in the plan: the share of modules in a cycle
and the share of references that bypass the public surface. The three
data-family measures are weakly related to each other and to the structural
ones, which is what distinct smells would look like. Bootstrap intervals are
not computed yet, and with 10 to 15 repositories each coefficient is loose.

## Instrument quality so far

- Calibration: `analysis/CALIBRATION.md`. Six references that are built
  as modular monoliths show no cross-owner link, query, or multi-writer table,
  and a seventh (Laravel) shows one, a true association across two modules. The staged Rails
  reference shows cross-context foreign keys while its contexts share a schema
  and none after the split into one database per context.
- Mutation check: 69 of 69 injected violations detected across 16 copies. This
  is an instrument check, not recall.
- Resolved share of query sites: median 0.91, from 0.39 (plausible) to 0.99.
  Below 0.75: plausible, strapi, wagtail, magento2.
- No precision or recall estimate exists until the oracle worksheet
  (`analysis/oracle/data_family_worksheet.csv`, 110 items) is adjudicated.

## Limits

- **Under-approximation of DC1.** Reading a table through an association
  traversal is not a site. Interface-typed repositories in magento2, joins in
  Ecto queries, query-builder joins in TypeORM, and view entities in
  ofbiz-framework are not read. In n8n every raw SQL statement names its table
  by interpolation and is unresolved.
- **Under-approximation of DC5.** Write lists are literal (Amendment 10):
  `destroy!` in ActiveRecord, repository `add` in Doctrine, entity-auto
  services in ofbiz-framework, and saves on receivers of unknown type are not
  write sites. The resolved share of write sites is as low as 0.26 (wagtail)
  and 0.45 (magento2). One hop is followed in two data layers only.
- **plausible.** Its table list comes from structure dumps older than its
  migrations; 108 query sites name tables outside that list.
- **No reference for ten data layers.** Their support is synthetic tests and
  the mutation check.
- **EV3 and BE1, symbol reading.** Name-based resolution, no type inference.
  Unresolved references stay out of both values; their share is large in
  posthog and in the kibana frame. No dead symbol or bypassing reference of a
  corpus repository was opened individually, and the mutation check ran on
  references and on three corpus copies only. Generated files count as
  symbols (665 in elasticsearch, 656 of them dead).
- **Selection.** See SQ1. Rates hold for the 14 eligible repositories.
- **Ordering evidence.** The plan was pushed to the public repository before
  these runs; the timestamp deposit the plan asks for has not been made.
- **Extractors were built with LLM assistance** under the pre-registered
  definitions; every value is produced by the committed scripts.
