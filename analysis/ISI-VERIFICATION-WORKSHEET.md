# ISI Author-Verification Worksheet

The one open obligation before the ISI results lose their provisional marker.
Pending: 19 repos. For each: open the sample file, check every
classification against its snippet (contract / model / functional / intrusive),
correct in place if needed, then set `isi.verified_share` to 1.0 in the repo's
metrics.json and note any corrections. Re-run `python3 scripts/aggregate.py`
and `python3 scripts/summary_stats.py` afterward if any value changed.

**Start from the worklist, not from the samples.** A machine second rating has since
re-classified all 604 sites against `analysis/ISI_Classification_Rulebook.md`
(`analysis/ISI-RULEBOOK-PASS.md`). It agrees with the author on 90.4 % of the sites
already verified, kappa 0.847. It does **not** set `verified_share` anywhere — that
field denotes author verification and a machine rating is a second rater, not a
sign-off. What it does is shrink the reading: `analysis/ISI-ADJUDICATION-WORKLIST.md`
lists the 42 sites in these 19 repositories where the two raters disagree, with the
33 that cross the contract boundary (the only ones that can move an ISI value)
separated from the 9 that cannot. Working the worklist first and the full samples
second turns this from a 604-site re-read into a 42-site adjudication plus one
metric-definition decision (the utility-function convention, §3 of the pass report).
Ticking a box below still means the author read that repository's sample.

- [ ] **abpframework/abp** (10 sites): [data/raw/abp/isi-sample.md](data/raw/abp/isi-sample.md)
- [ ] **backstage/backstage** (20 sites): [data/raw/backstage/isi-sample.md](data/raw/backstage/isi-sample.md)
- [ ] **instructure/canvas-lms** (20 sites): [data/raw/canvas-lms/isi-sample.md](data/raw/canvas-lms/isi-sample.md)
- [ ] **documenso/documenso** (20 sites): [data/raw/documenso/isi-sample.md](data/raw/documenso/isi-sample.md)
- [ ] **elastic/elasticsearch** (20 sites): [data/raw/elasticsearch/isi-sample.md](data/raw/elasticsearch/isi-sample.md)
- [ ] **forem/forem** (20 sites): [data/raw/forem/isi-sample.md](data/raw/forem/isi-sample.md)
- [ ] **TryGhost/Ghost** (20 sites): [data/raw/ghost/isi-sample.md](data/raw/ghost/isi-sample.md)
- [ ] **gitlabhq/gitlabhq** (20 sites): [data/raw/gitlabhq/isi-sample.md](data/raw/gitlabhq/isi-sample.md)
- [ ] **keycloak/keycloak** (20 sites): [data/raw/keycloak/isi-sample.md](data/raw/keycloak/isi-sample.md)
- [ ] **magento/magento2** (20 sites): [data/raw/magento2/isi-sample.md](data/raw/magento2/isi-sample.md)
- [ ] **n8n-io/n8n** (20 sites): [data/raw/n8n/isi-sample.md](data/raw/n8n/isi-sample.md)
- [ ] **apache/ofbiz-framework** (20 sites): [data/raw/ofbiz-framework/isi-sample.md](data/raw/ofbiz-framework/isi-sample.md)
- [ ] **opf/openproject** (20 sites): [data/raw/openproject/isi-sample.md](data/raw/openproject/isi-sample.md)
- [ ] **posthog** (20 sites): [data/raw/posthog/isi-sample.md](data/raw/posthog/isi-sample.md)
- [ ] **shopware/shopware** (20 sites): [data/raw/shopware/isi-sample.md](data/raw/shopware/isi-sample.md)
- [ ] **solidusio/solidus** (20 sites): [data/raw/solidus/isi-sample.md](data/raw/solidus/isi-sample.md)
- [ ] **spree/spree** (20 sites): [data/raw/spree/isi-sample.md](data/raw/spree/isi-sample.md)
- [ ] **Sylius/Sylius** (20 sites): [data/raw/sylius/isi-sample.md](data/raw/sylius/isi-sample.md)
- [ ] **wagtail/wagtail** (20 sites): [data/raw/wagtail/isi-sample.md](data/raw/wagtail/isi-sample.md)
