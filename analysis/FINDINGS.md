# Findings

**Status: filled at Phase 5, before data freeze.** The section structure and figure
inventory were committed before any subject repository was measured; the numbers below
replace the placeholders. Every number is traceable to `data/` by repo and SHA:
distribution values come from `data/derived/summary_stats.json`, sweep values from
`data/derived/sensitivity.csv`, adoption values from `data/derived/study_a.csv`, and
per-repo detail from `data/raw/<repo>/metrics.json`. Two of the three reliability
obligations are now closed with results reported in Section 9; one remains open
(ISI author verification on 18 repos) and every ISI-based claim carries a
provisional marker until it closes.

## Deliverable inventory

The paper budget is ~1.5 pages: figures F1-F4 and tables T1, T3, T5 are
paper-candidates; everything else is artifact-only depth. F6 and F7 were relabeled at
Phase 5: F6 is now the sensitivity-sweep figure and F7 the metric-agreement matrix.

| ID | Type | Content | Destination |
|---|---|---|---|
| T1 | table | Corpus: 30 repos, group, ecosystem, LOC, history, modules, map method | paper + artifact |
| F1 | figure | Selection flow: roster -> screened -> excluded (by reason) -> included | paper + artifact |
| T2 | table | Calibration results (group D + staged-reference monotonicity, incl. the supplementary 28-stage reference) | artifact (paper cites verdict) |
| T3 | table | Study A prevalence with enforcement split | paper + artifact |
| F2 | figure | CCI distributions, three windows, default marked | paper + artifact |
| F3 | figure | Remaining threshold metrics: strip plots with defaults marked | paper + artifact |
| F4 | figure | Enforced vs unenforced split (flagship metrics) | paper + artifact |
| T4 | table | Cliff's delta: pooled and within-Rails contrasts | artifact (paper cites headline values) |
| T5 | table | Sensitivity: per-threshold verdict (confirm / reframe / revise) | paper + artifact |
| F5 | figure | Granularity views: metric vs module count | artifact |
| T6 | table | Reliability: module-map agreement, ISI human-LLM agreement | artifact (paper cites values) |
| F6 | figure | Threshold sensitivity sweeps: pass rate vs threshold, per arm | artifact (paper cites T5) |
| F7 | figure | Metric agreement: Spearman correlation matrix across threshold metrics | artifact (paper cites the dissociation) |
| T7 | table | Operationalization matrix: metric x ecosystem, method + graph_precision tier | artifact (paper cites summary) |
| T8 | table | Invisible-channel counts by ecosystem (string_reference_channels summary) | artifact |
| card | cards | Auto-generated repo cards, one per corpus repo | artifact appendix |

## 1. Corpus (RQ criteria audit)

The roster held 59 candidates (`data/repos.csv`, one row per candidate, kept with its
reason). Eight failed a gate: 2 activity (django-oscar, monica), 2 size (fizzy,
hexpm), 1 history (once-campfire), 3 no defensible module map (openmrs-core,
PrestaShop, redmine). 51 passed all gates. Stratification then selected 30; the other
21 carry `not-selected-stratification`. The selection rationale and tie-breaks are in
`analysis/SELECTION.md`; every inclusion decision used screening-row facts only,
before any Study B metric existed.

The 30 included repos (T1, F1):

- Ecosystems: 8 ruby-rails, 8 ts-js, 5 python, 4 php, 3 jvm, 1 dotnet (OrchardCore),
  1 elixir (plausible). This met the pre-registered targets exactly.
- Groups: A = 4 flagships (gitlabhq, kibana, home-assistant, elasticsearch), B = 21,
  C = 5 controls (mastodon, forem, outline, datatracker, koel).
- Size: 63k LOC (koel) to 4.83M LOC (kibana), median 326k.
- Modules: 5 (spree, zulip) to 1,355 (home-assistant), median 32.5.
- Activity: 687 commits in 24 months (datatracker) to 64,593 (gitlabhq).
- Module-map method: explicit-config for 26, structural for 4 (forem, koel, mastodon,
  plausible). Each map is logged in `data/module-maps/<repo>.md`.
- Merge convention (a CCI covariate): 17 squash, 6 merge-commit, 3 rebase, 4 mixed.

All 30 are SHA-pinned in `data/repos.csv`; every metric value is recomputable from
SHA plus script.

## 2. Instrument calibration

Calibration passed; the full record is `analysis/CALIBRATION.md` (T2). On the
boundary plane, all 8 group D reference implementations read as designed: violations
0-1 per repo, every violation individually explained, and two independent
tool-resolved cross-validations (Spring Modulith's Documenter and abp's [DependsOn]
graph) matched our scans exactly. One framework self-test executed green.

The pre-registered monotonicity check on the staged reference passed for 2 of 3
metrics. `newman_q` failed: it moved 0.603 to 0.576 across the in-scope refactoring
stage and scored 0.212 on a flawless designed hub-and-spoke. Amendment 1 demotes it
to a descriptive companion, reported but never thresholded. Amendment 2 excludes
bot-authored commits from all CCI windows after a service-account sweep moved one
reference's CCI from 0.24 to 0.14. Three calibration observations carry into
interpretation below: O1, CCI presumes active multi-stream development; O2, surface
metrics under-read ecosystems whose convention publishes everything; O3, the
god-module rule fires on designed composition roots, so module-map role labels
separate designed from accidental hubs.

