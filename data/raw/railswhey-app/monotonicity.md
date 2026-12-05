# Monotonicity report: railswhey/app (supplementary staged reference)

- Clone URL: https://github.com/railswhey/app
- Pinned SHA: 8729e33504c722ffb4dd73cb40bcbb66faf87356 (branch `main` = stage 7D); all 28 stage pins in `stages.txt`
- Clone date: 2026-12-05
- Status: SUPPLEMENTARY. This reference was added after the calibration verdict
  (2026-07-17) and after the data freeze. The pre-registered monotonicity contract in
  EXPERIMENT_DESIGN.md names one staged reference and that check stands as recorded.
  The same gates are applied here for information: this report can corroborate or
  qualify what calibration taught, it cannot change the verdict, the amendment log,
  or the frozen group D medians.
- Stage ordering as designed by the repository: 28 branches in seven families, each
  applying one rule on top of the previous stage (1A fat controller ... 3A namespaced
  controllers ... 4A entry-point families ... 5C namespaced models ... 7A bounded
  contexts ... 7C per-context databases ... 7D engines over a shared kernel).
- Instrument: `scripts/railswhey_graph.py`, identical for every stage, over maps
  generated from file paths by `scripts/railswhey_map.py` and frozen before
  measurement (`data/module-maps/railswhey-app.md`).

## Series (generated: `series-table.md`, machine-readable: `series.json`)

| Stage | LOC app | Named modules | Coverage | Edges | Violations | Violation rate | Cycles | Newman Q | Instability | Attraction | Domain edges | Domain sites | class_name cross | Schema FKs | ISI |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1A | 3319 | 0 | 0.0 | n/c | n/c | n/c | n/c | n/c | n/c | n/c | n/c | n/c | n/c | 14 | n/c |
| 1B | 3386 | 0 | 0.0 | n/c | n/c | n/c | n/c | n/c | n/c | n/c | n/c | n/c | n/c | 14 | n/c |
| 2A | 3364 | 0 | 0.0 | n/c | n/c | n/c | n/c | n/c | n/c | n/c | n/c | n/c | n/c | 14 | n/c |
| 2B | 3400 | 0 | 0.0 | n/c | n/c | n/c | n/c | n/c | n/c | n/c | n/c | n/c | n/c | 14 | n/c |
| 3A | 3400 | 3 | 0.44 | 3 | n/c | n/c | 0 | -0.1265 | 0.75 | 0.75 | 0 | 0 | 0 | 14 | n/c |
| 3B | 3400 | 3 | 0.44 | 3 | n/c | n/c | 0 | -0.1265 | 0.75 | 0.75 | 0 | 0 | 0 | 14 | n/c |
| 3C | 3327 | 3 | 0.44 | 3 | n/c | n/c | 0 | -0.1265 | 0.75 | 0.75 | 0 | 0 | 0 | 14 | n/c |
| 3D | 3330 | 3 | 0.48 | 3 | n/c | n/c | 0 | -0.1012 | 0.75 | 0.75 | 0 | 0 | 0 | 14 | n/c |
| 3E | 3329 | 3 | 0.4694 | 3 | n/c | n/c | 0 | -0.0971 | 0.75 | 0.75 | 0 | 0 | 0 | 14 | n/c |
| 3F | 3337 | 3 | 0.5098 | 3 | n/c | n/c | 0 | -0.1317 | 0.75 | 0.75 | 0 | 0 | 0 | 14 | n/c |
| 3G | 3365 | 3 | 0.5192 | 3 | n/c | n/c | 0 | -0.1348 | 0.75 | 0.75 | 0 | 0 | 0 | 14 | n/c |
| 4A | 3689 | 4 | 0.6944 | 8 | n/c | n/c | 0 | 0.1434 | 0.5333 | 0.8 | 0 | 0 | 0 | 14 | n/c |
| 4B | 3615 | 4 | 0.6933 | 8 | n/c | n/c | 0 | 0.1473 | 0.5333 | 0.8 | 0 | 0 | 0 | 14 | n/c |
| 5A | 3577 | 4 | 0.7027 | 8 | n/c | n/c | 0 | 0.1894 | 0.5333 | 0.8 | 0 | 0 | 0 | 14 | n/c |
| 5B | 3575 | 4 | 0.7027 | 6 | n/c | n/c | 1 | 0.2147 | 0.6667 | 0.8 | 0 | 0 | 0 | 14 | n/c |
| 5C | 3578 | 5 | 0.84 | 18 | n/c | n/c | 1 | 0.1687 | 0.5704 | 0.8333 | 4 | 13 | 15 | 14 | n/c |
| 5D | 3583 | 5 | 0.84 | 18 | n/c | n/c | 1 | 0.1558 | 0.5704 | 0.8333 | 4 | 14 | 15 | 14 | n/c |
| 6A | 3631 | 5 | 0.8442 | 17 | n/c | n/c | 1 | 0.1656 | 0.5635 | 0.8333 | 4 | 19 | 15 | 14 | n/c |
| 6B | 3649 | 5 | 0.8462 | 17 | n/c | n/c | 1 | 0.1722 | 0.5635 | 0.8333 | 4 | 19 | 15 | 14 | n/c |
| 6C | 3654 | 5 | 0.8462 | 17 | n/c | n/c | 1 | 0.1741 | 0.5635 | 0.8333 | 4 | 19 | 15 | 14 | n/c |
| 6D | 3672 | 5 | 0.85 | 17 | n/c | n/c | 1 | 0.186 | 0.5635 | 0.8333 | 4 | 18 | 15 | 14 | n/c |
| 6E | 3654 | 5 | 0.85 | 18 | n/c | n/c | 1 | 0.1959 | 0.5704 | 0.8333 | 4 | 22 | 15 | 14 | n/c |
| 6F | 3654 | 5 | 0.85 | 18 | n/c | n/c | 1 | 0.1959 | 0.5704 | 0.8333 | 4 | 22 | 15 | 14 | n/c |
| 6G | 3719 | 5 | 0.8605 | 18 | n/c | n/c | 1 | 0.2218 | 0.5704 | 0.8333 | 4 | 17 | 15 | 14 | 0.05 |
| 7A | 3859 | 6 | 0.8713 | 21 | 0 | 0.0 | 1 | 0.1708 | 0.5102 | 0.8571 | 0 | 0 | 0 | 15 | n/c |
| 7B | 3873 | 6 | 0.8713 | 21 | 0 | 0.0 | 1 | 0.1708 | 0.5102 | 0.8571 | 0 | 0 | 0 | 15 | n/c |
| 7C | 3984 | 7 | 0.8679 | 23 | 0 | 0.0 | 1 | 0.1778 | 0.4798 | 0.75 | 0 | 0 | 0 | 15 | n/c |
| 7D | 4071 | 7 | 0.9189 | 18 | 0 | 0.0 | 0 | 0.2845 | 0.4646 | 0.625 | 0 | 0 | 0 | 15 | 0.1 |

