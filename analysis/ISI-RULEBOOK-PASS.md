# ISI rulebook pass — reliability and dual-convention results

Machine-executed second rating of every Integration Strength Index sample in the
corpus, produced by re-classifying each site against
`analysis/ISI_Classification_Rulebook.md` **blind** — using only the Site, Pair and
Evidence columns of `data/raw/<repo>/isi-sample.md`, deciding a label before
looking at the recorded one. The same classifier and the same prompt were used for
all 31 repositories, which is what makes the reliability measured on the
author-verified subset transferable to the pending one.

**This pass does not change `isi.verified_share` anywhere.** That field denotes
*author* verification. A machine rating is a second rater, not the author's
sign-off, and recording it as such would misstate provenance in a paper under
review. What the pass produces instead is a reliability coefficient and a short
adjudication list.

## 1. Reliability

Cohen's kappa between the recorded first-pass labels and the independent rulebook
pass. Ordinal weights use Khononov's numeric integration strengths (contract 1,
model 3, functional 8, intrusive 10), linearly normalised. The contract-binary
column collapses the four levels to contract vs not-contract, which is the only
distinction the ISI metric actually consumes.

| Block | Sites | Agreement | kappa (plain) | kappa (ordinal) | kappa (contract binary) |
|---|---|---|---|---|---|
| 12 author-verified repos | 239 | 0.904 | 0.847 | 0.795 | 0.833 |
| 19 pending repos | 365 | 0.885 | 0.811 | 0.727 | 0.820 |
| all 31 repos | 604 | 0.892 | 0.829 | 0.763 | 0.825 |

On the 12 repositories the author has already verified, the first-pass column *is*
the author-verified label, so this block is a true inter-rater comparison:
kappa = 0.847 plain (almost perfect on the Landis-Koch
bands), 0.795 ordinal-weighted, 0.833
on the contract binary. The 19-repo block measures classifier stability rather than
agreement with a human, because no verified label exists there yet — but the two
blocks sit close enough together that the reliability established on the verified
subset is a defensible estimate for the pending one.

## 2. Per repository

`ISI recorded` is the value currently in `data/raw/<repo>/metrics.json`.
`ISI conservative` and `ISI book-faithful` are the rulebook pass recomputed under
the two utility-function conventions (see §3).

| Repo | Status | Sites | Agree | kappa | ISI recorded | ISI conservative | ISI book-faithful | delta |
|---|---|---|---|---|---|---|---|---|
| abp | pending | 10 | 1.00 | 1.00 | 0.4 | 0.40 | 0.40 | +0.00 |
| backstage | pending | 20 | 1.00 | 1.00 | 0.9 | 0.65 | 0.90 | +0.25 |
| canvas-lms | pending | 20 | 0.75 | 0.57 | 0.55 | 0.55 | 0.70 | +0.15 |
| datatracker | author-verified | 20 | 0.95 | 0.92 | 0.4 | 0.30 | 0.45 | +0.15 |
| discourse | author-verified | 19 | 0.84 | 0.73 | 0.5263 | 0.53 | 0.63 | +0.11 |
| documenso | pending | 20 | 0.80 | 0.71 | 0.15 | 0.15 | 0.25 | +0.10 |
| elasticsearch | pending | 20 | 0.75 | 0.59 | 0.4 | 0.50 | 0.55 | +0.05 |
| forem | pending | 20 | 0.90 | 0.64 | 0.0 | 0.05 | 0.10 | +0.05 |
| ghost | pending | 20 | 1.00 | 1.00 | 0.85 | 0.80 | 0.85 | +0.05 |
| gitlabhq | pending | 20 | 0.95 | 0.92 | 0.5 | 0.45 | 0.50 | +0.05 |
| home-assistant | author-verified | 20 | 0.90 | 0.47 | 0.85 | 0.90 | 0.95 | +0.05 |
| keycloak | pending | 20 | 0.95 | 0.90 | 0.45 | 0.50 | 0.50 | +0.00 |
| kibana | author-verified | 20 | 0.95 | 0.83 | 0.85 | 0.25 | 0.80 | +0.55 |
| koel | author-verified | 20 | 1.00 | 1.00 | 0.3 | 0.30 | 0.35 | +0.05 |
| magento2 | pending | 20 | 0.85 | 0.77 | 0.45 | 0.45 | 0.50 | +0.05 |
| mastodon | author-verified | 20 | 0.95 | 0.90 | 0.0 | 0.00 | 0.10 | +0.10 |
| n8n | pending | 20 | 0.70 | 0.44 | 0.65 | 0.60 | 0.65 | +0.05 |
| ofbiz-framework | pending | 15 | 1.00 | 1.00 | 0.3 | 0.40 | 0.67 | +0.27 |
| openproject | pending | 20 | 1.00 | 1.00 | 0.25 | 0.25 | 0.40 | +0.15 |
| orchardcore | author-verified | 20 | 1.00 | 1.00 | 0.85 | 0.85 | 0.85 | +0.00 |
| outline | author-verified | 20 | 0.80 | 0.64 | 0.0 | 0.00 | 0.20 | +0.20 |
| plausible | author-verified | 20 | 0.95 | 0.92 | 0.4 | 0.45 | 0.45 | +0.00 |
| posthog | pending | 20 | 0.90 | 0.84 | 0.35 | 0.35 | 0.45 | +0.10 |
| shopware | pending | 20 | 0.95 | 0.73 | 0.9 | 0.85 | 0.90 | +0.05 |
| solidus | pending | 20 | 0.90 | 0.62 | 0.1 | 0.20 | 0.20 | +0.00 |
| spree | pending | 20 | 0.90 | 0.78 | 0.7 | 0.10 | 0.60 | +0.50 |
| strapi | author-verified | 20 | 0.95 | 0.85 | 0.8 | 0.80 | 0.85 | +0.05 |
| sylius | pending | 20 | 0.85 | 0.76 | 0.35 | 0.45 | 0.50 | +0.05 |
| vendure | author-verified | 20 | 0.70 | 0.18 | 0.65 | 0.65 | 0.95 | +0.30 |
| wagtail | pending | 20 | 0.75 | 0.66 | 0.2 | 0.20 | 0.45 | +0.25 |
| zulip | author-verified | 20 | 0.85 | 0.78 | 0.0 | 0.00 | 0.15 | +0.15 |

