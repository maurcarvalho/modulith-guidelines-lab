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

# =============================================================================
# Phase: FULL EVALUATION (Study A + Study B), 2026-07-18
# Repo: gitlabhq/gitlabhq  SHA a0e6525514ac63625589a3f8aa84d2c35a4b25d6 (mirror clone kept from screening)
# Tools: git 2.50.1, cloc 2.10, python3 3.9.4 (stdlib only for the evaluation scripts; pin deviation logged in scripts/ENVIRONMENT.md)
# Module map consumed FROZEN from data/module-maps/gitlabhq.{md,json}; never revised.
# Execute from the lab root.
# =============================================================================

# --- 8. Verify pins -----------------------------------------------------------
git -C workdir/gitlabhq rev-parse HEAD                    # a0e6525514ac63625589a3f8aa84d2c35a4b25d6
git -C workdir/gitlabhq-upstream-history rev-parse HEAD   # f65aff1e036696deaf54183f3617fe1430ed2c2e (screening tree:0 clone)

# --- 9. LOC (same canonical invocations as screening; JSON captured) ----------
cd workdir/gitlabhq
cloc --json --quiet --fullpath --not-match-d '(^|/)(vendor|node_modules|tmp|public|\.git)(/|$)' . \
  > ../../data/raw/gitlabhq/cloc-full.json     # SUM code 9,902,805
cloc --json --quiet --fullpath --not-match-d '(^|/)(spec|fixtures|node_modules|vendor)(/|$)' \
  app bin config db gems lib metrics_server sidekiq_cluster \
  > ../../data/raw/gitlabhq/cloc-app.json      # loc_application = Ruby 650464 + Vuejs 349712 + JS 152415
cd ../..                                       #   + SCSS 28548 + Haml 27989 + GraphQL 20692 + ERB 1022 + CSS 267 = 1,231,109

# --- 10. Actual graph (constant-resolution scan, frozen map) ------------------
# scripts/gitlabhq_graph.py: Zeitwerk first-segment classifier (= frozen map rule),
# defined-constant/namespace index with the repo's real inflections
# (config/initializers_before_autoloader/004_zeitwerk.rb segment overrides +
# 000_inflections.rb acronyms), comment stripping, string-literal removal
# (string-embedded constants counted as a separate channel, not merged),
# heredoc-opener removal, lexical-lookup approximation (own-namespace prefixes
# innermost-first, then top level). Sites JSONL feeds the seeded ISI sampler.
python3 scripts/gitlabhq_graph.py workdir/gitlabhq data/module-maps/gitlabhq.json \
    /tmp/gitlabhq-sites.jsonl > data/raw/gitlabhq/graph.json
# -> 11,370 files; 86,823 resolved refs (47,716 unresolved tokens are dominated by
#    Ruby core/stdlib and external gems: String, StandardError, GraphQL::*);
#    20,604 cross-module sites; 338 module edges (54-node partition incl. residual),
#    236 among the 53 named contexts; newman_q 0.3551 on 43,212 deduped file edges.
# Spot verification (graph_precision=scan-verified): 12 seeded-random sites
# (seed 20260718) manually opened and checked; 12/12 resolved to the correct
# defining module.
python3 - <<'PYEOF'
import json, random
random.seed(20260718)
sites=[json.loads(l) for l in open("/tmp/gitlabhq-sites.jsonl")]
for s in random.sample(sites,12):
    print(f"{s['src']} -> {s['dst']} | {s['file']}:{s['line']} | {s['const']}\n    {s['text'][:150]}")
PYEOF

# --- 11. Declared graph -------------------------------------------------------
# config/bounded_contexts.yml declares module IDENTITY only (69 domain + 2
# platform contexts, no dependency lists) -> edges_declared, violations,
# violation_rate, declared_unused_edges, guarded_violations all n/c
# no-declared-graph. The cop's own violation notion (unregistered namespace) is a
# different quantity: its project-owned inventory is
# .rubocop_todo/gitlab/bounded_contexts.yml with 3,964 grandfathered files
# (recorded as Study A lint-budget evidence, NOT as Study B violations).

