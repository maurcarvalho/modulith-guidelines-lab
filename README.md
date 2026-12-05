# Guideline Metrics in Open-Source Monoliths

**A 30-repository empirical study of modular-monolith boundary practices: what teams
declare, what they enforce, and what the proposed guideline thresholds look like
against real systems.**

![screened](https://img.shields.io/badge/screened-59_repos-blue)
![corpus](https://img.shields.io/badge/measured-30_repos-blue)
![datapoints](https://img.shields.io/badge/metric_rows-570-blue)
![reproduced](https://img.shields.io/badge/spot--check-3%2F3_byte--identical-brightgreen)
![map-reliability](https://img.shields.io/badge/map_agreement-%CE%BA_0.94--1.00-brightgreen)
![freeze](https://img.shields.io/badge/data-frozen_v2-informational)

This repository is the replication package for the empirical study accompanying the
paper *Architectural Guidelines for Preserving Modularity in Evolving Monolithic
Applications* (under review; author identities withheld). The paper proposes six
guidelines (G1-G6) with numeric thresholds. This study puts those thresholds in
front of 30 active open-source monoliths and reports, without forcing agreement,
which ones practice confirms, which need reframing, and which need revision.

**Every number here is reproducible**: pinned SHAs, persisted commands, schema-validated
tables, byte-identical regeneration demonstrated on a random spot-check.

**Measured systems include** [GitLab](https://github.com/gitlabhq/gitlabhq) (1.2M LOC,
53 bounded contexts), [Kibana](https://github.com/elastic/kibana) (4.8M LOC, 1,230
declared plugins), [Elasticsearch](https://github.com/elastic/elasticsearch) (2.2M LOC,
182 modules), [Home Assistant](https://github.com/home-assistant/core) (1,355
integrations), [Discourse](https://github.com/discourse/discourse),
[Backstage](https://github.com/backstage/backstage) (229 packages),
[Magento 2](https://github.com/magento/magento2), [Keycloak](https://github.com/keycloak/keycloak),
[Ghost](https://github.com/TryGhost/Ghost), [n8n](https://github.com/n8n-io/n8n),
[Strapi](https://github.com/strapi/strapi), [PostHog](https://github.com/PostHog/posthog),
[Mastodon](https://github.com/mastodon/mastodon), [Canvas LMS](https://github.com/instructure/canvas-lms),
and [OpenProject](https://github.com/opf/openproject); the screened pool of 59 also
covers [Grafana](https://github.com/grafana/grafana), [Odoo](https://github.com/odoo/odoo),
[Moodle](https://github.com/moodle/moodle), [Sentry](https://github.com/getsentry/sentry),
[Nextcloud](https://github.com/nextcloud/server), [Metabase](https://github.com/metabase/metabase),
[cal.com](https://github.com/calcom/cal.com), and [Liferay](https://github.com/liferay/liferay-portal)
(all screening rows retained with reasons in [`data/repos.csv`](data/repos.csv)).

---

## Navigate

| I want to... | Go to |
|---|---|
| Read the results | [`analysis/FINDINGS.md`](analysis/FINDINGS.md) (the full write-up) or the summary below |
| See what a skeptical reviewer said | [`analysis/REVIEW-CHECK.md`](analysis/REVIEW-CHECK.md) |
| Check one repository's evidence | [Corpus table](#the-corpus-30-repositories) below: card, map, and raw data per repo |
| Reproduce a published number | [`docs/HOWTO-REPLICATE.md`](docs/HOWTO-REPLICATE.md), then `data/raw/<repo>/commands.sh` |
| Understand the protocol | [`EXPERIMENT_DESIGN.md`](EXPERIMENT_DESIGN.md) → [`MEASUREMENT_PLAYBOOK.md`](MEASUREMENT_PLAYBOOK.md) → [`ANALYSIS_PLAN.md`](ANALYSIS_PLAN.md) |
| Audit the instrument | [`analysis/CALIBRATION.md`](analysis/CALIBRATION.md) (8 reference systems, amendment log, plus 1 supplementary staged reference) |
| Audit the sampling | [`analysis/SELECTION.md`](analysis/SELECTION.md) + [`data/repos.csv`](data/repos.csv) (all 59 candidates, every exclusion coded) |
| Query the data | [`data/derived/`](data/derived/) CSVs, schema in [`data/datapackage.json`](data/datapackage.json), meanings in [`data/DICTIONARY.md`](data/DICTIONARY.md) |
| Check standards compliance | [`docs/STANDARDS-CHECKLIST.md`](docs/STANDARDS-CHECKLIST.md) (SIGSOFT Empirical Standards self-assessment) |

---

## Findings at a glance

Data freeze `data-freeze-v2`. Full detail with per-claim traceability in
[`analysis/FINDINGS.md`](analysis/FINDINGS.md).

### 1. The Enforcement Gap is real and measurable

45 of 51 gates-passed monoliths declare module boundaries in a machine-readable form,
but only 28 verify them as a blocking CI check. Among the 19 corpus repos with a
measurable declared graph, 14 carry actual dependencies beyond their declarations,
with violation rates up to **0.925** (openproject: 74 of 80 real edges undeclared).
One subject keeps explicitly forbidden edges alive behind inline lint suppressions
annotated "will be fixed with the next major."

Enforcement itself comes in **six recurring shapes**, from full-graph checkers
(kibana, backstage) through ratchets (n8n's 168-issue baseline) and compiler-enforced
structure, down to identity-only cops and one case of institutional self-waiver
(home-assistant: 89.7% of cross-integration edges sanctioned by the enforcement
tool's own allow-lists).

### 2. Contract-level metrics separate enforced from unenforced repos

![Enforced vs unenforced split](analysis/figures/png/enforced-split.png)

Integration Strength Index separates the arms at Cliff's delta **+0.71** (medians
0.70 vs 0.40; +1.00 on the author-verified subset, provisional pending full
verification; values follow the utility-function convention adopted 3 Oct 2026,
see FINDINGS Section 9), Newman Q at **+0.62**, violation rate at **-0.33**. The separations
survive arm-reassignment sensitivity checks. Change coupling (CCI) does not separate
the arms pooled; the study documents three applicability conditions (active
multi-stream history, map coverage of the changed code, partition granularity) under
which it becomes informative.

### 3. Where the proposed thresholds actually sit

![Threshold metric distributions](analysis/figures/png/metric-strips.png)

| Threshold | Observed | Verdict |
|---|---|---|
| Dependency Attraction <= 0.8 | admits 11/30, sits mid-distribution | **consistent**, granularity caveat |
| API Boundary Ratio >= 0.95 | admits 7/15 where computable | **consistent**; the 15 n/c repos lack any public-surface convention, itself an Enforcement Gap datum |
| CCI <= 0.2 | admits 10/29 | **reframe** with applicability conditions |
| ISI >= 0.8 | admits 8/30, enforced median 0.70 | **reframe** as aspirational target |
| Complexity Concentration <= 3.0 | admits 1/30 | **revise**: residual-dominated at repo scale |
| Contract Stability >= 0.9 | admits 28/28 (median 0.9971) | **revise**: inert in the wild |

![Threshold sensitivity sweeps](analysis/figures/png/sensitivity.png)

### 4. The metrics measure different things

![Metric correlation matrix](analysis/figures/png/metric-correlation.png)

The largest pairwise Spearman correlation among the threshold metrics is **0.42**.
No single metric proxies the others, which is consistent with the paper's
composite-gate design. The corpus shows every dissociation pattern: repos with clean
static boundaries and high change coupling (strapi, n8n), honest declarations around
a tightly coupled interior (magento2's 48-module cycle), and a fork pair (spree vs
solidus) whose shared architecture diverges on evolution metrics.

### 5. The pervasive topology: modular edge, monolithic heart

In 13 of 30 repos the named modules cover the periphery while a residual core holds
37-90% of the source. Controls fail uniformly whenever coverage permits measurement
(datatracker: a 24-app cycle at 0.948 map coverage). Only one large subject
(elasticsearch) shows a fully acyclic actual module graph. String and runtime
channels rival or exceed the import graph (ofbiz: 9,193 string-dispatch sites vs
7,197 imports), which is why every measurement quantifies them per repo.

---

## The selection pipeline

![Selection flow](analysis/figures/png/selection-flow.png)

59 candidates screened blind (inclusion decisions frozen before any metric was
computed), 8 excluded by mechanical gates with closed-vocabulary reasons, 51 passed,
30 selected by pre-registered stratification. Every candidate keeps its row and its
reason in [`data/repos.csv`](data/repos.csv).

## The corpus: 30 repositories

Groups: **A** large flagship claimants, **B** production claimants, **C** no-claim
controls. Enforcement is the screening-time Study A fact (declaration mechanism +
blocking CI). Per repo: a one-page evidence card, the frozen module map, and the raw
measurement outputs including the exact commands that produced every number.

| Repository | Grp | Ecosystem | App LOC | Modules | Enforcement | Evidence |
|---|---|---|---|---|---|---|
| [discourse/discourse](https://github.com/discourse/discourse) | B | ruby-rails | 875k | 44 | declared-only | [card](analysis/repo-cards/discourse.md) · [map](data/module-maps/discourse.md) · [raw](data/raw/discourse/) |
| [forem/forem](https://github.com/forem/forem) | C | ruby-rails | 157k | 26 | none | [card](analysis/repo-cards/forem.md) · [map](data/module-maps/forem.md) · [raw](data/raw/forem/) |
| [gitlabhq/gitlabhq](https://github.com/gitlabhq/gitlabhq) | A | ruby-rails | 1231k | 53 | dedicated +blocking | [card](analysis/repo-cards/gitlabhq.md) · [map](data/module-maps/gitlabhq.md) · [raw](data/raw/gitlabhq/) |
| [instructure/canvas-lms](https://github.com/instructure/canvas-lms) | B | ruby-rails | 1050k | 58 | structural +blocking | [card](analysis/repo-cards/canvas-lms.md) · [map](data/module-maps/canvas-lms.md) · [raw](data/raw/canvas-lms/) |
| [mastodon/mastodon](https://github.com/mastodon/mastodon) | C | ruby-rails | 168k | 7 | none | [card](analysis/repo-cards/mastodon.md) · [map](data/module-maps/mastodon.md) · [raw](data/raw/mastodon/) |
| [opf/openproject](https://github.com/opf/openproject) | B | ruby-rails | 396k | 30 | declared-only | [card](analysis/repo-cards/openproject.md) · [map](data/module-maps/openproject.md) · [raw](data/raw/openproject/) |
| [solidusio/solidus](https://github.com/solidusio/solidus) | B | ruby-rails | 67k | 7 | structural +blocking | [card](analysis/repo-cards/solidus.md) · [map](data/module-maps/solidus.md) · [raw](data/raw/solidus/) |
| [spree/spree](https://github.com/spree/spree) | B | ruby-rails | 136k | 5 | structural +blocking | [card](analysis/repo-cards/spree.md) · [map](data/module-maps/spree.md) · [raw](data/raw/spree/) |
| [backstage/backstage](https://github.com/backstage/backstage) | B | ts-js | 326k | 229 | dedicated +blocking | [card](analysis/repo-cards/backstage.md) · [map](data/module-maps/backstage.md) · [raw](data/raw/backstage/) |
| [documenso/documenso](https://github.com/documenso/documenso) | B | ts-js | 166k | 11 | declared-only | [card](analysis/repo-cards/documenso.md) · [map](data/module-maps/documenso.md) · [raw](data/raw/documenso/) |
| [elastic/kibana](https://github.com/elastic/kibana) | A | ts-js | 4832k | 1230 | dedicated +blocking | [card](analysis/repo-cards/kibana.md) · [map](data/module-maps/kibana.md) · [raw](data/raw/kibana/) |
| [n8n-io/n8n](https://github.com/n8n-io/n8n) | B | ts-js | 1543k | 56 | dedicated +blocking | [card](analysis/repo-cards/n8n.md) · [map](data/module-maps/n8n.md) · [raw](data/raw/n8n/) |
| [outline/outline](https://github.com/outline/outline) | C | ts-js | 180k | 23 | declared-only | [card](analysis/repo-cards/outline.md) · [map](data/module-maps/outline.md) · [raw](data/raw/outline/) |
| [strapi/strapi](https://github.com/strapi/strapi) | B | ts-js | 237k | 37 | dedicated +blocking | [card](analysis/repo-cards/strapi.md) · [map](data/module-maps/strapi.md) · [raw](data/raw/strapi/) |
| [TryGhost/Ghost](https://github.com/TryGhost/Ghost) | B | ts-js | 369k | 33 | dedicated +blocking | [card](analysis/repo-cards/Ghost.md) · [map](data/module-maps/Ghost.md) · [raw](data/raw/Ghost/) |
| [vendure-ecommerce/vendure](https://github.com/vendure-ecommerce/vendure) | B | ts-js | 239k | 11 | structural +blocking | [card](analysis/repo-cards/vendure.md) · [map](data/module-maps/vendure.md) · [raw](data/raw/vendure/) |
| [home-assistant/core](https://github.com/home-assistant/core) | A | python | 1100k | 1355 | structural +blocking | [card](analysis/repo-cards/OrchardCore.md) · [map](data/module-maps/OrchardCore.md) · [raw](data/raw/OrchardCore/) |
| [ietf-tools/datatracker](https://github.com/ietf-tools/datatracker) | C | python | 125k | 33 | declared-only | [card](analysis/repo-cards/datatracker.md) · [map](data/module-maps/datatracker.md) · [raw](data/raw/datatracker/) |
| [PostHog/posthog](https://github.com/PostHog/posthog) | B | python | 2383k | 74 | dedicated +blocking | [card](analysis/repo-cards/posthog.md) · [map](data/module-maps/posthog.md) · [raw](data/raw/posthog/) |
| [wagtail/wagtail](https://github.com/wagtail/wagtail) | B | python | 107k | 22 | declared-only | [card](analysis/repo-cards/wagtail.md) · [map](data/module-maps/wagtail.md) · [raw](data/raw/wagtail/) |
| [zulip/zulip](https://github.com/zulip/zulip) | B | python | 318k | 5 | declared-only | [card](analysis/repo-cards/zulip.md) · [map](data/module-maps/zulip.md) · [raw](data/raw/zulip/) |
| [koel/koel](https://github.com/koel/koel) | C | php | 63k | 8 | none | [card](analysis/repo-cards/koel.md) · [map](data/module-maps/koel.md) · [raw](data/raw/koel/) |
| [magento/magento2](https://github.com/magento/magento2) | B | php | 1107k | 222 | dedicated | [card](analysis/repo-cards/magento2.md) · [map](data/module-maps/magento2.md) · [raw](data/raw/magento2/) |
| [shopware/shopware](https://github.com/shopware/shopware) | B | php | 741k | 12 | dedicated +blocking | [card](analysis/repo-cards/shopware.md) · [map](data/module-maps/shopware.md) · [raw](data/raw/shopware/) |
| [Sylius/Sylius](https://github.com/Sylius/Sylius) | B | php | 114k | 41 | dedicated +blocking | [card](analysis/repo-cards/Sylius.md) · [map](data/module-maps/Sylius.md) · [raw](data/raw/Sylius/) |
| [apache/ofbiz-framework](https://github.com/apache/ofbiz-framework) | B | jvm | 568k | 32 | declared-only | [card](analysis/repo-cards/ofbiz-framework.md) · [map](data/module-maps/ofbiz-framework.md) · [raw](data/raw/ofbiz-framework/) |
| [elastic/elasticsearch](https://github.com/elastic/elasticsearch) | A | jvm | 2212k | 182 | structural +blocking | [card](analysis/repo-cards/elasticsearch.md) · [map](data/module-maps/elasticsearch.md) · [raw](data/raw/elasticsearch/) |
| [keycloak/keycloak](https://github.com/keycloak/keycloak) | B | jvm | 488k | 19 | structural +blocking | [card](analysis/repo-cards/keycloak.md) · [map](data/module-maps/keycloak.md) · [raw](data/raw/keycloak/) |
| [OrchardCMS/OrchardCore](https://github.com/OrchardCMS/OrchardCore) | B | dotnet | 325k | 95 | structural +blocking | [card](analysis/repo-cards/OrchardCore.md) · [map](data/module-maps/OrchardCore.md) · [raw](data/raw/OrchardCore/) |
| [plausible/analytics](https://github.com/plausible/analytics) | B | elixir | 92k | 24 | none | [card](analysis/repo-cards/plausible.md) · [map](data/module-maps/plausible.md) · [raw](data/raw/plausible/) |

Instrument calibration ran first on 8 designed reference implementations (group D,
outside the corpus): [`analysis/CALIBRATION.md`](analysis/CALIBRATION.md). One
pre-registered gate metric (Newman Q) failed its own calibration and was demoted to a
descriptive companion by a numbered amendment; that audit trail is the point.

A ninth designed reference was added after the verdict as a supplementary staged
case: [railswhey/app](https://github.com/railswhey/app), one Rails application
published as 28 branches of increasing structure
([report](data/raw/railswhey-app/monotonicity.md) ·
[map](data/module-maps/railswhey-app.md) · [raw](data/raw/railswhey-app/)). The
instrument locates the reference's boundary rule at the stage that introduces it
(cross-domain edges 4 to 0, then 0 violations through the final stage). It is outside
the corpus and does not change the calibration verdict or any corpus number.

---

## Reliability record

| Check | Result |
|---|---|
| Metric regeneration (random 3-repo spot-check, seed 20260718) | 3/3 byte-identical (keycloak, canvas-lms, wagtail) |
| Independent module-map re-derivation (random 5 repos) | agreement 0.96-1.00, kappa 0.94-1.00; explicit-config maps reproduce exactly |
| Pre-registered calibration ordering check (D vs C) | passes all three metrics |
| Schema validation | 59/30/570 rows clean against [`data/datapackage.json`](data/datapackage.json) |
| Adversarial review (two skeptical reviewer passes) | verdicts and applied fixes in [`analysis/REVIEW-CHECK.md`](analysis/REVIEW-CHECK.md) |
| ISI author verification | complete on 12/30 repos, pending on 18; ISI results marked provisional |

## Replication quick start

```bash
make env-check     # git, python, cloc
make validate      # schema-check the shipped tables
make figures       # regenerate all figures from the derived tables
make reproduce REPO=keycloak   # re-execute one repo's commands.sh and diff metrics
```

Full pipeline (calibrate → screen → measure → aggregate) and the
verify-a-single-number recipe: [`docs/HOWTO-REPLICATE.md`](docs/HOWTO-REPLICATE.md).

Requirements: git >= 2.40, Python >= 3.9, `cloc`; per-ecosystem extractors installed
on demand; versions pinned in [`scripts/ENVIRONMENT.md`](scripts/ENVIRONMENT.md).
Full-history clones of the corpus need roughly 40-80 GB in `workdir/` (never
committed).

## Reproducibility contract

1. Every repository is pinned to a commit SHA in `data/repos.csv`; all metrics are recomputable from SHA + script + pinned tool version. Re-execution requires no LLM; see the AI-assistance section for the role LLM agents played in producing the recorded values.
2. Every command that produced a recorded value is persisted, in order, in `data/raw/<repo>/commands.sh`.
3. Non-computable metrics are recorded as `n/c` with a closed-vocabulary reason code (`data/DICTIONARY.md`), never silently dropped.
4. All flat tables conform to `data/datapackage.json`; `make validate` enforces types, enums, keys, and cross-field rules.
5. Module mapping is a logged decision per repository (`data/module-maps/<repo>.md`), frozen at screening.
6. Instrument changes after first calibration results are numbered, dated amendments in `analysis/CALIBRATION.md`; the git history of this package is the pre-registration trail.

## Use of AI assistance (disclosed)

The role of LLM agents in this package is larger than a single step and is stated
precisely here, mirroring the AI-use controls declared in the paper.

LLM evaluator agents (`agents/`) orchestrated the measurement and wrote the per-repo
extraction code: one stack-expert agent per ecosystem, all bound to the shared
protocol (`agents/EVALUATION-PROTOCOL.md`) and output schema. Every recorded metric
value originates from an executed command persisted in `data/raw/<repo>/commands.sh`
and is reproducible without an LLM by replaying those commands against the pinned
SHA, demonstrated byte-identical on a random three-repo spot-check. "Scan-verified"
in the operationalization matrix means site inspection performed inside this
agent-orchestrated pipeline, not independent human inspection.

ISI classification is an LLM first pass with every classification logged alongside
its code snippet in `data/raw/<repo>/isi-sample.md`. Author verification is per-repo
and full-sample: complete on 12 of 30 repos, pending on 18; ISI-based results are
marked provisional in `analysis/FINDINGS.md` until it completes.

## Corpus structure and sampling frame

| Group | Role | In the 30-repo corpus? |
|---|---|---|
| **A** | Very large codebases with explicit modularity claims | Yes (4: gitlabhq, kibana, home-assistant, elasticsearch) |
| **B** | Large production applications with modularity claims | Yes (21) |
| **C** | Monoliths with no modularity claim | Yes (5 controls) |
| **D** | Designed reference modular monoliths | No: instrument calibration |
| **X** | Non-application giants (kernel, IDE, browser) | No: out of population |
| **TOOL** | Boundary-enforcement instruments | Never measured |

The machine-readable frame is [`repos.json`](repos.json) (79 group-tagged entries);
per-ecosystem rationale in [`REPO_CANDIDATES.md`](REPO_CANDIDATES.md).

## Data availability

This package is archived as an immutable deposit with a DOI at submission time:
**DOI: [to be minted at deposit]**. Until then, this repository tree at tag
`data-freeze-v2` is the authoritative version.

## License

See [`LICENSE`](LICENSE). Code under MIT; derived data tables under CC BY 4.0. The
copyright holder line is withheld during anonymous review and completed upon
acceptance.
