# R4 Adversarial Review Check, Round 2: Practitioner Relevance, Adoption Cost, Disclosure Honesty

Stance: skeptical IEEE Access reviewer with a practitioner-relevance focus. Read in
full: `README.md`, `analysis/FINDINGS.md`, `docs/STANDARDS-CHECKLIST.md`,
`docs/HOWTO-REPLICATE.md`, `data/derived/AGGREGATION-NOTES.md`,
`analysis/ISI_Classification_Rulebook.md`, `analysis/ISI-ADJUDICATION-CHECKLIST.md`,
`analysis/EXTENSION-PLAN.md`, `analysis/REVIEW-CHECK.md`. Spot-checked end to end:
openproject, home-assistant, vendure. Headline deltas, the arm-reassignment table,
the verified-subset delta, the within-Rails table, and the 51-row denominators were
recomputed from `data/derived/study_b_long.csv` and `data/screening/*.json` and match
the write-up (one rounding difference: within-Rails newman_q recomputes to +0.12,
the table prints +0.13).

Not checked: no commands were re-executed against clones; figures were not
regenerated; the 21 unselected screening rows and group D raw data were not audited.

## 1. Is the original objection neutralized?

**Partially, and less than the previous round concluded.** The design still answers
the objection: 30 pinned repositories, distributions with the defaults marked, and a
verdict table in which four of six defaults fail to travel. The arithmetic from raw
files to derived tables to the write-up is sound wherever it was recomputed.

Two findings from this round pull the verdict down:

1. Two of the three reliability results that were reported as closed do not hold
   on inspection of their own evidence files (reproduction logs, and the meaning of
   `verified_share`; see Sections 2 and 3).
2. The one metric that discriminates (ISI) had its definition changed after the
   data were seen, the change was applied through per-site flags produced by an LLM
   second rater, and the result is still called frozen.

The objection "thresholds rest on one author-built baseline" is now closer to
"thresholds are tested against 30 systems measured by one LLM-agent pipeline whose
human verification layer is not evidenced in the package." That is progress, but it
is not closure.

## 2. Did the fixes claimed in `analysis/REVIEW-CHECK.md` land?

| # | Claimed fix | Landed? |
|---|---|---|
| 1a | Reproduce spot-check, 3/3 byte-identical | **No, in substance.** Text landed; evidence contradicts it (below). |
| 1b | Module-map second pass, kappa 0.94-1.00 | Text landed. The second pass is the same stack-expert LLM evaluator re-run, not an independent or human rater. |
| 1c | D-vs-C ordering check | Landed. `data/derived/ordering_check.json` matches. |
| 2 | Verified-only ISI delta (+1.00) | Number landed and recomputes. Its premise (author verification of the 12) is not supported; one sentence is stale (below). |
| 3 | Arm-assignment sensitivity | Landed. All eight perturbed deltas recompute exactly. Variants (a) exclusion and (d) three-level ordinal from the earlier review were not run. |
| 4 | Overreaching sentences softened | Landed in `analysis/FINDINGS.md`. `README.md` was not brought along (Section 5). |
| 5 | Dual-denominator Study A | Landed. 45/51 and 28/51 recompute from `data/screening/`. |
| 6 | Disclosure reconciled | **Partially.** README wording changed, but the new wording asserts things the package does not show (Section 3). "10% sample" survives in `MEASUREMENT_PLAYBOOK.md` and `EXPERIMENT_DESIGN.md` with no logged deviation. |
| 7 | Standards checklist updated | Landed, but the row is titled "Human judgments checked for reliability" and every check it cites is LLM against LLM. |

**Fix 1a detail.** `scripts/reproduce.sh` runs `data/raw/<repo>/commands.sh` and then
diffs `data/raw/<repo>/metrics.json` against a snapshot. None of the three replayed
`commands.sh` files writes `metrics.json` (it is assembled by the evaluator agent),
so the diff compares the committed file with itself and cannot fail. The logs show
the replays themselves broke:

- All three logs open with `fatal: destination path 'workdir/<repo>' already exists`,
  so the run was not a fresh clone in a clean environment.
- `data/derived/reproduce-canvas-lms.log`: `fatal: cannot change to
  'workdir/canvas-lms'`, a `FileNotFoundError` on `data/module-maps/canvas-lms.json`,
  failed redirects for `graph.json` and both CCI outputs, a second traceback.
  21 error lines.
- `data/derived/reproduce-keycloak.log`: 42 error lines, including
  `cd: workdir/keycloak: No such file or directory` and `rg: command not found`.
