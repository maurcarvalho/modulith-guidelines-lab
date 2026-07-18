# Module map: ietf-tools/datatracker

- URL: https://github.com/ietf-tools/datatracker.git
- SHA: a828b395dd0c275ae2b1e9ab6ac4e0343f7708d0
- Clone date: 2026-07-17
- Group: C (CONTROL: long-lived Django monolith, no strong modularity claim)
- Frozen at screening (Phase 2, blind: no Study B metrics computed)

## Chosen method

**explicit-config** (playbook §2, first priority): Django's `INSTALLED_APPS` in
`ietf/settings.py` (lines 452-513) explicitly declares 31 first-party app units
(27 `ietf.*` apps + 4 `ietf.secr.*` secretariat apps). Two additional app
packages, `ietf/cookies` and `ietf/help`, are not in `INSTALLED_APPS` but are
URL-routed app packages (`ietf/urls.py` lines 44 and 50) with the same
structural shape; they are added structurally, giving 33 named modules.

This is a unit declaration only: Django declares app identity, NOT inter-app
dependency edges, and does not restrict cross-app imports. No import-linter
config exists anywhere in the repo (no `.importlinter`, no `importlinter`
section in setup.cfg/pyproject/tox). Declared dependency graph: n/c,
reason `no-declared-graph` (expected for group C).

Domain vs infrastructure annotation (for analysis slicing): domain-oriented
apps = doc, group, meeting, person, submit, review, nomcom, ipr, liaisons,
iesg, community, mailinglists, message, sync, stats, idindex, ietfauth, name,
dbtemplate, mailtrigger, status, blobdb, cookies, help, secr-announcement,
secr-meetings, secr-rolodex, secr-telechat (28). Infrastructure/utility apps =
utils, api, admin, redirects, release (5). The >= 3 named-domain-modules gate
is met many times over.

## Module list (name -> path globs; non-test, non-migration .py file counts at the pinned SHA)

Each module owns `ietf/<app>/**` (minus migrations and tests) plus its
centralized template subtree `ietf/templates/<app>/**` (datatracker keeps HTML
templates in one shared tree mirroring app names; this centralization is itself
a control-typical coupling signal, logged here, measured later).

