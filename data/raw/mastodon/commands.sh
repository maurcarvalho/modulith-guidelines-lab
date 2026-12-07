#!/usr/bin/env bash
# Repo: mastodon/mastodon
# Clone URL: https://github.com/mastodon/mastodon.git
# Pinned SHA: 9edbe4706a94daa2ad63ee3ec6f1241cc4dd0456
# Clone date: 2026-07-17
# Stage: Phase 2 SCREENING only (blind rule: no Study B metrics computed).
# Execution from the lab root. Tools: git 2.x, cloc 2.10, python3 (stdlib).
# Fresh clone; Phase 0 pilot outputs for this repo were discarded per instruction.

# 1. Clone (full history, no old blobs) and pin
git clone --filter=blob:none https://github.com/mastodon/mastodon.git workdir/mastodon
cd workdir/mastodon
git rev-parse HEAD                              # -> 9edbe4706a94daa2ad63ee3ec6f1241cc4dd0456
git log -1 --format='%ci'                       # -> 2026-07-17 (HEAD date)
git log --reverse --format='%ci' | head -1      # -> 2016-02-20 (history >= 2 years: PASS)

# 2. Activity gate: non-merge commits in 24 months, bots excluded (Amendment 2)
git log --no-merges --since=2024-07-17 --oneline | wc -l    # -> 5212 (raw)
git log --no-merges --since=2024-07-17 --format='%an' \
  | grep -vE '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot' \
  | wc -l                                                   # -> 3533 (>= 200: PASS)
# Bot audit (per-repo service accounts): author frequency list
git log --no-merges --since=2024-07-17 --format='%an <%ae>' | sort | uniq -c | sort -rn | head -25
# -> bots found: renovate[bot] (1228), github-actions[bot] (451); no other service accounts

# 3. Merge convention
git log --merges --since=2024-07-17 --oneline | wc -l        # -> 0 merge commits
git log --no-merges -100 --format='%s' | grep -cE '\(#[0-9]+\)$'  # -> 100/100 squash-style (#NNNN)

# 4. Monolith criterion evidence
grep -E 'image:|build|command' docker-compose.yml | head -20
# -> one Rails image (ghcr.io/mastodon/mastodon) run as puma web + sidekiq worker,
#    plus mastodon-streaming sidecar (Node, streaming/ = 1380 LOC incl. JSON/Dockerfile)
cloc --json --quiet streaming    # -> JavaScript 1265 code lines

# 5. LOC (cloc 2.10)
# loc_total: repo-wide minus vendored/generated
cloc --json --quiet --fullpath --not-match-d '(^|/)(vendor|node_modules|\.git|dist|log|tmp)(/|$)' .
# -> SUM code = 637742 (incl. spec, locales YAML 217100, JSON 92480, SVG 70225)
# loc_application: app+lib+streaming+db+config, excluding tests/locales/migrations/vendored
cloc --json --quiet --fullpath --not-match-d '(^|/)(vendor|node_modules|spec|db/migrate|config/locales|dist|log|public|chart|docs)(/|$)' app lib streaming db config
# -> code languages only (JSON/SVG/YAML/Markdown/Text/SQL/Dockerfile data excluded):
#    Ruby 59021 + TypeScript 61892 + JSX 12178 + JavaScript 8363 + SCSS 19255
#    + Haml 7401 + CSS 312 + ERB 296 = 168718 (>= 50k: PASS)

# 6. Module-map viability + coverage (structural method; namespaces across layers)
for d in app/models app/services app/serializers app/controllers app/workers app/lib app/policies app/presenters; do
  find $d -maxdepth 1 -type d; done   # namespace inventory per layer
