# Reviewer 1 check: does the 30-repo study neutralize objection C1?

Role: skeptical methods reviewer (statistics and validity), IEEE Access style.
Documents examined: `analysis/FINDINGS.md`, `analysis/CALIBRATION.md`,
`analysis/SELECTION.md`, `EXPERIMENT_DESIGN.md`, plus the artifact inventory under
`data/`. Objection C1: the six guideline thresholds were presented as "proposed
defaults" but were calibrated on a single author-built reference implementation
that passes every gate by construction.

---

## 1. Verdict on C1: PARTIALLY neutralized

**What genuinely lands.** The circularity component of C1 is addressed by design,
not just by data: pre-registered inclusion criteria and threats
(`EXPERIMENT_DESIGN.md`), blind screening with inclusion decisions dated before any
Study B value existed, calibration on 8 external references with ordering/monotonicity
criteria rather than absolute scores, and a numbered amendment log. The corpus
distributions (FINDINGS §4) put every default in empirical context for the first
time, and the write-up is unusually candid: two defaults confirmed, two reframed,
two revised (T5). A study that reports its own thresholds mostly failing is not
tuning to the references. That candor is the strongest evidence against circularity.

**Why only partially.**

1. The evidence does not *validate* the defaults; it shows most do not travel.
   Complexity concentration <= 3.0 admits 1/30. Contract stability >= 0.9 admits
   28/28 (inert). CCI's pooled enforcement contrast runs in the wrong direction
   (+0.21). Only dependency attraction and API boundary ratio are "confirmed," the
   latter on 15 of 30 repos. C1 said the thresholds lacked empirical grounding;
   the response is "here is the grounding, and it says four of six defaults need
   changing." That converts C1 into an obligation to revise the paper's normative
   claims, not a justification of them. Until the revised thresholds and applicability
   conditions actually appear in the manuscript, C1 stands against the published
   defaults.

