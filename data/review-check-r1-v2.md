# Reviewer 1 check, round 2: post-convention package at `data-freeze-v2`

Role: skeptical methods and statistics reviewer, IEEE Access style. Objection under
test (C1): the six guideline thresholds were calibrated on one author-built reference
implementation that passes every gate by construction.

Read in full: `analysis/FINDINGS.md`, `analysis/CALIBRATION.md`, `analysis/SELECTION.md`,
`EXPERIMENT_DESIGN.md`, `analysis/ISI_Classification_Rulebook.md`,
`analysis/ISI-RULEBOOK-PASS.md`, `analysis/isi_reliability.json`,
`scripts/isi_apply_convention.py`, `analysis/EXTENSION-PLAN.md`, `README.md`,
`analysis/REVIEW-CHECK.md`, `data/review-check-r1.md`. Numbers were recomputed from
`data/derived/study_b_long.csv`, `data/derived/summary_stats.json`,
`analysis/isi_rulebook_raw/*.json`, `data/screening/*.json`, and the pre-convention
tables recovered from the parent of commit `460fa88`. Every figure marked
"recomputed" below is this reviewer's arithmetic on those files, not a number the
package reports.

Not examined: the untracked extension outputs that were appearing in the working
tree during this review (see Section 3.4), the figures, and the per-repo source
snippets behind any ISI label.

---

## 1. Is C1 neutralized? PARTIALLY, and less securely than in round 1

**What still lands.** Blind screening, SHA pinning, external calibration on orderings,
a closed n/c vocabulary, and a write-up that reports four of six defaults as needing
reframing or revision. The derived tables are internally consistent: every value in
the FINDINGS distribution table, T4, the within-Rails table, and the arm-reassignment
table reproduced exactly from `study_b_long.csv`. The three mechanical reliability
checks (3/3 reproduction, map kappa 0.94 to 1.00, D-vs-C ordering) are reported and
match their source files.

**Why only partially.**

1. The evidence grounds the defaults by mostly disconfirming them. That part of the
   round-1 verdict is unchanged: C1 closes only when the manuscript adopts revised,
   condition-bound thresholds.
2. The one metric that carries the discrimination story (ISI) had its definition
   changed after all 30 values were known, with both candidate definitions tabulated
   per repository before the choice was made (Section 3.1). The change is not in the
   numbered amendment log.
3. The "author-verified" status that the reliability argument rests on is not
   supported by the raw logs: they describe `verified_share` 1.0 as the evaluator
   agent reading its own sites in context (Section 4, W1). If that reading is right,
   the kappa of 0.847 is machine-versus-machine and the verified-subset delta of
   +1.00 has no human in it.
4. The threshold-placement sentence for ISI ("0.8 marks the upper quartile") is true
   only under the newly adopted convention (Section 3.1).

Round 1 held the partial back on open obligations. Two of those closed. The reason
for the partial now is different and more serious: analytic flexibility on the
headline instrument, and a provenance label that the artifact itself contradicts.

---

## 2. Did the fixes claimed in `analysis/REVIEW-CHECK.md` land?

