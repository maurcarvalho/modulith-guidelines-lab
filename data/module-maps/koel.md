# Module map: koel/koel

- Clone URL: https://github.com/koel/koel.git
- Pinned SHA: 81a3ca88d727bbe51ccb4054b2a2ff3a796e19a4
- Clone date: 2026-07-17
- Group: C (control, no modularity claim)
- Ecosystem: php (Laravel backend + Vue 3 SPA in resources/assets, single deployable)
- Frozen at screening (Phase 2). Machine-readable twin: data/module-maps/koel.json

## Chosen method

`structural` (playbook §2 third priority). No explicit boundary config exists: no
deptrac.yaml, no per-module composer.json, no Modules/ or app-modules/ package
layout, no import/boundary lint rules. composer.json declares one PSR-4 root
(`App\` -> app/). The only static-analysis tools are phpstan (types,
phpstan.neon.dist) and mago (format/lint, mago.toml); neither declares or checks
module boundaries. No documented module list in README/AGENTS.md/docs/. The
repository is layer-first vanilla Laravel (app/Models, app/Services, app/Http,
app/Repositories, ...); per protocol these layer directories are NOT modules.

The map is therefore a domain-namespace map: a named module is a recurring
domain-oriented PSR-4 sub-namespace directory that appears inside layer
directories (e.g. `App\Services\Podcast`, `App\Values\Podcast`,
`App\Http\Controllers\API\Podcast`). Selection rule (same census rule as the
chatwoot control map): candidate namespace directories were censused across
`app/<layer>/<ns>/` (and nested layer paths such as `app/Http/Requests/API/<ns>/`)
and selected when (i) domain-oriented (not a layer, not infrastructure like
Network/Image/Geolocation helpers) and (ii) >= 10 .php files in the census.

## Module list (name -> domain, .php files at SHA, first-match precedence)

| Module | Domain | .php files | Primary namespace roots |
|---|---|---|---|
| subsonic | Subsonic-compatible API surface (controllers, responses, services) | 108 | `App\*\Subsonic` (7 layer dirs) |
| integrations | third-party connectors (Last.fm, Spotify, YouTube, MusicBrainz, Ticketmaster) | 42 | `App\Http\Integrations`, `App\Services\Integrations` |
| playlist | playlists incl. smart playlists | 17 | `App\*\Playlist`, `App\Values\SmartPlaylist` |
| auth | authentication (tokens, password reset, API auth endpoints) | 16 | `App\Services\Auth`, `App\Http\*\API\Auth` |
| scanning | media library scanning | 15 | `App\Services\Scanners`, `App\Values\Scanning` |
| song-storage | storage backends (local, S3, Dropbox, SFTP) | 13 | `App\Services\SongStorages` |
| streamer | streaming adapters (php, x-sendfile, transcoding streamers) | 13 | `App\Services\Streamer` |
| podcast | podcast subscription/playback | 13 | `App\*\Podcast` (5 layer dirs) |
| core (RESIDUAL) | unnamespaced Laravel remainder | 662 | flat files in layer dirs |

- Named modules: 8 (residual excluded from the count per protocol).
- Scope: 899 .php files under app/. Named-module files: 237.
- **module_map_coverage = 0.264** (237/899). Low coverage is itself the control
  datum: the dominant structure is layer-first, with domain namespaces emerging
  only where a feature grew large (Subsonic API) or plugged in external systems.
- Sub-threshold domain namespaces folded into core (logged, revisit forbidden
  after freeze): transcoding (9 files), radio (7), license (6).
- Precedence note: `app/Http/Integrations/Lastfm/Auth/**` matches integrations
  (listed before auth); no other overlaps exist at SHA.

## Exclusions (one canonical list, reused by LOC, graph, CCI)

- `vendor/**`, `node_modules/**` (vendored; not committed but excluded defensively)
- `tests/**` (backend tests), `**/*.spec.ts`, `**/*.test.ts`, `**/__tests__/**`
  (frontend tests co-located in resources/assets/js)
- `resources/**` (frontend SPA + blade views + lang; SPA counts toward
  loc_application but is scoped out of the module graph: the Vue app is organized
  by UI concern (components/stores/composables) and talks to the backend over
  HTTP, not via PHP references; decision logged here)
- `public/**`, `storage/**`, `bootstrap/**` (generated/runtime)
- `config/**`, `routes/**`, `database/**` (wiring/config/schema, not module code;
  routes and DI bindings are counted later as string-reference channels, not edges)
- `docs/**`, `api-docs/**`, `scripts/**`

## Tests policy

Backend tests live in a top-level `tests/` tree (excluded from cross-module edges).
Frontend unit tests are co-located `.spec.ts` files (392 at SHA) plus `__tests__/`
dirs; excluded via the glob patterns above.

## Known invisible channels (to quantify in Phase 3, PHP stack list)

Laravel DI container bindings in app/Providers/**, facades (app/Facades),
event/listener wiring, `::class` string references in config arrays, Eloquent
relation strings. Not counted as graph edges; counted under
string_reference_channels at evaluation time.

## Bot/service-account audit (Amendment 2)

Standard pattern catches `dependabot[bot]` (31 commits in 24 months). No
project-specific service accounts found in the 24-month author list (single
dominant human author: Phan An, 745/804 non-merge commits).

## Phase 3 evaluation addendum (2026-07-18; map unchanged, frozen at screening)

- **Actual graph**: PSR-4 use-statement + inline-FQCN scan (scripts/koel_graph.py)
  over the frozen map; 899 files, 21 module edges, 2,398 file edges, 692
  cross-module reference sites; unresolved refs 0. Graph tier: scan-verified
  (streamer->song-storage, streamer->core, subsonic->core edges spot-checked in
  source). Matcher note: koel_graph.py applies zero-directory `**` semantics so
  `app/**/*.php` also matches `app/Helpers.php` (assigned to core, as in the
  screening census); git_cci.py's plain fnmatch leaves that one file unmatched
  (a commit touching only it is skipped; negligible, logged).
- **Guarded/optional edges**: none found (no `class_exists()`/`interface_exists()`
  conditional cross-module references in app/). Violations family is n/c
  `no-declared-graph` (group C control).
- **Adapter deltas (no public-surface convention in vanilla Laravel)**:
  complexity_concentration and contract_stability use the path-derived
  defined-symbol proxy (class/interface/trait/enum declarations per module;
  PSR-4 makes app/**/*.php paths a 1:1 class inventory). api_boundary_ratio is
  n/c `no-public-surface-convention`.
- **CCI map variant**: canonical CCI uses data/raw/koel/cci-map.json (frozen map
  + module-owned test globs mirrored from tests/{Unit,Integration,Feature}
  domain dirs, per the test co-change rule; built by
  data/raw/koel/build_cci_map.py). Frozen-map-only sensitivity variant in
  data/raw/koel/cci-nospec.json. Frontend resources/** stays unmapped: CCI
  measures backend co-change only (524 of the 12-month non-merge commits are
  mostly SPA-only and are skipped; 200 qualify).
- **String-reference channels** (counted, never merged into edges): 13 DI
  binding sites in app/Providers, 5 facade accessors (45 use sites), 8
  event=>listener map entries (17 ::class refs), 9 #[ObservedBy] attributes,
  6 morph-map string aliases, 8 App-class refs in config/, 166 in routes/,
  0 string-based Eloquent relations.
