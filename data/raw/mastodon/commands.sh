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