# Coverage: app/ .rb + .haml files excluding app/javascript, innermost-namespace match
python3 - << 'EOF'
import subprocess
from collections import Counter
files = subprocess.run(['find','app','-type','f','(','-name','*.rb','-o','-name','*.haml',')','-not','-path','app/javascript/*'],capture_output=True,text=True).stdout.split()
named = ['activitypub','fasp','trends','webhooks','annual_report','account_suggestions','admin']
def ns_of(p):
    parts = p.split('/'); base = parts[-1]
    hits = [d for d in parts[:-1] if d in named]
    if hits: return hits[-1]
    if base in ('webhook.rb',): return 'webhooks'
    if base in ('annual_report.rb',): return 'annual_report'
    if base in ('account_suggestions.rb',): return 'account_suggestions'
    return 'core'
c = Counter(ns_of(f) for f in files)
total = sum(c.values()); named_n = total - c['core']
print(c, total, named_n, round(named_n/total,4))
EOF
# -> named 524 / total 1557 = coverage 0.3365; 7 named modules + residual core (1033)

# 7. Boundary tooling / stratification facts
ls packwerk.yml package.yml                                  # -> none
find . -name 'package.yml' -not -path './node_modules/*'     # -> none
grep -il packwerk Gemfile .rubocop.yml                       # -> none
ls .github/workflows/                                        # -> lint-ruby.yml (rubocop style only), no boundary job
ls .github/CODEOWNERS                                        # -> none
# -> boundary_decl=none, boundary_enforcement=none, boundary_ci_blocking=null

# ============================================================================
# Stage: Phase 3 FULL EVALUATION (2026-07-18), same clone, SHA re-verified.
# Tools: git 2.50.1 (Apple Git-155), cloc 2.10, python3.13 3.13.0 (stdlib only).
# Frozen map consumed exactly: data/module-maps/mastodon.json (7 named + residual core).
# ============================================================================

# 0. SHA verification
git -C workdir/mastodon rev-parse HEAD    # -> 9edbe4706a94daa2ad63ee3ec6f1241cc4dd0456

# 1. LOC (canonical invocations re-run, JSON outputs kept)
cd workdir/mastodon && cloc --json --quiet --fullpath --not-match-d '(^|/)(vendor|node_modules|\.git|dist|log|tmp)(/|$)' . > ../../data/raw/mastodon/cloc-full.json
# -> SUM code 637742 = loc_total
cd workdir/mastodon && cloc --json --quiet --fullpath --not-match-d '(^|/)(vendor|node_modules|spec|db/migrate|config/locales|dist|log|public|chart|docs)(/|$)' app lib streaming db config > ../../data/raw/mastodon/cloc-app.json
# -> code languages (Ruby+TS+JSX+JS+SCSS+Haml+CSS+ERB) = 168718 = loc_application

# 2. Actual graph: constant-resolution scan on the frozen partition
#    (Zeitwerk camelization w/ config/initializers/inflections.rb acronyms;
#    comments+strings stripped; Ruby-nesting-aware longest-prefix resolution;
#    .rb only, views/.haml and app/javascript scoped out; spot-verified edges)
python3.13 scripts/mastodon_graph.py workdir/mastodon data/module-maps/mastodon.json > data/raw/mastodon/graph.json
# -> 1247 .rb files, 22 directed module edges, 1 SCC of size 8, newman_q 0.2232,
#    dependency_attraction 0.875, channels: class_name total 98 / cross-module 3,
#    constantize 2, cross-module concern includes 147 (subset of edges, annotated)

# 3. CCI (canonical: frozen map + mirrored spec globs per test-co-change rule)
python3.13 data/raw/mastodon/derive_cci_map.py     # -> data/raw/mastodon/cci-map.json
python3.13 scripts/git_cci.py --repo workdir/mastodon --map data/raw/mastodon/cci-map.json --pin-date 2026-07-17 > data/raw/mastodon/cci.json
# -> n50 0.26, n200 0.20, months12 0.1978 (920 commits), bots excluded 5474
# Sensitivity: frozen map only (no spec mirroring)
python3.13 scripts/git_cci.py --repo workdir/mastodon --map data/module-maps/mastodon.json --pin-date 2026-07-17 > data/raw/mastodon/cci-nospec.json
# -> n50 0.22, n200 0.195, months12 0.2023
# Per-PR aggregation + span histograms (squash convention, (#NNNN) linkage >= 98%):
python3.13 data/raw/mastodon/cci_perpr.py
# -> data/raw/mastodon/cci-perpr.json: per-PR n50 0.26 (= commit-level; squash 1:1)

