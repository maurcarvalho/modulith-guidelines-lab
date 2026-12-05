#!/usr/bin/env bash
# repo: pimcore/pimcore
# url: https://github.com/pimcore/pimcore.git
# sha: 8c45ef1975025a63565cd4766ce259d0301581dd
# clone_date: 2026-07-17
# phase: SCREENING (Phase 2). Blind rule: no Study B metrics computed.
# tools: git 2.x, cloc 2.10, python3 (json pretty-printing only)
# Execute from the lab root.

# clone (full history, no old blobs: gates + merge convention need history)
git clone --filter=blob:none https://github.com/pimcore/pimcore.git workdir/pimcore

cd workdir/pimcore

# pin + history depth gate
git rev-parse HEAD                                   # 8c45ef1975025a63565cd4766ce259d0301581dd
git log -1 --format='%ci'                            # 2026-07-17 14:47:51 +0200
git log --reverse --format='%ci' | head -1           # 2011-03-24 -> 15.3 years of history

# activity gate: 24-month non-merge commits, bot-excluded (Amendment 2)
git log --no-merges --since="2024-07-17" --format='%an' | wc -l              # 997
git log --no-merges --since="2024-07-17" --format='%an' \
  | grep -Ei '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot' # (none)
# per-repo service-account audit
git log --format='%an' -500 | grep -i bot | sort | uniq -c                    # 2 "Pimcore Deployments Bot"
git log --no-merges --since="2024-07-17" --format='%an' \
  | grep -Evi '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|Pimcore Deployments Bot' \
  | wc -l                                                                     # 995

# LOC total (repo-wide minus vendored)
cloc --json --quiet . --fullpath --not-match-d='(^|/)(\.git|vendor|node_modules)(/|$)'
# SUM code=170403 ; PHP=142790

# LOC application (canonical exclusion list, mirrored in data/module-maps/pimcore.json)
cloc --json --quiet . --fullpath \
  --not-match-d='(^|/)(\.git|vendor|node_modules|tests|doc|bin|stubs)(/|$)|/translations(/|$)|/public(/|$)'
# PHP=117609 Twig=133 -> loc_application = 117742 (YAML/SQL/JSON/MD/SVG excluded as config/data)