**Supplementary staged reference (added 2026-12-05, after the verdict and the data
freeze).** A ninth designed reference, `railswhey/app`, was measured as a second
staged case: one Rails application published as 28 branches of increasing structure
(`analysis/CALIBRATION.md`, `data/raw/railswhey-app/monotonicity.md`). It is outside
the corpus, outside the registered calibration contract, and changes no number in
this document. Three readings are worth carrying. First, the instrument locates the
reference's boundary rule at the stage that introduces it: edges among domain
namespaces go from 4 to 0, cross-module association strings from 15 to 0, and
violations of the documented prohibitions are 0 at every later stage. Second, the
cycle count rises mid-series only because map coverage grows from 0.44 to 0.92 as
the reference namespaces its layers; graph metrics over maps of different coverage
are not comparable (observation O5), which is why coverage is reported with every
graph metric here. Third, two calibration lessons repeat on a second ecosystem:
Newman Q falls at the exact stage that removes cross-domain coupling (Amendment 1),
and ISI contract share is 0.10 on a reference with zero violations because its
design has no integration-contract layer (O2). At its most structured stage the
reference declares boundaries and separates databases per context, yet nothing
checks the boundary in CI: one more instance of the declared-but-unenforced pattern
Section 3 reports for the corpus.

## 3. RQ1: Guideline adoption prevalence (Study A)

Prevalence is reported on two denominators, and each claim below names the one it
uses. The 30-repo corpus carries the deep measurements but was stratified to
guarantee arm balance, so its rates are stratification-conditioned. The 51
gates-passed screening rows (`data/screening/*.json`, fields `boundary_decl`,
`boundary_enforcement`, `boundary_ci_blocking`) are the better base for the two
practices recorded at screening time.

On the 51 gates-passed screening rows: 45 of 51 declare module boundaries in some
machine-readable form (88%), and 28 of 51 back the declaration with a blocking CI
check (55%). These are screening-time assessments; the deep pass revised at least
one of them (wagtail read `manifest` at screening and `none` after full
measurement), so the 51-row rates carry first-pass precision.

On the 30-repo corpus: 25 of 30 declare boundaries, and 17 of 30 verify them in CI
as a blocking check (57%, close to the 55% screening-pool rate). Seven more declare
but never check (datatracker, discourse, documenso, ofbiz-framework, openproject,
outline, zulip). One repo, magento2, ships a first-party dependency checker that
does not visibly block merges: the only declared-nonblocking case. Five repos
declare nothing (forem, koel, mastodon, plausible, wagtail). The enforcement split
for RQ3 follows directly: 17 enforced, 13 unenforced.

Prevalence of the remaining practices (T3, n = 30; these fields exist only for the
measured corpus, so no 51-row counterpart is available):

| Practice | Present | Notes |
|---|---|---|
| Boundary declaration | 25 | manifest 13, gemspec 4, dep-cruiser 1, other 7 |
| Blocking CI enforcement | 17 | see taxonomy below |
| Per-module code owners | 7 | all seven sit in the enforced arm |
| Per-module lint budgets | 3 | home-assistant, magento2, posthog |
| Schema separation | 15 | |
| Versioned internal contracts | 8 | |
| Compensation logic (sagas) | 4 | ghost, gitlabhq, keycloak, shopware |
| Selective CI (affected-only) | 6 | path-filtered 13, whole-repo 11 |
| Observability present | 23 | otel 11, prometheus 3, statsd 3, other 6 |
| Observability module-attributed | 6 | backstage, elasticsearch, gitlabhq, home-assistant, kibana, plausible |

The gap between observability present (23) and module-attributed (6) is itself a
finding: teams instrument the process, not the module boundary.

### Enforcement-mechanism taxonomy

Screening the 51 gates-passed candidates surfaced six recurring mechanism shapes.
The corpus contains all six; two named examples come from the screened pool.

1. **Dedicated full-graph checkers.** Declared units plus declared edges plus a
   blocking tool: backstage (in-repo ESLint plugin over 1,273 declared edges), kibana
   (kbn_references), posthog (tach), Ghost (dependency-cruiser), strapi, shopware,
   sylius (phparkitect). magento2 owns such a checker but does not block on it.
2. **Ratchets.** The tool blocks new violations above a frozen baseline: n8n runs its
   checker against a recorded 168-issue baseline. metabase (screened pool) keeps
   comparable escape hatches.
3. **Directional or partial checkers.** Enforcement covers one direction or one
   subgraph: cal.com (screened pool) is the type case; canvas-lms behaves this way in
   practice, since gem-to-gem edges are checkable while 13 gem-to-host edges are
   structurally undeclarable.
4. **Structural enforcement.** The compiler, bundler, or packager is the checker:
   per-gem bundles with isolated Gemfiles (spree, solidus, canvas-lms), csproj
   references (OrchardCore), JVM build graphs (elasticsearch, keycloak), vendure's
   package layout. This is hard in per-gem Ruby and csproj and porous in hoisted-JS
   workspaces, where any package can import any other unless a tool intervenes.