"Domain edges / sites" are module edges and reference sites among the domain
namespaces (account, user, task or workspace). "class_name cross" counts association
strings that name a class of another module. n/c in the first four rows means no
module map exists (zero namespaces); n/c under Violations before 7A means nothing is
declared (`no-declared-graph`); ISI was classified at 6G and 7D only.

## The three gates, applied for information

| Metric | Gate | Whole series (3A to 7D) | Comparable window (5C to 7D) |
|---|---|---|---|
| violation_rate | non-increasing | defined only for 7A to 7D: 0.0, 0.0, 0.0, 0.0. **PASS** (flat at zero) | same |
| cycles (SCC > 1) | non-increasing | 0 (3A to 5A), 1 (5B to 7C), 0 (7D). **FAIL at 5A to 5B** | 1, 1, ..., 1, 0. **PASS** |
| newman_q | non-decreasing (descriptive since Amendment 1) | -0.13 to 0.28 overall, with dips at 5B to 5C (0.215 to 0.169) and 6G to 7A (0.222 to 0.171). **FAIL** | **FAIL** (the 6G to 7A dip) |

Cycles among named modules only (residual excluded): 0 for 3A to 5B, 1 for 5C to 6G
(account, task, user), 0 for 7A to 7D.

## Reading

**What the instrument sees correctly.** The reference's central claim is located at
one stage: 7A, "no model references another domain's classes." The instrument finds
the transition exactly there and nowhere else. Edges among domain namespaces go from
4 (13 to 22 reference sites across 5C to 6G) to 0 at 7A and stay 0; cross-module
`class_name:` association strings go from 15 to 0 at the same stage; the cycle among
the three domain namespaces disappears at the same stage; violations of the
documented prohibitions are 0 of 21, 21, 23, and 18 edges for 7A to 7D. An independent
grep at 7D confirms the zero (commands.sh step 6). At 7D the last cycle, which ran
through the unnamespaced remainder (base controller and `Current`), disappears when
the controllers move into engines; mean instability falls from 0.57 to 0.46 and
dependency attraction from 0.83 to 0.63 across 6G to 7D.