# module map evidence
python3 -c "import json; print(json.dumps(json.load(open('composer.json'))['autoload'], indent=1))"
ls bundles/                                          # 7 bundles
find bundles -maxdepth 2 -name composer.json         # none -> units declared, edges not
for d in bundles/* lib models; do echo "$d $(find $d -name '*.php' | wc -l)"; done
# bundles total 414 PHP files; lib 558; models 517 -> coverage 414/1489 = 0.278

# boundary enforcement search
grep -l deptrac -r . --include='*.yaml' --include='*.yml' --include='*.neon' -s   # (none)
head -30 phpstan.neon                                # generic static analysis, no boundary layers
ls .github/workflows/                                # no deptrac/boundary job

# merge convention
git log --no-merges --format='%s' -200 | grep -cE '\(#[0-9]+\)$'   # 132 -> 66% squash-suffixed
git log --since="2024-07-17" --format='%p' | awk 'NF>1' | wc -l    # 218 merges
git log --since="2024-07-17" --oneline | wc -l                     # 1215 total -> mixed

# =====================================================================
# phase: FULL EVALUATION, held-out replication (extension E1), 2026-11-18
# repo: pimcore/pimcore  url: https://github.com/pimcore/pimcore.git
# sha: 8c45ef1975025a63565cd4766ce259d0301581dd  clone_date: 2026-07-17
# tools: python3.13 (3.13.0), tree-sitter 0.26.1 + tree-sitter-language-pack
#        (php grammar), git 2.x, cloc 2.06 (this run)
# Execute from the lab root. Frozen map data/module-maps/pimcore.json consumed as is.
# =====================================================================
cd "$(git rev-parse --show-toplevel)"
git -C workdir/pimcore rev-parse HEAD                # 8c45ef1975025a63565cd4766ce259d0301581dd

# LOC by language (screening invocation re-run to persist the JSON; totals from screening)
(cd workdir/pimcore && cloc --json --quiet . --fullpath \
  --not-match-d='(^|/)(\.git|vendor|node_modules|tests|doc|bin|stubs)(/|$)|/translations(/|$)|/public(/|$)') \
  > data/raw/pimcore/cloc_app.json                   # PHP 117609, Twig 133

# actual graph, graph health, public surface (@internal), string channels
python3.13 scripts/pimcore_graph.py
# -> data/raw/pimcore/{sites.json,graph.json,channels.json}
# 1488 PHP files, 0 parse errors, 1701 cross-module sites, 13 edges, 1 cycle (size 5),
# attraction 7/8 = 0.875, newman_q 0.1125, api_boundary_ratio 1448/1701 = 0.8513,
# complexity_concentration 5.9931; channels: service_ids 72, event_names 0,
# string_class_names 378
# spot verification: first site of each of the 13 edges read in the source (all real
# use declarations of a class in the target module)

# declared graph: none (find bundles -maxdepth 2 -name composer.json -> empty at screening)
# -> edges_declared / violations / violation_rate / declared_unused_edges = n/c no-declared-graph

# CCI (Amendment 2 bot pattern + the screening service account; map exclude globs applied)
BOT='\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|Pimcore Deployments Bot'
python3.13 scripts/git_cci.py --repo workdir/pimcore --map data/module-maps/pimcore.json \
  --pin-date 2026-07-17 --apply-excludes --exclude-authors "$BOT" > data/raw/pimcore/cci.json
# n50 0.14 (50), n200 0.175 (200), months12 0.1667 (342); PR linkage n50 0.78
# sensitivity without the map's exclude globs
python3.13 scripts/git_cci.py --repo workdir/pimcore --map data/module-maps/pimcore.json \
  --pin-date 2026-07-17 --exclude-authors "$BOT" > data/raw/pimcore/cci_no_excludes.json
# per-PR aggregation (linkage >= 50% in every window)
python3.13 scripts/pimcore_cci_per_pr.py > data/raw/pimcore/cci_per_pr.json
# n50 0.14 (50 units), n200 0.1735 (196), months12 0.1672 (335)

# contract stability: two latest repo-global minor tags (v2026.1.0, v2026.2.0)
git -C workdir/pimcore tag --sort=-v:refname | head -25
mkdir -p workdir/pimcore_tags/v2026.1.0 workdir/pimcore_tags/v2026.2.0
for t in v2026.1.0 v2026.2.0; do
  git -C workdir/pimcore archive $t bundles lib models composer.json | tar -x -C workdir/pimcore_tags/$t
done
python3.13 scripts/pimcore_graph.py --surface-diff workdir/pimcore_tags/v2026.1.0 \
  workdir/pimcore_tags/v2026.2.0 > data/raw/pimcore/contract_stability.json
# 842 -> 862 public class-likes, 842 retained -> 1.0
rm -rf workdir/pimcore_tags

# ISI: two-stage weighted draw, seed 20261118, 20 sites
python3.13 scripts/pimcore_isi_sample.py             # -> data/raw/pimcore/isi_candidates.json
# classification logged in data/raw/pimcore/isi-sample.md: contract 9, model 4,
# functional 0, intrusive 7 -> ISI 0.45 (verified_share 0.0)

# Study A adoption evidence (-> data/raw/pimcore/adoption.json)
cat workdir/pimcore/.github/CODEOWNERS
sed -n 1,60p workdir/pimcore/.github/workflows/static-analysis.yaml
head -40 workdir/pimcore/phpstan.neon
(cd workdir/pimcore && find . -type d -iname Migrations; find bundles -name '*.sql')
(cd workdir/pimcore && grep -rniE "opentelemetry|prometheus|statsd|datadog" composer.json; \
  grep -rliE "opentelemetry|prometheus|statsd" lib bundles models; \
  grep -rliE "outbox|saga|compensat" lib bundles models; \
  grep -rniE "schema_?version|message_?version|eventVersion" lib bundles models)

# assemble the superset of record
python3.13 data/raw/pimcore/assemble_metrics.py      # -> data/raw/pimcore/metrics.json
