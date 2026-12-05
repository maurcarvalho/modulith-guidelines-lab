#!/usr/bin/env bash
# Repo: chatwoot/chatwoot
# Clone URL: https://github.com/chatwoot/chatwoot.git
# Pinned SHA: a61a8bfbc63bbfee1c981b8e80748a1bae87fde6
# Clone date: 2026-07-17
# Phase: SCREENING (Phase 2). Blind rule: no Study B metrics computed.
# Execute from the lab root. Tools: git 2.x, cloc 2.10, python3.

# 1. Clone (full history, blobless)
git clone --filter=blob:none https://github.com/chatwoot/chatwoot.git workdir/chatwoot

# 2. Pin + history depth (gate a)
git -C workdir/chatwoot rev-parse HEAD
git -C workdir/chatwoot log -1 --format='%ci'                      # 2026-07-17
git -C workdir/chatwoot log --reverse --format='%ci' | head -1     # 2019-08-14 -> 6.9 years

# 3. Activity gate (b): non-merge, bot-excluded commits in 24 months
#    Standard Amendment 2 pattern + per-repo service account 'chatwoot-bot'
#    (author names 'Chatwoot Bot' and 'Captain', email 92152627+chatwoot-bot@...)
git -C workdir/chatwoot log --no-merges --since=2024-07-17 --format='%an|%ae' \
  | grep -viE '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|chatwoot-bot' \
  | wc -l                                                          # 2015

# Service-account audit (top authors)
git -C workdir/chatwoot log --no-merges --since=2024-07-17 --format='%an|%ae' | sort | uniq -c | sort -rn | head -25

# 4. Monolith criterion (c): single deployable; evidence:
#    docker-compose.production.yaml (rails + sidekiq from one chatwoot/chatwoot image),
#    Procfile, app.json; enterprise/ is in-process code, not a service.

# 5. LOC (gate d)
# loc_total (repo minus vendored/generated dirs): SUM = 1064749
cd workdir/chatwoot && cloc --json --quiet --fullpath \
  --not-match-d='(^|/)(vendor|node_modules|tmp|log|public|\.git)(/|$)' . ; cd ../..
# loc_application (app+enterprise+lib, minus tests/mocks/stories/fixtures/locales,
# code languages only: Ruby, Vuejs Component, JavaScript, TypeScript, SCSS, ERB, liquid, HTML)
# = 235210
cd workdir/chatwoot && cloc --json --quiet --fullpath \
  --not-match-d='(^|/)(vendor|node_modules|tmp|log|public|\.git|spec|specs|__tests__|__mocks__|stories|fixtures|locale|locales|i18n)(/|$)' \
  --not-match-f='(\.spec\.(js|ts|vue)|\.test\.(js|ts)|\.stories\.(js|vue|ts))$' \
  app enterprise lib ; cd ../..

# 6. Module-map viability (gate e): namespace census across layers
cd workdir/chatwoot && find app enterprise/app lib -name '*.rb' -not -path '*/concerns/*' | awk -F/ '
{ if ($1=="app" && NF>3) print $3;
  else if ($1=="enterprise" && NF>4) print $4;
  else if ($1=="lib" && NF>2) print $2; }' | sort | uniq -c | sort -rn ; cd ../..
# -> 12 named domain modules selected (>=10-file census, domain-oriented);
#    per-module counts + coverage 0.318 computed by the python block recorded in
#    data/module-maps/chatwoot.md (glob precedence per data/module-maps/chatwoot.json)

# 7. Boundary tooling evidence (stratification facts)
grep -iE 'packwerk|packs' workdir/chatwoot/Gemfile                                   # no match
find workdir/chatwoot -name 'packwerk.yml' -o -name 'package.yml' -not -path '*/node_modules/*'  # none
ls workdir/chatwoot/rubocop/    # style cops only: attachment_download, custom_cop_location,
                                # one_class_per_file, use_from_email
ls workdir/chatwoot/.github/workflows/   # lint/spec/docker workflows; no boundary job

# 8. Merge convention
git -C workdir/chatwoot log --since=2024-07-17 --oneline | wc -l                     # 2206
git -C workdir/chatwoot log --since=2024-07-17 --merges --oneline | wc -l            # 67
git -C workdir/chatwoot log --since=2024-07-17 --no-merges --format='%s' | grep -cE '\(#[0-9]+\)$'  # 2096 -> squash