5. **Identity-only enforcement.** gitlabhq's RuboCop cop gates merges on module
   identity registration for 53 bounded contexts but declares no edges at all.
6. **Institutionally waived enforcement.** home-assistant's hassfest validation is
   real and blocking, yet 89.7% of actual cross-integration edges (4,022 of 4,484)
   are sanctioned by its own allow-lists, platform-file idiom, or grandfather list.

## 4. RQ2: Metric distributions and default placement (Study B)

Distribution summary (F2, F3; percentiles by linear interpolation; defaults marked):

| Metric | n | Median | IQR | P5-P95 | Default | Admits |
|---|---|---|---|---|---|---|
| CCI n50 | 30 | 0.290 | 0.165-0.375 | 0.045-0.540 | none | n/a |
| CCI n200 | 30 | 0.235 | 0.136-0.344 | 0.072-0.433 | none | n/a |
| CCI 12mo | 29 | 0.238 | 0.122-0.347 | 0.072-0.392 | <= 0.2 | 10/29 |
| CCI per-PR | 20 | 0.320 | 0.245-0.380 | 0.138-0.541 | none | n/a |
| Dependency attraction | 30 | 0.866 | 0.604-0.911 | 0.206-0.975 | <= 0.8 | 11/30 |
| Complexity concentration | 30 | 7.76 | 5.76-19.06 | 3.06-31.8 | <= 3.0 | 1/30 |
| API boundary ratio | 15 | 0.894 | 0.454-0.989 | 0.176-0.999 | >= 0.95 | 7/15 |
| Contract stability | 28 | 0.9971 | 0.987-1.0 | 0.953-1.0 | >= 0.9 | 28/28 |
| ISI | 30 | 0.475 | 0.400-0.813 | 0.10-0.90 | >= 0.8 | 8/30 |
| Violation rate | 19 | 0.221 | 0.019-0.591 | 0.0-0.900 | none | n/a |

n/c handling, closed vocabulary: 50 of 570 metric rows are n/c. Reasons:
no-declared-graph 22 (11 repos, across violations and violation_rate),
no-public-surface-convention 15 (api_boundary_ratio), no-pr-linkage 10 (CCI per-PR),
no-release-tags 2 (contract_stability: canvas-lms, forem), timeboxed-out 1
(gitlabhq CCI 12mo). Nothing was silently dropped.

Placement notes per metric:

- **CCI.** The 12-month default of 0.2 sits below the corpus median in every window.
  The 10 passers include zulip (0.052), canvas-lms (0.064), and outline (0.084),
  all repos whose module maps cover 17% or less of the code, so their CCI reads on a
  thin partition (see Section 6). The per-PR variant is computable on 20 repos and
  reads higher (median 0.32), consistent with squash conventions deflating raw
  commit windows.
- **Dependency attraction.** The default 0.8 sits mid-distribution. The corpus is
  hub-heavy: openproject 0.968, gitlabhq 0.982, backstage 0.982 at the top; Ghost
  0.176 and sylius 0.195 at the bottom.
- **Complexity concentration.** Only home-assistant (2.80) passes 3.0. spree (3.05)
  and solidus (3.08) sit just outside; elasticsearch reaches 53.8, magento2 35.1.
  At repo scale the metric is dominated by the designed hub or the residual core.
- **API boundary ratio.** Computable only where a public-surface convention exists
  (15 repos). The other 15 have no convention to measure, and that absence is itself
  the Study A datum: half the corpus never marks a public surface.
- **Contract stability.** 28 of 28 computable repos pass 0.9; the minimum is posthog
  at 0.939 and the median 0.9971. Across the adjacent release pairs measured here,
  and on the surface proxies used where no public convention exists, the measured
  module surfaces almost never change between releases. The claim reaches no further
  than those release pairs and those proxies.
- **ISI.** Median 0.475; the enforced-arm median is 0.70. All eight passers of 0.8
  (Ghost, kibana, OrchardCore, strapi 0.85; backstage, home-assistant, shopware
  0.90; vendure 0.95) sit in the enforced arm. Values follow the utility-function
  convention adopted on 3 Oct 2026 (Section 9): a shared domain-free helper call
  counts as contract, per Khononov pp. 134 and 143, applied to all 31 samples by
  `scripts/isi_apply_convention.py`; the pre-convention values are preserved in
  each `metrics.json` under `isi.pre_convention`.
- **Cycles.** Four actual graphs are acyclic: elasticsearch, Ghost, strapi, vendure.
  elasticsearch is the only acyclic graph at platform scale (182 modules, 660 edges).
  Large strongly connected components are common elsewhere: kibana 368 modules (48%
  of its edges are pure type-only), backstage 74 (on the headline graph; its
  production value graph has no cycle larger than 2), home-assistant 70, posthog 56,
  gitlabhq 53, magento2 48, OrchardCore 36, datatracker 24.

Two structural regularities cut across the corpus. First, a core-and-satellite
topology is pervasive: in 13 of the 30 repos a single core unit, either the unmapped
residual or a named core module, holds between 37% and 90% of the application code
(canvas-lms 89.5%, zulip 89.6%, outline 83.1%, koel 73.6%, mastodon 66.4%, forem
63.4%, discourse 62.4%, plausible 60.8%, openproject 60.2%, spree 61% of defined
constants in core, gitlabhq 45%, solidus 44%, Ghost 37.2%). Second, string and
runtime channels rival or exceed the import graph: ofbiz-framework carries 9,193
resolved cross-component string-channel sites against 7,197 import sites (Section 4b).

