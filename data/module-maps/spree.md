# Module map: spree/spree

- Clone URL: https://github.com/spree/spree.git
- Pinned SHA: 3b2a8625f1009f9ff9d12468c039702bf2697baf
- Clone date: 2026-07-17
- Group: B (claimed modular monolith) | Ecosystem: ruby-rails
- Frozen at screening (Phase 2). No Study B metrics were computed at freeze time
  (blind-screening rule).

## Chosen method

**explicit-config** (playbook §2 priority 1): the repository is a Rails-engine
monorepo where each module is a gem with its own gemspec under `spree/`. The
boundary artifact is the gemspec set (matches the `ground_truth` declared in
repos.json: "gemspec per gem"). `spree/README.md` documents the same structure
(core, api, admin, emails, plus dashboard).

## Module list (name -> path globs)

| Module | Globs | Gemspec |
|---|---|---|
| core | `spree/core/**` | `spree/core/spree_core.gemspec` |
| api | `spree/api/**` | `spree/api/spree_api.gemspec` |
| admin | `spree/admin/**` | `spree/admin/spree_admin.gemspec` |
| dashboard | `spree/dashboard/**` | `spree/dashboard/spree_dashboard.gemspec` |
| emails | `spree/emails/**` | `spree/emails/spree_emails.gemspec` |

5 named modules. No residual module.

### Meta-gem decision

`spree/spree.gemspec` + `spree/lib/**` (3 files: installer generator + template)
is the **meta-gem** `spree` (depends on `spree_core` + `spree_api`; it is what
`admin`, `emails`, and `dashboard` declare as their dependency). It contains no
domain code (an install generator only), so it is NOT mapped as a module. For the
Phase 3 declared graph, dependencies on the meta-gem `spree` must be transitively
expanded to `core` + `api` (log this expansion when the graph is built):
declared edges at freeze time: api -> core; spree(meta) -> core, api;
admin -> spree(meta); emails -> spree(meta); dashboard -> spree(meta).

## Exclusions (canonical list, reused by LOC scoping, graph, CCI)

- `packages/**` — TypeScript pnpm workspace: npm client SDKs (`sdk`, `admin-sdk`,
  `sdk-core`), tooling (`cli`, `create-spree-app`, `docs`), and the in-development
  React dashboard SPA (`dashboard`, `dashboard-core`, `dashboard-ui`,
  `dashboard-starter`, `dashboard-plugin-example`). Scope decision: out of the
  Ruby module graph. The dashboard SPA is served by the deployable (via the
  `spree_dashboard` gem, see its gemspec description), so
  `packages/dashboard`, `packages/dashboard-core`, `packages/dashboard-ui` DO
  count toward `loc_application` (logged delta; see commands.sh cloc invocation).
- `docs/**`, `scripts/**` at repo root — documentation and release tooling.
- `**/vendor/**` — vendored JS inside `spree/core` and `spree/admin`.
- `**/node_modules/**`, `pnpm-lock.yaml` — installed/lockfile artifacts.
- `**/config/locales/**` — i18n data (YAML, ~78k lines).
- `**/db/sample_data/**` — seed/fixture data.

### Tests policy

Per protocol: `spree/*/spec/**` is EXCLUDED from `loc_application` and from
graph-edge extraction, but module-owned spec files COUNT as module files for the
CCI (test co-change is co-change). The canonical exclude list above therefore does
not list `spec/`; the LOC and graph stages apply the spec exclusion as a
documented stage-level filter (see commands.sh).

## Coverage

`module_map_coverage` = 3362 / 3372 = 0.997 (git-tracked files under `spree/`
after canonical exclusions; the 10 unmapped files are the meta-gem: root
`Gemfile`, `Rakefile`, `spree.gemspec`, `template.rb`,
`common_spree_dependencies.rb`, `README.md`, and `spree/lib/**`).

## Merge convention

**mixed**: 99 merge commits vs 3469 non-merge commits in the last 24 months
(low merge density); 86 of the last 200 non-merge subjects carry a `(#NNNN)`
squash suffix; the remainder are direct pushes (dominant author Damian Legawiec,
2600 commits/24mo).

## Bot / service accounts (Amendment 2 audit)

Found in the 24-month author list, all matching the standard pattern:
`mintlify[bot]` (147), `github-actions[bot]` (42), `dependabot[bot]` (12).
No additional per-repo service accounts identified in the author audit.

## Guarded-edge annotations

None recorded at screening (graph not built; blind rule).

## Known invisible channels (to quantify in Phase 3, not merged into edges)

Rails/Zeitwerk ecosystem: `class_name:`/string FKs across gems, `constantize`/
`const_get` metaprogramming, Rails engine hooks (`Spree::Core::Engine` initializers,
`Rails.application.config.spree.*` registries), preference/dependency-injection
containers (`Spree::Dependencies`), ActiveSupport notifications/webhooks.
