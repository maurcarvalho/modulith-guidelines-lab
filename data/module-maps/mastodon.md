# Module map: mastodon/mastodon

- **Pinned SHA**: `9edbe4706a94daa2ad63ee3ec6f1241cc4dd0456` (2026-07-17)
- **Group**: C (control, no modularity claim)
- **Mapping method**: `structural` (playbook §2 priority 3). Checked in priority order:
  1. Explicit boundary config: NONE. No `packwerk.yml`, no `package.yml` anywhere, no
     gemspecs/engines in-tree, no deptrac/import-linter equivalents. (Commands in
     `data/raw/mastodon/commands.sh`.)
  2. Documented modules: NONE. `docs/` contains only DEVELOPMENT.md and a gif; README
     names no bounded contexts or modules.
  3. Structural convention: PARTIAL. The codebase is organized layer-first
     (app/models, app/services, app/controllers, ...), which per protocol are NOT
     modules. However, a recurring set of domain namespaces cuts across the layer
     directories (same namespace directory appearing in 2-7 layer dirs). These
     namespaces are the only domain partition the repo itself expresses.

## Decision path (mappable vs unmappable)

Namespace census across the 13 layer dirs under `app/` (1,597 Ruby/Haml/ERB files):
`admin` spans 7 layers (290 files), `activitypub` spans 6 layers (138 files),
`fasp` 3 layers, `web` (push) 3 layers, `trends`, `settings`, `auth`,
chewy/importer (search) also recur. That yields a defensible partition with >= 3
domain modules, so the repo is MAPPABLE, with one honest consequence: roughly 60%
of app files carry no domain namespace at all (the social-graph heart: Account,
Status, Follow, timelines, notifications, media, polls). Those files form a single
residual module `core`. This is itself the control finding: organic Rails growth
namespaces the periphery (moderation UI, federation protocol, auxiliary-service
protocol, trends, search plumbing) and leaves the domain heart flat.

## Module list (10 modules, first-match path globs, order matters)

| Module | Path globs (first match wins) | Root constants (Zeitwerk) |
|---|---|---|
| cli | `lib/mastodon/cli/**` | `Mastodon::CLI` |
| fasp | `app/controllers/api/fasp/**`, `app/{lib,models,workers}/fasp/**`, `app/models/fasp.rb` | `Fasp` |
| trends | `app/models/trends/**`, `app/models/trends.rb`, `app/controllers/api/v1/trends/**` | `Trends` |
| web_push | `app/controllers/api/web/**`, `app/controllers/api/v1/push/**`, `app/{models,serializers,workers}/web/**`, `app/models/web.rb` | `Web`, `Api::Web` |
| search | `app/chewy/**`, `app/lib/importer/**` | `*Index` (5 chewy indexes), `Importer` |
| admin | `app/{controllers,helpers,lib,models,policies,views,workers}/admin/**`, `app/views/admin_mailer/**`, `app/mailers/admin_mailer.rb`, `app/controllers/api/v1/admin/**` | `Admin`, `AdminMailer`, `Api::V1::Admin` |
| activitypub | `app/{controllers,lib,presenters,serializers,services,workers}/activitypub/**` | `ActivityPub` |
| settings | `app/controllers/settings/**`, `app/views/settings/**`, `app/models/user_settings/**`, `app/models/user_settings.rb` | `Settings`, `UserSettings` |
| auth | `app/controllers/auth/**`, `app/views/auth/**`, `app/controllers/oauth/**`, `app/views/oauth/**` | `Auth`, `Oauth` |
| core | remainder of `app/{chewy,controllers,helpers,inputs,lib,mailers,models,policies,presenters,serializers,services,validators,workers,views}/**` and `lib/mastodon/**` (non-CLI) | everything else (~900 top-level constants via Zeitwerk path->constant convention) |

Overlap resolution: more specific globs listed first (e.g. `app/controllers/admin/trends/**`
matches `admin` because admin-glob ordering precedes trends' model globs only for
paths under `admin/`; assignment is by the first glob that matches the path, and the
admin UI for trends is deliberately assigned to `admin`).

## Exclusions

- `app/javascript/**` (62k LOC TS/JSX SPA frontend): different ecosystem, separate
  build; excluded from module graph AND from CCI file mapping. Logged as a scope
  decision: the study unit is the Rails monolith.
- `streaming/**`: separate Node.js process (own package.json, separate deployable in
  Procfile); excluded, same rationale.
- `spec/**`: tests excluded from cross-module edges per playbook §2 policy.
- `db/**`, `config/**`, `public/**`, `vendor/**`, `lib/tasks/**` (rake glue),
  `lib/{action_dispatch,active_record,devise,paperclip,...}/**` (framework monkey
  patches, invisible-channel caveat), `chart/**`, `dist/**`.
- Lockfiles and generated dirs excluded from CCI (`Gemfile.lock`, `yarn.lock`,
  `emoji_data.json` etc. are outside mapped globs anyway).

## Adapter deltas from the paper's metric definitions

- Public surface: no convention exists (no packwerk `public/`, no engine lib
  entrypoints). API Boundary Ratio, Complexity Concentration, Contract Stability are
  n/c `no-public-surface-convention`; the absence is itself a Study A datum.
- Actual graph: ripgrep/Python constant-resolution scan (no packwerk to resolve
  constants). Precision limits: metaprogramming (`constantize`, `const_get`), string
  `class_name:` associations, Rails string references, monkey patches are invisible.
  `class_name:` cross-module strings were grepped separately (see commands.sh).
- `core` is a residual module by construction; god-module and fan metrics involving
  core must be read as properties of the unnamespaced remainder, not of a designed
  module.