## 3. The utility-function convention, reported both ways

How a shared, **domain-free** utility function counts is a metric-definition
choice, not something the instrument can settle. The lab's logged convention calls
it **functional** (behaviour is being shared); a strict reading of Khononov calls
it **contract**, because the functional level requires shared *business* logic and
a generic helper passing primitives is data coupling (pp. 134, 143). Rather than
pick for the author, this pass emits both labels per site and reports both indices
side by side. The conservative convention is the deflationary one; adopting the
book-faithful reading raises ISI wherever utility sites appear.

| Repo | Utility sites | ISI conservative | ISI book-faithful | delta |
|---|---|---|---|---|
| backstage | 5 | 0.65 | 0.90 | +0.25 |
| canvas-lms | 3 | 0.55 | 0.70 | +0.15 |
| datatracker | 3 | 0.30 | 0.45 | +0.15 |
| discourse | 2 | 0.53 | 0.63 | +0.11 |
| documenso | 2 | 0.15 | 0.25 | +0.10 |
| elasticsearch | 1 | 0.50 | 0.55 | +0.05 |
| forem | 1 | 0.05 | 0.10 | +0.05 |
| ghost | 1 | 0.80 | 0.85 | +0.05 |
| gitlabhq | 1 | 0.45 | 0.50 | +0.05 |
| home-assistant | 1 | 0.90 | 0.95 | +0.05 |
| kibana | 11 | 0.25 | 0.80 | +0.55 |
| koel | 1 | 0.30 | 0.35 | +0.05 |
| magento2 | 1 | 0.45 | 0.50 | +0.05 |
| mastodon | 2 | 0.00 | 0.10 | +0.10 |
| n8n | 1 | 0.60 | 0.65 | +0.05 |
| ofbiz-framework | 4 | 0.40 | 0.67 | +0.27 |
| openproject | 3 | 0.25 | 0.40 | +0.15 |
| outline | 4 | 0.00 | 0.20 | +0.20 |
| posthog | 2 | 0.35 | 0.45 | +0.10 |
| shopware | 1 | 0.85 | 0.90 | +0.05 |
| spree | 10 | 0.10 | 0.60 | +0.50 |
| strapi | 1 | 0.80 | 0.85 | +0.05 |
| sylius | 1 | 0.45 | 0.50 | +0.05 |
| vendure | 6 | 0.65 | 0.95 | +0.30 |
| wagtail | 5 | 0.20 | 0.45 | +0.25 |
| zulip | 3 | 0.00 | 0.15 | +0.15 |