# =============================================================================
# Phase: FULL EVALUATION, held-out replication (analysis/EXTENSION-PLAN.md E1).
# Repo: chatwoot/chatwoot  URL: https://github.com/chatwoot/chatwoot.git
# Pinned SHA: a61a8bfbc63bbfee1c981b8e80748a1bae87fde6  Clone date: 2026-07-17
# Run date: 2026-11-18. Execute from the lab root. Frozen map consumed, not revised.
# Tools: git 2.50.1, cloc 2.10, python3.13, tree-sitter 0.26.1 +
# tree-sitter-language-pack 1.25.2 (ruby grammar).
# =============================================================================

# 9. Pin check
git -C workdir/chatwoot rev-parse HEAD   # a61a8bfbc63bbfee1c981b8e80748a1bae87fde6

# 10. Actual graph: syntax-tree constant references through a constant index and
#     the frozen map (aborts unless per-module file counts match the glob-literal
#     counts; see the FROZEN_COUNTS note in the script). Also counts the string
#     channels. -> graph.json (53 edges, 931 sites, 1 cycle of 13, Q 0.2011)
python3.13 scripts/chatwoot_graph.py --repo workdir/chatwoot \
  --map data/module-maps/chatwoot.json --out data/raw/chatwoot/graph.json \
  --sites-out data/raw/chatwoot/ref-sites.tsv
#     Spot verification: one site per thin edge (<= 2 sites; 20 edges) plus 15
#     random sites (random.Random(7).sample over ref-sites.tsv rows), read
#     against the source: 35 of 35 correct.

# 11. CCI: derived fnmatch map (precedence order, spec mirrors, frozen excludes
#     minus spec/tests), then scripts/git_cci.py with the screening bot list.
python3 data/raw/chatwoot/derive_cci_map.py      # -> data/raw/chatwoot/cci-map.json
python3 scripts/git_cci.py --repo workdir/chatwoot --map data/raw/chatwoot/cci-map.json \
  --pin-date 2026-07-17 --apply-excludes \
  --exclude-authors '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|chatwoot-bot' \
  > data/raw/chatwoot/cci.json                   # n50 0.24, n200 0.25, 12mo 0.2243
python3 data/raw/chatwoot/cci_perpr.py > data/raw/chatwoot/cci-perpr.json   # 0.24 (50 PR units)

# 12. Contract stability (path-derived symbol surface, v4.14.0 -> v4.15.0)
python3.13 data/raw/chatwoot/contract_stability.py > data/raw/chatwoot/contract_stability.json  # 0.9971

# 13. ISI sample: two-stage pair-weighted, seed 20261118, n=20
#     -> data/raw/chatwoot/isi-drawn.json; classifications in isi-sample.md
python3 scripts/chatwoot_isi_sample.py

# 14. LOC by language (same canonical invocations as steps 5 above, JSON kept)
cd workdir/chatwoot && cloc --json --quiet --fullpath \
  --not-match-d='(^|/)(vendor|node_modules|tmp|log|public|\.git|spec|specs|__tests__|__mocks__|stories|fixtures|locale|locales|i18n)(/|$)' \
  --not-match-f='(\.spec\.(js|ts|vue)|\.test\.(js|ts)|\.stories\.(js|vue|ts))$' \
  app enterprise lib > ../../data/raw/chatwoot/cloc-app.json ; cd ../..
cd workdir/chatwoot && cloc --json --quiet --fullpath \
  --not-match-d='(^|/)(vendor|node_modules|tmp|log|public|\.git)(/|$)' . \
  > ../../data/raw/chatwoot/cloc-total.json ; cd ../..

# 15. Study A adoption evidence (-> data/raw/chatwoot/adoption.json)
ls workdir/chatwoot/.github/workflows ; cat workdir/chatwoot/.github/CODEOWNERS
grep -niE 'packwerk|statsd|prometheus|yabeda|ddtrace|datadog|opentelemetry|newrelic|scout|sentry|elastic-apm' workdir/chatwoot/Gemfile
ls workdir/chatwoot/.rubocop* workdir/chatwoot/db
(cd workdir/chatwoot && grep -rn 'connects_to\|apartment' app config lib | head -5)                       # empty
(cd workdir/chatwoot && grep -rniE 'saga|outbox|compensat' app lib enterprise --include='*.rb' -l)        # empty
(cd workdir/chatwoot && grep -rnE 'schema_version|event_version|avro|protobuf' app lib enterprise --include='*.rb' -l)  # empty
grep -n 'rubocop\|run:' workdir/chatwoot/.github/workflows/run_foss_spec.yml | head
(cd workdir/chatwoot && grep -rn 'set_tags\|in_span' --include='*.rb' app lib enterprise | wc -l)         # 9

# 16. metrics.json: assembled from graph.json, cci.json, cci-perpr.json,
#     contract_stability.json, cloc-app.json, cloc-total.json (no retyped values)
#     plus the ISI tally of isi-sample.md.