| # | Claimed fix | Status | Evidence |
|---|---|---|---|
| 1 | Reliability results reported | **Landed** | FINDINGS Section 9; values match `data/derived/map_agreement.json`, `ordering_check.json`, the three reproduce logs. Minor: `map_agreement.json` records 1,356 modules for home-assistant and 8 for mastodon; FINDINGS Section 1 and `data/repos.csv` say 1,355 and 7. |
| 2 | Verified-only ISI delta | **Landed in part** | +1.00 on 5 vs 7 is reported and reproduces. But (a) the caution sentence is stale after the convention: it says the verified enforced five "include four of the seven 0.8-passers"; the tables now give five of eight (all five pass). (b) Round 1 asked for pooled and within-Rails on the verified subset; within-Rails cannot be shown because all four enforced Rails repos are unverified, and the text does not say so. (c) The complementary unverified-only delta is not reported: recomputed +0.53 (12 vs 6), against +1.00 verified. |
| 3 | Arm-assignment sensitivity | **Landed** | All eight perturbed deltas reproduce. Covers ISI, violation rate, Newman Q, CCI only; API boundary ratio and attraction are not perturbed, yet Section 11 claims survival for them too (Section 5, claim 1). |
| 4 | Overreaching sentences softened | **Landed in FINDINGS, not in README** | FINDINGS carries the four softened sentences. `README.md` still has the heading "The metrics measure different things", "No single metric proxies the others", "The corpus shows every dissociation pattern", and "The Enforcement Gap is real and measurable". The construct-independence limit stated in FINDINGS Section 4b is absent from the front page. |
| 5 | Dual-denominator Study A | **Landed** | 45/51 and 28/51 reproduce from `data/screening/*.json`. `analysis/SELECTION.md` still says "prevalence claims (Study A) use all 51 gates-passed rows", which is true for two practices of ten. |
| 6 | Disclosure reconciled; phrasings "gone" | **Landed in README only** | `MEASUREMENT_PLAYBOOK.md` line 82 still prescribes "the researchers verify a 10% sample" and "Report with its sampling CI"; line 17 still says "no LLM in the loop". `EXPERIMENT_DESIGN.md` keeps the 10% text (legitimate as registered text, but the deviation to per-repo full-sample verification is logged nowhere as a deviation). `data/raw/openproject/isi-sample.md`, `data/raw/kibana/isi-sample.md`, and `data/raw/koel/isi-sample.md` still refer to the 10% researcher sample. No ISI sampling CI appears anywhere in FINDINGS. |
| 7 | Standards checklist updated | **Landed** | `docs/STANDARDS-CHECKLIST.md` row reads "partially met". Its limitations list says ISI is "reported with sampling uncertainty"; it is not. |

Round-1 recommendations that REVIEW-CHECK neither claims nor rebuts, and that are
still absent: CCI admits recomputed under the stated applicability conditions; the
resolution 1/(n1 x n2) printed next to each delta; a deviation note in
`analysis/CALIBRATION.md` for the waived group D re-runs; verdicts stratified by
granularity band; the n = 3 deltas demoted out of T4 (they remain in T4, and
violation rate -0.33 is a bolded headline in `README.md`).

The closing note of REVIEW-CHECK says its ISI figures "were refreshed" after the
convention while "the review items above were not re-run". A record of a past review
whose numbers were edited afterwards is no longer a record of that review. The
round-1 text it summarizes quotes +0.80 and +0.63; the summary now says +0.71 and
+0.56.

---

## 3. What changed since that round, and what it costs

History after the round-1 revision (`7e7c49a`, tagged `data-freeze-v1`, 18 Jul):

| Commit | Commit date | Content |
|---|---|---|
| `ad820c0` | 27 Jul | Rulebook written; machine second rating of 604 sites; both conventions tabulated per repo; roster-expansion notes |
| `460fa88` | 18 Nov 18:42:06 | Utility convention applied to 31 samples; all derived tables, figures, FINDINGS, README, REVIEW-CHECK refreshed; tagged `data-freeze-v2` |
| `13a11f6` | 18 Nov 18:42:07 | Extension plan "pre-registered" |

### 3.1 Post-hoc decision A: the utility-function convention

**What it is.** A cross-module call into a domain-free helper is relabeled from
functional to contract. `scripts/isi_apply_convention.py` rewrites the ISI block of
every `metrics.json`.

**Timing relative to the data.** After everything. All 30 values were frozen on
18 Jul. On 27 Jul `analysis/ISI-RULEBOOK-PASS.md` Section 3 printed, for each of 26
repositories, the ISI under each convention side by side. The choice was made with
that table in hand. The prose dates the adoption to 3 Oct; the history contains no
commit between 27 Jul and 18 Nov, so the date is asserted, not evidenced. The
package's own rule (README, reproducibility contract item 6) is that "the git history
of this package is the pre-registration trail".

**It was a three-way choice, and only one arm is reported.** Options: (i) leave the
recorded mix, (ii) apply the lab's originally logged reading uniformly (utility =
functional), (iii) apply the book reading uniformly. The per-repo logs written at
measurement time state reading (ii) explicitly (`data/raw/vendure/isi-sample.md`:
"functional (conservative; deflates ISI rather than inflating it)"). The package
chose (iii) and reports nothing for (ii). Recomputed from the first-pass labels:

