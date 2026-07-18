# Corpus Selection (Stratification to 30)

Date: 2026-07-18. Input: 59 screening rows (data/screening/*.json), 51 gates-passed.
Output: data/repos.csv (30 included; 21 gates-passed rows carry
not-selected-stratification). Selection encoded in scripts/screening_to_csv.py;
this file is the rationale. Blind-screening note: every inclusion decision below
uses only screening-row facts (gates, enforcement category, group, ecosystem,
module counts); no Study B metric existed when it was made.

## Constraints applied (pre-registered)

- Ecosystem targets: 8 ruby-rails, 8 ts-js, 5 python, 4 php, 3 jvm, 2 other -> met exactly (other = dotnet + elixir).
- RQ3 arms: >= 8 blocking-enforced and >= 8 unenforced -> met with margin (17 enforced-blocking, 12 unenforced/declared-only, 1 dedicated-not-blocking middle case).
- Within-Rails contrast: 4 enforced (gitlab dedicated; spree, solidus, canvas-lms structural) vs 4 unenforced (openproject, discourse declared-only; mastodon, forem controls).
- Groups: A = 4 (gitlab, kibana, home-assistant, elasticsearch: one per major ecosystem, time-boxed), B = 21, C = 5 controls (mastodon, forem, outline, datatracker, koel).

## Tie-break rationale within strata (profile diversity, then measurement cost)

- ts-js: kept the enforcement-flavor spread (full-graph kibana/backstage, ratchet n8n, rule-set Ghost/strapi, structural vendure, declared-only documenso, control outline); dropped cal.com and twenty (directional/coarse dedicated variants already represented), medusa (structural represented; workflow-layer profile noted for a possible annex), appsmith (JVM-structural covered by keycloak).
- python: kept home-assistant (A; declared edges + blocking validation), posthog (declared graph + dual dedicated tools), zulip (extreme core-dominance discrimination case), wagtail (declared-unenforced, near-total coverage), datatracker (control). Dropped odoo (A redundancy with HA's declared-graph profile at lower cost), sentry (split-brain enforced-partition caveat + 1.35M cost), saleor/netbox/erpnext (declared-unenforced Django already represented by wagtail).
- php: shopware + sylius (dedicated blocking), magento2 (full declared graph + first-party checker not visibly blocking: the middle category, high evidentiary value), koel (control). Dropped moodle (A, giant, declared-unenforced represented), nextcloud/joomla/dolibarr/pimcore (declared-unenforced variants).
- jvm: keycloak (structural + SPI contracts), elasticsearch (A, dual declaration layers), ofbiz (declared-none). Dropped liferay (8.2M/1696 modules: cost; richest ground truth noted for annex).
- other: OrchardCore (dotnet, structural, feature-edge declared graph) + plausible (elixir, convention-only unenforced) to balance arms and add two ecosystems. Dropped grafana/metabase (dedicated-blocking already abundant), DNN/nopCommerce (structural represented).

## Consequences to state in the write-up

- The not-selected pool (21) skews toward declared-unenforced and giant repos; prevalence claims (Study A) use all 51 gates-passed rows, distributions (Study B) use the 30.
- Dropped high-value profiles (liferay OSGi, metabase kondo graph, medusa workflow layer, sentry split-brain) are annex candidates, not corpus members.
