# ISI sample: plausible/analytics

- Clone URL: https://github.com/plausible/analytics.git
- Pinned SHA: 53c831a8416d3db221416cd5504b74edc609356b
- Clone date: 2026-07-17 (measured 2026-07-18)
- Sampling frame: `data/raw/plausible/sites.jsonl` (2,723 cross-module Elixir
  reference sites from `scripts/plausible_graph.py`; lib/ + extra/lib only, test
  dirs excluded by the frozen module-map scope)
- Design: fixed two-stage (protocol step 9): 20 draws; each draw picks a module
  pair with probability proportional to its reference-site count, then one
  uniform-random site within the pair. Seed 20260718 (`random.Random(20260718)`,
  `rng.choices` for the pair, `rng.choice` for the site). Command in commands.sh.
- Population note: the residual `core` (Phoenix web layer + workers + Repo and
  other shared infrastructure) carries 1,258 of 2,723 sites as source and 787 as
  target, so about half the draw mass involves the residual. That is the mass of
  the codebase, not a sampling artifact.
- Classification: Khononov four levels (contract / model / functional /
  intrusive), LLM first pass (this evaluation), every snippet inspected in
  context (verified_share 1.0). Rules used consistently for Phoenix contexts:
  - **contract**: the site goes through a surface the target purposely exposes:
    the context entry module (`Plausible.Segments`, `Plausible.Imported`), a
    context's designed API namespace (`Plausible.Plugins.API.*`), or core's
    deliberately shared infrastructure (`Plausible.Repo`, used by every context
    per the Phoenix single-repo idiom).
  - **model**: the site pattern-matches, typespecs, or query-composes another
    context's Ecto schema/struct (`%Plausible.Auth.User{}`, `Site.t()`,
    `from(s in Plausible.Site...)`, `Subscription.Status`).
  - **functional**: the site invokes business logic of an internal (non-entry)
    module of another context (`Teams.Invitations.InviteToSite.invite/4`,
    `Billing.SiteLocker.update_for/2`).
  - **intrusive**: reaching into private state or internals not meant for
    outside use. None drawn.

## Sites and classifications

| # | Pair | Site | Snippet (abridged) | Level |
|---|---|---|---|---|
| S01 | teams->site | lib/plausible/teams.ex:127 | `from(s in Plausible.Site.regular(), where: s.team_id == ^team.id)` : query composition over site's schema with direct column access | model |
| S02 | teams->auth | lib/plausible/teams/invitations.ex:83 | `@spec pending_guest_invitations_for(Auth.User.t())` + `%Plausible.Auth.User{}` pattern match | model |
| S03 | core->segments | lib/plausible_web/controllers/api/internal/segments_controller.ex:37 | `Segments.to_response_map(segment, site)` : context entry-module public function | contract |
| S04 | auth->core | lib/plausible/auth/totp.ex:275 | `Repo.delete!(matching_code)` : shared persistence infrastructure on auth's own record | contract |
| S05 | auth->core | extra/lib/plausible/auth/sso/domain/verification/worker.ex:15 | `alias Plausible.Repo` (worker persists via shared Repo) | contract |
| S06 | core->site | lib/plausible/telemetry/plausible_metrics.ex:60 | `Plausible.Site.TrackerScriptIdCache.telemetry_event_refresh(:all)` : internal cache submodule of site | functional |
| S07 | core->teams | extra/lib/plausible_web/controllers/api/external_sites_controller.ex:288 | `Teams.Invitations.InviteToSite.invite(site, user, email, ...)` : internal command module, not the Teams entry | functional |
| S08 | customer_support->teams | extra/lib/plausible/customer_support/resource/team.ex:72 | `left_lateral_join: s in subquery(Teams.last_subscription_join_query())` : composes teams' query internals into own SQL | model |
| S09 | consolidated_view->core | extra/lib/plausible/consolidated_view.ex:107 | `Plausible.Repo.delete_all(from(s in sites(), ...))` : shared Repo | contract |
| S10 | consolidated_view->teams | extra/lib/plausible/consolidated_view.ex:136 | `@spec change_stats_dates(..., Team.t())` + `%Team{}` pattern match | model |
| S11 | stats->imported | lib/plausible/stats/query.ex:183 | `Plausible.Imported.completed_imports_in_query_range(site, comparison_query)` : entry-module public function | contract |
| S12 | imported->site | lib/plausible/imported/site_import.ex:42 | `@spec create_changeset(Site.t(), User.t(), map())` : schema type reference | model |
| S13 | site->billing | lib/plausible/site/removal.ex:27 | `Plausible.Billing.SiteLocker.update_for(site.team, send_email?: false)` : internal service module | functional |
| S14 | core->billing | lib/plausible_web/components/billing/plan_box.ex:237 | `Subscription.Status.deleted?(subscription)` : billing schema's status enum helper | model |
| S15 | consolidated_view->teams | extra/lib/plausible/consolidated_view.ex:28 | `Teams.Memberships.get_team_membership/2` + `set_preference/3` : subcontext service, not the Teams entry | functional |
| S16 | teams->core | lib/plausible/teams/memberships.ex:167 | `Repo.transaction(fn -> Repo.delete!(...) ...)` : shared Repo | contract |
| S17 | core->auth | lib/plausible_web/live/goal_settings/form.ex:421 | `attr(:current_user, Plausible.Auth.User)` : LiveView component typed by auth's schema | model |
| S18 | core->billing | extra/lib/plausible_web/live/customer_support/team.ex:56 | `Plausible.Billing.SiteLocker.set_lock_status_for(team, true)` : internal service module | functional |
| S19 | core->plugins | lib/plausible_web/controllers/site_controller.ex:211 | `Plausible.Plugins.API.Tokens.any?(site)` : plugins context's designed API namespace | contract |
| S20 | shield->core | lib/plausible/shield/page_rule_cache.ex:26 | `Plausible.Repo.aggregate(PageRule, :count)` : shared Repo | contract |

## Result

- Valid sites: 20 of 20 (no false positives; every token resolved to a real
  module reference at the stated line).
- contract 8 / model 7 / functional 5 / intrusive 0.
- **ISI = 8/20 = 0.40** (paper default >= 0.8: well below threshold).
- Composition caveat: 6 of the 8 contract sites are `Plausible.Repo` calls,
  i.e., shared persistence infrastructure in the residual, not context-to-
  context API use. Among the 12 context-to-context sites (neither endpoint the
  residual as target-infra), contract-level integration is 2 of 12 (S03 core is
  source not target; strictly named-to-named pairs: S01, S02, S08, S10, S11,
  S12, S13, S15 = 8 sites, of which 1 contract (S11) = 0.125). Cross-context
  integration is dominated by Ecto model coupling and direct service calls;
  the Phoenix context entry-module discipline is used in a minority of sites.