76 sites across 26 repositories turn on this convention. Repositories
with no utility-case sites are unaffected and their two columns are identical.

### 3b. The convention was not applied uniformly

Because the pass recomputes both indices, the recorded value can be checked
against each convention to see which one the original first pass actually
followed. It should be the conservative one everywhere, since that is what the
lab logged. It is not.

| Repo | Utility sites | ISI recorded | conservative | book-faithful | tracks |
|---|---|---|---|---|---|
| kibana | 11 | 0.85 | 0.25 | 0.80 | book-faithful |
| spree | 10 | 0.7 | 0.10 | 0.60 | book-faithful |
| vendure | 6 | 0.65 | 0.65 | 0.95 | conservative |
| backstage | 5 | 0.9 | 0.65 | 0.90 | book-faithful |
| wagtail | 5 | 0.2 | 0.20 | 0.45 | conservative |
| ofbiz-framework | 4 | 0.3 | 0.40 | 0.67 | conservative |
| outline | 4 | 0.0 | 0.00 | 0.20 | conservative |
| canvas-lms | 3 | 0.55 | 0.55 | 0.70 | conservative |
| datatracker | 3 | 0.4 | 0.30 | 0.45 | book-faithful |
| openproject | 3 | 0.25 | 0.25 | 0.40 | conservative |
| zulip | 3 | 0.0 | 0.00 | 0.15 | conservative |
| discourse | 2 | 0.5263 | 0.53 | 0.63 | conservative |
| documenso | 2 | 0.15 | 0.15 | 0.25 | conservative |
| mastodon | 2 | 0.0 | 0.00 | 0.10 | conservative |
| posthog | 2 | 0.35 | 0.35 | 0.45 | conservative |
| elasticsearch | 1 | 0.4 | 0.50 | 0.55 | conservative |
| forem | 1 | 0.0 | 0.05 | 0.10 | conservative |
| ghost | 1 | 0.85 | 0.80 | 0.85 | book-faithful |
| gitlabhq | 1 | 0.5 | 0.45 | 0.50 | book-faithful |
| home-assistant | 1 | 0.85 | 0.90 | 0.95 | conservative |
| koel | 1 | 0.3 | 0.30 | 0.35 | conservative |
| magento2 | 1 | 0.45 | 0.45 | 0.50 | conservative |
| n8n | 1 | 0.65 | 0.60 | 0.65 | book-faithful |
| shopware | 1 | 0.9 | 0.85 | 0.90 | book-faithful |
| strapi | 1 | 0.8 | 0.80 | 0.85 | conservative |
| sylius | 1 | 0.35 | 0.45 | 0.50 | conservative |

18 of 26 repositories track the conservative convention and 8 track
the book-faithful one (mean absolute deviation 0.083 vs 0.109). The logged
convention is therefore the modal practice but not a uniform one — and the
departure is concentrated exactly where it costs most: **kibana** (11 utility
sites) and **spree** (10) are the two repositories with the largest utility
caseload in the corpus, and in both the recorded value follows the book-faithful
reading rather than the logged one. Under the logged convention kibana would be
0.25 rather than 0.85 and spree 0.10 rather than 0.70; those are not rounding
differences, they are rank-order changes.

This is a construct-validity issue independent of which convention wins: whichever
the author picks, it has to be applied to all 31 samples, and today it is not.
Settling §3 therefore does more than resolve an open question — it removes a
live inconsistency from the frozen data. kibana and spree should head the
adjudication list for that reason, and kibana is already marked author-verified,
so its `verified_share` may need to be reopened rather than merely confirmed.

## 4. What still needs the author

See `analysis/ISI-ADJUDICATION-WORKLIST.md`. The tiering is designed so that the
author reads tens of sites, not 604: only a disagreement that crosses the
contract / not-contract boundary can move ISI at all.

1. Decide the utility-function convention (§3). One decision, not a per-site list.
2. Adjudicate the T1 sites — the ones that cross the contract boundary.
3. Adjudicate T2 if label precision matters for the qualitative discussion; it
   cannot move any ISI value.
4. Set `isi.verified_share` per repository once satisfied, then re-run
   `scripts/aggregate.py` and `scripts/summary_stats.py` if any value changed.

