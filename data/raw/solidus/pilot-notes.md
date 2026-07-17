# Pilot notes — solidusio/solidus (Phase 0)

Friction observed while executing the full protocol. Numbered for triage; each item
says what I decided ad hoc and what the protocol should decide instead.

## Schema / protocol mismatches

1. **Output schema vs DICTIONARY metrics.json disagree.** The protocol's final JSON
   has no fields for dependency_attraction, complexity_concentration,
   api_boundary_ratio, contract_stability, or ISI, yet the pipeline computes them and
   DICTIONARY.md requires them in metrics.json. Decided: full values live in
   `data/raw/solidus/metrics.json`; the returned JSON carries only the protocol
   fields. The protocol should either extend the return schema or state that
   metrics.json is the superset of record.
2. **`cci.commits_counted` shape unspecified.** I used per-window keys
   `{n50, n200, months12, per_pr}`; per_pr counts PRs, not commits. Pin the shape.
3. **`boundary_decl` enum lacks the group-B Ruby mechanism.** Gems-in-a-monorepo is
   the claimed mechanism for several corpus repos but maps only to `other`. Suggest
   adding `gemspec` (and possibly `rails-engines`) to the enum, else Study A
   aggregation will bucket a first-class mechanism under `other`.
4. **`boundary_ci_blocking` semantics for structural enforcement.** Solidus has no
   boundary linter, but CI tests each gem in isolation (`cd <lib_name>`, own bundle),
   so an unguarded undeclared cross-gem reference fails the pipeline with NameError.
   I recorded `true`. The protocol should say whether structural (bundler/compiler)
   enforcement counts as blocking or only dedicated boundary checks do.

## Metric operationalization gaps

5. **CCI denominator policy.** Commits touching only non-module files (storefront/,
   docs/, .github/) were excluded from the denominator; at N=50 only 22 commits
   counted because recent work is storefront-heavy. Alternative (count them as
   span-1) would drive CCI down mechanically. This choice moves the number; the
   protocol must fix it globally.
6. **Spec files in CCI vs edges.** Playbook excludes spec dirs from edges; it is
   silent for CCI. I counted module-owned spec files as module files for CCI
   (test co-change is real co-change). Pin this.
7. **Violations: direct vs transitive-closure declared graph.** Ruby gem activation
   is transitive, so an undeclared-but-transitively-available constant reference
   never fails at runtime. Here both counts coincide (12), but the protocol should
   state which is canonical. Related: `backend -> api` is declared but produced no
   observed edge; "declared-but-unused" is not a schema concept anywhere.
8. **Guarded/optional dependencies have no category.** Several violation edges
   (core->backend, core->api, legacy_promotions->admin) are `defined?()` /
   `const_defined?`-guarded optional integrations, a deliberate Rails-engine idiom.
   They count as violations identically to hard references. Consider a `guarded`
   annotation or a caveat convention; otherwise the Enforcement Gap number
   overstates unmanaged coupling in engine-style monorepos.
9. **newman_q granularity unspecified.** Modularity needs a graph finer than the
   partition; I used the file/constant-level reference graph grouped by module.
   First attempt silently produced Q = -0.29 because self-module references were
   dropped before edge recording; the protocol should define the node set, edge
   dedup (I deduped file-pairs, unweighted), and directedness (treated undirected).
10. **god_modules threshold cannot fire on small module counts.** With 7 modules the
    median fan is 3 and the max possible fan is 6 < 3x median. The 3x-median rule is
    structurally inert below ~10 modules; note this when interpreting corpus-wide
    god-module prevalence.
11. **contract_stability tag selection.** "Two latest minor releases" required
    judgment: patch tags (v4.6.1, v4.6.2) skipped, component-scoped tag namespace
    (`solidus_admin/v0.4.0`) ignored, compared v4.6.0 -> v4.7.0. Pin a tag-selection
    rule (semver parse of repo-global tags; skip prereleases and path-scoped tags).
12. **Public-surface proxy for Ruby gems.** No packwerk `public/`; every constant is
    reachable. I computed complexity_concentration and contract_stability over the
    path-derived defined-constant surface (adapter delta logged in module map) and
    put api_boundary_ratio as n/c `no-public-surface-convention`. Confirm this split
    is the intended reading; a stricter reading makes all three n/c.
13. **ISI sampling rule.** Task said up to 10 sites; playbook says up to 20
    stratified random by module pair. I took the 10 heaviest pairs, one site each
    (deterministic, not random) — biased toward diverse pairs, against the dominant
    backend->core mass. Pin: random within pair, pairs weighted how?

## Tooling friction

14. **`rg` is not a real binary in this environment** (shell function shadowing to
    the claude binary; `command rg` fails). Used `grep -rnE` everywhere. cloc/tokei
    not installed; used `npx --yes cloc` (2.06), which needs network. The real run
    should preinstall cloc/tokei and ripgrep.
15. **Read tool + system grep are fine for everything else**; no Ruby toolchain was
    needed (no bundler install, no packwerk). Full protocol ran in well under the
    2h box; contract_stability via `git worktree` on the blob:none clone worked
    (blobs fetched on demand).

## Data-quality observations worth keeping

16. **Comment noise in the constant scan.** The regex counts references inside
    comments and doc strings; spot-checks show violation-edge site counts are
    inflated by comment/template hits (e.g., several core->backend sites are
    comments in testing_support and generator templates). Edge existence was
    verified manually for all 12 violation edges; site magnitudes are upper bounds.
    Consider stripping `#` comments before scanning in the real run.
17. **repos.json loc_tier (~200-500k) vs measured ~100k** (excl. spec/vendor;
    42k Ruby). The tier presumably counted specs. The size-gate definition
    ("application code") should say whether specs count.
18. **Shared Spree namespace across gems** breaks any per-top-constant attribution;
    the Zeitwerk path-camelization index (427/46/71/201/136/87/3 constants per
    module) plus longest-prefix resolution handled it (0 unresolved references).
    Reusable for other Rails-engine monorepos (spree itself).