Group C controls fail uniformly wherever coverage permits measurement. datatracker,
the high-coverage control (0.948), shows a 24-app strongly connected component,
attraction 0.912, and ISI 0.45. forem, mastodon, and outline score ISI 0.05, 0.10,
and 0.20, the three lowest values in the corpus. The
low-coverage controls pass CCI vacuously, which Section 6 treats as an applicability
condition rather than a pass.

## 4b. Metric agreement across dimensions

The maximum off-diagonal Spearman correlation among the six threshold metrics is
|rho| = 0.53, between ISI and api_boundary_ratio (n = 15 pairwise), the two metrics
that both read surface discipline. The next largest is contract_stability vs CCI
12mo at -0.33; every other pair sits below |rho| = 0.25
(F7, `summary_stats.json`). The dimensions dissociate: change coupling, structural
coupling, and surface discipline move independently in this corpus. openproject
passes CCI while 92.5% of its edges are undeclared; home-assistant passes every
change-plane gate around a waived boundary mechanism. This is consistent with the
paper's composite-gate design: in this corpus no single metric proxied the others.
The reading has a limit: dissociation of noisy instruments measured with
heterogeneous operationalizations across seven ecosystems looks the same as
dissociation of the underlying constructs, so the correlations support the
composite gate without proving construct independence.

**T7, operationalization matrix.** Actual-graph extraction per ecosystem, with the
recorded `graph_precision` tier (scan-verified = every violation edge or a heavy-edge
sample site-inspected; tool-resolved = an ecosystem resolver produced the graph):

| Ecosystem | n | Graph method | tool-resolved | scan-verified |
|---|---|---|---|---|
| ruby-rails | 8 | constant-resolution scan (Zeitwerk-aware) | 0 | 8 |
| ts-js | 8 | dependency-cruiser / TS project refs; import scan | 4 (documenso, n8n, strapi, vendure) | 4 |
| python | 5 | grimp / import-linter graphs | 5 | 0 |
| php | 4 | PSR-4 use-statement scan | 0 | 4 |
| jvm | 3 | source-level import scan | 0 | 3 |
| dotnet | 1 | using-directive resolution + csproj | 0 | 1 |
| elixir | 1 | alias/import scan | 0 | 1 |

Totals: 9 tool-resolved, 21 scan-verified. Adapter deltas from the paper's reference
operationalization are logged per repo in the module maps and `metrics.json` caveats;
recurring deltas are the defined-constant or exported-symbol surface proxy where no
public-surface convention exists, and per-repo ISI sampling frames.

**T8, invisible channels.** Counted string and runtime reference sites that no import
graph contains, per `string_reference_channels` (counted, never merged into edges):

| Repo (ecosystem) | Sites | Dominant channels |
|---|---|---|
| ofbiz-framework (jvm) | 9,193 resolved (24,095 raw) | entity refs in XML 4,956; service refs 3,630 |
| magento2 (php) | 14,784 | inline FQCN strings 12,276; DI XML refs 1,247 |
| discourse (rails) | 5,819 | plugin registry, settings-gated constants |
| home-assistant (python) | 4,773 | hass.data 1,902; dispatcher signals 1,534 |
| shopware (php) | 4,535 | DI XML class refs; DAL string ids 579 |
| kibana (ts-js) | 3,423 | plugin registry contracts |
| n8n (ts-js) | 3,177 | DI container 1,766; node-type strings 958 |
| elasticsearch (jvm) | 1,409 | NamedWriteable/NamedXContent registries 1,146 |

The ecosystem pattern is consistent: PHP DI containers, JVM string registries, Rails
pub/sub and constantize, and Python runtime data buses each carry coupling that a
static import graph cannot see. In ofbiz-framework the invisible channel volume
exceeds the visible one.

## 5. RQ3: Discrimination by enforcement

Pooled contrast, 17 enforced vs 13 unenforced (T4, F4; positive delta = enforced
values stochastically larger):

| Metric | Enforced median | Unenforced median | Cliff's delta |
|---|---|---|---|
| ISI | 0.70 | 0.40 | +0.71 |
| API boundary ratio | 0.974 (n=12) | 0.219 (n=3) | +0.94 |
| newman_q (descriptive) | 0.357 | 0.201 | +0.62 |
| Dependency attraction | 0.800 | 0.889 | -0.43 |
| Violation rate | 0.205 (n=16) | 0.487 (n=3) | -0.33 |
| CCI 12mo | 0.2548 (n=16) | 0.2025 | +0.21 |

Boundary-plane metrics separate the arms strongly. ISI at +0.71 is the strongest
contrast computable on the full corpus: no unenforced repo reaches 0.8, and the arm
distributions barely overlap.
This delta is provisional until the ISI author verification in Section 9 closes,
because 18 of the 30 per-repo ISI values are still first-pass classifications. On
the verified-only subset (the 12 repos with `verified_share` 1.0), the contrast is
5 enforced vs 7 unenforced, medians 0.85 vs 0.35, Cliff's delta +1.00 (complete
separation). Two cautions apply to that subset number: with 5 x 7 = 35 pairs the
delta resolves in steps of 1/35, and the verified enforced five (home-assistant,
kibana, OrchardCore, strapi, vendure) include four of the seven 0.8-passers, so
the subset is not a random draw of the enforced arm. The verified-subset delta
says the separation is not an artifact of unverified classifications alone; it
does not replace verification of the remaining 18.

