# ISI Sample-Size Sensitivity

Extension E3 of `analysis/EXTENSION-PLAN.md`. Ten repositories (seeded subset, five per arm),
60 further sites each, drawn with the same two-stage weighted design (seed 20261118, the frozen
20 sites excluded) and classified with the decision tree of `analysis/ISI_Classification_Rulebook.md`.

**Status of these ratings.** Single-pass LLM ratings with no second rater and no author
verification. They test whether a 20-site ISI is stable under a larger sample; they replace no
frozen value. Per-site logs: `data/raw/<repo>/isi-sample-ext.md`. Draw scripts:
`scripts/isi_ext_draw_<repo>.py`. Per-repository values: `data/derived/isi_ext_<repo>.json`.

## Results

| Repository | Arm | ISI at 20 (frozen) | ISI at 60 new | ISI at 80 combined | Abs. diff (60 vs 20) | New sites: contract / model / functional / intrusive | Rejected draws |
|---|---|---|---|---|---|---|---|
| keycloak | enforced | 0.45 | 0.633 | 0.588 | 0.183 | 38 / 20 / 2 / 0 | 0 |
| kibana | enforced | 0.85 | 0.883 | 0.875 | 0.033 | 53 / 6 / 1 / 0 | 4 |
| orchardcore | enforced | 0.85 | 0.917 | 0.900 | 0.067 | 55 / 4 / 1 / 0 | 8 |
| posthog | enforced | 0.45 | 0.483 | 0.475 | 0.033 | 29 / 20 / 11 / 0 | 0 |
| shopware | enforced | 0.90 | 0.783 | 0.812 | 0.117 | 47 / 9 / 4 / 0 | 0 |
| forem | unenforced | 0.05 | 0.067 | 0.062 | 0.017 | 4 / 45 / 10 / 1 | 7 |
| koel | unenforced | 0.35 | 0.300 | 0.312 | 0.050 | 18 / 18 / 24 / 0 | 0 |
| magento2 | unenforced | 0.50 | 0.450 | 0.463 | 0.050 | 27 / 22 / 3 / 8 | 2 |
| mastodon | unenforced | 0.10 | 0.033 | 0.050 | 0.067 | 2 / 28 / 29 / 1 | 2 |
| ofbiz-framework | unenforced | 0.50 | 0.483 | 0.487 | 0.017 | 29 / 27 / 1 / 3 | 1 |

- Absolute difference between the 60 new sites and the frozen 20: median 0.050, maximum 0.183 (keycloak).
- Repositories whose position relative to the 0.8 default differs across the three sample sizes: shopware.
- Cliff's delta, enforced vs unenforced, on this ten-repository subset: +0.68 at 20 sites, +0.96 at 60 new sites, +0.92 at 80 combined.

## Reading

A 20-site ISI moved by more than 0.10 in two of ten repositories (keycloak, shopware) and by
0.07 or less in the other eight. The arm ordering on the subset is unchanged at every sample size.
A value within about 0.1 of the 0.8 default should not be read as passing or failing on a 20-site sample.

## Rater-convention sensitivity logged by the raters

Several logs state that the result depends more on a classification convention than on the sample:

- mastodon, forem: public entry points invoked with primitives only (worker enqueues, service calls with
  ids or URLs) were rated functional, matching the frozen samples. Rated contract instead, the 60-site ISI
  would be 0.25 (mastodon) and 0.10 (forem).
- shopware: first-party use of targets marked internal was rated as acknowledged access. Read strictly, or
  with request-scope types rated model, the 60-site ISI would be 0.733 in either case.
- keycloak: three contract labels are arguable as model; flipping all three gives 0.583 at 60 sites.

## Departures from the frozen draw procedure

Logged in `analysis/EXTENSION-PLAN.md` under Deviations: rejection rules that are stricter than the frozen
samples (namespace-declaration lines, test-support files the path filter misses, references attributed to a
module that hosts no type used in the file, dead or docblock-only imports), and kibana pairs drawn with
replacement.
