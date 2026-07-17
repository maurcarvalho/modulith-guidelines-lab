# Historic Context — How We Got Here

## The research line

1. **WEBIST 2025 position paper** (published): "Towards a Progressive Scalability for Modular Monolith Applications", Carvalho, Bezerra, Fook, pp. 228-235, DOI 10.5220/0013786800003985. Proposed the guideline concept (then G1-G12) and coined the **Enforcement Gap**: the measurable distance between the boundaries a team declares and the boundaries its build system verifies.
2. **Master's dissertation** (ITA, defended 29 June 2026, approved): "Architectural Guidelines for Preserving Modularity in Evolving Monolithic Applications". Narrowed to six fully specified guidelines (G1-G6), each with metrics, targets, and composite gates; built **Tiny Store** (github.com/maurcarvalho/tiny-store), a four-module TypeScript/Nx reference implementation where every check runs; validated through **15 semi-structured expert interviews** (29 May-10 Jun 2026; 11 industry / 3 mixed / 1 academic; 4-17 yrs experience) + a questionnaire returned by 13 interviewees + 7 independent form-only respondents.
   - Advisor: Prof. Dra. Karla Donato Fook (ITA). Co-advisor: Prof. Dra. Juliana de Melo Bezerra (ITA).
   - Examiners: Prof. Dr. Valério Rosset (ITA), **Prof. Dr. Otávio Augusto Lazzarini Lemos (UNIFESP, external)**.
3. **IEEE Access journal paper** (in preparation, ~23 pp, complete draft in `../6a56b63d94cfaa9ac5870676/`): distills the dissertation. Structure: I Introduction, II Background+Related Work, III Methodology (SLR + validation design), IV The Guidelines (G1-G6 + gates b_m, g_m, epsilon_m), V The Extraction Decision, VI Expert Validation Results, VII Threats, VIII Conclusion.

## The six guidelines in one line each

- **G1 Enforce Modular Boundaries**: declared dependencies checked in CI; five binary metrics compose the boundary gate b_m.
- **G2 Preserve Maintainability**: six trend metrics (incl. Change Coupling Index from git history, Integration Strength Index on Khononov's spectrum) compose the maintainability gate g_m.
- **G3 Design for Progressive Scalability**: staged spectrum L0 Tune → L1 Decouple → L2 Isolate → L3 Extract; verification targets (Sync Ratio <= 30%, Data Ownership 100%, Abstraction Coverage 100%) complete the extraction readiness gate epsilon_m.
- **G4 Prepare for Migration**: ACL coverage, saga/compensation completeness, API version coverage as named preconditions.
- **G5 Align Deployment Strategy**: dependency-graph-driven CI (D0-D2 spectrum), monorepo preservation.
- **G6 Establish Observability**: module-scoped traces, metrics, logs, alerts, baselines; adoptable first.

## Why THIS experiment (the direct triggers)

1. **Prof. Otávio's defense recommendation**: apply the metric suite to real open-source repositories to ground the framework beyond the reference implementation.
2. **Simulated IEEE peer review (Jul 2026, 5 independent reviewer agents + editor synthesis; reports in `../6a56b63d94cfaa9ac5870676/peer-review-*.md`)**: 4/5 recommended reject-resubmit, and the consensus killer (C1, raised by R1/R2/R4/R5 at high severity) was: thresholds "calibrated" on a degenerate n=1 baseline that passes every gate by construction; participant P11 in the validation itself called them "unexplained magic numbers". The editor's verdict: mining 2-3+ public repositories is "decisive: the concern most likely to sink any resubmission if untouched", and simultaneously fixes the discrimination question (do the gates separate healthy from decayed boundaries?).
3. The paper's own Future Research (Section VIII) already promises repository mining reusing the G1-G3 analyzers; this lab pulls that forward, at scale (30 repos, exceeding the reviewers' 2-3 minimum by an order of magnitude).

## What already exists that the lab reuses

- **Tiny Store analyzers** (in the tiny-store repo): boundary analyzer (imports vs descriptor), integration-point classifier (ISI), scalability checks (`npm run test:boundary`, `test:integration`, `test:scalability`, `extraction-readiness.ts`). TypeScript/Nx-specific; the lab generalizes their *definitions*, not their code.
- **The paper's didactic register**: every metric already has a written "what it captures + how it is obtained" definition (paper Section IV; also `../6a56b63d94cfaa9ac5870676/IEEE_Access_Writing_Plan.md` §5 register). The lab's operationalizations must stay faithful to those definitions.
- **Proposed defaults under test**: CCI <= 0.2 (share of commits touching >= 2 modules over last 50 commits), Sync Ratio <= 30%, Dependency Attraction <= 0.8 (max inbound edges / module count), ISI >= 0.8, API Boundary Ratio >= 0.95, Contract Stability >= 0.9, Complexity Concentration <= 3.0.

## Key cautions inherited from the project

- Two related manuscripts are under review elsewhere (WEBIST 2026 smells MLR; SBCARS 2026 SLR): the lab's write-up must not overlap their contributions.
- Style contract for any text that may reach the paper: American English, no em-dashes, ~17-word sentences, no AI-pattern phrasing, claims never past the evidence.
- The paper now (post-review fixes) claims honestly that thresholds are proposed defaults; the lab's job is to give them an empirical footing or revise them, whichever the data says. **Both outcomes are publishable; forcing confirmation is not.**