**Cycles gate, 5A to 5B: a coverage artifact, not a regression in the reference.**
Map coverage grows from 0.44 (3A) to 0.92 (7D) because the reference namespaces its
layers one family at a time. Before 5C the models are flat and sit in the residual,
so model-to-model coupling is residual-internal and invisible to a module graph. The
cycle that appears at 5B is two flat models starting to enqueue namespaced mailers
(callbacks), and the cycle among domain namespaces that appears at 5C is coupling
between models that were flat, and so residual-internal, one stage earlier; it becomes
visible because the models gained namespaces. A
metric computed over a partial map is not comparable across stages whose coverage
differs. In the window where coverage is stable (5C to 7D, 0.84 to 0.92) the gate
passes. This is the staged analog of the residual caveat the protocol already
attaches to low-coverage maps, and it is why `module_map_coverage` must travel with
every graph metric.

**Newman Q: corroborates Amendment 1 on a second ecosystem.** Q falls at the exact
stage where cross-domain coupling is removed (6G to 7A, 0.222 to 0.171; named-only
variant 0.435 to 0.210). The removal introduces the `application` module, which
both entry-point families call on almost every request, so edge mass shifts between
communities while boundary separation improves. That is the same mechanism recorded
at calibration (Q measures the balance of edge mass, not boundary quality), observed
here on Ruby rather than C#. No instrument change follows; Q was already descriptive.

**ISI: low on a designed reference, for a stated reason.** Contract share is 0.05
at 6G (1 of 20) and 0.10 at 7D (2 of 20), with no intrusive site at either stage
(6G: 18 model, 1 functional; 7D: 15 model, 3 functional). The reference is designed
without an integration-contract layer on purpose (its notes rule out service
objects and hexagonal layers): engines and process managers consume the kernel's
persisted classes directly, so nearly every cross-module site is model-level by
construction. Per the group D rule this is stated as an instrument-convention
finding, not softened: contract share reads a framework-native modular design as
model-coupled, the same pattern as calibration observation O2. What the reference
changes between 6G and 7D is where coupling may exist (no domain-to-domain sites),
which ISI contract share does not capture and the violation and domain-edge counts
do. Classifications are a first pass with every snippet read; they have no researcher
verification yet and were not part of the independent second rating. The
utility-function convention adopted on 2026-10-03 changes no label: no sampled site
calls a domain-free helper.

**Stages 1A to 2B.** No namespace directory, zero named modules, no module map. The
instrument does not apply below the point where a partition exists; recorded as
n/c, the staged analog of the screening exclusion for repositories without a
defensible module map.

## Syntax-tree cross-check

The stage graphs come from a regex scan, so the cross-check introduced by the
extension plan (E2) was applied here too, outside its pre-registered scope:
`scripts/railswhey_ast_crosscheck.py` runs the frozen extractor unmodified and
replaces only reference discovery with a tree-sitter parse (constant-reference nodes
kept, comments, strings, symbols, and hash keys blanked). For all 24 stages that have
a map, the control run reproduces the stored edge set, and the syntax-tree run gives
an identical edge set, identical per-edge site counts, and identical violations,
cycles, attraction, instability, Newman Q, and domain-edge counts; no file had a
parse error. Record: `ast-crosscheck.json`. Stored values are unchanged.

## Exempt or non-computable metrics

| Metric | Value | Reason |
|---|---|---|
| CCI (all windows, per-PR) | n/c `insufficient-history` | one commit per branch |
| contract_stability | n/c `no-release-tags` | no tags |
| api_boundary_ratio | n/c `no-public-surface-convention` | no public-surface convention at any stage |
| god_modules | n/c `metric-degenerate` | fewer than 8 modules |
| complexity_concentration | 1.23 (3A) to 2.47 (7D) | path-derived surface proxy; `web` grows to 36 files |

## Not run

The application was not booted and no autoloader resolved the constants; the
reference ships no architecture test or boundary checker that could be executed. Its
own quality score (Rubycritic) was not reproduced and plays no role here.

## Files in this directory

`stages.txt` (branch, SHA, commit date), `commands.sh`, `annotations.json`
(hand-recorded constants), `isi-classified.json` (classifications and judgment
rules), `ast-crosscheck.json`, `series.json` and `series-table.md` (generated), and per stage `<stage>/`:
`cloc-full.json`, `cloc-app.json`, `graph.json`, `metrics.json`, plus
`isi-drawn.json` and `isi-sample.md` at 6G and 7D and `adoption.json` at 7D.
