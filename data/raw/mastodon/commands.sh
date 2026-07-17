#!/usr/bin/env bash
# mastodon/mastodon pilot measurement — commands in execution order (2026-07-17)
# Reproduction target: SHA 9edbe4706a94daa2ad63ee3ec6f1241cc4dd0456 + this file +
# scripts/ENVIRONMENT.md. Run from the lab root.

# 1. Clone (full history, no old blobs; CCI needs history)
git clone --filter=blob:none https://github.com/mastodon/mastodon.git workdir/mastodon

# 2. Pin SHA, history depth, 24-month commit count
git -C workdir/mastodon rev-parse HEAD                                   # 9edbe4706a94daa2ad63ee3ec6f1241cc4dd0456
git -C workdir/mastodon log -1 --format='%ci'                            # 2026-07-17 14:44:20 +0000
git -C workdir/mastodon log --oneline | wc -l                            # 21844
git -C workdir/mastodon log --oneline --since="2024-07-17" --no-merges | wc -l   # 5212

# 3. LOC (cloc 2.06 via npm, <npm-global-bin>/cloc)
cd workdir/mastodon
cloc --json --quiet --exclude-dir=node_modules,vendor,.git,tmp,log .     # TOTAL 637742 (see loc_by_language)
cloc --json --quiet app lib streaming db config --exclude-dir=node_modules,locales  # 240872 (app-code scope)

# 4. Module-map screening (playbook §2 priority order)
ls packwerk.yml package.yml                                              # none
find . -name "package.yml" -not -path "./node_modules/*"                 # none
find . -name "*.gemspec" -not -path "./vendor/*"                         # none (no engines)
ls docs; grep -rni "architecture\|module" README.md                      # no documented modules
# namespace census across app layer dirs (inline python over os.walk of app/<layer>/<subdir>):
#   counts files per recurring domain namespace; basis for the structural map in
#   data/module-maps/mastodon.md (10 modules incl. residual core)

# 5. Study A adoption evidence
ls .github/CODEOWNERS CODEOWNERS                                         # none
ls .rubocop.yml .rubocop_todo.yml                                        # repo-wide only
ls .github/workflows/                                                    # 22 workflows
grep -nE "prometheus|statsd|yabeda|ddtrace|opentelemetry|nsa" Gemfile    # otel suite + prometheus_exporter
rg -l -i "saga|outbox" app lib                                            # only ActivityPub protocol outboxes
grep -l "paths:" .github/workflows/*.yml                                 # language-level path filters
grep -n "rspec" .github/workflows/test-ruby.yml                          # bin/flatware rspec (whole suite)
ls app/controllers/api/                                                  # v1, v1_alpha, v2 (external API versioning)
grep -n "OTEL_SERVICE" config/initializers/opentelemetry.rb              # service name per process, not module
ls db/; wc -l db/schema.rb                                               # single schema.rb (1720 lines)
cd ../..

# 6. Actual graph: constant-resolution scan (module map inlined in script)
python3 scripts/pilot_mastodon_graph.py workdir/mastodon > data/raw/mastodon/graph.json
# -> edges_actual=29, cycles=1 (9-module SCC), fan_in_max=9 (core), fan_out_max=8 (core),
#    instability_mean=0.54, newman_q=0.1697 (file graph, module partition),
#    dependency_attraction=0.9, god_modules=[core], class_name cross refs=5 (all on existing edges)

# 7. CCI (N=50, N=200, 12 months) + per-PR variant + merge convention
python3 scripts/pilot_mastodon_cci.py workdir/mastodon > data/raw/mastodon/cci.json
# -> n50=0.24 (50), n200=0.225 (200), months12=0.2167 (803 commits),
#    per_pr: n200=0.2194 (196 PRs), 12mo=0.2112 (786 PRs)
#    merge convention: squash (0/500 merge commits, 498/500 '(#NNNN)' subjects)

# 8. ISI sample: 10 sites drawn from graph.json sample_sites, classified in
#    data/raw/mastodon/isi-sample.md -> ISI = 0.10 (1 contract / 7 model / 2 functional)