- `data/derived/reproduce-wagtail.log`: 19 error lines, repeated `rg: command not found`.

Each log nevertheless ends in `REPRODUCED`. The README badge, the Reliability
record row, FINDINGS Section 9, and the standards checklist all cite this as
demonstrated byte-identical regeneration. It demonstrates nothing.

**Fix 2 detail.** FINDINGS Section 5 still says the verified enforced five "include
four of the seven 0.8-passers." After the convention change there are eight passers
and the five include five of them (vendure moved from 0.65 to 0.95).

## 3. Is the AI-assistance disclosure accurate and complete?

No. It is more candid than before about orchestration, and wrong about verification.

**3a. "Author verification complete on 12 of 30" is not supported by the package.**
`verified_share: 1.0` was written into each of the 12 `metrics.json` files in the
same commit that first added the measurement (the automated measurement batches);
no later commit sets it. The sample logs for those repositories say who did the
reading:

- `data/raw/vendure/isi-sample.md`: "First pass by the evaluator agent reading each
  site's code; ... verified_share 1.0 (all 20 sites read in context...)".
- `data/raw/mastodon/isi-sample.md`: "verified_share = 1.0 (all 20 read in context by
  the evaluator)".
- `data/raw/home-assistant/isi-sample.md`: "researcher spot-verification per playbook
  §4 happens at FINDINGS time".
- `data/raw/kibana/isi-sample.md`: "researcher verification of a 10% subsample
  happens at the FINDINGS stage".
- `data/raw/koel/isi-sample.md`: "researcher verification sample pending" (its
  `verified_share` is 1.0).
- `data/raw/datatracker/isi-sample.md`: "verified line-by-line against the pinned
  tree by the evaluator".

The 12 versus 18 split therefore tracks how different evaluator agents filled one
field, not which samples a person signed off. A second sign that no human pass
caught much: the 12 include kibana (11 utility sites labeled contract) and vendure
(6 utility sites labeled functional), both at 1.0 under opposite conventions.

Sentences that overstate, as a result:

- `README.md`: "Author verification is per-repo and full-sample: complete on 12 of
  30 repos, pending on 18".
- `analysis/FINDINGS.md` Section 9: "Researcher verification is complete on 12 of 30
  repos (recorded `verified_share` 1.0 ...)".
- `analysis/FINDINGS.md` Section 9: "On the 12 verified repos the first-pass column
  is the author-verified label, so this block is a genuine inter-rater comparison".
  On the evidence it is one LLM pass compared with another. Kappa 0.847 measures
  classifier consistency, and the pre-registered human-LLM agreement is still
  unreported.
- `analysis/FINDINGS.md` Section 5: "The verified-subset delta says the separation
  is not an artifact of unverified classifications alone".

If a human sign-off did happen, the package needs a dated record of it per
repository. Without one these sentences must go.

**3b. The second rating is described as reliability-only; it changed the data.**
`docs/STANDARDS-CHECKLIST.md`: "an LLM second rating of all 604 ISI sites was run for
reliability only ... substitutes for no author judgment". `scripts/isi_apply_convention.py`
reads the second rater's per-site `utility_case` flag from `analysis/isi_rulebook_raw/`
and relabels those sites as contract. That moved 76 sites and 20 of 31 recorded ISI
values, including values on the 12 repositories labeled verified. The README AI
section does not mention the second rating, the rulebook, or the convention script.

**3c. "Blind" and "independent" are asserted, not demonstrable.** No script strips
the Level column before the second rating; the raw outputs carry `first_pass` next
to `rulebook`; the second rater read the first rater's Evidence text, not the source.
The rulebook itself opens with a pipeline artifact ("the 7-reader notes payload was
not delivered (template variable came through empty)"), which says it too is
agent-written; that is undisclosed.

**3d. "Every recorded metric value originates from an executed command" is false as
written** (`README.md`). ISI values come from classification, then from a script
that appears in no `commands.sh`. `metrics.json` is hand-assembled by the agent.
`data/raw/home-assistant/commands.sh` records steps as "Generator inline (session
log)" and "inline python" with no persisted code. 30 of 67 `commands.sh` files
contain such inline or one-liner notes.

**3e. Understated scope.** The README says agents "orchestrated the measurement and
wrote the per-repo extraction code." They also made the screening decisions, the
module maps (the second passes name the evaluator agent), the Study A adoption
facts, the declared-graph definitions, and the per-repo verdicts. FINDINGS Section 9
calls structural maps "the researcher-inferred method." The git history places
protocol baseline, calibration, 59 screenings, 30 measurements, and the write-up
inside about 34 hours; "the git history ... is the pre-registration trail"
(`README.md`) should be read with that in mind.

