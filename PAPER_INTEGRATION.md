# Paper Integration — What This Analysis Is FOR

Conformity is the wrong question, and this lab was not designed for it. Open-source projects have never heard of G1-G6; measuring their "compliance" with a framework they do not know validates nothing. The study has four distinct jobs, each answering a specific reviewer objection from the simulated peer review (see `../6a56b63d94cfaa9ac5870676/peer-review-editor-report.md`).

## Job 1 — Ground the thresholds (kills C1, the decisive objection) → RQ2, RQ4

The paper proposes numeric defaults (CCI <= 0.2, Dependency Attraction <= 0.8, ISI >= 0.8, Complexity Concentration <= 3.0, Contract Stability >= 0.9) on n=1 evidence. The distributions across 30 real codebases tell us where those numbers sit in reality: is CCI 0.2 the 30th percentile of practice or an unreachable ideal?

Three outcomes, ALL publishable:
- **Confirm**: the default sits at a natural break in the distribution.
- **Reframe**: the default is stricter than practice → present it as an aspirational target alongside observed entry values (medians of the enforced group).
- **Revise**: the default does not discriminate anything → change it, and say so.
"Magic numbers" become "numbers positioned against evidence". Forcing confirmation is the only failure mode.

## Job 2 — Test whether the metrics discriminate (the scientific heart) → RQ3