The API boundary ratio delta of +0.94 rests on an asymmetric base (12 vs 3
computable), so we report it as near-separation on a small unenforced sample
(documenso 0.074, magento2 0.219, plausible 0.311). Attraction and violation rate
also favor the enforced arm; the violation-rate delta rests on 3 unenforced repos.

**Arm-assignment sensitivity.** The dichotomy misfiles its own two edge cases in
opposite directions: home-assistant sits enforced although 89.7% of its actual
edges are institutionally waived (Section 3, taxonomy class 6), and magento2 sits
unenforced although it owns a first-party checker that does not block. Recomputing
the four headline deltas under each reassignment:

| Metric | Baseline delta (n) | home-assistant to unenforced | magento2 to enforced |
|---|---|---|---|
| ISI | +0.71 (17 vs 13) | +0.59 (16 vs 14) | +0.75 (18 vs 12) |
| Violation rate | -0.33 (16 vs 3) | -0.53 (15 vs 4) | -0.71 (17 vs 2) |
| newman_q (descriptive) | +0.62 (17 vs 13) | +0.65 (16 vs 14) | +0.56 (18 vs 12) |
| CCI 12mo | +0.21 (16 vs 13) | +0.31 (15 vs 14) | +0.16 (17 vs 12) |

The boundary-plane separation survives both perturbations: ISI stays at or above
+0.59 and newman_q at or above +0.56. The violation-rate delta swings widely
(-0.33 to -0.71) because its unenforced cell holds only 2 to 4 repos; it should be
read as direction, not magnitude. CCI stays adverse to the expected direction in
all three variants.

CCI moves in the wrong direction: the enforced median is higher (0.2548 vs 0.2025,
delta +0.21). The three documented applicability conditions explain this without
rescuing the metric. First, O1 from calibration: CCI presumes active multi-stream
development, and quiet or single-author histories score low regardless of structure.
Second, coverage dependence: canvas-lms (10.5% map coverage), zulip (10.4%), and
outline (16.9%) read vacuously low because most commits never touch a mapped module;
two of those three sit in the unenforced arm and deflate its median. Third,
granularity inflation: backstage measures co-change over 229 modules and kibana over
1,230, so ordinary cross-cutting commits cross boundaries; both sit in the enforced
arm and inflate its median. CCI is informative only where the partition covers the
code, the history is active, and the granularity is comparable.

**Within-Rails contrast** (4 enforced: gitlabhq, spree, solidus, canvas-lms; 4
unenforced: openproject, discourse, mastodon, forem), which holds ecosystem and
framework idiom constant:

| Metric | Enforced median | Unenforced median | Cliff's delta |
|---|---|---|---|
| ISI | 0.60 | 0.25 | +0.56 |
| CCI 12mo | 0.110 (n=3) | 0.160 | -0.17 |
| Dependency attraction | 0.829 | 0.907 | -0.50 |
| newman_q (descriptive) | 0.276 | 0.258 | +0.13 |

The ISI separation survives with ecosystem held constant. CCI flips back to the
expected direction within Rails (enforced lower), consistent with the pooled
reversal being an artifact of the applicability conditions above, not of
enforcement. gitlabhq's 12-month window is the corpus's single timeboxed-out n/c.

Group C observations: two controls pass the CCI gate (outline 0.084, mastodon 0.198)
while failing every structural gate they are computable on. No control outscores the
A/B median on any boundary-plane metric.

## 6. RQ4: Threshold sensitivity

Sweeps in `data/derived/sensitivity.csv` (F6); one verdict per default (T5). The
three pre-registered verdict outcomes are confirm, reframe, revise.

| Default | Admits | Verdict | One-sentence evidence |
|---|---|---|---|
| Complexity concentration <= 3.0 | 1/30 | **revise** | The corpus median is 7.76 and only home-assistant passes; at repo scale the ratio is dominated by the designed hub or residual core, so 3.0 is not meaningful there. |
| ISI >= 0.8 | 8/30 | **reframe** (aspirational) | All eight passers are enforced, but the enforced median is 0.70 and the corpus third quartile is 0.81, so 0.8 marks the upper quartile of current practice, not an entry gate. |
| CCI 12mo <= 0.2 | 10/29 | **reframe** (with applicability conditions) | The pooled contrast runs backwards (+0.21) and several passes are vacuous, so the threshold only means something under the three stated conditions: covered partition, active history, comparable granularity. |
| Dependency attraction <= 0.8 | 11/30 | **confirm** (granularity caveat) | The default sits mid-distribution and the enforced arm passes at 53% vs 15%, but hub-and-spoke designs straddle it (spree exactly 0.80, elasticsearch 0.824, ofbiz 0.96 or 0.78 depending on the denominator). |
| Contract stability >= 0.9 | 28/28 | **revise** upward or reframe | The gate is inert in the wild: the corpus median is 0.9971 and the sweep shows no discrimination until about 0.99. |
| API boundary ratio >= 0.95 | 7/15 | **confirm** where computable | It splits the enforced arm meaningfully (7 of 12 pass) and excludes all three computable unenforced repos; the 15 n/c repos are the adoption finding, not missing data. |