## 4. The five things a practitioner or hostile reviewer would distrust most

**D1. The reproduction claim is void and the verification claim is unevidenced**
(Sections 2 and 3a). These were the two fixes that moved the last verdict toward
"neutralized." A hostile reviewer who opens one log will stop trusting every other
"closed" label.

**D2. ISI is a definition, not a measurement, at the top of the distribution.**
Under the convention the lab originally logged, kibana reads 0.25 and spree 0.10;
under the adopted one, 0.85 and 0.70 (`analysis/ISI-RULEBOOK-PASS.md` Section 3b).
vendure's 0.95 is 19 of 20 sites, 17 of them imports from one shared `common`
package of types and helpers. The convention was chosen after both outcomes were
tabulated, 20 values rose and none fell, and the rulebook cites "moves the frozen
values least" as a reason. The delta fell (+0.80 to +0.71), which is to the authors'
credit, but a practitioner asked to hit "ISI >= 0.8" is being asked to hit a number
that swings 0.6 on whether a call to a string helper counts.

**D3. Per-repo operationalization varies in ways that move the headline numbers.**
- Declared graph: canvas-lms counts host-to-gem Gemfile entries as declared (49
  edges); openproject has the same construct (`Gemfile.modules`, 30 path gems) and
  it is not counted, so 17 core-to-module edges become violations.
- Violation rate includes edges the mechanism cannot express: 30 of openproject's
  74 are plugin-to-host; 13 of canvas-lms's 19 are gem-to-host; all 4,022 of
  home-assistant's are tool-sanctioned.
- Dependency attraction: home-assistant excludes the residual core ("1,355
  named->core edges would otherwise dominate"), openproject and canvas-lms include
  it. home-assistant passes 0.8 only because of that choice.
- Complexity concentration: home-assistant's 2.80, the single pass in the corpus,
  is a ratio over a 20-module sample; other repositories use all modules.
Each choice is logged per repo, which is good practice, and each was made by an
agent without a cross-repo consistency rule.

**D4. The only fully mechanical longitudinal metric points the wrong way, and the
favorable metric gets no symmetric scrutiny.** CCI is +0.21 pooled and adverse in
all three assignment variants. Three applicability conditions were found for it
after the fact. No equivalent probe was run on ISI (for example, holding out
repositories whose shared-types package dominates the sample frame, or the
ecosystems with explicit interface files). Raised last round, still open.

**D5. Small cells and a two-day agent pipeline behind confident verdicts.** API
boundary ratio and violation rate rest on 3 unenforced repositories. Module-map
kappa of 0.99 on mastodon coexists with 8 modules in one pass and 17 in the other,
because agreement is scored after best-overlap matching; Section 7 of FINDINGS says
the thresholds are granularity-bound, so that difference matters and the kappa
hides it. Only two structural maps were re-derived; the three explicit-config ones
agree trivially.

## 5. Claims exceeding evidence

1. `README.md`: "**Every number here is reproducible** ... byte-identical
   regeneration demonstrated on a random spot-check." Not demonstrated (Section 2).
2. `analysis/FINDINGS.md` Section 9: "re-cloned at their pinned SHAs and re-measured
   ... in a clean environment." The logs show an existing clone and failed commands.
3. `analysis/FINDINGS.md` Section 8: "violation rate 0.925, every edge
   site-inspected". `data/raw/openproject/commands.sh` says "every site of every
   edge with <= 3 sites read in source": 30 of 80 edges.
4. `README.md`: "74 of 80 real edges undeclared" as the Enforcement Gap flagship,
   with no mention that 30 cannot be declared by the mechanism
   (`data/module-maps/openproject.md` states it; the headline drops it).
5. `README.md`: "The largest pairwise Spearman correlation among the threshold
   metrics is **0.42**." `data/derived/summary_stats.json` and FINDINGS say 0.53.
6. `README.md`: "14 carry actual dependencies beyond their declarations." 17 of 19
   have a nonzero rate; 14 is the count above the 0.02 reporting cut, which the
   README does not state.
7. `analysis/FINDINGS.md` Section 6: Dependency attraction "**confirm**". The metric's
   denominator and residual handling differ across repositories (D3); a threshold
   cannot be confirmed on a quantity that is not the same quantity in each row.
8. `analysis/FINDINGS.md` Section 4: "Only home-assistant (2.80) passes 3.0", with
   no sampled-ratio caveat.
9. `analysis/FINDINGS.md` Section 9: "kappa 0.847 is almost-perfect on the
   Landis-Koch bands". Computed before the convention change against labels since
   rewritten, between two LLM passes; per-repo values in the same block run from
   0.18 (vendure) and 0.47 (home-assistant) to 1.00.
10. `analysis/FINDINGS.md` Section 9: "reduces it to 42 sites across those 19
    repositories". `analysis/ISI-ADJUDICATION-CHECKLIST.md` says 26 (17 that can move
    a value, 9 that cannot). The checklist row in `docs/STANDARDS-CHECKLIST.md`
    repeats 42. "19" includes a calibration reference outside the corpus.
