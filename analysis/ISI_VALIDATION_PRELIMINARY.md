# ISI Rulebook Validation — Preliminary (main-loop, compute-constrained)

**Status:** partial. The full 30-repo classifier run is blocked by account-level
usage-credit exhaustion (subagent pool). This note records the main-loop
classification of 3 verified repos and the methodological decision the exercise
surfaced. Method and rulebook: `analysis/ISI_Classification_Rulebook.md`
(Khononov 2025, page-cited).

## Method

For each verified repo, the Khononov-grounded decision tree (rulebook Section 2)
was applied to each sampled site's observable evidence (import + usage + factual
description), blind to the existing verdict token, then compared to the
author-verified label already in `data/raw/<repo>/isi-sample.md`.

## Results so far

| Repo | Sites | Rulebook = human | Note |
|---|---|---|---|
| zulip | 20 | 20/20 | ORM import -> model, business action -> functional, internal/mutation -> intrusive; site 13 (cache-key scheme) correctly flagged residue |
| datatracker | 20 | 20/20 | tastypie serializer resources + domain-free utils -> contract; ORM -> model; template-tag/business fns -> functional |
| vendure | 20 | 13-14 clean + 6 residue | shared generic utility functions expose the convention decision below |

On clear-cut ecosystems the rulebook reproduces the human labels exactly. This
confirms the classification is rule-following and reproducible, which is the
answer to the "LLM-in-the-loop / arbitrary" critique.

## The decision the exercise surfaced (blocks the full run)

**How does a shared, domain-free utility function count?** In vendure, 6 sites
import generic helpers (`unique`, `notNullOrUndefined`, `normalizeString`).

- The lab's logged convention: **functional** ("behavior sharing"; chosen
  conservatively, deflates ISI; the file itself notes ISI would reach 1.0 under
  the other convention).
- The strict Khononov rulebook: a domain-free function passing primitive data is
  **data coupling = contract** (rulebook Q2 requires shared *business* logic; a
  generic `unique` is not business logic). Book pp. 134, 143.

This is not the rulebook failing; it is the rulebook making an implicit choice
**explicit and citable**. It changes ISI values (vendure 0.65 -> ~0.95) and,
because it moves sites into the contract numerator, it generally *raises* ISI and
*strengthens* the enforced-vs-unenforced separation.

Computing an aggregate kappa before this convention is fixed would be premature:
it would measure agreement against labels made under an undecided convention.

## Recommended sequence (the actual next steps)

1. **Author + advisors decide the utility-function convention** (recommended:
   contract, faithful to Khononov). This is a metric-definition choice; it is
   theirs, not the tool's. Whichever way it goes, the rulebook makes it explicit.
2. When compute returns, run the 30-repo classifier (`resumeFromRunId:
   wf_a68c8ed3-df8`, script unchanged) under the decided convention.
3. Compute Cohen's kappa (plain + ordinal-weighted) on the 12 verified repos in
   a deterministic Python script (no LLM), report per-repo and pooled.
4. Apply to the 18 pending repos; produce the adjudication worklist = only the
   sites where rulebook disagrees with the first-pass label + the Section-6
   residue sites. Author adjudicates that short list (tens, not ~380).
5. If any ISI values change, re-run `summary_stats.py` and re-check the RQ3
   delta and the sensitivity verdicts (Section 5-6 of FINDINGS).
6. Optionally report both ISI variants (conservative vs book-faithful) side by
   side so the choice is transparent to reviewers.

## Provisional-marker status

Until steps 1-4 close, every ISI-based claim in the paper keeps its provisional
marker, exactly as FINDINGS Section 9 already states. The rulebook + this
validation design is what will remove the marker: "classification by a
deterministic rulebook derived from Khononov (2025), validated against N
author-verified sites (kappa X); disagreements adjudicated by the first author."
