# Pilot notes: wagtail/wagtail (Phase 0 friction log)

Recorded by the Python evaluator, 2026-07-17. Outputs of this pilot are disposable;
these notes are the deliverable.

## Protocol ambiguities the protocol should decide

1. **"Declared module list" vs "declared graph" when ground truth is structural.**
   repos.json ground_truth is "wagtail/* app packages": that declares a module LIST
   (23 AppConfigs) but zero dependency edges. The output schema has one
   `ground_truth_found` boolean and numeric `edges_declared`/`violations`. I set
   `ground_truth_found: true` (packages exist as claimed) and edges fields n/c
   `no-declared-graph`. The protocol should state explicitly that
   `ground_truth_found` refers to the module-boundary artifact, not to a dependency
   declaration, and that `modules_declared` may be countable while `edges_declared`
   is n/c. Otherwise different agents will encode this differently.
2. **God-module rule degenerates at median 0.** Fan-in median here is 0.5 (12 of 24
   modules have fan-in 0), so "fan > 3x median" flags any module with fan-in >= 2:
   10 of 24 modules are "god modules", which is useless as a signal. The protocol
   should specify a floor (e.g., median taken over nonzero degrees, or an absolute
   minimum fan of, say, > mean + 2sd, or only report when median >= 1).
3. **Which fan counts?** I used unweighted module-level degree (a module importing
   another counts 1 regardless of 204 file-import pairs). The playbook does not say
   whether fan/instability/attraction use weighted or unweighted module edges.
   admin->core has weight 204; unweighted treats it like contrib.sitemaps->core
   (weight 1). Decide once, globally.
4. **Newman Q partition granularity.** At module level the partition equals the
   nodes, which is degenerate; I computed Q on the FILE-level import graph with
   files grouped by module (Q = 0.3577). The playbook says "modularity of the actual
   graph using the declared partition" without fixing the graph granularity. Decide:
   file-level graph, module partition (what I did) and say so.
5. **CCI denominator scope.** I counted only commits touching >= 1 mapped module
   (docs-only and client-only commits excluded), which required over-fetching
   (`-n N*6`) and trimming to N. Alternative reading: last N commits of the whole
   repo regardless of touching modules. The two differ a lot on a repo where ~40%
   of commits are docs/client/translations. Protocol must fix the definition; my
   choice inflates comparability across repos with different docs volume.
6. **Per-PR CCI when linkage is partial.** Only 15.5% of subjects carry `(#NNNN)`
   (rebase-landing repo). I computed the variant anyway (0.1015 vs 0.1000 raw);
   with 84% of commits unlinked it is nearly identical by construction. Protocol
   should set a minimum linkage share (e.g., >= 50%) below which the variant is n/c
   `no-pr-linkage` even though some suffixes exist.
7. **Sub-app collapsing.** wagtail/api contains two AppConfigs (v2, v3) in one
   package; I collapsed to one module. Similarly two contrib packages have no
   AppConfig at all (typed_table_block, legacy) but are documented INSTALLED_APPS
   units; I included them. The Django mapping rule should be stated as: module =
   documented INSTALLED_APPS-able package, AppConfig presence is evidence but
   neither necessary nor sufficient.
8. **"core" as residual module.** Everything under wagtail/ not owned by a named app
   fell into "core" (fan-in 21). That residual-assignment rule is a judgment the
   protocol should bless explicitly for framework-style repos (core app + satellite
   apps), because dependency_attraction (0.875) is decided almost entirely by it.

## Schema fields that did not fit

- `adoption.json.schema_separation` is a bool; Django repos are `true` by
  construction (per-app migrations), which makes the field uninformative for the
  ecosystem. The informative datum (3 cross-app string FKs + shared-model FKs) has
  no field; I put it in the evidence blob and metrics.json under a
  `string_reference_channels` object that is NOT in DICTIONARY.md's metrics.json
  schema (schema violation, flagged deliberately: either add a field or move it to
  the module-map log).
- `merge_convention` enum lacks a value for "rebase with occasional merge"; wagtail
  is clean rebase (1 merge/24mo) so it fit, but expect boundary cases.
- Output JSON has no `sha` or `loc` field oddly (`loc_total` exists; repos.csv wants
  sha). Fine, but `metrics.json` in DICTIONARY.md has no sha field either; I added
  one anyway for traceability (second deliberate schema deviation).

## Tooling notes

- No cloc/tokei on PATH; installed cloc 2.10 via brew. NOTE: solidus pilot pinned
  cloc 2.06 via npx and python 3.9.4; wagtail needed Homebrew python 3.13.0 for
  grimp 3.15. Version divergence between pilot agents logged in ENVIRONMENT.md;
  the real run must standardize one toolchain image.
- `cloc --exclude-dir=test` silently failed to exclude `wagtail/test` in one
  invocation (numbers implied test was still counted); `--fullpath --not-match-d`
  worked and is verifiable. Recommend standardizing on `--fullpath --not-match-d`
  in the shared script.
- grimp 3.15 built the wagtail graph statically in ~seconds with only
  `sys.path.insert(repo)`; no Django settings needed. Good default for all Django
  repos.
- Read tool cannot read PDFs here (known); irrelevant to this pilot. rg multiline
  (-U) needed for string-FK detection: single-line regex found 0 of 7 sites.

## Decisions I made that the protocol should own

- Tests policy applied at THREE layers (LOC, import graph, CCI file mapping) with
  slightly different mechanics each (cloc regex, grimp module-name filter, CCI path
  regex). One canonical exclusion regex per repo should live in the module map and
  be consumed by all three.
- client/ (56k LOC TS/JS) counted in LOC but excluded from the module graph; its
  coupling to Python apps (templates, static bundles, Storybook) is invisible.
  Recorded in caveats; protocol should say whether frontend workspaces inside a
  monolith are in or out of scope for LOC (they change the loc_tier).
- String-reference channels: counted, reported, NOT added as edges (all 3 string-FK
  couplings coincide with existing import edges anyway). Rule logged here and in
  metrics.json.
- ISI at 10 sites (time-box) instead of playbook's up-to-20; drew one site per
  sampled pair (pair-first, then first non-test import site) rather than uniform
  over all sites; this under-weights heavy pairs like admin->core (204 file pairs).
  Protocol should fix the two-stage sampling design.

## Timing (rough)

Clone 2 min; tooling setup 5 min; module map 20 min; graph+metrics 25 min; CCI
15 min; Study A 15 min; string channels 10 min; ISI 20 min; write-up 20 min.
Total ~2h. Fits the time-box only because grimp worked first try.