11. `README.md` badge and prose: "data frozen v2". The freeze tag was moved onto a
    commit that rewrote 31 `metrics.json` files; `analysis/EXTENSION-PLAN.md` then
    describes the corpus as unchanged. A freeze that is re-cut after a definition
    change needs to be called a second analysis, not a freeze.
12. `analysis/FINDINGS.md` Section 2: the two tool-resolved cross-validations
    "matched our scans exactly", still without the limit that both are small
    designed references. Flagged last round, unchanged.

Also broken: the home-assistant row of the README corpus table links to the
OrchardCore card, map, and raw directory. `data/raw/openproject/metrics.json` carries
a stale `isi_breakdown` (5/9/6/0) beside the new `isi.levels` (8/9/3/0); the
home-assistant `rationale` still says ISI 0.85.

## 6. Could a team apply the revised thresholds from FINDINGS alone?

No. Each verdict says what is wrong with the default and stops short of what to do.

| Default | Verdict | Missing to act on it |
|---|---|---|
| Dependency attraction <= 0.8 | confirm, granularity caveat | Whether the host or residual core counts as a module; which denominator (ofbiz reads 0.96 or 0.78); the module-count band where 0.8 applies; what a plugin-host design, which sits near 1.0 by construction, should do. |
| API boundary ratio >= 0.95 | confirm where computable | What counts as a public-surface convention per ecosystem; what the 15 teams without one should adopt first; any cost estimate. Rests on 3 unenforced repositories. |
| CCI <= 0.2 | reframe with conditions | Numeric cut-offs for "covered partition", "active history", and "comparable granularity"; which window; what to do under squash merges; a replacement value. As stated, a team cannot tell whether its CCI is applicable. |
| ISI >= 0.8 | reframe as aspirational | A classification procedure a team can run without the authors' agents; the settled utility rule in the paper, not only in the rulebook; a sampling frame (site-weighted sampling lets one shared package dominate); a sample size (20 sites gives steps of 0.05 and a wide interval); an entry value stated as a number, not "at the observed median". |
| Complexity concentration <= 3.0 | revise | Any revised value or band; whether to compute with or without the residual (openproject reads 19.2 or 4.9); whether the metric should be dropped at repository scale. |
| Contract stability >= 0.9 | revise upward or reframe | The new value (the text points near 0.99 without committing); the surface definition where no public convention exists; the release-pair rule. |

Across all six: no adoption cost (the `measurement_minutes` fields are agent
self-reports of 70 to 150 minutes per repository and are not offered as cost data),
no tooling a team could install, and the composite gate's pass rule is not restated
under the revised values. Only home-assistant passes most gates and the write-up
itself classes it as institutionally waived, which leaves no positive exemplar.

## 7. End-to-end spot-checks

**openproject (claim: violation rate 0.925, 74 of 80; attraction 0.968; 19-module
cycle; CCI 0.10; contract stability 0.993; coverage 39.8%).** FINDINGS to
`study_b_long.csv` to `metrics.json` to `graph-metrics.json` to `commands.sh`: every
number matches. The chain holds numerically. It does not hold semantically: "every
edge site-inspected" is contradicted by the command log (weak edges only); 30 of 74
violations are plugin-to-host edges no gemspec can declare; the declared graph is
defined more narrowly than for canvas-lms. Excluding undeclarable edges gives 44 of
50 (0.88); also counting the host Gemfile as canvas-lms does gives 27 of 50 (0.54).
The scan left 32,536 references unresolved against 31,094 resolved. The ISI sample
has no runnable command (the log points to a sampler block in a Markdown header)
and `isi.seed` is null.

**home-assistant (claim: CCI 0.093, ISI 0.90, attraction 0.568, contract stability
0.998, complexity concentration 2.80, 4,022 of 4,484 edges, 70-integration cycle).**
All values match through to `metrics.json` and the result comments in `commands.sh`.
Breaks: ISI in `commands.sh` is 0.85 (the 0.90 comes from the convention script,
recorded nowhere in the command log); the CCI map generator and the contract
stability computation are "inline", not persisted; attraction excludes the kernel;
complexity concentration and contract stability are on a 20-module sample with a
stated upward bias. The README links for this repository point at another one.