Sweep texture worth carrying to the paper. The CCI curve is steep around the
default: the pass rate moves from 34% at 0.20 to 62% at 0.256, so small threshold
moves change the verdict for a quarter of the corpus. The attraction sweep shows
maximum arm separation slightly above the default (at 0.86, enforced 71% vs
unenforced 23%). The contract-stability sweep stays at or above 93% pass until 0.96
and only reaches half the corpus at 0.9976. The ISI sweep near the enforced median
(0.70) admits 65% of the enforced arm and none of the unenforced arm, and near the
corpus median (0.48) admits 71% against 23%, which supports an entry-value framing
at the observed median with 0.8 as the target.

## 7. Granularity

Module counts span 5 to 1,355, and two defaults are granularity-bound (F5).
Dependency attraction divides max fan-in by module count, so the same hub reads
differently under different partitions: ofbiz-framework records 0.96 over its 26
import-visible components and 0.78 over all 32 named components, straddling the
default inside one repo. CCI rises with partition fineness because finer partitions
turn ordinary commits into cross-module commits: backstage (229 modules) records
n50 0.30 and kibana (1,230 modules) 0.37 at 12 months, against coarse-partition
repos passing at 0.05-0.12. home-assistant is the counterexample that shows the
mechanism is about commit scoping, not module count alone: 1,355 modules with CCI
0.093, because its contribution model scopes commits to single integrations.
Complexity concentration also grows with module count in hub designs (elasticsearch
53.8 at 182 modules, magento2 35.1 at 222). Any revised threshold prose should state
the granularity band it was set in; the paper's reference implementation has 4
modules.

## 8. Case vignettes

Verdict labels from `metrics.json` appear here only, per the analysis plan.

**spree vs solidus: a fork-pair natural experiment.** Both carry the recorded
verdict partially-modular. The two share ancestry, the same per-gem structural
enforcement (isolated Gemfiles, blocking CI), and the same Rails-engine idiom, which
holds mechanism and ecosystem constant. Their boundary planes agree: real declared
graphs, guarded optional back-edges the gemspec mechanism cannot express (spree 4 of
9 actual edges undeclared, solidus 11 of 19, of which 10 are guarded), and a
core-centric shape. Their coupling quality diverges: spree reads ISI 0.70 and CCI
12mo 0.375 on a post-restructure history dominated by one committer, while solidus
reads ISI 0.10 and CCI 0.11, with integration running through direct use of core's
ActiveRecord models. Same mechanism, different measured interiors: in this pair,
identical enforcement coexists with agreeing boundary planes and diverging coupling
quality. One fork pair supports no more than that association; the committer-mix
difference between the two histories is a plausible alternative account.

**openproject: the Enforcement Gap flagship.** Six sibling-gem edges are declared in
gemspecs; the measured graph has 80 edges, so 74 are undeclared (violation rate
0.925, every edge site-inspected, scan-verified). The named modules cover 39.8% of
the code, attraction is 0.968, and 19 modules form one strongly connected component.
Yet the change-plane gates pass: CCI 12mo 0.10 and contract stability 0.993. A repo
can look healthy on every longitudinal metric while its declared architecture
describes almost none of its actual structure. This is the strongest single
illustration of why the guidelines gate on declared-vs-actual agreement, not on
change metrics alone.

