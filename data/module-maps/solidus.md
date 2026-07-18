# Module map: solidusio/solidus

- Clone URL: https://github.com/solidusio/solidus.git
- Pinned SHA: d4463ad0109036caf507624ad521dd9879406bd9
- Clone date: 2026-07-17
- Group: B (claimed mechanism: gems in a monorepo)
- Screening decision: PASS (map frozen at screening; Phase 0 pilot outputs were
  discarded and this map was re-derived from scratch per protocol)

## Chosen method

`explicit-config` (playbook §2 priority 1): the repository is a monorepo of Rails
engine gems, each with its own `.gemspec` declaring its inter-gem dependencies. The
gemspec set is the ground-truth boundary artifact named in repos.json. Seven
component gemspecs exist at HEAD (`core/solidus_core.gemspec`,
`api/solidus_api.gemspec`, `backend/solidus_backend.gemspec`,
`admin/solidus_admin.gemspec`, `promotions/solidus_promotions.gemspec`,
`legacy_promotions/solidus_legacy_promotions.gemspec`,
`sample/solidus_sample.gemspec`), plus the umbrella meta-gem `solidus.gemspec` at
the root (dependency-only, no code of its own beyond `lib/solidus.rb`).

## Module list (name -> path globs) with application LOC at screening

| Module | Globs | loc_application |
|---|---|---|
| core | `core/**` | 18328 |
| api | `api/**` | 3126 |
| backend | `backend/**` | 17297 |
| admin | `admin/**` | 10168 |
| promotions | `promotions/**` | 6826 |
| legacy_promotions | `legacy_promotions/**` | 4670 |
| sample | `sample/**` | 1229 |

7 named modules; no residual module.

## Declared inter-gem dependencies (from gemspecs; recorded for later phases, not measured at screening)

- api -> core
- backend -> api, core
- admin -> backend, core
- promotions -> core (+ external solidus_support)
- legacy_promotions -> api, core (+ external solidus_support)
- sample -> core
- (umbrella solidus.gemspec -> api, backend, core, legacy_promotions, sample)

## Exclusions (one canonical list, reused by LOC, graph, and CCI)

- `**/spec/**` — test policy: specs excluded from loc_application and from graph
  edges per playbook; module-owned spec files DO count as module files for CCI
  (protocol step 7), the CCI runner applies the map globs without the spec
  exclusion for co-change only.
- `**/vendor/**`, `**/node_modules/**` — vendored.
- `**/fixtures/**` — test data.
- `**/docs/**` — per-gem documentation trees (e.g. `admin/docs`, `storefront/docs`).
- `**/config/locales/**` — i18n YAML data.
- `storefront/**` — SCOPE DECISION: `storefront/` has NO gemspec; it is a Rails
  application template (`template.rb` + `templates/**`) used by the installer to
  generate a starter storefront app. It is not a platform component gem, so it is
  outside the module map. Its 172 application files (mostly ERB/JS template
  sources) still count toward loc_application per protocol step 2 (frontend
  application code inside the deployable), and the scope-out is logged here.
- Root glue outside modules: `lib/` (umbrella require shims `solidus.rb`,
  `spree.rb`, `lib/demo`), `tasks/`, `bin/`, `eslint.config.mjs` — 6 files,
  meta-gem/release tooling, not a domain module.

## Residual-module decision and coverage

No residual module declared: the unmapped remainder (storefront template + root
glue) is release/scaffolding tooling, not domain code operating inside the
deployable. `module_map_coverage` = 1907 / 2085 application files = **0.915**.

## Guarded-edge annotations

None recorded at screening (violation analysis is a Study B activity; placeholder
for the evaluation phase).

## Bot / service-account audit (Amendment 2)

- 24-month window (2024-07-17..2026-07-17): 0 commits matched
  `\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot`; no per-repo
  service accounts found in the author list (top authors are named humans).
- Full history: `dependabot[bot]` (21 commits, all older than the window). Logged
  for the CCI exclusion pattern; no additional per-repo accounts needed.

## Merge convention

merge-commit: 375 merge commits vs 1419 non-merge commits in the 24-month window;
merge subjects are `Merge pull request #NNNN ...`; only 1 of 1419 non-merge
commits carries a squash-style `(#NNNN)` subject suffix.

## Adapter deltas from the paper's metric definitions

None at screening. Note for the evaluation phase: Ruby has no import statements;
the actual graph must come from constant-reference resolution (Zeitwerk
camelization index, longest-prefix resolution across the shared `Spree`/
`SolidusAdmin`/`SolidusPromotions` namespaces); precision limits (metaprogramming,
`class_name:` string associations, monkey patches) must be declared as caveats.

## LOC notes

- Canonical cloc invocation (v2.10): `cloc --json --quiet --fullpath
  --not-match-d='(^|/)(spec|vendor|node_modules|fixtures|docs)(/|$)|config/locales' .`
  then summing code lines of code languages only (excluding SVG, YAML, JSON,
  Markdown, Text, INI as data/doc formats).
- loc_total (repo-wide code lines, vendored included in cloc's view minus nothing
  beyond cloc defaults): 189287. loc_application: 67218 (Ruby 42127, ERB 16355,
  JavaScript 4912, SCSS 2969, Handlebars 346, CSS 153, shell/Docker ~356).
- Delta vs priors: repos.json sized the repo in the ~200-500k tier (spec-inclusive
  raw line counting; repo has 238479 total lines, of which 69083 code lines are
  Ruby specs alone). The Phase 0 pilot's "~100k excluding specs" figure is NOT
  reproduced by the canonical definition; the canonical loc_application is 67218
  (the pilot figure likely retained YAML/Markdown/SVG or locale data). The size
  gate (>= 50k) passes either way.