| Quantity | (i) recorded, v1 | (ii) uniform conservative | (iii) adopted, v2 |
|---|---|---|---|
| Pooled Cliff's delta (17 vs 13) | +0.80 | +0.71 | +0.71 |
| Corpus median | 0.425 | 0.375 | 0.475 |
| Enforced / unenforced median | 0.65 / 0.25 | 0.55 / 0.25 | 0.70 / 0.40 |
| Third quartile | 0.69 | 0.63 | 0.81 |
| Repos passing 0.8 | 7 of 30 | 5 of 30 | 8 of 30 |
| Enforced-arm pass share | 41% | 29% | 47% |
| Within-Rails delta (4 vs 4) | +0.63 | +0.38 | +0.56 |
| Verified-only delta (5 vs 7) | +1.00 | +0.83 | +1.00 |
| Unverified-only delta (12 vs 6) | +0.76 | +0.65 | +0.53 |
| kibana / spree / backstage | 0.85 / 0.70 / 0.90 | 0.30 / 0.20 / 0.65 | 0.85 / 0.70 / 0.90 |

Readings:

- To the package's credit, the pooled delta is the same under either uniform
  convention (+0.71), and the adopted one lowered the headline from +0.80. The
  discrimination claim is not manufactured by the choice.
- The threshold-placement claim is. T5 justifies "reframe (aspirational)" with "the
  corpus third quartile is 0.81, so 0.8 marks the upper quartile of current
  practice". Under the reading the lab logged at measurement time the third quartile
  is 0.63 and five repositories pass. The adopted convention is the only one of the
  three under which the paper's default coincides with a quartile.
- The direction is one-sided by construction: 20 values rose, none fell. A definition
  change that can only raise the metric whose threshold is under review needs a
  stronger justification than a page citation.
- The stated selection criterion is outcome-based. Rulebook Section 4 defends the
  choice because it "moves the frozen values least (largest shift 0.37 vs 0.60)".
  Choosing a measurement definition by its effect on the results is the practice a
  pre-registration exists to prevent. The 0.37 is also wrong against the applied
  data: FINDINGS and the tables give 0.30 (vendure) as the largest shift; 0.37 is
  ofbiz-framework on a 15-site denominator that the script does not use (it uses 20,
  giving 0.30 to 0.50).
- The fork-pair vignette is a convention artifact. spree 0.70 vs solidus 0.10
  ("diverging coupling quality") is 0.20 vs 0.10 under the logged reading; spree has
  10 utility sites of 20. Both repositories are unverified.

**Process defects in how it was applied.**

- Not a numbered amendment. `analysis/CALIBRATION.md` logs two amendments;
  FINDINGS Section 10 still says "Two calibration amendments were made, both before
  subject measurement". This is a third instrument change, made after subject
  measurement, outside the log.
- The registered amendment rule ("after any amendment the entire D set re-runs")
  was not followed: the script covers 30 corpus repos plus abp. The other seven
  group D references keep pre-convention ISI values in the calibration table.
- The utility flag is the second rater's. `utility_case` comes from the machine
  rulebook pass. 76 sites carry it (45 enforced-arm, 31 unenforced-arm); 34 labels
  were flipped to contract. The published values are now a blend of first-pass
  labels and second-rater judgments, so the two ratings are no longer independent
  and the kappa in Section 9 describes labels that no longer produce the published
  ISI. Of the 23 disagreements in the "verified" block, 17 were utility sites: the
  convention resolved most of the measured disagreement by adopting the second
  rater's side.
- Labels on "verified" repositories were overwritten without re-verification, and
  `verified_share` stays 1.0. vendure is the clearest case: six of its seven
  functional labels flipped, it moved 0.65 to 0.95, it is now the highest ISI in
  the corpus, and its per-repo kappa is 0.18, the lowest of the 31.
- Two riders travel with the convention: ofbiz-framework's five "implementation"
  labels are mapped to intrusive (and were excluded from the kappa, which reports
  agreement 1.00 on 15 sites while the raw file records 4 disagreements on 20), and
  one discourse site is dropped from the denominator.

### 3.2 Post-hoc decision B: reliability claimed by transfer

FINDINGS Section 9 and the pass report argue that because the same classifier ran on
all 31 samples, the kappa on the 12 "transfers" to the pending 19. The second rater
saw only the Site, Pair, and Evidence columns. The Evidence column is the first
rater's own description of the site. Agreement therefore measures whether two
machine passes map the same description to the same label. It says nothing about
whether the description is faithful to the code, which is where a classification
error would originate. The extension plan concedes this indirectly: E4 promises
briefs "from the full source context".

### 3.3 Post-hoc decision C: the freeze was reopened