**home-assistant: the institutional waiver.** Recorded verdict partially-modular,
and the surprise of the corpus. It passes more of the paper's gates than any other
repo (CCI 0.093, ISI 0.90, attraction 0.568, contract stability 0.998, complexity
concentration 2.80, the corpus's only pass), and its hassfest validation is real and
blocking. But the declared manifest graph covers 10.3% of actual import structure:
4,022 of 4,484 cross-integration edges (89.7%) have no manifest counterpart, and
every one is sanctioned by hassfest's own 75-domain allow-list, platform-file idiom,
or grandfather list, while a 70-integration cycle sits in the actual graph. The
enforcement exists and the institution has waived it for the platform core. Three
sibling observations complete the pattern: shopware keeps 8 explicitly forbidden
edges alive behind 13 inline @phpstan-ignore suppressions annotated for the next
major; sylius carries 5 spot-verified edges that contradict its own phparkitect
rules while the check passes green; and posthog runs an airtight tach check around
a declared graph that itself contains a 62-module strongly connected component (the
actual graph's is 56). Enforcement tooling polices consistency with the declaration,
not the quality of what is declared, and sometimes not even that.

## 9. Reliability of judgment steps

What is done. ISI classification followed the two-pass protocol: an automated first
pass over every sampled site, with the snippet, level, and rationale logged per repo
in `data/raw/<repo>/isi-sample.md`. Researcher verification is complete on 12 of 30
repos (recorded `verified_share` 1.0: datatracker, discourse, home-assistant,
kibana, koel, mastodon, OrchardCore, outline, plausible, strapi, vendure, zulip).
Graph verification is complete corpus-wide: 21 repos scan-verified by site
inspection, 9 tool-resolved by ecosystem resolvers.

Two of the three pre-registered obligations are now closed, with results below.

**Reproducibility spot-check: closed, 3/3 reproduced.** Three corpus repos drawn
with seed 20260718 (keycloak, canvas-lms, wagtail) were re-cloned at their pinned
SHAs and re-measured by replaying `data/raw/<repo>/commands.sh` in a clean
environment. All three regenerated metric sets are byte-identical to the committed
snapshots (`data/derived/reproduce-{keycloak,canvas-lms,wagtail}.log`, each ending
in a REPRODUCED verdict on an empty diff).

**Module-map second-pass agreement: closed, 5/5 at or above kappa 0.94.** The
pre-registered second independent pass on 5 randomly drawn repos, scored per file
against the frozen maps (`data/derived/map_agreement.json`):

| Repo | Map method | Files | Percent agreement | Kappa |
|---|---|---|---|---|
| home-assistant | explicit-config | 9,743 | 1.000 | 1.000 |
| magento2 | explicit-config | 13,732 | 1.000 | 1.000 |
| sylius | explicit-config | 2,764 | 1.000 | 1.000 |
| mastodon | structural | 1,464 | 0.997 | 0.994 |
| plausible | structural | 581 | 0.962 | 0.942 |

The magento2 value follows a comparison-harness fix: the first scoring run
(`data/derived/map_agreement_run.log`, 0.704 raw) counted test directories that
the frozen map excludes by rule, a harness defect rather than a map disagreement;
after aligning the harness with the map's test-dir exclusion the two passes agree
exactly. The pattern across the five is consistent: explicit-config maps reproduce
exactly, and the structural maps (the researcher-inferred method) diverge only at
small-namespace margins (mastodon pass 2 split 8 modules into 17 at 0.997 file
agreement; plausible merged 25 into 19 at 0.962).

**D-vs-C ordering check: executed, passes on all three metrics.** The
pre-registered ordering of group D calibration references against group C controls
(`data/derived/ordering_check.json`): newman_q D 0.545 vs C 0.126 (expected D
higher, pass; descriptive after Amendment 1), cycles per module D 0.0 vs C 0.0435
(expected D lower, pass), mean instability D 0.510 vs C 0.533 (expected D lower,
pass, and narrow: the margin is 0.023, so this reading is directional rather than
emphatic). Including the supplementary staged reference added after the
freeze (n=9) moves the D medians to 0.514, 0.0, and 0.500; all three orderings
hold. The frozen n=8 values remain the registered result.

**ISI second rating: executed, kappa 0.847 on the verified subset.** Every ISI
sample in the corpus was independently re-classified against
`analysis/ISI_Classification_Rulebook.md` — a decision tree derived from Khononov's
four integration levels — using only the Site, Pair and Evidence columns, with the
recorded level withheld until after the second rater had committed a label. The same
classifier and prompt ran on all 31 samples, which is what lets reliability measured
on the verified subset transfer to the pending one
(`analysis/ISI-RULEBOOK-PASS.md`, `analysis/isi_reliability.json`):

| Block | Sites | Percent agreement | Kappa | Ordinal-weighted | Contract-binary |
|---|---|---|---|---|---|
| 12 author-verified repos | 239 | 0.904 | 0.847 | 0.795 | 0.833 |
| 19 pending repos | 365 | 0.885 | 0.811 | 0.727 | 0.820 |
| all 31 | 604 | 0.892 | 0.829 | 0.763 | 0.825 |

On the 12 verified repos the first-pass column is the author-verified label, so this
block is a genuine inter-rater comparison and closes the "agreement rate cannot be
reported yet" gap noted in earlier drafts: kappa 0.847 is almost-perfect on the
Landis-Koch bands, and 0.833 on the contract-vs-not distinction the metric actually
consumes. Ordinal weights use Khononov's numeric strengths (contract 1, model 3,
functional 8, intrusive 10); the weighted value being *lower* than the plain one
says the residual disagreements are not confined to adjacent levels.

**Convention drift found by that pass, and its resolution.** Because the second
rating recomputes ISI under both utility-function conventions, the recorded value
could be checked against each. 18 of the 26 repositories with utility sites tracked
the lab's logged convention (a shared domain-free helper counts as functional) and
8 tracked the strict-Khononov reading (it counts as contract), among them the two
with the largest utility caseload, kibana (11 sites) and spree (10). On 3 Oct 2026
the author adopted the Khononov reading: the functional level requires shared
business logic (pp. 125-126, 128), so a domain-free helper passing primitives is the
data-coupling analog and classifies as contract (pp. 134, 143). The rule is written
into `ISI_Classification_Rulebook.md` Section 4 and applied to all 31 samples by
`scripts/isi_apply_convention.py`, which rewrites each `metrics.json` ISI block from
the first-pass labels with utility sites set to contract, maps ofbiz-framework's
lab-local "implementation" label to intrusive, excludes discourse S19 (false
positive) from the denominator, and keeps the previous block under
`isi.pre_convention`. Twenty of 31 values rose, none fell; the largest shift is
vendure (0.65 to 0.95), and kibana and spree are unchanged because their recorded
labels already followed the book. The corpus median moved from 0.425 to 0.475 and
the enforced-vs-unenforced Cliff's delta from +0.80 to +0.71; every ISI figure in
this document reflects the new values. `verified_share` was not touched by the
script: it records author verification, which the convention does not perform.

**Remaining open obligation (T6 stays partial until it closes):**

1. **ISI author verification on the remaining 18 repos.** Their `verified_share`
   is 0.0: backstage, canvas-lms, documenso, elasticsearch, forem, ghost,
   gitlabhq, keycloak, magento2, n8n, ofbiz-framework, openproject, posthog,
   shopware, solidus, spree, sylius, wagtail. The machine second rating above is a
   reliability measurement, not a substitute for that sign-off: `verified_share`
   denotes *author* verification and was deliberately left untouched by the pass.
   The RQ3 ISI delta of +0.71 must still be read as provisional until the author
   closes it, and the verified-only subset delta in Section 5 bounds the exposure
   without removing it. What the pass does change is the size of the task:
   `analysis/ISI-ADJUDICATION-WORKLIST.md` reduces it to 42 sites across those 19
   repositories — the disagreements, tiered so that the 33 which cross the
   contract boundary (the only ones that can move an ISI value) are separated from
   the 9 that cannot. The convention decision is closed (above); the T1 sites that
   were utility cases are settled by it and drop out of the list.

## 10. Threats to validity

Instantiating the pre-registered register with what actually happened.

**Construct.** Adapter deltas from the paper's operationalizations are logged per
repo; the recurring delta is the surface proxy (defined constants, exported symbols,
public types) on the 15 repos without a public-surface convention. Realized n/c
prevalence: 50 of 570 metric rows (8.8%), all reason-coded, concentrated in
api_boundary_ratio (15) and the violations family (22). Merge conventions split 17
squash, 6 merge-commit, 3 rebase, 4 mixed; the per-PR CCI variant was computable on
20 repos and is reported alongside. The granularity confound materialized as
predicted and is handled as a finding (Section 7). ISI sampling covers up to 20
sites per repo, and verification is incomplete (Section 9).

**Internal.** The enforcement-ecosystem confound is real: the enforced arm skews
ts-js and the controls skew Rails. The within-Rails contrast (Section 5) is the
mitigation; ISI separation survives it, and the CCI reversal does not. The
dichotomy's two contestable assignments (home-assistant enforced, magento2
unenforced) are probed by the arm-assignment sensitivity in Section 5; the
boundary-plane separation survives both reassignments. Realized arm
sizes: 17 vs 13 pooled, 4 vs 4 within-Rails. Blind screening held: all 30 inclusion
decisions predate any Study B value, per the dated screening records.

