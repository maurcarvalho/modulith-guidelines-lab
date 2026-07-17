# Pilot notes: mastodon/mastodon (group C control, Ruby/Rails)

Friction log from the Phase 0 pilot. Numbers are real but pilot outputs will be
recomputed in the real run.

## Environment / tooling friction

1. **`rg` is shadowed on this machine** by a shell function wrapping the claude
   binary; `command rg` fails because no system ripgrep binary exists on PATH.
   The playbook's `rg`-based recipes work only through the shell function.
   Real-run scripts should call plain `grep`/python or pin a real ripgrep binary.
2. **cloc/tokei not preinstalled**; installed cloc 2.06 via `npm install -g`, and
   npm's global bin (`<npm global bin>`) is not on PATH, so invocation needs the
   absolute path. ENVIRONMENT.md now pins this.
3. No Ruby-side tooling was needed (no packwerk here), so the packwerk/packs install
   path is still unexercised; a group A/B Rails subject should be piloted before the
   real run if any exists in the corpus.

## Protocol ambiguities the pilot had to decide (protocol should decide instead)

4. **LOC definition**: the protocol says "record total and per language" but
   repos.csv wants application-code LOC. On mastodon the raw total (637,742) is
   dominated by i18n YAML (217k), JSON fixtures (92k), and SVG assets (70k).
   Application code is ~233k (Ruby 141k incl. spec/, TS 62k, JSX 12k, JS 9k, Haml
   7k). The protocol needs ONE canonical cloc invocation + exclusion list (locales,
   assets, fixtures, spec?) or the loc column will not be comparable across repos.
5. **Residual "core" module for controls**: the protocol's mappable/unmappable
   binary does not cover the common control case: partial namespace coverage.
   Mastodon has real recurring domain namespaces (admin 290 files across 7 layers,
   activitypub 138 across 6, fasp, trends, search, settings, auth, web_push) but
   ~60% of app files (996/1639) are un-namespaced flat files that only work as a
   residual `core` module. Decided: allow the residual, report coverage, read
   core-involving metrics as properties of the remainder. The protocol should state
   whether a residual module is legal, whether it counts toward the >= 3 minimum,
   and require a coverage figure in the module-map log.
6. **Schema mismatch for group C counts**: the output JSON schema types
   `modules_declared`/`edges_declared`/`violations` as numbers (0), while
   DICTIONARY.md's metrics.json wants `{"nc": "no-declared-graph"}`. Wrote nc
   objects in metrics.json and 0 in the return JSON; the two schemas should agree.
7. **ci_scope enum too coarse**: mastodon uses language-level `paths:` filters
   (lint-js vs lint-ruby vs test-ruby) but runs the whole rspec suite. That is
   neither `affected-only` (not module-scoped) nor cleanly `whole-repo`. Chose
   `whole-repo`; enum could use a `path-filtered` middle value.
8. **versioned_contracts ambiguity**: mastodon versions its *external* REST API
   (api/v1, v1_alpha, v2 controllers) but has no inter-module contract versioning.
   Chose false (inter-module reading). The dictionary should say explicitly that
   external client-facing API versioning does not count.
9. **newman_q granularity unspecified**: on the 10-node module graph Q is
   near-degenerate; computed Q on the file-level reference graph under the module
   partition (Q = 0.1697). The playbook should fix the graph granularity for Q or
   values will not be comparable across evaluators.
10. **CCI denominator scope**: commits touching only unmapped files (frontend
    app/javascript, config, locales, spec) are excluded from the denominator here
    (window = last N commits *touching >= 1 mapped file*). On mastodon this matters:
    much recent activity is frontend-only. The protocol should specify the
    denominator rule; it changes CCI materially.
11. **Instability weighting**: computed Martin instability on unweighted binary
    module edges. Reference-count-weighted edges would change it (core edges carry
    hundreds of references, e.g. activitypub->core 387). Playbook is silent.
12. **Views policy**: .haml/.erb views were included in the CCI file->module map but
    excluded from the constant graph (scan is .rb-only). Worth an explicit playbook
    line.
13. **Module-map single source of truth**: the map lived inline in two pilot scripts
    (graph + CCI), i.e., duplicated glob lists with drift risk. The real run should
    freeze each map as machine-readable JSON consumed by shared scripts.
14. **ISI on Rails without boundaries saturates at "model"**: 7/10 sites are direct
    ActiveRecord access; the four-level rubric discriminates little here. Fine as a
    finding (the shared AR model IS the integration surface), but for controls the
    real run could stratify the sample to avoid 10x the same pattern.
15. **Per-PR CCI under squash is a near-no-op**: 498/500 recent commits are
    squash-merged with `(#NNNN)` suffixes, so per-PR CCI ~= commit CCI (0.211 vs
    0.217). Cheap to compute, keep it, but expect no information gain on
    squash-convention repos.

## Control-handling observations (first real test of group C semantics)

- The "missing declared graph is expected data" rule worked cleanly: three metric
  families landed as n/c (`no-declared-graph` x3 fields, `no-public-surface-convention`
  x3 fields) with zero guessing, and the *absence* of packwerk/CODEOWNERS/budgets is
  itself the Study A row.
- Group C verdicts risk sounding pejorative; "coupled-monolith" here is a factual
  description backed by: dependency_attraction 0.9 (> 0.8 default), CCI 0.22-0.24
  (> 0.2 default), ISI 0.10 (<< 0.8), newman_q 0.17, one 9-module SCC containing
  every module except cli.
- Time spent: ~2h including tooling setup; the namespace census and the residual-core
  decision were the largest judgment cost, as predicted by the protocol's warning
  that module mapping is the most attackable step.
