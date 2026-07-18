#!/usr/bin/env bash
# Repo: gitlabhq/gitlabhq (GitHub mirror of gitlab-org/gitlab FOSS/CE tree)
# URL:  https://github.com/gitlabhq/gitlabhq
# SHA:  a0e6525514ac63625589a3f8aa84d2c35a4b25d6
# Clone date: 2026-07-17
# Phase: SCREENING (blind: no Study B metrics computed)
# Tools: git 2.x, cloc 2.10, python3 (stdlib + PyYAML), curl (GitHub API)
# Execute from the lab root.

# --- 1. Clone (working tree; mirror) -----------------------------------------
git clone --depth 1 --filter=blob:none https://github.com/gitlabhq/gitlabhq workdir/gitlabhq
git -C workdir/gitlabhq rev-parse HEAD   # a0e6525514ac63625589a3f8aa84d2c35a4b25d6

# --- 2. Gate (a)/(b) evidence: GitHub API counts (mirror) --------------------
curl -s https://api.github.com/repos/gitlabhq/gitlabhq   # created_at 2011-10-02T16:25:27Z
curl -sI "https://api.github.com/repos/gitlabhq/gitlabhq/commits?per_page=1"                            # last page = 117787 total commits
curl -sI "https://api.github.com/repos/gitlabhq/gitlabhq/commits?per_page=1&since=2024-07-17T00:00:00Z" # last page = 4752 commits/24mo
# Sample of 100 recent mirror commits: 100/100 authored "GitLab Bot",
# subject "Add latest changes from gitlab-org/gitlab@master" -> mirror history is
# batched sync commits; unusable for authorship/activity/CCI.
curl -s "https://api.github.com/repos/gitlabhq/gitlabhq/commits?per_page=100"

# --- 3. Gate (a)/(b) on canonical upstream history (tree-less partial clone) --
git clone --filter=tree:0 --shallow-since=2024-07-01 --no-checkout --single-branch -b master \
    https://gitlab.com/gitlab-org/gitlab.git workdir/gitlabhq-upstream-history
git -C workdir/gitlabhq-upstream-history rev-parse HEAD  # f65aff1e036696deaf54183f3617fe1430ed2c2e
git -C workdir/gitlabhq-upstream-history rev-list --count --since=2024-07-17 HEAD               # 138996
git -C workdir/gitlabhq-upstream-history rev-list --count --no-merges --since=2024-07-17 HEAD   # 69374
# Bot/service-account audit (authors, non-merge, 24mo):
git -C workdir/gitlabhq-upstream-history log --no-merges --since=2024-07-17 --format='%an <%ae>' | sort -u \
  | grep -Ei '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk|bot@|-bot|bot-|release tools|quarantin|crowdin'
# Bot-excluded non-merge commit count (24mo):
git -C workdir/gitlabhq-upstream-history log --no-merges --since=2024-07-17 --format='%an <%ae>' \
  | grep -Eciv '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|gitlab-bot@|release-tools@|quarantine-bot|translation-bot@|crowdinbot|housekeeping-bot|docs-bot@|argo-bot|_bot_'   # 64593
# Merge convention (upstream, last 2000 commits): 1021 merges / 979 non-merges -> merge-commit
git -C workdir/gitlabhq-upstream-history log -2000 --format='%p|%s' \
  | awk -F'|' 'NF{if (split($1,a," ")>1) m++; else s++} END {print "merges:", m, "non-merges:", s}'

# --- 4. Gate (c) monolith criterion (evidence read, judgment in screening JSON)
# config.ru (single Rack/Rails app), Gemfile, sidekiq_cluster/ (worker mode, same
# codebase), GITALY_SERVER_VERSION / GITLAB_WORKHORSE_VERSION etc. = satellite
# services pinned as EXTERNAL components (separate repos); workhorse/ = in-repo Go
# sidecar binary (excluded from application scope).
ls workdir/gitlabhq

# --- 5. Gate (d) LOC (cloc 2.10) ---------------------------------------------
# loc_total: repo-wide minus vendored/generated
cd workdir/gitlabhq
cloc --json --quiet --fullpath --not-match-d '(^|/)(vendor|node_modules|tmp|public|\.git)(/|$)' .
#   -> SUM code = 9,902,805 (61,969 files); Ruby 2,350,388; PO 4,080,611; Markdown 1,479,562
# loc_application: deployable app dirs only, tests/fixtures excluded
cloc --json --quiet --fullpath --not-match-d '(^|/)(spec|fixtures|node_modules|vendor)(/|$)' \
    app bin config db gems lib metrics_server sidekiq_cluster
#   -> code-language sum (Ruby 650,464 + Vuejs 349,712 + JS 152,415 + SCSS 28,548 +
#      Haml 27,989 + ERB (in scope) + GraphQL 20,692) = 1,231,109
#   Excluded from the sum as data/generated: YAML 161,948, SQL 89,149 (db/structure.sql),
#   JSON 12,927, Markdown, Text. Excluded dirs (not in arg list): spec/ qa/ tooling/
#   doc/ locale/ workhorse/ scripts/ rubocop/ danger/ storybook/ etc.
cd ../..

# --- 6. Gate (e) module map from the registry --------------------------------
# Registry: config/bounded_contexts.yml (69 domain + 2 platform contexts).
# Classifier (Zeitwerk first-segment rule), emits per-context file counts + coverage:
# roots = app/<layer> for layer not in {assets,views}, plus lib; strip leading
# 'concerns'/'ee' segments; first segment camelized and matched against registry.
# Result: 11,370 in-scope Ruby files; 6,259 in 53 named contexts; 5,111 residual;
# coverage 0.550; 18 registered contexts empty in this CE tree.
python3 - <<'EOF'
import os, re, json, yaml
os.chdir('workdir/gitlabhq')
data=yaml.safe_load(open('config/bounded_contexts.yml'))
contexts=set(data['domains'].keys())|set(data['platform'].keys())
snake={re.sub(r'(?<!^)(?=[A-Z])','_',c).lower():c for c in contexts}
counts={}; residual=0; total=0
roots=[('app/'+l) for l in sorted(os.listdir('app'))
       if os.path.isdir('app/'+l) and l not in ('assets','views')]+['lib']
for r in roots:
    for dirpath,dirnames,filenames in os.walk(r):
        for f in filenames:
            if not f.endswith('.rb'): continue
            rel=os.path.relpath(os.path.join(dirpath,f),r).split(os.sep)
            while rel and rel[0] in ('concerns','ee'): rel=rel[1:]
            total+=1
            first=rel[0][:-3] if rel[0].endswith('.rb') else rel[0]
            c=snake.get(first)
            if c: counts[c]=counts.get(c,0)+1
            else: residual+=1
print(total, total-residual, residual, len({k:v for k,v in counts.items() if v>0}))
EOF

# --- 7. Enforcement / stratification evidence --------------------------------
grep -n -A20 "^Gitlab/BoundedContexts" workdir/gitlabhq/.rubocop.yml          # Enabled: true; Include app/lib (+ee); app-layer Excludes
grep -c "    - " workdir/gitlabhq/.rubocop_todo/gitlab/bounded_contexts.yml   # 3964 grandfathered files
grep -n "rubocop" workdir/gitlabhq/.gitlab/ci/static-analysis.gitlab-ci.yml   # static-analysis job (line 14): fail_on_warnings bundle exec rubocop (line 193); no allow_failure on that job
head -60 workdir/gitlabhq/rubocop/cop/gitlab/bounded_contexts.rb              # cop reads config/bounded_contexts.yml; ignores EE + GraphQL namespaces