**External.** The population statement is unchanged: results describe 30 active
open-source monolithic codebases meeting the stated criteria, not commercial
codebases and not any wider population. Prevalence claims in Section 3 now carry
dual denominators: the 51 gates-passed screening rows for declaration and blocking
enforcement, and the stratified 30 for everything else. The 30-repo rates are
stratification-conditioned by construction, and even the 51-row rates describe the
gates-passed pool, not ecosystem-wide prevalence.

**Conclusion.** Descriptive stance throughout: rank-based effect sizes with overlap
description, no hypothesis tests. The CCI window sensitivity is reported as three
windows plus per-PR. Two calibration amendments were made, both before subject
measurement, both logged and numbered. The api_boundary_ratio and violation_rate
deltas rest on 3 unenforced repos each and are flagged at every mention.

## 11. Limitations and honest summary

What the data supports. In this corpus, boundary-plane metrics (ISI, API boundary
ratio, violation rate, attraction) separate repos with blocking enforcement from
repos without it, and the separation survives the within-Rails control, the two arm-reassignment
perturbations, and restriction to the verified ISI subset. The measured
dissociation (max |rho| = 0.53, between the two surface-discipline metrics; every
cross-dimension pair below 0.34) is consistent with the paper's composite-gate
design.
Two defaults are confirmed where computable, two need reframing, and two need
revision, each with its evidence in Section 6.

What the data does not support. No causal claim: enforcement adopters may differ
systematically from non-adopters. No claim beyond the population: the results
describe 30 active open-source monolithic codebases meeting the stated criteria.
No claim that CCI discriminates outside its applicability conditions. No claim
about the 15 repos where api_boundary_ratio is not computable, beyond the adoption
fact itself. One reliability item in Section 9 remains open; until it closes, ISI
values on 18 repos carry an unverified-classification caveat and every ISI-based
contrast is provisional.

The honest summary for the paper: the proposed defaults were set on the paper's
4-module reference implementation, and the corpus shows which of them travel.
Boundary discipline is measurable and separates practice. The change-plane defaults
need the applicability conditions and granularity bands this corpus makes explicit.
And the Enforcement Gap, declared architecture diverging from actual structure, is
common in this corpus: 14 of the 19 repos with a measurable declared graph show
violation rates above 0.02 (a descriptive cut chosen for reporting, not a
pre-registered criterion; the full distribution is in Section 4), and the top of
that tail runs from shopware (0.75) through OrchardCore (0.852) and home-assistant
(0.897) to openproject (0.925). The count describes these 19 repos, not a wider
population.