**vendure (claim: ISI 0.95, largest convention shift from 0.65; acyclic; zero
violations).** Derived table, `metrics.json`, and the convention script agree: 13
contract plus 6 utility sites relabeled gives 19 of 20. `commands.sh` records 0.65.
The 6 relabeled sites were identified by the LLM second rater's flag.
`verified_share` 1.0 is, per the sample file, the evaluator agent's own reading.
Graph claims hold (`graph_precision` tool-resolved, 17 actual edges inside 19
declared).

Summary: derived tables are a faithful function of `metrics.json` in all three.
The link from `metrics.json` back to `commands.sh` holds for graph and CCI values
and fails for ISI in all three; and several headline qualifiers in the prose are
stronger than what the raw files record.

## 8. Fixes feasible without new data, and the extension plan

**Feasible now.**

1. Retract the 3/3 reproduction claim everywhere (README badge and table, FINDINGS
   Section 9, standards checklist, `analysis/REVIEW-CHECK.md`), or make it true:
   have `commands.sh` emit the intermediate JSON files into a scratch directory,
   diff those, fail on any nonzero exit, and run from an empty `workdir/`.
2. Rename the field or the claim. Either produce a dated per-repository human
   sign-off, or relabel `verified_share` 1.0 as "agent read every site in context"
   and report zero repositories author-verified. Drop the verified-subset delta or
   relabel it as a subset defined by agent behavior.
3. Relabel kappa 0.847 as LLM-to-LLM consistency, recompute it on post-convention
   labels, and report the per-repo range beside the pooled value.
4. Report ISI under both conventions side by side in the verdict table (the data
   exist in `analysis/isi_reliability.json`), and name who flagged the utility sites.
5. Add a harmonized variant for violation rate (undeclarable edges excluded, host
   manifests treated uniformly) and for dependency attraction (residual in, residual
   out) from existing `graph.json` files; downgrade attraction from "confirm" until
   the variants agree.
6. Synchronize `README.md` with FINDINGS: 0.53, the 0.02 cut, the 30 undeclarable
   edges, the home-assistant links, the "frozen" wording. Fix "four of the seven",
   "42 sites", "every edge site-inspected", and the stale JSON fields.
7. Log the 10% to full-sample change as a numbered protocol deviation.
8. Extend the AI disclosure to screening, module maps, adoption facts, declared-graph
   definitions, the rulebook, the second rating, and the convention script.
9. In FINDINGS Section 6, state for each verdict the value or condition a team
   should use, or say plainly that the corpus does not support one.

**Does the extension plan target the right weaknesses?** Partly.

- E1 (held-out 21) is the right test of the discrimination claim and its sign-only
  predictions are fair. It inherits the unverified ISI and the per-repo
  operationalization drift, and "sign replicates" on four correlated metrics with 11
  versus 10 is a low bar. It should fix the declared-graph and residual rules before
  measuring.
- E2 (syntax-tree cross-check) targets a real gap from last round. It lists 20
  scan-tier repositories; FINDINGS lists 21 (the dotnet one is missing, unexplained).
  It reuses each repository's resolution logic, so it tests reference discovery, not
  resolution, where 51% of openproject's references went unresolved.
- E3 (ISI at 80 sites) addresses sampling noise, which is not the main ISI problem.
  It is again LLM-rated with no human check.
- E4 changes no label, so the verification gap stays open by design.

Not targeted by anything: a working reproduction check; any human ground truth for
ISI (even 60 sites labeled by a person without seeing the LLM label would be worth
more than E3); cross-repo consistency of declared-graph and residual handling; the
symmetric applicability probe for ISI; and the practitioner-facing gap in Section 6.
The plan file is dated the same day as untracked extension outputs already present
in the working tree (`data/derived/ast_crosscheck_*.json`, `data/raw/*/isi-ext-*.json`);
commit order should be made verifiable before "pre-registered" is claimed for them.

## Verdict

Major revision. The objection is partially neutralized: the corpus and the candid
verdict table are real contributions, and the derived arithmetic is sound. But the
reproduction evidence is void, the author-verification claim is contradicted by the
package's own sample logs, the flagship metric's definition moved after the data
were seen, and no verdict is yet actionable by a team. Items 1, 2, 4, 5, and 8 in
Section 8 are blocking.