`data-freeze-v1` was superseded by `data-freeze-v2` on the commit that changed 20
values. FINDINGS still opens with "Status: filled at Phase 5, before data freeze".
A freeze that moves when a definition changes is a version label.

### 3.4 Post-hoc decision D: the extension "pre-registration"

The plan was committed one second after the convention commit. At review time both
commits were local only (the tracked remote branch sat at `ad820c0`), and within
eight minutes the working tree held untracked extension outputs: held-out graph and
CCI files (odoo, sentry, twenty, metabase), syntax-tree cross-check JSON for two
ecosystems, and extended ISI draws for ten repositories. The ordering "plan, then
measurement" may well be true, but it is attested only by an unpushed local commit
whose timestamp the committer controls. A hostile reviewer will not accept that as
registration.

### 3.5 Stale text left by the refresh

See Section 6. The refresh updated tables but not every sentence that depended on
them, and missed the correlation headline on the front page.

---

## 4. The five weakest points now

### W1. "Author-verified" is contradicted by the artifact

FINDINGS Section 9 says researcher verification is complete on 12 repos and calls
the 239-site block "a genuine inter-rater comparison". The raw logs committed at
measurement time (18 Jul, batch commits) say otherwise:

- `data/raw/vendure/isi-sample.md`: "First pass by the evaluator agent ...
  verified_share 1.0 (all 20 sites read in context, not classified from the
  specifier alone)".
- `data/raw/mastodon/isi-sample.md`: "verified_share = 1.0 (all 20 read in context
  by the evaluator)".
- `data/raw/home-assistant/isi-sample.md`: inspected in source context
  "(verified_share 1.0); researcher spot-verification per playbook §4 happens at
  FINDINGS time".
- `data/raw/kibana/isi-sample.md` and `data/raw/koel/isi-sample.md` describe the
  researcher sample as pending, while both carry `verified_share` 1.0.

On this evidence the field was set by the measuring agent to mean "I read the site
in context", in the same commits that produced the values. No file records a human
pass over the 12. If so: kappa 0.847 is agreement between two machine passes; the
verified-only delta of +1.00 (5 vs 7, step 1/35) contains no human judgment; and the
"12 verified, 18 pending" split is an artifact of which agents wrote that phrase.
All ISI evidence is then unverified, not 18 of 30. If a human pass did happen, the
package must show where.

### W2. Analytic flexibility on the headline metric

Section 3.1. A definition change after unblinding, chosen from a per-repo table of
consequences, outside the amendment log, justified by its effect on values, applied
through the second rater's flags, with the unchosen uniform alternative unreported.
It moves the threshold-placement evidence in the paper's favor (5 passers to 8,
third quartile 0.63 to 0.81).

### W3. The ISI contrast is small, confounded, and noisy at the threshold

- Ecosystem: the enforced arm is 6 ts-js of 17; the unenforced arm 2 of 13. Five of
  the eight 0.8-passers are ts-js; none is Rails or JVM. Recomputed with ts-js
  removed: +0.51 (11 vs 11).
- Within-Rails is 4 vs 4, resolution 1/16, all four enforced repos unverified, and
  +0.56 becomes +0.38 under the logged convention.
- Verified and unverified subsets disagree: +1.00 vs +0.53.
- The lowest enforced value (solidus 0.10) ties the second-lowest in the corpus,
  and home-assistant (0.90, enforced) is the repository the write-up itself says has
  89.7% of edges waived.
- Sampling: 20 sites per repo, so each ISI moves in steps of 0.05 and a binomial
  95% interval at 0.70 is roughly 0.46 to 0.88. Every value from 0.65 to 0.95 is
  compatible with either side of 0.8. The registered "Report with its sampling CI"
  was never done.
- Raters were not blind to repository identity or enforcement status.

### W4. Missingness tracks the treatment, and "enforced" does not mean bounded

- API boundary ratio: 12 enforced vs 3 unenforced; no Rails repo is computable in
  either arm. Violation rate: 16 vs 3. Both deltas (+0.94, -0.33) remain in T4 and
  the README headline.
- Seven of the 16 enforced repos with a declared graph have violation rates above
  0.40 (elasticsearch 0.42, spree 0.44, solidus 0.58, sylius 0.60, shopware 0.75,
  OrchardCore 0.85, home-assistant 0.90). The binary arm label lumps six mechanism
  classes; "blocking CI check" is compatible with most actual edges being
  undeclared. The arm variable is a weak proxy for the construct the guidelines
  care about.