Compare repos WITH blocking boundary enforcement (packwerk, import-linter, Nx rules in CI) against structurally modular repos WITHOUT it.
- If distributions differ (e.g., CCI): the metric detects what it claims; enforcement leaves a measurable signature in commit history.
- If they do not differ: also a finding: structure without verification decays equally, which supports the Enforcement Gap thesis from another angle.
This is the closest we get to construct validity without a controlled experiment. Report rank-based effect sizes (Cliff's delta), descriptive register only.

## Job 3 — Measure the Enforcement Gap at population scale → RQ1 (Study A)

The census answers: of 30 active, structurally modular monoliths, how many DECLARE boundaries? How many VERIFY them in CI, blocking? The headline lands as: "X of 30 structurally modular repositories verify nothing." The concept coined in the WEBIST 2025 paper stops being an argument and becomes a measured prevalence. This is not auditing conformity; it is measuring the size of the problem the paper claims exists.

## Job 4 — Position the guidelines against real practice → RQ1

Which G-practices already emerge organically (affected-only CI, per-module schemas, module-attributed observability)? Where they exist, the guidelines codify emerging practice; where absent, the void is real. This also feeds the adoption-cost answer reviewer R4 demanded.

## What we explicitly do NOT claim

No compliance ranking. No "OSS projects should adopt G1-G6". No causal claims (enforcement → health). No inferential statistics. Population statement: "30 active open-source monolithic codebases meeting the stated criteria", nothing broader.

## Where results land in the manuscript (executed in the paper session, not here)

1. **Section III** gains III-C: repository study design (corpus criteria, module-map protocol, metrics computed, windows).
2. **New results section "Repository Evidence"** (placement decided at integration; ~1.5 pp budget from the standing cut menu): corpus table, Enforcement Gap prevalence headline, distributions with defaults marked, enforcement-split comparison, sensitivity table.
3. **Section IV**: each threshold's prose gains one clause citing its observed distribution.
4. **Section VII**: the Tiny Store circularity threat gains its mitigation sentence; new threats added (module-map judgment, OSS vs startup target context).
5. **Section VIII**: repository mining moves from future work to delivered; coding-agent experiments stay future.
6. **Abstract + contributions**: the evidence base becomes four legs: systematic review → reference implementation → expert validation → repository evidence; each leg covers another's weakness (experts = perception; Tiny Store = feasibility; repos = ecological reality).
7. **Cover letter**: the study is presented as the pre-emptive answer to the predicted threshold objection.

Rhetorical closure worth keeping: the paper's thesis is "distribution should follow evidence"; with this study, the framework's own numbers follow evidence.

---

# POST-STUDY ADDENDUM (data-freeze-v1, 2026-07-18)

Everything above was written before data existed and stands as the pre-study record.
The results added integration material the four-job frame did not anticipate. The
paper session should treat this addendum as the delta.

## A. Job 1 hardened: the verdicts now need enacted revisions, not just citations

C1 closes only when Section IV actually changes the numbers (both reviewer personas
converged on this). Concrete decision procedure per threshold:

- **Complexity Concentration <= 3.0 (revise)**: at repo scale the metric is residual-dominated (admits 1/30). Options for IV: rescope to named-modules-only (named-only variants exist per repo), or demote to a module-pair diagnostic rather than a gate metric. Do not just raise the number.
- **Contract Stability >= 0.9 (revise)**: inert (28/28 pass, median 0.9971). Raise toward the observed floor (>= 0.99) or reframe as a signature-level check (file-symbol proxies saturate; method-level breaks were invisible to the study, say so).
- **CCI <= 0.2 (reframe)**: keep the number, add the three applicability conditions as normative preconditions in the guideline text: active multi-stream history, map coverage of the actively changed code, and stated partition granularity. The enforced-arm reversal (+0.21 pooled, flips to -0.17 within-Rails) MUST be presented by the paper before a reviewer finds it: it is explainable, but only if we explain it first.
- **ISI >= 0.8 (reframe)**: aspirational target plus adoption-entry value = enforced-arm median 0.70 (corpus median 0.475, Q3 0.81, under the utility-function convention adopted 3 Oct 2026; see FINDINGS Section 9). Mark provisional until author verification completes on the 18 pending repos; this is submission-blocking.
- **Dependency Attraction <= 0.8 and API Boundary Ratio >= 0.95 (consistent)**: cite the distributions; add the granularity caveat (DA) and the "15 of 30 repos cannot compute ABR because no public-surface convention exists, which is itself the Enforcement Gap" sentence (ABR).

## B. The Enforcement Gap gained internal structure (conceptual upgrade, likely a new subsection)

The coined term was a scalar (declared minus verified). The corpus shows it has at
least five distinct forms, each with a flagship:

1. **Declared-but-unpoliced** (openproject, 74/80 edges undeclared): the original meaning.
2. **Enforcement bypassed in place** (shopware: 8 forbidden edges behind inline suppressions; sylius: 5 edges contradicting its own passing checker): the gate exists and leaks.
3. **Institutional self-waiver** (home-assistant: 89.7% of edges sanctioned by the checker's own allow-lists): enforcement that exempts the platform.
4. **Declaration-quality inversion** (posthog: airtight checking of a declared graph that itself contains a 62-module cycle): enforcement presence and declaration quality are independent axes.
5. **Mechanism mismatch** (OrchardCore: manifests declare runtime activation, not code dependencies): the declared plane and the measured plane are incommensurable, and no tool spans them.

This taxonomy of gaps is arguably the study's most citable conceptual contribution
beyond the numbers; it upgrades the WEBIST-coined concept rather than only measuring it.

## C. Study A produced a six-shape enforcement taxonomy (lands in G1 prose)

Full-graph checker / ratchet (n8n's 168-issue baseline; packwerk-todo analogue) /
directional-partial / structural (with the hardness gradient: per-gem Ruby and csproj
are hard, hoisted-JS is porous) / identity-only (gitlab's cop) / institutionally
waived. G1's current blocking-vs-advisory binary is too coarse; adopting the taxonomy
makes G1's "enforce" verb precise. The ratchet shape also gives G2 a practice-grounded
mechanism (budgets that only shrink).

## D. New landing points not in the original map

- **Composite-gate rationale (Section IV, gates b_m/g_m/epsilon_m)**: max pairwise Spearman |rho| = 0.42 across threshold metrics; one sentence: the dimensions dissociate empirically, so no single metric can replace the gate composition. This is the cheapest, highest-value addition.
- **Core-and-satellite topology (G3 or Discussion)**: 13/30 repos keep 37-90% of source in an unpartitioned core behind a modular periphery; module-map coverage emerges as a candidate progression measure for the L0-L3 spectrum (frame as observation, not a new metric claim).
- **Runtime-channel plane (G1 limitation + threats)**: string/registry channels rival or exceed import graphs (ofbiz 9,193 vs 7,197 sites); static boundary checking governs a subset of real coupling; quantified per repo in the artifact.
- **One-directional enforcement** (canvas-lms: gems cannot reach out, host reaches in freely): a G1 nuance no current guideline sentence covers.
- **Observability attribution gap (G6 prose)**: 23/30 instrument the process, only 6/30 attribute to modules; G6's module-scoped requirement is exactly the uncommon part, which strengthens its reason to exist.
- **Fork-pair natural experiment (spree vs solidus)** for the results vignette: same architecture lineage, divergent evolution metrics; association language only.

## E. Manuscript-stage obligations inherited from the adversarial check (analysis/REVIEW-CHECK.md)

1. Enact threshold revisions in IV (A above); C1 stays open otherwise.
2. Complete ISI author verification (18 repos listed in FINDINGS §9) before submission; until then every ISI number is provisional.
3. Adopt the precise AI-use disclosure wording (README "Use of AI assistance" section) into the methodology; the earlier "no LLM in the loop"/"10% sample" phrasings are retired.
4. State the ABR contrast's n=3 unenforced cell as unresolvable without new data (threats).
5. Population statement stays verbatim: "30 active open-source monolithic codebases meeting the stated criteria."

## F. Updated do-NOT-claim list (additions)

- Do not claim enforcement causes lower coupling (arms are observational; ecosystems confound; say "separates" or "is associated with").
- Do not generalize the CCI reversal into "enforcement does not help evolution" (granularity and activity confounds are documented; the within-Rails flip shows the sign is not stable).
- Do not present the +1.00 verified-subset ISI delta without its selection caveat (verified repos are not a random draw of their arm).
- Do not describe Newman Q as a quality gate anywhere (demoted by calibration Amendment 1; descriptive only).

## G. Page-budget concretization (~1.5 pp)

Paper set per the FINDINGS inventory: F1 (selection flow) + F4 (enforced split) as
the two figures; T3 (prevalence with enforcement split) + T5 (per-threshold verdicts)
as the two tables; F2/F3/F6/F7 and T4/T6-T8 stay artifact-only and are cited by
value. The corpus table (T1) can compress to one summary row per ecosystem with a
pointer to the artifact.

## H2. Name recognition as positioning (use it, carefully)

The corpus contains systems every reviewer knows: GitLab, Kibana, Elasticsearch,
Home Assistant, Discourse, Backstage, Magento 2, Keycloak, Ghost, n8n, Strapi,
PostHog, Mastodon, Canvas LMS, OpenProject; the screened pool adds Grafana, Odoo,
Moodle, Sentry, Nextcloud, Metabase, Liferay. All subjects are public repositories,
so naming them is legitimate and every per-repo claim stays attributable to the
artifact. Recommended placements:

- **Abstract**: one clause, e.g. "across 30 active open-source monoliths including GitLab, Kibana, and Elasticsearch". Three names maximum; more reads as name-dropping.
- **Corpus table T1**: full names (it will carry them anyway); the recognizability does the credibility work there.
- **Vignettes**: named per the FINDINGS vignettes (spree/solidus, openproject, home-assistant); names make the Enforcement Gap forms concrete and memorable.
- **Introduction**: at most one sentence noting the corpus spans widely deployed systems; do not enumerate there.
- **Do not** imply endorsement by or collaboration with any named project, and do not rank named projects against each other outside the measured values; verdict labels stay vignette-internal per the standing rule.

## G2. Supplementary staged reference (railswhey/app, added 2026-12-05)

A ninth group D reference: one Rails application at 28 staged branches, measured after the verdict and the freeze (`analysis/CALIBRATION.md` supplementary section; `data/raw/railswhey-app/monotonicity.md`). It is NOT a corpus subject and changes no corpus number; the paper still says 30. How the paper session may use it:

- **Calibration sentence (optional, one clause)**: "the instrument was additionally exercised on a 28-stage reference in a second ecosystem, where it located the stage that introduces the boundary rule (cross-domain edges 4 to 0)". Cite as supplementary; never fold it into the registered calibration claim.
- **Threats / construct validity**: O5 (graph metrics are not comparable across maps of different coverage) is a clean, citable caveat for any longitudinal or within-repo trend claim.
- **ISI reframing (supports the existing "aspirational target" reading)**: a designed reference with zero boundary violations scores ISI 0.10 because its design has no contract layer. Pairs with the abp observation (O2).
- **Enforcement Gap texture**: even the most structured stage declares and isolates (engines, per-context databases) but verifies nothing in CI.
- **Do not**: call it part of the corpus, quote its ISI as verified (first pass only, 40 sites, no researcher verification, not in the second-rating set), or present the cycles gate as passed without the coverage qualification.

## H. Cover-letter bullets, now with numbers

- Predicted objection C1 answered by design: 59 screened, 30 measured, thresholds tested against practice, and the manuscript enacts the two revisions the data demands.
- Reproducibility beyond claim: byte-identical regeneration on a random spot-check, independent map re-derivation at kappa 0.94-1.00, pre-registered protocol with a public amendment trail.
- The guidelines' weakest empirical point (thresholds) converted into its strongest: two confirmed, two reframed with conditions, two revised, all with stated evidence.

## Handoff contract back to the paper session

Deliver `analysis/FINDINGS.md` with: the corpus table, per-metric distribution summaries (n computable, median, IQR, P5-P95, default position), the enforcement-split comparison with effect sizes, the sensitivity verdict per threshold (confirm / reframe / revise + the sentence of evidence), the prevalence headline numbers, 2-3 case vignettes, and the limitations paragraph (module-map subjectivity, OSS context, adapter deltas). Every number traceable to `data/` by repo and SHA.
