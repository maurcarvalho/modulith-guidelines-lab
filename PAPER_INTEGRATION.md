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

## Handoff contract back to the paper session

Deliver `analysis/FINDINGS.md` with: the corpus table, per-metric distribution summaries (n computable, median, IQR, P5-P95, default position), the enforcement-split comparison with effect sizes, the sensitivity verdict per threshold (confirm / reframe / revise + the sentence of evidence), the prevalence headline numbers, 2-3 case vignettes, and the limitations paragraph (module-map subjectivity, OSS context, adapter deltas). Every number traceable to `data/` by repo and SHA.
