# Module map: chatwoot/chatwoot

- Clone URL: https://github.com/chatwoot/chatwoot.git
- Pinned SHA: a61a8bfbc63bbfee1c981b8e80748a1bae87fde6
- Clone date: 2026-07-17
- Group: C (control, no strong modularity claim)
- Ecosystem: ruby-rails (Rails backend + Vue 3 frontend, single deployable)
- Frozen at screening (Phase 2). Machine-readable twin: data/module-maps/chatwoot.json

## Chosen method

`structural` (playbook §2 third priority). No explicit boundary config exists: no
packwerk.yml / package.yml anywhere, no engines/gems-in-monorepo, no bounded-context
config, no boundary-related custom RuboCop cops (the four custom cops in `rubocop/`
are style-level: one_class_per_file, use_from_email, attachment_download,
custom_cop_location). No documented module list in README/CONTRIBUTING/AGENTS.md.
The repository is layer-first vanilla Rails (app/models, app/services,
app/controllers, ...); per protocol these layer directories are NOT modules.

The map is therefore a domain-namespace map: a named module is a recurring Ruby
constant namespace (Zeitwerk directory) that is domain-oriented and appears across
layer directories. Selection rule: candidate namespace directories were censused
across `app/<layer>/<ns>/`, `enterprise/app/<layer>/<ns>/`, `lib/<ns>/` and
selected when (i) domain-oriented (not API routing, not edition overlay, not
infrastructure) and (ii) >= 10 .rb files in the census. After disjoint first-match
precedence assignment, `voice` retains 8 files (its remaining candidate files
overlap `twilio`/`captain` namespaces); it is kept as named with this note.

## Module list (name -> path globs, first-match precedence, file counts at SHA)

| Module | Domain | .rb files | Primary constant namespace |
|---|---|---|---|
| captain | AI agent/copilot (assistants, scenarios, tools) | 129 | `Captain::` |
| conversations | conversation workflows/services | 42 | `Conversations::` |
| integrations | third-party app integrations | 40 | `Integrations::` |
| whatsapp | WhatsApp channel providers | 37 | `Whatsapp::` |
| messages | message processing/rendering | 24 | `Messages::` |
| twilio | Twilio channel (SMS/voice provider) | 22 | `Twilio::` |
| instagram | Instagram channel | 13 | `Instagram::` |
| data_import | data import pipelines | 13 | `DataImport::`, `DataImports::` |
| channel | channel STI models | 12 | `Channel::` |
| notification | notification delivery | 11 | `Notification::` |
| crm | CRM sync (Leadsquared etc.) | 10 | `Crm::` |
| voice | enterprise voice channel | 8 | `Voice::` |
| core (RESIDUAL) | unnamespaced Rails remainder | 775 | top-level constants |

- Named modules: 12 (residual excluded from the count per protocol).
- Scope: 1136 .rb files (app/, enterprise/app/, enterprise/lib/, lib/, minus
  exclusions below). Named-module files: 361.
- **module_map_coverage = 0.318** (361/1136). Low coverage is itself the control
  finding: roughly two-thirds of backend code lives in the unnamespaced core
  (Conversation, Message, Contact, Inbox, Account models; api/v1/v2 controllers;
  layer-level services/jobs/finders/builders).

## Namespaces considered and rejected as non-domain (judgment log)

- `api`, `v2`, `public`, `platform`, `super_admin`, `devise_overrides`,
  `webhooks` (133/18/10/5/21/5/19 files): API-routing / controller-versioning
  namespaces, layers not domains.
- `enterprise` (91 files): edition overlay namespace; `Enterprise::*` modules are
  `prepend`-style patches of core classes, not a domain partition. Enterprise code
  that IS domain-namespaced (captain, voice, sla, companies) maps by its own
  namespace; the overlay remainder falls to the residual. `ee`-style duplication
  note: enterprise/ is measured as part of the one system.
- `internal` (28), `migration` (11), `seeders`, `test_data`, `custom_exceptions`,
  `redis`, `safe_fetch`, `llm` (6): operational/infrastructure housekeeping.
- `sla` (5), `companies` (5), `linear` (5), `telegram` (5), `sms` (4), `tiktok` (9),
  `twitter` (7), `imap` (7), `mailbox` (6), `auto_assignment` (7), etc.: genuine
  domain namespaces below the 10-file census threshold; they fall to the residual.

## Exclusions (canonical list, reused by LOC, graph, CCI)

- `spec/`, `tests/`, `__mocks__/` — test policy: excluded from edges per playbook;
  module-owned tests would count for CCI, but chatwoot centralizes all Ruby specs
  under top-level `spec/`, which mirrors namespaces; CCI stage may map
  `spec/**/<ns>/**` to the owning module (decision deferred to Phase 3, logged here).
- `app/javascript/` — the Vue 3 SPA (dashboard/widget/portal/survey/sdk entry
  points). Counts toward loc_application (frontend inside the deployable) but is
  scoped OUT of the module graph: cross-language constant resolution is not
  meaningful for a Ruby namespace map. Logged scope decision.
- `app/views/`, `app/assets/` — templates/assets.
- `**/concerns/**` — Rails concerns are shared by design; excluded rather than
  assigned (logged choice per Rails trap list).
- `config/`, `db/`, `swagger/`, `public/`, `vendor/`, `node_modules/`, `tmp/`,
  `log/`, `docker/`, `deployment/`, `bin/`, `script/`, `rubocop/`, `theme/`.

## Known invisible channels (to quantify in Phase 3, named here)

- ActiveRecord string couplings (`class_name:`/`foreign_key:` crossing modules).
- Wisper-style listeners/dispatchers (`app/dispatchers/`, `app/listeners/`,
  `lib/events/`) — event-bus channel.
- `Enterprise::` prepend/patch overlay (`enterprise/app/**/enterprise/**`) —
  runtime monkey-patch channel invisible to constant scan.
- Sidekiq job enqueue by class reference; Liquid templates (`app/drops/`).

## Guarded-edge annotations

None recorded at screening (Phase 3 concern).

## Bot / service-account authors (Amendment 2 audit)

- `dependabot[bot]` (standard pattern)
- `Chatwoot Bot <92152627+chatwoot-bot@users.noreply.github.com>` — repo service
  account, NOT caught by the standard pattern; also commits as author name
  `Captain` with the same email. Add `chatwoot-bot` to the exclusion regex for
  this repo.
