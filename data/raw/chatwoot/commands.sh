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
