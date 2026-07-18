# Module map: gitlabhq/gitlabhq (GitHub mirror of gitlab-org/gitlab FOSS tree)

- URL: https://github.com/gitlabhq/gitlabhq
- SHA: a0e6525514ac63625589a3f8aa84d2c35a4b25d6
- Clone date: 2026-07-17
- Group: A (GitLab-scale claimant; the corpus's canonical A subject)

## Chosen method

**explicit-config.** The boundary artifact is `config/bounded_contexts.yml` at the
pinned SHA: a machine-readable registry of bounded contexts expressed as Ruby
namespaces, split into a domain layer (69 contexts) and a platform layer (2 contexts:
`Gitlab`, `Banzai`). The registry is enforced by a custom RuboCop cop,
`rubocop/cop/gitlab/bounded_contexts.rb` (`Gitlab/BoundedContexts`), which flags any
class/module whose top-level namespace is not registered. Packwerk was proposed
upstream (issue #427133) but NOT adopted; there is no `package.yml` set and no
declared inter-context dependency graph. The registry declares module IDENTITY only:
`edges_declared` will be n/c `no-declared-graph` in Study B.

## Mirror caveats (two findings that shape every downstream measurement)

1. **CE-only tree.** The mirror named in repos.json carries the FOSS (CE) edition:
   there is NO `ee/` directory at the pinned SHA, although upstream
   `gitlab-org/gitlab` has one. The stack guidance "measure CE and EE as one system"
   is not applicable to this subject; the measured system is CE. 18 of the 71
   registered contexts have zero Ruby files in this tree (EE-only domains, listed in
   the .json notes: Ai, Geo, Vulnerabilities, ComplianceManagement, etc.).
2. **Sync-bot history.** Every commit on the mirror's master is a batched
   `GitLab Bot <...> "Add latest changes from gitlab-org/gitlab@master"` sync commit
   (100/100 in the sampled window). The mirror history is unusable for activity,
   authorship, merge-convention, and CCI measurements. All history facts in the
   screening row come from a tree-less partial clone of canonical
   `https://gitlab.com/gitlab-org/gitlab.git` (master, commits since 2024-07-01,
   `--filter=tree:0`), HEAD f65aff1e036696deaf54183f3617fe1430ed2c2e. Study B CCI
   must use that canonical history (with `ee/` paths dropped or mapped) — never the
   mirror's.

## Module list

53 named modules (registered contexts with >= 1 Ruby file in this tree) + 1 residual.
Assignment rule (Zeitwerk first-segment): a file belongs to context X iff its
constant path after the autoload root (`app/<layer>/`, `app/<layer>/concerns/`,
`lib/`) starts with a segment that camelizes to a registered context name.
`app/views/` and `app/assets/` are outside the Ruby namespace map (view layer and
frontend). Globs in the .json encode this rule; named-module globs take precedence
over the residual globs.

Largest contexts by non-test Ruby file count (full table derivable from the .json +
classifier command in `data/raw/gitlabhq/commands.sh`):

| Context | Files | | Context | Files |
|---|---|---|---|---|
| Gitlab (platform) | 3283 | | Integrations | 175 |
| Ci | 492 | | Banzai (platform) | 168 |
| Projects | 349 | | Import | 160 |
| Packages | 310 | | WorkItems | 134 |

- In-scope Ruby files (app minus assets/views, plus lib): 11,370
- Mapped to named contexts: 6,259 -> `module_map_coverage` = 6259/11370 = **0.550**
- Residual (`AppResidual`): 5,111 files. Composition: the application layer the cop
  deliberately exempts (controllers, helpers, presenters, serializers, components,
  API grape endpoints under `lib/api/`, GraphQL `Types`/`Resolvers`/`Mutations`
  namespaces) plus unregistered legacy namespaces. The residual describes the
  exempted remainder, not a designed module.
- The platform context `Gitlab` (lib/gitlab/**) holds 3,283 files, 52% of all
  named-context files: a registry-sanctioned catch-all. Any per-module metric on it
  describes a platform layer, not a cohesive domain module; flag in Study B caveats.

## Exclusions (canonical list, reused by LOC, graph, and CCI)

See `exclude` in the .json: tests (`spec/`, `qa/`), dev tooling (`tooling/`,
`rubocop/`, `scripts/`, `danger/`, `keeps/`), docs (`doc/`, `doc-locale/`), locales
(`locale/`), `vendor/`, `node_modules/`, `public/`, `tmp/`, fixtures, `workhorse/`
(Go sidecar binary, separate process), `gems/` (path-loaded internal gems, i.e.
already-extracted platform libraries outside the registry by design), `db/`
(migrations + generated structure.sql), `config/`, `app/assets/` and `app/views/`
(frontend/view layer: counted in loc_application, outside the Ruby module graph),
auxiliary process dirs (`sidekiq_cluster/`, `metrics_server/`, `cells-mailroom/`).

## Enforcement configuration found (evidence for Study A)

- `.rubocop.yml:764` — `Gitlab/BoundedContexts: Enabled: true`; Include:
  `app/**/*`, `ee/app/**/*`, `lib/**/*`, `ee/lib/**/*`; Exclude: `**/lib/api/**`,
  `**/app/controllers/**`, `**/app/helpers/**`, `**/app/presenters/**`,
  `**/app/serializers/**`-style app-layer paths (the documented app-layer
  exemption; exact list at that line).
- `.rubocop_todo/gitlab/bounded_contexts.yml` — 3,964 grandfathered file exclusions
  (project-owned violation inventory; a lint-budget signal for Study A).
- CI: `.gitlab/ci/static-analysis.gitlab-ci.yml:14` `static-analysis` job runs
  `fail_on_warnings bundle exec rubocop --parallel ...` (line 193) with no
  `allow_failure` -> blocking.

## Guarded-edge annotations

None recorded at screening (blind rule: no dependency graph extracted). Placeholder
for Study B.

## Adapter deltas from the paper's metric definitions

- The registry declares units but no edges: violations in the paper's sense
  (undeclared edge) are undefined; the cop's violation notion (unregistered
  namespace) is a different quantity and must not be conflated.
- `module_map_coverage` is computed over Ruby files only (bounded contexts are Ruby
  namespaces); frontend is in loc_application but outside the map.
