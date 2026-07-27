# Roster Expansion — 2026-07-27 (candidate frame, not the sampling frame)

**Status: input to a possible future round. Nothing here has been screened.**

`repos.json` remains the canonical sampling frame behind the frozen 30-repository corpus. This note
and its companion `roster-expansion-2026-07.json` record 56 additional repositories found in two
GitHub sweeps, so the search effort is not lost — but no entry may enter `data/` or any derived table
without passing Phase 2 screening under `EXPERIMENT_DESIGN.md` first.

Provenance: every entry was verified by a blobless tree probe
(`git clone --depth 1 --filter=blob:none --no-checkout` then `git ls-tree -r --name-only HEAD`) plus
targeted `raw.githubusercontent.com` fetches. The GitHub Search API is unavailable from the session,
so no entry originates from a search query. LOC figures marked MEASURED come from `cloc` or `wc -l`
on a real clone.

Breakdown of the 56: 13 tagged A, 24 tagged B, 19 tagged C — tags assigned by sweep evidence only.

## Two conflicts with the frozen frame — resolve before reuse

| Repo | Frozen | Sweep | Why it matters |
|---|---|---|---|
| `netbox-community/netbox` | B (claimant) | C (control) | The sweep found no declared module graph: single root `pyproject.toml`, no `.importlinter`, no `tach.toml`. One of the two classifications is wrong. |
| `wagtail/wagtail` | B (claimant) | C (control) | Same conflict, higher stakes — Wagtail is a **measured corpus subject**, one of the three clean-environment reproduce spot-checks, and it sits in the ISI verification worksheet. |

Recommendation in both cases: **the frozen tag stands** — screening evidence and executed
measurement outweigh a tree probe. But the conflict deserves an explicit check against the screening
row in `data/repos.csv`, because "a repository classified as a claimant that turns out to have no
declared boundary" is a construct-validity threat worth a sentence in FINDINGS if it is confirmed.

The eight group-X annex giants (`intellij-community`, `netbeans`, `eclipse.platform`, `vscode`,
`kubernetes`, `LibreOffice/core`, `linux`, `chromium`) were retagged A by the sweep, which is simply
wrong — the study deliberately moved them to the out-of-population annex. The frozen tags are
authoritative; the sweep tags for those eight are discarded.

## Control-group findings

The control sweep was run because the control group was proportionally thin and had three defects:
repositories under 30k LOC competing against 100k–2M LOC subjects (no size parity); 5 Ruby + 1 PHP
(language confounded with philosophy); and no matched pairs. The 19 control candidates address all
three — every one except `gogs/gogs` measures 120k+ LOC, and the group spans Go, Python, PHP, Ruby,
C, JS/TS and JVM.

### Matched pairs

| Control (no claim) | Subject (claims modularity) | Held constant |
|---|---|---|
| `gogs/gogs` | `go-gitea/gitea` | **Common ancestor** — Gitea forked from Gogs in 2016. Same domain, same language, same `internal/` layout. Gitea later wrote a directional layering rule in `docs/guidelines-backend.md`; Gogs never did. **Caveat: 8× size divergence (59k vs 486k LOC)** — size-normalize everything and treat the divergence as a confound rather than hiding it. |
| `mpv-player/mpv` | `videolan/vlc` | Domain (media player) + language (C) |
| `libretro/RetroArch` | `scummvm/scummvm` | Domain (emulation/game engine) + language (C/C++) |
| `salesagility/SuiteCRM` | `civicrm/civicrm-core` | Domain (CRM) + language (PHP) |
| `sharetribe/sharetribe` | `spree/spree`, `solidusio/solidus` | Domain (marketplace) + language (Ruby) |
| `zammad/zammad` | `instructure/canvas-lms`, `opf/openproject` | Large Rails app + language (Ruby) |
| `jitsi/jitsi-meet` | `RocketChat/Rocket.Chat` | Domain (real-time comms) + language (TS) |