# 4. Contract stability (proxy: path-derived symbol surface, adapter delta logged)
git -C workdir/mastodon tag --list | grep -E '^v?[0-9]+\.[0-9]+\.[0-9]+$' | sort -V | tail
# -> two latest minors: v4.5.0, v4.6.0 (patches skipped per rule)
python3.13 data/raw/mastodon/contract_stability.py
# -> prev 1153, new 1242, retained 1139, stability 0.9879

# 5. ISI two-stage sample, seed 20260718
python3.13 data/raw/mastodon/isi_draw.py            # -> data/raw/mastodon/isi-drawn.json
# Classification log: data/raw/mastodon/isi-sample.md
# -> contract 0 / model 9 / functional 11 / intrusive 0 => ISI 0.0

# 6. Study A adoption evidence
cd workdir/mastodon && grep -iE "opentelemetry|prometheus|statsd|ddtrace|datadog|yabeda|nsa" Gemfile
ls workdir/mastodon/config/initializers/ | grep -iE "telemetry|statsd|metrics|prometheus"
sed -n '1,30p' workdir/mastodon/config/initializers/opentelemetry.rb   # OTEL_*_ENDPOINT gated auto-instrumentation
grep -n "ENABLED" workdir/mastodon/config/initializers/prometheus_exporter.rb  # MASTODON_PROMETHEUS_EXPORTER_ENABLED
ls workdir/mastodon/.github/workflows/                                  # per-technology-plane workflows, no boundary job
grep -l "paths:" workdir/mastodon/.github/workflows/*.yml               # path filters = language planes, not modules
ls workdir/mastodon/.github/CODEOWNERS workdir/mastodon/CODEOWNERS      # -> none
ls workdir/mastodon/db/                                                 # single schema.rb, global migrate/post_migrate
ls workdir/mastodon/.rubocop_todo.yml                                   # repo-wide todo, no per-module budgets
grep -riE "\bsaga\b|compensat" workdir/mastodon/app workdir/mastodon/lib --include='*.rb'  # -> no hits
grep -rn "ActiveSupport::Notifications" workdir/mastodon/app --include='*.rb' | wc -l      # -> 1

# --- smell study eligibility gate (2026-12-05) ---
# Gates G-3 (table ownership) and G-4 (application shell) of analysis/SMELL-RULEBOOKS.md Part 1.
# Structure only; read-only on the clone. python3.13 + tree-sitter-language-pack (ruby grammar).
git -C workdir/mastodon rev-parse HEAD   # equals the sha pinned in data/repos.csv
python3.13 scripts/smells_gate_rails.py --selftest
python3.13 scripts/smells_gate_rails.py mastodon   # writes data/raw/mastodon/smells/gate.json

# --- smell study gate G-6, prospective-test preconditions (2026-12-05) ---
python3.13 scripts/smells_gate.py history mastodon
# rerun 2026-12-05 after Amendments 1 to 4 of analysis/SMELL-RULEBOOKS.md: same gate and history commands as above

# rerun 2026-12-06 after Amendments 5 and 6 (analysis/SMELL-RULEBOOKS.md): same gate commands as above; output unchanged unless the amendment text says otherwise

# rerun 2026-12-07 under Amendment 8 (ownership chain)
python3.13 scripts/smells_gate_rails.py mastodon
# 2026-12-07 frozen-based smell values (SC1, SC4, BE1, SC2), all corpus repositories in one run
# python3.13 scripts/smells_frozen.py

# rerun 2026-12-07 under Amendment 9 (ownership chain readings)
python3.13 scripts/smells_gate_rails.py mastodon
