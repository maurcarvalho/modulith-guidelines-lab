# Module map: pimcore/pimcore

- Clone URL: https://github.com/pimcore/pimcore.git
- Pinned SHA: 8c45ef1975025a63565cd4766ce259d0301581dd
- Clone date: 2026-07-17
- Group: B (claims modularity via Symfony bundles; claim source https://pimcore.com/docs/)
- Frozen at: screening (Phase 2). Blind rule honored: no dependency graph, no CCI, no ISI computed.

## Chosen method

**explicit-config.** The repository declares its module units as Symfony bundles: seven
bundle directories under `bundles/`, each with a bundle class (e.g.
`bundles/SeoBundle/src/PimcoreSeoBundle.php`) and a dedicated PSR-4 prefix in the root
`composer.json` autoload map (`Pimcore\\Bundle\\<Name>Bundle\\` -> `bundles/<Name>Bundle/src/`).
This matches the seed ground_truth (`bundles/*`) and is the highest-priority mapping
method (explicit boundary config). There are NO per-bundle `composer.json` files, so the
bundles declare unit identity but not a dependency graph (edges_declared will be
n/c `no-declared-graph` territory unless a deptrac config is authored by us in Phase 3;
per the PHP agent brief such a config would be ours, not theirs).

## Module list (name -> path globs)

| Module | Globs | PHP files (screening count) |
|---|---|---|
| ApplicationLoggerBundle | `bundles/ApplicationLoggerBundle/**` | 15 |
| CoreBundle | `bundles/CoreBundle/**` | 236 |
| CustomReportsBundle | `bundles/CustomReportsBundle/**` | 15 |
| GenericExecutionEngineBundle | `bundles/GenericExecutionEngineBundle/**` | 51 |
| InstallBundle | `bundles/InstallBundle/**` | 48 |
| SeoBundle | `bundles/SeoBundle/**` | 39 |
| UuidBundle | `bundles/UuidBundle/**` | 10 |
| core (RESIDUAL) | `lib/**`, `models/**` | 1075 (558 + 517) |

Named modules: **7** (>= 3 gate passes). The residual `core` module does not count
toward the minimum.

## Residual-module decision and coverage

`lib/` (namespace `Pimcore\`) and `models/` (namespace `Pimcore\Model\`) hold the
platform core: Assets/Documents/DataObjects domain models, cache, config, DB, event,
HTTP-kernel plumbing. They are NOT bundles and carry no declared boundary; they are
mapped as one residual module `core`.

**module_map_coverage = 414 / 1489 = 0.278** (PHP files in named bundles / all mapped
PHP files). This low coverage is itself a screening datum: the "Symfony bundles"
modularity claim covers a minority of the code at HEAD. Since Pimcore 11, most former
in-repo bundles (admin UI classic, e-commerce framework, web2print, etc.) were extracted
to satellite repos, leaving 7 in-repo bundles around a large unpartitioned core. Metrics
touching `core` describe the remainder, not a designed module.

## Exclusions (one canonical list, reused by LOC, graph, CCI)

`.git/**`, `vendor/**`, `node_modules/**`, `tests/**` (top-level Codeception suite),
`doc/**` (Markdown docs), `bin/**` (console entrypoints), `stubs/**` (IDE/analysis
stubs), `config/**` (single generated dao-classmap.php), `**/translations/**` (locale
data in 5 bundles), `**/public/**` (static frontend assets, `bundles/CoreBundle/public`;
also path-ignored by the repo's own CI).

## LOC (cloc 2.10, canonical invocation in data/raw/pimcore/commands.sh)

- loc_total (repo-wide minus vendored): 170,403
- loc_application (canonical exclusions; PHP 117,609 + Twig 133): 117,742
- Seed loc_tier "~500k-1M" is WRONG at HEAD: actual application code is ~118k LOC
  (post-v11 bundle extraction). Recorded as re-verified.

## Bot / service-account authors (Amendment 2 audit)

- `Pimcore Deployments Bot` (not matched by the standard `\[bot\]|dependabot|...`
  pattern; found by author audit; 2 commits in the 24-month window, excluded).
- No dependabot/renovate/github-actions authors in the audited window.

## Merge convention

**mixed**: 132/200 recent non-merge commits carry a `(#NNNN)` squash suffix (66%), but
merge commits are also dense (218 merges among 1,215 total commits in 24 months, 18%).
Squash-dominant with a persistent merge-commit stream.

## Guarded-edge annotations

None recorded at screening (deferred to Phase 3 graph extraction).

## Adapter deltas from the paper's metric definitions

None at screening. Phase 3 note: PHP invisible channels to count for this repo include
Symfony DI container wiring (`bundles/*/config/*.yaml`, `lib/DependencyInjection`),
Pimcore's own event manager, and string class references in config (`::class` in service
definitions).