### Some ecosystems cannot produce a control

Three ecosystems yielded **no large control at all**, because their default build tooling forces
boundary declaration: Java/Kotlin (Maven/Gradle multi-module), C#/.NET (`.csproj` `ProjectReference`
graphs) and Rust (Cargo workspaces). Every large repository checked in those ecosystems was
disqualified on structure alone. `nextcloud/android` is the only JVM control found (a single Gradle
module at ~175k LOC); **no C#/.NET control was found**; the only single-crate Rust candidate
(`starship`, 51k LOC) is below the size floor.

This is a finding, not an inconvenience: **"declares boundaries" is partly a property of the language
ecosystem rather than of team philosophy.** A Rust project with near-zero violations may be
demonstrating Cargo rather than discipline. It belongs in the external-validity discussion, and it
bounds how far any cross-language comparison can be pushed.

### Two patterns the sweep named

**Ceremonial manifest** — a project that adopted the *form* of a module system without the *content*.
`matomo-org/matomo` ships ~200 `plugin.json` manifests that are literally `{"name": "X"}` with no
requires block; `LimeSurvey`'s `config.xml` has no dependency block either. Both were rejected as weak
*claimants* in an earlier sweep; the same evidence qualifies them as *controls*.

**False friend** — the word "module" without a dependency declaration. `saltstack/salt` has the
richest module vocabulary of anything examined (execution modules, state modules, runners, beacons,
engines, returners, renderers) and no module boundaries whatsoever. A reader classifying by how often
the docs say "module" would rank Salt as highly modular, which is exactly the failure mode this study
measures.

### Longitudinal case

`apache/superset` was a control until 2025, when it extracted an editable-path `superset-core`
package declared in its root `pyproject.toml`, with 9 production files importing `superset_core`.
Re-running the instrument at pre-2025 tags measures a *"was a control, became modular"* transition
within a single repository — a design that removes the between-repository confounds entirely, and
probably the single highest-value follow-up in this file.

### Substitute bench

Verified controls held in reserve, rejected only on size or redundancy: `caddyserver/caddy`,
`curl/curl`, `redis/redis`, `ansible/ansible`, `hashicorp/consul`, `redmine/redmine`,
`loomio/loomio`, `alphagov/whitehall`, `paperless-ngx/paperless-ngx`, `LimeSurvey/LimeSurvey`,
`starship/starship`.

## Enforcement spectrum (proposed secondary independent variable)

The claimant candidates were selected to spread across *how* a boundary is enforced, not just
*whether* one is claimed, so that a future round can compare regimes rather than repositories. The
expected result is a monotonic decrease in violation rate as enforcement moves earlier in the
toolchain.

| Regime | When it fails | Examples |
|---|---|---|
| Compile-time | Won't compile | `apache/datafusion`, `zed-industries/zed` (Rust Cargo workspaces — expected ceiling) |
| Build-time | Won't build | `cockroachdb/cockroach` (Bazel + gazelle in CI), `chromium/chromium` (`checkdeps`) |
| Runtime — classloader | Fails on boot | `wildfly/wildfly` (`module.xml`), `apache/nifi` (NAR bundles) |
| Runtime — application | Fails in production | `getsentry/sentry` (silo decorators) |
| Lint-time (ratcheted) | CI red above a pinned baseline | `n8n-io/n8n`, `bitwarden/clients`, `payloadcms/payload` |
| Test-time | A test suite goes red | `apache/flink` (ArchUnit violation stores), `EventStore/EventStore` |
| Written rule only | Nothing fails | `go-gitea/gitea` |

**External validation opportunity:** `n8n-io/n8n` commits `.boundaries-baseline.json` (169 tolerated
issues at probe time) and `apache/flink` commits ArchUnit violation stores. Those are violation counts
the projects published *themselves* — running the instrument against them checks the instrument, not
the repository. If the numbers don't reproduce, the instrument is what's wrong.
