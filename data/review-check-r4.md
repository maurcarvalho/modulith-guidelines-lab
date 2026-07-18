# R4 Adversarial Review Check: Practitioner Relevance, Adoption Cost, Threats Honesty

Scope reviewed: `analysis/FINDINGS.md` (full), `docs/STANDARDS-CHECKLIST.md`,
`data/derived/AGGREGATION-NOTES.md`, plus spot-checks of `README.md` (AI-use
disclosure), `data/raw/*/metrics.json` (per-repo `verified_share`), and
`data/derived/study_a.csv` (arm-assignment fields). Reviewer stance: skeptical
IEEE Access practitioner-relevance reviewer, evaluating whether this study
neutralizes objection C1 (thresholds rested on an n=1 author-built baseline).

## 1. Is C1 neutralized?

**Partially.** The design is the right answer to C1: 30 SHA-pinned repos, pre-
registered calibration, blind screening, distributions with the defaults marked,
and a per-default verdict (confirm / reframe / revise). That converts "defaults
from one author-built toy" into "defaults tested against practice," and the
honesty of the verdict table (only 2 of 6 defaults confirmed, one of those on
n=15) is a strength, not a weakness.

But C1 is not yet closed, for three reasons:

1. **The study is not frozen.** Section 9 of FINDINGS.md lists three open
   reliability obligations: ISI human verification on 18 of 30 repos, the
   module-map second-pass agreement (0 of 5 repos run), and the clean-environment
   reproduce run (only `reproduce-keycloak.log` exists in `data/derived/`). The
   flagship RQ3 result (ISI Cliff's delta +0.80) rests substantially on
   classifications that no human has checked. A reviewer cannot mark C1 resolved
   on results whose own document says the reliability table "remains partial."
2. **The strongest surviving numbers are the least verified ones.** See
   weaknesses W1-W3 below: the metric that discriminates (ISI) is the LLM-judged
   one; the metric that is fully mechanical (CCI) runs backwards.
3. **What C1 becomes matters.** The empirical answer is largely "four of the six
   defaults do not travel as stated." That is a legitimate and publishable
   answer, but the paper must then replace the defaults with the applicability-
   conditioned framing this study produces, not keep the original numbers with a
   citation to the corpus. If the revision does that, C1 is neutralized; if it
   cites the corpus while keeping the defaults, C1 is aggravated.

## 2. Five weakest points

### W1. The AI-use disclosure is internally inconsistent and understates the LLM's role

Three statements in the package do not agree:

- README reproducibility contract, item 1: metrics are recomputable "with no LLM
  in the loop."
- README AI-assistance section: "per-repo evaluator agents (`agents/`)
  orchestrate measurement" and ISI uses "an LLM first pass, with ... a 10%
  sample verified by the researchers."
- Actual data: `verified_share` in `data/raw/*/metrics.json` is binary per repo:
  1.0 on 12 corpus repos, 0.0 on the other 18. There is no repo at 10%. The
  README's "10% sample verified" describes a protocol that the recorded data
  does not instantiate; FINDINGS §9 describes the real state correctly, but the
  README is what a replicator reads first.

Worse, the "no LLM in the loop" claim is only true for arithmetic re-execution
of persisted commands. The graph-extraction judgment itself was made by
stack-expert LLM agents (the `agents/` directory is explicitly "LLM evaluator
agents"), and "scan-verified" in T7 means site inspection performed inside that
agent-orchestrated pipeline, not independent human inspection. A practitioner
reading "every violation edge site-inspected" will assume a person looked at
it. The disclosure must say who inspected. Until it does, the study has the
same structural weakness it was built to fix: results resting on a single
judging instrument, this time an LLM instead of the authors' reference app.

### W2. The flagship result rests on the unverified 60%

ISI is carried as the headline discriminator (+0.80 pooled, +0.63 within-Rails,
the "reframe as aspirational" verdict, and the spree/solidus vignette). But of
the seven ISI >= 0.8 passers, at least backstage (0.90), shopware (0.90), and
Ghost (0.85) sit at `verified_share` 0.0; so do both vignette repos (spree
0.70, solidus 0.10) and gitlabhq (0.50). The verified 12 skew toward small and
control repos. FINDINGS §11 flags the caveat, but the presentation order does
the opposite: the +0.80 is promoted to "flagship" in §5 while the caveat lives
in §9 and §11. If verification shifts even 3-4 enforced-arm ISI values, the
delta, the sensitivity verdict, and the fork-pair vignette all move. No claim
built on ISI should be labeled a headline before T6 closes.

### W3. Scan-verified (21/30) vs tool-resolved (9/30), and calibration does not transfer

Seventy percent of the actual graphs come from purpose-built scans (Ruby
constant resolution, PSR-4 use-statement scans, JVM source import scans). The
two "independent tool-resolved cross-validations" that validated the scanner
were both on group D calibration references: small, designed, idiomatically
clean codebases. That says nothing about scan precision on gitlabhq-scale Rails
metaprogramming or Magento's runtime DI, which is exactly where the biggest
claims sit: openproject's violation rate of 0.925 and the "modal condition"
Enforcement Gap claim both depend on scan false-positive behavior in the
hardest ecosystems. The ecosystems where an independent resolver exists
(python: 5/5 tool-resolved) contribute none of the headline violation rates.
One convergent check on a large scan-verified subject repo, in each of Rails
and PHP, is the minimum a skeptical reader needs.

### W4. The enforced-arm CCI reversal is explained post hoc, and the rescue is n=3 vs 4

The pooled CCI contrast runs backwards (+0.21, enforced worse). The three
applicability conditions offered (activity, coverage, granularity) are
plausible, but they are invoked *after* the reversal, and the within-Rails
"flip back" that is offered as confirmation is a Cliff's delta of -0.17 on 3
enforced vs 4 unenforced repos, effectively noise. Meanwhile ISI's favorable
result is never subjected to the symmetric exercise: no applicability
conditions are hunted for that might deflate the +0.80 (e.g., enforced repos
have explicit interface files, which makes high-ISI classifications easier and
may prime an LLM classifier that can see the enforcement tooling in context).
Asymmetric skepticism, conditions applied only to the inconvenient result, is
the pattern practitioners and methodologists distrust most. Either both
flagship metrics get the applicability-condition treatment, or neither does.

### W5. The enforcement dichotomy that defines RQ3 misfiles its own edge cases

`enforced` is `boundary_decl != none AND boundary_ci_blocking = true` (per
AGGREGATION-NOTES). Under that rule, confirmed from `study_a.csv`:

- home-assistant sits in the **enforced** arm although FINDINGS §3 itself
  documents that 89.7% of its actual cross-integration edges are sanctioned by
  its own allow-lists ("institutionally waived enforcement"). It is
  simultaneously the corpus's best gate-passer, so it strengthens the
  enforced-arm numbers while being the study's own counterexample to what
  "enforced" means.
- magento2 sits in the **unenforced** arm although it ships a first-party
  full-graph dependency checker (taxonomy class 1, "owns such a checker but
  does not block").

Both assignments are defensible, but each one flatters the contrast in the
same direction, and no sensitivity of the RQ3 deltas to these assignments is
reported. Secondary practitioner-distrust items in the same vein: wagtail's
pilot-era data was hand-normalized into the corpus (14 normalization entries
in AGGREGATION-NOTES) rather than re-collected under the final schema; and
Study A prevalence (17/30 enforced) is reported as a headline although §10
concedes the not-selected pool "skews toward declared-unenforced," so the 57%
enforcement rate is an artifact of stratification, not an ecosystem estimate.

## 3. Claims exceeding evidence (quoted)

1. "Released module surfaces essentially do not break." (§4) — Contract
   stability was computable on 28 repos using, on roughly half the corpus, a
   defined-constant / exported-symbol proxy for surfaces that were never
   declared public. The evidence supports "tagged releases rarely change the
   measured surface proxy," not the general sentence as written.
2. "the Enforcement Gap ... is not an edge case but the modal condition: 14 of
   the 19 repos with a measurable declared graph show violation rates above
   0.02" (§11) — The 0.02 cut is unstated anywhere as a pre-registered
   criterion; at 0.02 nearly any large repo qualifies. The modal-condition
   language should be tied to a justified threshold or replaced by the
   distribution itself.
3. "This is direct evidence for the paper's composite-gate position: no single
   metric proxies the others." (§4b) — Low Spearman correlations (max |rho| =
   0.42, some pairs at n = 15) are equally consistent with heterogeneous
   operationalizations and measurement noise across seven ecosystems.
   Dissociation of constructs and dissociation of noisy instruments are
   observationally identical here; "direct evidence" overstates.
4. "two independent tool-resolved cross-validations (Spring Modulith's
   Documenter and abp's [DependsOn] graph) matched our scans exactly" (§2) —
   True, but both are small designed references; presenting this as validation
   of the scanning method without stating that limit lets it be read as
   corpus-wide scanner validation, which it is not (see W3).
5. "all metrics are recomputable from SHA + script + pinned tool version, with
   no LLM in the loop" (README) — Contradicted by the same file's disclosure
   that LLM evaluator agents orchestrate measurement and by the ISI protocol.
   Re-execution is LLM-free; production of the recorded judgments was not.
6. "ISI at +0.80 is the flagship" (§5) — A number carried by 18 unverified
   repos cannot be a flagship yet; see W2.

## 4. Feasible fixes without new data collection

All of these use artifacts already in the package.

1. **Close T6 with existing logs.** The ISI snippets, levels, and rationales
   for all 30 repos are already in `data/raw/<repo>/isi-sample.md`. Human
   verification of the remaining 18 is labor on existing artifacts, not new
   data. Report percent agreement + kappa, and re-report the RQ3 ISI delta on
   the verified-only subset as a robustness line. Same for the module-map
   second pass (5 repos, maps already written) and the `make reproduce` run.
2. **Fix the disclosure.** Reconcile the three inconsistent statements: delete
   or qualify "no LLM in the loop"; replace "a 10% sample verified" with the
   actual per-repo `verified_share` design; state explicitly in T7 that
   "scan-verified" means site inspection within the agent-orchestrated
   pipeline, and add a column for human-inspected. This costs a paragraph and
   removes the single most damaging discovery a hostile reviewer can make.
3. **Arm-assignment sensitivity for RQ3.** Recompute Cliff's deltas under (a)
   home-assistant excluded, (b) home-assistant reassigned per its own waiver
   finding, (c) magento2 reassigned, (d) a three-level ordinal
   (none / declared / blocking). All fields are in `study_a.csv`; this is one
   script. If ISI separation survives all four, the flagship claim gets
   dramatically stronger, not weaker.
4. **Symmetric applicability treatment.** Define the CCI applicability subset
   from already-recorded covariates (map coverage, commit activity, module-count
   band), report the CCI contrast on that subset, and run the same style of
   probe on ISI (e.g., delta computed only on verified repos; delta with the
   explicit-interface ecosystems held out). Whatever the outcome, reporting it
   removes the asymmetric-skepticism pattern of W4.
5. **Reframe the prevalence claim.** Report enforcement prevalence on the 51
   gates-passed candidates (screening fields exist for all 51 in
   `data/screening/`) with the 30-repo figure as the stratified subsample.
   This converts a selection artifact into a defensible population statement
   at zero collection cost.
6. **Convergent scanner check on subject repos.** For at least one large
   scan-verified Rails repo and one PHP repo, run an independent resolver on
   the already-pinned working copies and report edge-set agreement with the
   scan. Clones exist under `workdir/`; this is compute, not new sampling.
7. **Tone pass on the six quoted sentences.** Each has a defensible weaker
   form; §11's own "what the data does not support" list shows the authors
   know how to write it.

## Verdict

Major revision of the lab package before the paper session consumes it. The
design genuinely answers C1; the current state of the evidence does not yet.
Items 1-3 above are blocking; 4-7 are strongly recommended.