- ISI is called a "boundary-plane metric" in Sections 5 and 11 and "coupling
  quality" behind the boundary plane in Section 8. The construct label shifts with
  the argument.

### W5. Change-plane evidence is negative and still framed as conditional

CCI, registered as "the single most important distribution", passes 4 of 16
enforced and 6 of 13 unenforced at the default; pooled delta +0.21 in the wrong
direction; per-PR median 0.32. Two of the three applicability conditions were
written after the reversal was seen, and the admits column has still not been
recomputed under them. Contract stability is inert (28/28). Complexity
concentration admits 1/30. Calibration itself remains thin: one in-scope
monotonicity transition, three of four architecture self-tests not executed, and
the D-vs-C instability margin is 0.023.

---

## 5. Claims that exceed their evidence

1. `analysis/FINDINGS.md` Section 11: "boundary-plane metrics (ISI, API boundary
   ratio, violation rate, attraction) separate repos with blocking enforcement from
   repos without it, and the separation survives the within-Rails control, the two
   arm-reassignment perturbations, and restriction to the verified ISI subset."
   Within-Rails has zero computable API-boundary repos and a 3 vs 1 violation-rate
   cell; the perturbation table omits API boundary ratio and attraction; the
   verified subset exists for ISI only. The sentence is true for ISI alone.
2. `analysis/FINDINGS.md` Section 9: "this block is a genuine inter-rater
   comparison". See W1 and Section 3.2.
3. `analysis/FINDINGS.md` Section 9: "which is what lets reliability measured on
   the verified subset transfer to the pending one". Same classifier is a reason to
   expect similar label-given-description behavior, not similar validity.
4. `analysis/FINDINGS.md` Section 6 (T5): "0.8 marks the upper quartile of current
   practice". Convention-dependent (third quartile 0.63 to 0.81), on 30 stratified
   repos with 20-site samples.
5. `analysis/FINDINGS.md` Section 4: forem, mastodon, and outline score "the three
   lowest values in the corpus". False in the tables (Section 6, item 3).
6. `README.md`: "**Every number here is reproducible**". ISI values depend on
   machine classifications that re-execution does not regenerate; the README's own
   AI section says so.
7. `README.md`: "The metrics measure different things". FINDINGS Section 4b
   explicitly declines this inference.
8. `README.md`: "The separations survive arm-reassignment sensitivity checks",
   stated after listing violation rate, which FINDINGS calls direction-only on 2 to
   4 repos.
9. `analysis/ISI_Classification_Rulebook.md` Section 4: the convention "moves the
   frozen values least". Not a validity argument, and the number is wrong.
10. `analysis/EXTENSION-PLAN.md`: "Why it is a clean out-of-sample test." The 21
    were rejected by judgment-based tie-breaks (`analysis/SELECTION.md`), not at
    random, and the same instrument, agents, and convention are reused.

---

## 6. Numbers that do not match the derived tables

| # | File | States | Derived tables give |
|---|---|---|---|
| 1 | `README.md` (finding 4) | largest pairwise Spearman "**0.42**" | 0.5327 (ISI vs API boundary ratio, `summary_stats.json`); 0.4177 was the pre-convention value. FINDINGS says 0.53. `PAPER_INTEGRATION.md` also still carries 0.42. |
| 2 | `analysis/FINDINGS.md` Section 5 | verified enforced five "include four of the seven 0.8-passers" | five of eight (`study_b_long.csv`; Section 4 of the same file lists eight) |
| 3 | `analysis/FINDINGS.md` Section 4 | forem 0.05, mastodon 0.10, outline 0.20 are "the three lowest values in the corpus" | lowest five: forem 0.05, mastodon 0.10, solidus 0.10, zulip 0.15, outline 0.20 |
| 4 | `README.md` (finding 1) | "14 carry actual dependencies beyond their declarations" | 17 of 19 have a nonzero violation rate; 14 is the count above the 0.02 reporting cut (magento2 sits at 0.021) |
| 5 | `analysis/ISI_Classification_Rulebook.md` Section 4 | largest shift 0.37 | 0.30 (vendure 0.65 to 0.95) |
| 6 | `analysis/FINDINGS.md` T7 | 9 tool-resolved, 21 scan-verified | `metrics.json` files: 8 tool-resolved, 21 scan-verified, 1 missing (wagtail has no `graph_precision`) |
| 7 | `analysis/EXTENSION-PLAN.md` E2 | 20 scan-verified repos (8+4+4+3+1) | 21; the dotnet repository (OrchardCore) is silently dropped from scope |
| 8 | `analysis/FINDINGS.md` Section 9 | 42 adjudication sites across "those 19", listed as 18 | 19 includes the calibration repo abp; and 20 of the 42 are utility sites the same paragraph says "drop out", so the live count is not stated |
| 9 | `analysis/ISI-RULEBOOK-PASS.md` Section 2 | "ISI recorded is the value currently in metrics.json" | no longer true for 20 repos after `460fa88`; the report was not regenerated |
| 10 | `README.md` corpus table | home-assistant row links to the OrchardCore card, map, and raw directory | wrong evidence links for a flagship row |

