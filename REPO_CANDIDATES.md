# Repository Candidates (rationale doc — the machine-readable frame is repos.json)

**Status: merged into `repos.json` on 2026-07-17.** Every seed below now exists as a group-tagged entry there (A/B/C corpus seeds, D calibration, X annex); this file keeps the per-ecosystem rationale and screening notes. Screening works from repos.json and produces `data/repos.csv`. Screening order: verify (1) still a monolith at HEAD, (2) activity gate, (3) module map viability, (4) license permits analysis. Record every exclusion with reason. Stars/activity claims below are from prior knowledge and MUST be re-verified live during screening.

## Ruby / Rails (target ~8) — richest boundary-tooling ecosystem (packwerk)
| Repo | Why |
|---|---|
| discourse/discourse | Large production Rails monolith, plugin architecture |
| gitlab-org/gitlab (mirror: gitlabhq/gitlabhq) | Canonical mega-monolith; bounded-context work documented (WARNING: size; may exceed practical analysis budget, keep as stretch) |
| mastodon/mastodon | Production Rails monolith |
| forem/forem | dev.to platform, Rails |
| chatwoot/chatwoot | Rails + Vue support platform |
| solidusio/solidus | E-commerce, engine-based modularity |
| spree/spree | E-commerce, engines |
| opf/openproject | Rails, module concept in-app |
| redmine/redmine | Long-lived (20y) Rails monolith, plugin system |
| alphagov/whitehall | GOV.UK publishing monolith |

## TypeScript / JavaScript (target ~8) — Nx/turbo tooling comparable to the paper's reference implementation
| Repo | Why |
|---|---|
| calcom/cal.com | Turborepo modular monolith |
| twentyhq/twenty | CRM, Nx workspace |
| documenso/documenso | Turborepo |
| ghost/ghost | Long-lived Node monolith |
| n8n-io/n8n | Workflow platform, pnpm workspace modules |
| strapi/strapi | CMS, monorepo packages |
| appsmith/appsmithorg | Java+TS platform (check monolith status) |
| medusajs/medusa | E-commerce modules (verify: may have gone distributed) |
| vendure-ecommerce/vendure | Plugin-modular commerce core |
| outline/outline | Node/React knowledge base |

## Python (target ~5) — import-linter/Django-apps ecosystem
| Repo | Why |
|---|---|
| zulip/zulip | Django monolith, high engineering discipline |
| saleor/saleor | Django commerce (verify current architecture) |
| wagtail/wagtail | Django CMS, app-modular |
| django-oscar/django-oscar | App-per-domain commerce |
| getsentry/sentry | Historically monolithic Django platform (check current split state) |
| netbox-community/netbox | Django apps |
| ietf-tools/datatracker | Long-lived Django monolith |

## PHP (target ~4)
| Repo | Why |
|---|---|
| shopware/shopware | Commerce platform, domain modules, deptrac usage |
| sylius/sylius | Symfony commerce, component modularity |
| pimcore/pimcore | Platform monolith |
| monicahq/monica | Laravel CRM |
| koel/koel | Laravel app (smaller; screening will decide) |

## JVM / other (target ~3-5)
| Repo | Why |
|---|---|
| spring-projects/spring-modulith examples + real adopters found via GitHub search `@ApplicationModule` | The one ecosystem with first-class declared modules |
| keycloak/keycloak | Java platform monolith |
| openmrs/openmrs-core | Modular medical records platform |
| plausible/analytics | Elixir monolith (contexts = module map) |
| hexpm/hexpm or supabase/supabase studio | screening decides |

## Screening notes

- Prefer repos where BOTH groups of RQ3 get members: packwerk/import-linter/Nx-boundaries adopters (enforced) vs structurally modular but unenforced.
- GitLab and Sentry are high-value but heavy; time-box their analysis or demote to stretch goals.
- For every included repo, capture the enforcement tool version and config in `data/raw/<repo>/` (config files are primary evidence for Study A).
- Licenses: analysis of public code is fine; do not vendor source into the lab repo beyond config excerpts needed as evidence.