| Module | Primary glob | .py files |
|---|---|---|
| utils | ietf/utils/** | 68 |
| doc | ietf/doc/** | 59 |
| meeting | ietf/meeting/** | 29 |
| submit | ietf/submit/** | 22 |
| person | ietf/person/** | 21 |
| nomcom | ietf/nomcom/** | 20 |
| group | ietf/group/** | 19 |
| ipr | ietf/ipr/** | 18 |
| liaisons | ietf/liaisons/** | 18 |
| api | ietf/api/** | 17 |
| message | ietf/message/** | 12 |
| ietfauth | ietf/ietfauth/** | 11 |
| community | ietf/community/** | 11 |
| iesg | ietf/iesg/** | 10 |
| blobdb | ietf/blobdb/** | 10 |
| sync | ietf/sync/** | 10 |
| stats | ietf/stats/** | 10 |
| mailinglists | ietf/mailinglists/** | 9 |
| review | ietf/review/** | 9 |
| dbtemplate | ietf/dbtemplate/** | 9 |
| name | ietf/name/** | 9 |
| mailtrigger | ietf/mailtrigger/** | 8 |
| idindex | ietf/idindex/** | 7 |
| status | ietf/status/** | 6 |
| redirects | ietf/redirects/** | 6 |
| secr-meetings | ietf/secr/meetings/** | 5 |
| secr-telechat | ietf/secr/telechat/** | 4 |
| secr-announcement | ietf/secr/announcement/** | 4 |
| secr-rolodex | ietf/secr/rolodex/** | 4 |
| help | ietf/help/** | 4 |
| admin | ietf/admin/** | 3 |
| cookies | ietf/cookies/** | 3 |
| release | ietf/release/** | 2 |
| ietf-root (residual) | ietf/*.py, ietf/secr/{__init__.py,urls.py,context_processors.py,lib/**,utils/**,middleware/**}, ietf/bin/**, unmatched ietf/templates/**, ietf/static/** | 25 |

33 named modules + 1 residual. Mapped universe = non-test, non-migration
Python under `ietf/`: 482 files. `module_map_coverage` = 457/482 = **0.9481**.
Unlike the Rails controls, this control has a near-total native app partition;
the residual is only project plumbing (settings, urls, wsgi, celeryapp,
middleware, secretariat shared lib).

## Scope decisions

- `client/` (Vue 3 frontend workspace, ~11.8k LOC of JS/Vue/SCSS) is part of
  the single deployable (django-vite serves it) and COUNTS toward
  loc_application, but is scoped OUT of the Python module graph (logged per
  protocol step 2).
- `ietf/templates/` is centralized; template subtrees are attributed to the
  app of the same name, remainder to residual.
- `ietf/secr/` shared code (lib, utils, middleware) predates the app split and
  goes to residual, not to any secr-* app.

## Exclusions (canonical list, reused by LOC, graph, and CCI)

`node_modules/`, `.git/`, `svn-history/` (imported SVN metadata), `vzic/`
(vendored C timezone tool), `static/lib` (vendored assets), `dist/`, `build/`,
`**/migrations/` (generated Django migrations), `**/fixtures/`, test files
(`tests.py`, `tests_*.py`, `test_*.py`, `*_tests.py`, `factories.py`,
`playwright/`, `test/`, `dev/tests/`), `docker/`, `k8s/`, `patch/`, `bin/`
(root-level ops scripts).

cloc canonical invocations are in `data/raw/datatracker/commands.sh`.
`loc_application` = Python 73445 + HTML 36084 + JavaScript 6964 + Vuejs 4811 +
SCSS 1930 + CSS 1909 = **125143** (Text/SVG/JSON/CSV/Markdown/XML/TeX data
files excluded as data assets). `loc_total` = **257003** (repo-wide minus
vendored dirs).

## Guarded-edge annotations

None recorded at screening (blind rule: no dependency graph built). Known
Django invisible channels to quantify at full evaluation: string FKs
(`ForeignKey("app.Model")`), `apps.get_model()`, settings-string references,
signals/`@receiver`, celery task-name strings, `dbtemplate` (templates stored
in the database) and `mailtrigger` (mail routing by string slug) are
repo-specific string-dispatch subsystems.

## Bot/service-account audit (Amendment 2)

Standard pattern hit: `dependabot[bot]` (47 commits in 24 months). No other
service accounts found in the 24-month author/email audit.

## Merge convention

**squash** for PR integration: 591 of 734 non-merge commits in 24 months carry
a `(#NNNN)` squash suffix (81%). The 163 merge commits are automated
release-branch synchronization ("ci: merge release to main" / "ci: merge main
to release"), not PR merges.

## Full-evaluation annotations (Phase 3, 2026-07-18)

Frozen decisions above are unchanged; this section adds the annotations the
protocol assigns to the map log at measurement time.

- **Adapter delta (public-surface proxy)**: Django apps have no public-API
  convention, so `api_boundary_ratio` is n/c `no-public-surface-convention`;
  `complexity_concentration` and `contract_stability` use the path-derived
  defined-symbol proxy (top-level `def`/`class` per module, ast-parsed), per
  the playbook's proxy split. Commands: `scripts/datatracker_surface.py`.
- **Guarded/optional edges**: none found. Python here uses no conditional
  cross-app import idiom (no try/except ImportError around `ietf.*` imports
  in the graph pass or the ISI sample); `guarded_violations` = 0 and
  violations are n/c anyway (no declared graph).
- **CCI derivation**: `data/raw/datatracker/cci-map.json` = this map's module
  globs, with the test-file excludes REMOVED (protocol test-co-change rule)
  and migrations/vendored excludes retained; consumed via
  `scripts/git_cci.py --apply-excludes`. Derivation, not a revision.
- **Tooling workaround**: grimp 3.13/3.15 panics on the PEP 263
  `# coding: latin-1` line in `ietf/cookies/__init__.py`; the line was
  neutralized during the scan and restored (file has two comment lines, zero
  imports; graph unaffected). Logged in commands.sh step 11.
- **String-dispatch confirmation**: the two screening-flagged subsystems are
  heavily used cross-app: 121 mailtrigger slug-dispatch sites and 21
  dbtemplate DB-template path-dispatch sites outside their owning apps
  (counts and definitions in `data/raw/datatracker/channels.json`); counted,
  never merged into graph edges.