# --- 12. Contract stability (path-derived surface proxy; adapter delta) -------
# Two latest repo-global semver minor tags on the mirror (patch releases skipped):
git ls-remote --tags https://github.com/gitlabhq/gitlabhq | grep -E 'refs/tags/v[0-9]+\.[0-9]+\.[0-9]+$' | sed 's#.*refs/tags/##' | sort -V | tail -15   # -> v19.1.0, v19.2.0
git -C workdir/gitlabhq fetch --depth 1 --filter=blob:none origin refs/tags/v19.1.0:refs/tags/v19.1.0 refs/tags/v19.2.0:refs/tags/v19.2.0
# Surface = Zeitwerk path-derived constant set per module from `git ls-tree -r`
# (no public/ convention exists; adapter delta: defined-symbol proxy, playbook §4).
# Inline script (same classifier/camelization as gitlabhq_graph.py) writes
# data/raw/gitlabhq/contract-stability.json:
#   named contexts: retained 6121 / prev 6151 = 0.9951   (canonical)
#   incl. residual: retained 11189 / prev 11259 = 0.9938 (variant)

# --- 13. String/runtime reference channels (counted, never merged into edges) --
cd workdir/gitlabhq
grep -rE "class_name: ['\"]" app lib --include='*.rb' --exclude-dir=assets --exclude-dir=views | wc -l   # 1077
grep -rE "class_name: ['\"][A-Z][A-Za-z0-9]*::" app lib --include='*.rb' --exclude-dir=assets --exclude-dir=views | wc -l  # 713 namespace-qualified
grep -rE "\.(safe_)?constantize\b" app lib --include='*.rb' | wc -l    # 124
grep -rE "\bconst_get\b" app lib --include='*.rb' | wc -l              # 36
grep -rc "store.subscribe" lib/gitlab/event_store/subscriptions/*.rb | awk -F: '{s+=$2} END {print s}'  # 28
grep -rE "EventStore\.publish" app lib --include='*.rb' | wc -l        # 58
grep -rE "^\s*feature_category" app lib --include='*.rb' | wc -l       # 1305 (observability attribution, Study A)
cd ../..

# --- 14. Study A adoption evidence (see data/raw/gitlabhq/adoption.json) ------
wc -l workdir/gitlabhq/.gitlab/CODEOWNERS                              # 2444; 40+ [sections] of domain paths -> teams
grep -n "prometheus\|opentelemetry" workdir/gitlabhq/Gemfile | head    # prometheus-client-mmap (455), opentelemetry group (473+)
head -20 workdir/gitlabhq/db/docs/users.yml; ls workdir/gitlabhq/db/docs | wc -l  # 1084 table docs with gitlab_schema ownership
ls workdir/gitlabhq/app/events/                                        # 17 domain event dirs; base validates per-event JSON schema
grep -n "json_schema" workdir/gitlabhq/lib/gitlab/event_store/event.rb # schema validation, no version fields
ls workdir/gitlabhq/app/models/authn/iam_outbox.rb workdir/gitlabhq/config/gitlab_loose_foreign_keys.yml  # outbox + async cross-schema cleanup
grep -c "changes:" workdir/gitlabhq/.gitlab/ci/rules.gitlab-ci.yml     # 362 path-filter blocks
grep -n "allow_failure" workdir/gitlabhq/.gitlab/ci/static-analysis.gitlab-ci.yml  # only eslint-todo advisory jobs; rubocop blocking

# --- 15. ISI sample (two-stage weighted, seed 20260718) -----------------------
# Pair drawn ~ site-count weight (with replacement), site uniform within pair,
# duplicates redrawn; 20 sites; draw log data/raw/gitlabhq/isi-sample-draw.json;
# classifications data/raw/gitlabhq/isi-sample.md. ISI = 10 contract / 20 = 0.50.

# --- 16. Complexity concentration (path-derived surface proxy) ----------------
# From graph.json defined_constants_per_module:
#   named contexts: largest (Gitlab platform context) 3283 / avg 118.1 = 27.80 (canonical)
#   incl. residual: 5111 / 210.6 = 24.27 (variant; residual is not a designed module)

# --- 17. CCI on canonical upstream history (mirror history is sync-bot only) --
# The screening tree:0 clone lacks trees for --name-only, so a blob:none window
# clone was attempted. gitlab.com's git backend rejected EVERY fetch shape for
# 90+ minutes with "fatal: remote error: GitLab is currently unable to handle
# this request due to load": clone blob:none+shallow-since (12 attempts), clone
# tree:0+shallow-since (same shape that succeeded at screening), and even
# single-object promisor fetches on the existing screening clone. Attempted
# (reproduction path for the 12-month window when the server permits):
#   git clone --filter=blob:none --no-checkout --shallow-since=2025-07-01 \
#       --single-branch -b master https://gitlab.com/gitlab-org/gitlab.git \
#       workdir/gitlabhq-cci-history
#   python3 scripts/gitlabhq_cci.py --repo workdir/gitlabhq-cci-history \
#     --map data/module-maps/gitlabhq.json --pin-date 2026-07-17 \
#     --exclude-authors '<bot pattern below>' > data/raw/gitlabhq/cci.json
# FALLBACK EXECUTED: the REST API sits on a separate throttle
# (throttle_unauthenticated_api) and stayed available. Commit list + authorship
# from the LOCAL tree:0 screening clone; per-commit file lists from
# GET /api/v4/projects/278964/repository/commits/:sha/diff. Window rules
# identical to git_cci.py (protocol step 7 + Amendment 2); file->module matcher =
# frozen map's Zeitwerk first-segment classifier (adapter delta, documented in
# scripts/gitlabhq_cci.py header: fnmatch '*' crosses '/' and would mis-assign
# e.g. app/graphql/types/ci/** to Ci; also O(globs x files) infeasible at this
# scale). ee/**, spec/**, doc/**, config/**, db/**, frontend and all non-app/lib
# paths are unmapped; .rb only (map scope). Bot list = screening audit.
# n50 and n200 computed; months12 n/c timeboxed-out (would need ~35k paged API
# diffs); per-PR n/c no-pr-linkage (upstream commits carry no (#N) linkage).
python3 scripts/gitlabhq_cci_api.py --repo workdir/gitlabhq-upstream-history \
  --map data/module-maps/gitlabhq.json --target 200 \
  --exclude-authors '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|gitlab-bot@|release-tools@|quarantine-bot|translation-bot@|crowdinbot|housekeeping-bot|docs-bot@|argo-bot|_bot_' \
  > data/raw/gitlabhq/cci-api.json

# --- 18. Guarded-edge idiom count (violations n/c -> recorded as a channel) ----
cd workdir/gitlabhq && grep -rE "defined\?\(" app lib --include='*.rb' | grep -vE "^\s*#" | wc -l && cd ../..   # 164 (EE/optional guards)

# --- smell study eligibility gate (2026-12-05) ---
# Gates G-3 (table ownership) and G-4 (application shell) of analysis/SMELL-RULEBOOKS.md Part 1.
# Structure only; read-only on the clone. python3.13 + tree-sitter-language-pack (ruby grammar).
git -C workdir/gitlabhq rev-parse HEAD   # equals the sha pinned in data/repos.csv
python3.13 scripts/smells_gate_rails.py --selftest
python3.13 scripts/smells_gate_rails.py gitlabhq   # writes data/raw/gitlabhq/smells/gate.json

# --- smell study gate G-6, prospective-test preconditions (2026-12-05) ---
python3.13 scripts/smells_gate.py history gitlabhq
# rerun 2026-12-05 after Amendments 1 to 4 of analysis/SMELL-RULEBOOKS.md: same gate and history commands as above

# rerun 2026-12-06 after Amendments 5 and 6 (analysis/SMELL-RULEBOOKS.md): same gate commands as above; output unchanged unless the amendment text says otherwise

# rerun 2026-12-07 under Amendment 8 (ownership chain)
python3.13 scripts/smells_gate_rails.py gitlabhq
# 2026-12-07 frozen-based smell values (SC1, SC4, BE1, SC2), all corpus repositories in one run
# python3.13 scripts/smells_frozen.py

# rerun 2026-12-07 under Amendment 9 (ownership chain readings)
python3.13 scripts/smells_gate_rails.py gitlabhq