Everything else spot-checked in FINDINGS Sections 1, 3 to 7, and 11 and the README
threshold table matched.

---

## 7. Fixes without new data, what new data would settle, and the extension plan

| Weakness | Fix feasible now | New data that would settle it |
|---|---|---|
| W1 provenance of "verified" | State in FINDINGS exactly who verified what and when. If no human pass exists, rename the field's meaning ("agent in-context read"), withdraw "author-verified" and "genuine inter-rater", and report all ISI as machine-classified. | A human rating of a random sample of sites (stratified by arm, rater blind to arm and to machine labels), from source code, with human-vs-machine kappa. |
| W2 convention | Log it as Amendment 3 with date and rationale; re-run all eight D references; report every ISI statistic under both uniform conventions side by side (the table in Section 3.1 is computable from committed files); delete the "moves the values least" rationale; restate T5 without the quartile coincidence. | Human adjudication of the 76 utility-flagged sites: is each one in fact domain-free? |
| W3 confound and noise | Print the ts-js-excluded delta (+0.51), the unverified-only delta (+0.53), the resolution of each delta, and a binomial interval per ISI value; mark every repo whose interval spans 0.8. | Larger per-repo samples and more unenforced ts-js and enforced Rails or JVM repositories. |
| W4 missingness and arm validity | Move API boundary ratio and violation rate out of T4 and the README headline into direction-only prose; add best and worst case bounds over the n/c repos; replace the binary arm with the six-class taxonomy as an ordinal covariate, at least descriptively; fix the Section 11 sentence. | More unenforced repositories with a declared graph or a public-surface convention. |
| W5 CCI | Recompute admits under the three stated conditions and print "10/29 raw, k/m conditioned"; say plainly that the default did not discriminate. | Held-out CCI with the conditions fixed in advance. |
| Stale numbers | Correct the ten items in Section 6; regenerate the pass report; fix the FINDINGS status line. | None needed. |

**Does the extension plan aim at the right weaknesses?** Partly.

- **E1 (21 held-out)** is the right idea and the most valuable item: it can enlarge
  the n = 3 cells and test sign stability. Limits: the set is a judgment-rejected
  remainder, heavy in giants (1,696, 611, 468 modules) and PHP, with only two Rails
  repos, both controls, so it cannot replicate the within-Rails contrast; arms are
  11 vs 10, which reproduces from the screening rows. Predictions are sign-only,
  which chance satisfies half the time per metric; no prediction is registered for
  threshold pass shares, which is what C1 is about; CCI has no prediction at all.
  ISI there is unverified machine output under the contested convention, with no
  commitment to report both conventions. It does not address W1 or W2.
- **E2 (syntax-tree cross-check)** addresses graph-extraction validity, which was
  not among the five weakest points. Useful, lower priority, and its scope count is
  off by one.
- **E3 (ISI at 80 sites)** addresses sampling noise (part of W3) on 10 repos. It
  does not address classification validity; the added ratings are again unverified.
- **E4** explicitly changes no label and no `verified_share`. The one obligation
  both earlier reviews called decisive, human verification of ISI, is not in the
  plan, and W1 suggests it is larger than the package says.
- Registration quality: push and tag the plan commit before any further extension
  output is produced or read, and record in the Deviations section that measurement
  began within minutes of the commit.

**Bottom line.** The corpus study still answers C1 in the right way and the tables
are clean. But since round 1 the package changed the definition of its headline
metric after seeing the data, and its claim of human verification does not survive a
reading of its own raw logs. Until a human rating exists and both conventions are
reported, every ISI-based statement, including the +0.71, is machine-classified
evidence under a post-hoc definition, and C1 stays partially neutralized.
