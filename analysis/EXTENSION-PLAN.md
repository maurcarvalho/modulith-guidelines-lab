# Extension Plan (pre-registered before any extension measurement)

Committed on 2026-11-18, before any of the work below produced a number. The 30-repo
corpus at tag `data-freeze-v2` is not changed by anything in this plan: its tables,
figures, and verdicts stay as frozen. Every extension result lands in separate files
and is reported separately first.

## E1. Held-out replication (21 repositories)

**Set.** The 21 rows of `data/repos.csv` with exclusion reason
`not-selected-stratification`: candidates that passed every inclusion gate at
screening but were not drawn by the stratification. The set is fixed by that file
as committed in July; no repository is added or dropped here.

**Why it is a clean out-of-sample test.** Each of the 21 has a module map frozen at
blind screening (`data/module-maps/<repo>.{md,json}`), a pinned SHA, and screening-time
enforcement facts, all recorded before any Study B metric existed for any repository.
Maps are consumed as frozen and never revised.

**Protocol.** `agents/EVALUATION-PROTOCOL.md` unchanged, including calibration
Amendments 1 and 2 and the ISI utility-function convention of
`analysis/ISI_Classification_Rulebook.md` Section 4. Giant sampling and time-boxes
apply as written; a metric that cannot be computed is `n/c` with a closed reason code.

**Arms.** By the same rule as the corpus (declaration present and CI-blocking at
screening): 11 enforced, 10 unenforced.

**Predictions stated in advance (sign only, Cliff's delta, enforced vs unenforced).**

| Metric | Corpus result | Replicates if |
|---|---|---|
| ISI | positive | delta > 0 |
| Newman Q (descriptive) | positive | delta > 0 |
| Violation rate | negative | delta < 0 |
| API boundary ratio | positive | delta > 0 |
| CCI 12 months | adverse, with stated applicability conditions | no prediction; reported |

"Replicates" means same sign. Magnitudes are reported without tests. A sign that
does not replicate is reported with the same prominence as one that does.

**Reporting.** Held-out values go to `data/derived/replication_*.csv`. Results are
reported for the 21 alone, then pooled over 51 as a secondary view. Threshold pass
shares are reported for the 21 next to the corpus shares. ISI on the held-out set is
an unverified LLM first pass (`verified_share` 0.0) and is provisional by construction.

## E2. Syntax-tree cross-check of scan-derived graphs

**Scope.** The 20 corpus repositories whose graph tier is `scan-verified`
(regex or token scans): 8 ruby-rails, 4 ts-js, 4 php, 3 jvm, 1 elixir.

**Method.** Re-extract module-level edges with a syntax-tree parser, reusing each
repository's existing resolution logic (module map, symbol index) and replacing only
reference discovery. Compare edge sets against the frozen scan graph.

**Reported per repository.** Edges in both, only in the scan, only in the tree
parse; Jaccard agreement; and whether violations, cycle count, or dependency
attraction would change under the tree-parse graph.

**Rule.** Frozen values are not replaced. The output is a convergent-validity
report (`analysis/AST-CROSSCHECK.md`, `data/derived/ast_crosscheck.json`).

## E3. ISI sample-size sensitivity

**Question.** Is a 20-site ISI stable under a larger sample?

**Subset (seeded draw, seed 20261118, 5 per arm from the 30).** Enforced: kibana,
keycloak, posthog, OrchardCore, shopware. Unenforced: ofbiz-framework, forem,
magento2, koel, mastodon.

**Method.** Draw 60 further sites per repository with the same two-stage weighted
design (new seed 20261118, sites already sampled excluded), classify with the
rulebook decision tree, log every snippet. Report ISI at 20, at 60 new, and at 80
combined, and the absolute difference.

**Rule.** The frozen 20-site values are not replaced. The new ratings are LLM
ratings with no author verification and are reported only as a sampling-sensitivity
check (`analysis/ISI-SAMPLE-SENSITIVITY.md`).

## E4. Adjudication briefs and second adversarial review

No measurement. Evidence briefs for the disputed ISI sites argue both labels from
the full source context and change no label, value, or `verified_share`. A second
adversarial review reads the post-convention findings.

## Deviations

Append-only. Any departure from this plan is logged here with date and reason.

- 2026-11-18, E3. Draw rejections were stricter than in the frozen samples, which
  kept some sites of these kinds: namespace-declaration lines (forem, mastodon: 3),
  test-support files the frame's path filter misses (kibana: 4, ofbiz-framework: 1),
  references attributed to a module that hosts no type used in the file
  (OrchardCore: 8), and a dead import and a docblock-only mention (magento2: 2).
  Every rejection is logged per site and replaced by the next draw of the same
  seeded stream. Reason: the plan said "scan artifacts" without defining them.
- 2026-11-18, E3. kibana pairs were drawn with replacement (sites deduplicated),
  where the frozen draw kept 20 distinct pairs. magento2 drew pairs without
  replacement within the new 60. Reason: the plan did not fix this choice.
- 2026-11-18, E3. The per-site labels were assigned by LLM raters and tallied into
  `data/derived/isi_ext_<repo>.json`; only the draws are script-reproducible. The
  tallies are recomputable from the label column of each `isi-sample-ext.md`.
- 2026-11-18, E1. `scripts/git_cci.py`, a shared script, received a parser fix
  during the cal.com run: a commit header is now matched as `@<40-hex sha>|`
  where it was any line starting with `@`. Tracked paths that start with `@`
  (a root `@types/` directory in old cal.com commits) made the old test raise
  an unpacking error, so a run either crashed or was unaffected; no corpus run
  crashed, and no corpus value is recomputed.
- 2026-11-18, E2. The PHP cross-check added a stricter "code-backed" variant that
  drops module pairs resting on an import used only in a docblock. Reported next
  to the planned comparison, not in place of it.
