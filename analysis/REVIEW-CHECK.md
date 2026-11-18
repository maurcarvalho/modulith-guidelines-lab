# Review Check: Consolidated Verdicts and Revision Record

This page consolidates the two adversarial review checks run against the lab
package before the paper session consumes it, records the fixes applied in the
final revision, and names what remains open for the manuscript stage. The full
reviews are `data/review-check-r1.md` (methods and validity stance) and
`data/review-check-r4.md` (practitioner relevance and disclosure stance).

## Verdicts

Both reviews reached the same verdict on objection C1 (thresholds rested on an
n=1 author-built baseline): **partially neutralized**. Both credit the design
(pre-registration, blind screening, external calibration, candid per-default
verdicts) and both hold the partial back on the same grounds: open reliability
obligations at write-up time, the flagship ISI contrast resting on unverified
first-pass classifications, denominator and disclosure inconsistencies, and a
set of sentences that exceed the evidence.

## Fixes applied in this revision

All fixes use existing package data; no new collection was performed.

1. **Reliability results reported (R1 verdict point 2, R1 W4, R4 point 1).**
   Section 9 of FINDINGS.md now reports: the clean-environment reproduce
   spot-check, 3/3 byte-identical (keycloak, canvas-lms, wagtail, seed
   20260718); the module-map second-pass agreement on 5 repos (kappa 0.94-1.00,
   explicit-config maps exact, structural maps diverging only at
   small-namespace margins, one comparison-harness test-dir fix noted); and the
   previously unreported pre-registered D-vs-C ordering check, executed and
   passing on all three metrics (the instability margin is narrow and is said
   to be).
2. **Verified-only ISI delta reported (R1 W1, R4 W2).** Next to the pooled
   +0.71, Section 5 reports the contrast on the 12 verified repos: 5 enforced
   vs 7 unenforced, medians 0.85 vs 0.35, Cliff's delta +1.00, with the two
   cautions that the delta resolves in 1/35 steps and the verified enforced
   subset is not a random draw of its arm.
3. **Arm-assignment sensitivity added (R4 W5, fix 3).** The four headline
   deltas recomputed under home-assistant reassigned to unenforced and magento2
   reassigned to enforced; boundary-plane separation survives both, the
   violation-rate delta is flagged as direction-only on 2-4 unenforced repos.
4. **Overreaching sentences softened (R1 §3, R4 §3).** "Direct evidence for the
   composite-gate position" is now "consistent with the composite-gate design"
   with the noise-vs-construct limit stated; the contract-stability claim is
   tied to the measured release pairs and surface proxies; the "modal
   condition" phrasing is replaced by the exact count and denominator (14 of
   19) with the 0.02 cut labeled descriptive; the fork-pair vignette drops
   causal phrasing for association language with the committer-mix alternative
   named.
5. **Dual-denominator Study A (R1 W4d, R4 W5 secondary).** Section 3 reports
   declaration and blocking-enforcement prevalence on both the 51 gates-passed
   screening rows (45/51 and 28/51) and the 30-repo corpus (25/30 and 17/30),
   labels each claim's denominator, and notes the wagtail screening-vs-deep
   revision as a precision caveat on the 51-row rates.
6. **Disclosure reconciled (R4 W1).** README now states that LLM agents
   orchestrated measurement and wrote the extraction code, that every recorded
   value originates from an executed persisted command and re-executes without
   an LLM (demonstrated 3/3), that "scan-verified" means inspection inside the
   agent-orchestrated pipeline, and that ISI author verification is per-repo
   full-sample, complete on 12 of 30 and pending on 18. The "no LLM in the
   loop" and "10% sample" phrasings are gone.
7. **Standards checklist updated.** The human-judgment reliability row is now
   "partially met" with the module-map kappas and the 3/3 reproduction cited,
   and the ISI verification gap named.

## Open for the manuscript stage

1. **Threshold revision in the paper itself.** Both reviews converge on this:
   the corpus evidence says four of six defaults need reframing or revision,
   and C1 is only closed when the manuscript adopts the revised,
   applicability-conditioned thresholds rather than citing the corpus while
   keeping the original numbers.
2. **ISI author verification on 18 repos.** The one remaining reliability
   obligation. Until it closes, the +0.71 pooled delta, the within-Rails +0.56,
   the ISI sensitivity verdict, and the fork-pair vignette are provisional; the
   verified-subset delta bounds the exposure but does not remove it.
3. **The n=3 unenforced cells (api_boundary_ratio, violation_rate).**
   Unresolvable without new data: the missingness is structural (repos without
   a public-surface convention or a declared graph are mostly unenforced).
   These deltas stay flagged at every mention and should enter the paper as
   direction-only statements.

**Convention update (3 Oct 2026).** ISI figures in this file were refreshed after the utility-function convention was adopted and applied to all 31 samples (FINDINGS Section 9, `scripts/isi_apply_convention.py`). The review items above were not re-run; their verdicts refer to the pre-convention draft and hold unchanged in direction.