2. Three pre-registered reliability obligations are open at write-up time
   (FINDINGS §9): ISI human verification on 18/30 repos, the module-map second-pass
   agreement study, and the reproducibility re-run. The flagship RQ3 result (ISI
   Cliff's delta +0.80) rests on the least-verified instrument in the study. A
   result whose reliability audit is pending cannot close a validity objection.

3. One pre-registered analysis appears to be missing entirely: the D-vs-C ordering
   check ("finalized in Phase 4 against these frozen values,"
   `analysis/CALIBRATION.md`, frozen D medians section; pre-registered in
   `EXPERIMENT_DESIGN.md` calibration contract). Group C medians now exist, but no
   document reports the ordering outcome. An unreported pre-registered check is
   exactly the pattern C1-style reviewers hunt for.

**Verdict: PARTIALLY.** The methodological circularity is broken; the empirical
grounding exists; but the defaults themselves are largely disconfirmed, key
reliability numbers are pending, and one pre-registered check is unreported.

---

## 2. Five weakest points a hostile reviewer will attack

### W1. The flagship effect rides on an unverified, LLM-assisted classifier

ISI is the headline discriminator (pooled Cliff's delta +0.80; within-Rails +0.63;
"no unenforced repo reaches 0.8"). Yet FINDINGS §9 records `verified_share = 0.0`
on 18 of 30 repos, and the human-LLM agreement rate (percent + kappa) promised in
`EXPERIMENT_DESIGN.md` (construct threats, "researcher verifies a 10% sample")
cannot be reported. Worse, the verification is not missing at random with respect
to the result: of the 12 verified repos, the majority (datatracker, discourse,
koel, mastodon, outline, plausible, zulip) sit in the unenforced/control arm, so
the *enforced-arm* ISI values driving the +0.80 delta (backstage 0.90, shopware
0.90, Ghost 0.85 among others) are disproportionately unverified. A reviewer will
say: your strongest number is produced by the instrument with the weakest audit
trail, sampled at up to 20 sites per repo, classified by an LLM.

### W2. The RQ3 contrast is confounded and its most dramatic deltas rest on n = 3

Three compounding problems. (a) Arm-ecosystem confound, admitted in FINDINGS §10:
the enforced arm skews ts-js, controls skew Rails; the mitigation is a 4-vs-4
within-Rails contrast, where the enforced-arm CCI cell is n = 3 (gitlabhq
timeboxed-out). Cliff's delta on 4 vs 4 has a granularity of 1/16; +0.63 means
the distributions overlap at 3 of 16 pairs. No uncertainty statement accompanies
any delta. (b) The API boundary ratio delta of +0.94 is computed on 12 enforced
vs 3 unenforced repos, and violation rate -0.33 on 16 vs 3. Effect sizes on
three observations are anecdotes with a decimal point. (c) Missingness is
correlated with the treatment: api_boundary_ratio is n/c on 15 repos because they
lack a public-surface convention, and repos without such a convention are
overwhelmingly the unenforced ones. The metric is computable almost exactly where
enforcement exists, so the "discrimination" partially measures computability, not
boundary quality. The write-up flags the asymmetry but still prints +0.94 in T4.

### W3. CCI, "the single most important distribution," is rescued post hoc

`EXPERIMENT_DESIGN.md` names CCI the most important distribution testing the 0.2
default. The result: the pooled contrast runs backwards (+0.21, enforced higher),
and 10/29 "admits" include passes the text itself calls vacuous (canvas-lms 10.5%
map coverage, zulip 10.4%, outline 16.9%). The three "applicability conditions"
(active history, covered partition, comparable granularity) are invoked to explain
the reversal, but only O1 predates subject measurement; the coverage and
granularity conditions were articulated after seeing the disconfirming pooled
delta. The headline "10/29 admit" is never recomputed under those conditions, so
the reader cannot tell how many *non-vacuous* passes exist. Meanwhile the per-PR
variant, the pre-registered merge-convention control, has median 0.32, above the
default on the majority of the 20 repos where it is computable, and the sweep is
steepest exactly at the default (pass rate 34% at 0.20 to 62% at 0.256). A hostile
reading: the one pre-registered primary metric failed, and the write-up reframes
rather than reports a failure rate under stated conditions.

### W4. Pre-registration deviations and pending obligations

Four concrete items. (a) The D-vs-C ordering check pre-registered in the
calibration contract is never reported anywhere (see verdict point 3). (b) The
amendment rule states "after any amendment the entire D set re-runs"; Amendment 1
records "Not required" and Amendment 2 re-ran only abp, with a narrative
justification ("no other D repo has bot/service authors") replacing the
pre-registered mechanical rule. (c) The monotonicity check was advertised as a
staged progression but the in-scope test collapsed to a single transition (stage 1
to stage 2), on which one of three metrics failed; "monotonicity across chapters"
verified on one step is a weak calibration. (d) `analysis/SELECTION.md` states
"prevalence claims (Study A) use all 51 gates-passed rows," but FINDINGS §3
reports every prevalence figure on n = 30 (T3, "n = 30"), and the 30 were
stratified to guarantee >= 8 per arm. Consequently "17 of 30 enforce in CI" is a
sampling artifact of the stratification targets, not field prevalence; the
not-selected pool "skews toward declared-unenforced," so the reported adoption
rates are biased upward by construction. Two documents currently disagree about
the denominator of the study's own RQ1.

### W5. The unit of measurement is not comparable across the corpus

Module counts span 5 to 1,355; map coverage spans 10.3% (home-assistant declared
graph) to 94.8%; 21 graphs are hand-scan-verified while 9 are tool-resolved; 15
repos use a surface *proxy* (defined constants / exported symbols) for the API
metrics; module maps for 4 repos are researcher-inferred ("structural") rather
than project-declared. Every distribution in T5/F2/F3 pools these incommensurate
partitions, and the sensitivity verdicts (confirm/reframe/revise) are rendered on
the pooled distributions. Section 7 documents the granularity dependence
(attraction straddles its own default *within one repo*, 0.96 vs 0.78 for
ofbiz-framework depending on the denominator) and then the study confirms that
same attraction default anyway. The module-map agreement study that would bound
this subjectivity (5-repo second pass, percent agreement + kappa) has not been
run. This is the study's most attackable judgment layer, by its own admission
(operating instructions, ground rule 4), and it is exactly the layer with no
quantified reliability.

---

## 3. Claims that exceed the evidence

1. "This is direct evidence for the paper's composite-gate position: no single
   metric proxies the others." (FINDINGS §4b.) Low pairwise Spearman correlations
   (max |rho| = 0.42, and that on n = 15 pairs) are equally consistent with
   measurement noise, heterogeneous operationalizations across seven ecosystems,
   and non-comparable partitions (W5). Dissociation of noisy instruments is not
   direct evidence of dissociated constructs. "Consistent with" is defensible;
   "direct evidence" is not.

2. "The Enforcement Gap ... is not an edge case but the modal condition."
   (FINDINGS §11.) The denominator is 19 repos with a measurable declared graph;
   the 11 without one are excluded, and the corpus was stratified, not sampled.
   "Modal condition" is population language expressly disclaimed two paragraphs
   earlier ("not any wider population").

3. "Enforcement fixes the boundary plane, not the coupling quality behind it."
   (FINDINGS §8, spree/solidus vignette.) That is a causal mechanism claim
   ("fixes") derived from a single fork pair with an acknowledged confound in the
   same sentence (spree's history "dominated by one committer"). The design's own
   conclusion-validity stance ("no generalization language") forbids this phrasing.

4. "Released module surfaces essentially do not break." (FINDINGS §4, contract
   stability note.) Computed on 28 repos via release-tag surface diffs, with
   surface proxies on the repos lacking a public-surface convention; the claim
   generalizes to "released module surfaces" as a class.

---

## 4. One improvement per weakness, feasible without new data collection

- **W1 (ISI verification asymmetry).** Recompute the pooled and within-Rails ISI
  Cliff's deltas on the 12-repo verified subset and report both values side by
  side in T4; if the verified-subset delta holds, the attack loses most force.
  Additionally complete researcher verification of the already-logged
  `data/raw/<repo>/isi-sample.md` snippets for the 18 pending repos: this is
  labor over existing artifacts, not new collection, and it closes obligation 1.

- **W2 (n = 3 deltas, missingness-treatment correlation).** Demote the
  api_boundary_ratio and violation_rate deltas from T4 headline values to
  descriptive text, and add worst/best-case bounds treating each unenforced n/c
  repo as a hypothetical pass (pattern-mixture bounding uses only existing data).
  State the 1/(n1*n2) resolution of every Cliff's delta next to its value.

- **W3 (CCI post-hoc conditions).** Recompute the admits column under the stated
  applicability conditions (coverage above a declared floor, activity gate,
  granularity band) and report both numbers: "10/29 raw, k/m under conditions."
  Promote the per-PR variant to co-primary in the revised threshold prose, since
  it was pre-registered as the merge-convention control and is computable on 20
  repos. All inputs already exist in `data/derived/`.

- **W4 (pre-registration hygiene).** Run and report the D-vs-C ordering check
  from the frozen D medians and the already-measured C values (pure arithmetic on
  existing data); add a numbered deviation note to `analysis/CALIBRATION.md`
  recording why the full D re-run was waived for Amendments 1-2; reconcile the
  Study A denominator by publishing prevalence twice, on the 51 gates-passed rows
  (per `analysis/SELECTION.md`) and on the stratified 30, labeling the 30-repo
  figures as stratification-conditioned. Finish the reproducibility spot-check:
  logs for canvas-lms, keycloak, and wagtail already sit in `data/derived/`, so
  either report that partial run or complete it against pinned SHAs.

- **W5 (incommensurate units).** Re-present every threshold verdict stratified by
  the granularity band and coverage tier already recorded as covariates (module
  count and map coverage are in `data/repos.csv` and the module maps), and flag
  vacuous passes in every admits column. Run the pre-registered 5-repo module-map
  second pass: it re-derives maps from already-cloned pinned SHAs, requiring no
  new repository data.

---

## Bottom line for the response letter

The study is the right instrument aimed at the right objection, with unusually
honest reporting. But as it stands, C1 is answered with "the defaults were indeed
uncalibrated, and here is what calibration against reality does to them." That is
a strong contribution and a weak justification. Close the three open obligations plus
the unreported ordering check, recompute the flagship delta on the verified
subset, fix the RQ1 denominator inconsistency, and delete the four
over-claims, and the partial becomes a near-full neutralization, with the
threshold-revision story as the paper's new centerpiece rather than its exposed
flank.
