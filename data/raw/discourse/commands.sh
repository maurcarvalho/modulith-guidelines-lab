#!/usr/bin/env bash
# discourse/discourse — SCREENING (Phase 2) commands, in execution order.
# Clone URL: https://github.com/discourse/discourse.git
# Pinned SHA: 30d8364f0abba8599fc0b82df0d9017b54d85d21
# Clone date: 2026-07-17
# Run from the lab root. Blind screening: no Study B metrics computed.
# Tools: git 2.50.1 (Apple Git-155), cloc 2.10, python3 (json summarization only).

# 1. Clone (full history, no old blobs: gates + merge convention need history)
git clone --filter=blob:none https://github.com/discourse/discourse.git workdir/discourse

cd workdir/discourse

# 2. Pin + history-depth gate (>= 2 years)
git rev-parse HEAD                              # 30d8364f0abba8599fc0b82df0d9017b54d85d21
git log --reverse --format=%ci | head -1        # 2013-02-05 -> ~13.4 years
git log -1 --format=%ci                         # 2026-07-17

# 3. Bot / service-account audit (Amendment 2) then activity gate (>= 200)
git log --no-merges --since='24 months ago' --format='%an|%ae' | sort | uniq -c | sort -rn | head -25
git log --no-merges --since='24 months ago' --format='%an|%ae' | sort -u \
  | grep -iE 'bot|automation|ci@|actions|discourse\.org.*noreply|translator'
# per-repo service accounts found: discourse.translator.bot@gmail.com, team@discourse.org (discoursebot)
git log --no-merges --since='24 months ago' --format='%an|%ae' \
  | grep -Eiv '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|discourse\.translator\.bot|team@discourse\.org' \
  | wc -l                                       # 9786

# 4. Merge convention
git log --merges --since='24 months ago' --oneline | wc -l          # 6
git log --no-merges --since='24 months ago' --oneline | wc -l       # 11812
git log --no-merges --since='6 months ago' --format='%s' | grep -cE '\(#[0-9]+\)$'  # 3657 of 3827 -> squash

# 5. Monolith criterion evidence
head -20 config.ru        # single Rails deployable: Discourse::Application
ls plugins/               # 44 bundled plugins loaded into the same process (lib/plugin/instance.rb)

# 6. LOC gates (canonical cloc invocations; JSON outputs kept as evidence)
cloc --json --quiet --fullpath --not-match-d='(^|/)(vendor|node_modules|public)(/|$)' . \
  > ../../data/raw/discourse/cloc_total.json
cloc --json --quiet --fullpath \
  --not-match-d='(^|/)(vendor|node_modules|public|spec|test|tests|test-support|fixtures|images|log|tmp|dist|locales)(/|$)' . \
  > ../../data/raw/discourse/cloc_app.json
# loc_total = sum of code lines over all languages in cloc_total.json            = 2,431,676
# loc_application = sum over cloc_app.json EXCLUDING data languages
#   (JSON, YAML, SVG, XML, Markdown, Text, CSV, TOML, INI, Properties, reST)     = 875,232

# 7. Module-map viability gate (>= 3 named domain modules)
ls plugins/*/plugin.rb | wc -l                  # 44 of 44 dirs carry the manifest
ls -d plugins/*/ | sed 's|plugins/||;s|/||'     # names frozen in data/module-maps/discourse.json

# 8. Map coverage (named vs residual), source-file counts under the canonical exclusions
find plugins -type f \( -name '*.rb' -o -name '*.js' -o -name '*.gjs' -o -name '*.ts' -o -name '*.gts' \
  -o -name '*.scss' -o -name '*.erb' -o -name '*.hbs' \) \
  ! -path '*/spec/*' ! -path '*/test/*' ! -path '*/tests/*' ! -path '*/fixtures/*' \
  ! -path '*/locales/*' ! -path '*/vendor/*' ! -path '*/node_modules/*' | wc -l   # 4390
find app lib frontend db config script -type f \( -name '*.rb' -o -name '*.js' -o -name '*.gjs' \
  -o -name '*.ts' -o -name '*.gts' -o -name '*.scss' -o -name '*.erb' -o -name '*.hbs' \) \
  ! -path '*/spec/*' ! -path '*/test/*' ! -path '*/tests/*' ! -path '*/fixtures/*' \
  ! -path '*/locales/*' ! -path '*/vendor/*' ! -path '*/node_modules/*' ! -path '*/dist/*' | wc -l  # 7275
# module_map_coverage = 4390 / (4390 + 7275) = 0.3763

# 9. Boundary-enforcement stratification evidence
grep -iE "boundar|plugin" .rubocop.yml | head   # Discourse/Plugins/* namespace cops on plugins/**
grep -nE "rubocop|pull_request|on:" .github/workflows/linting.yml | head -12  # blocking lint CI; not a reference checker

# ============================================================================
# discourse/discourse — PHASE 3 FULL EVALUATION commands (2026-07-18), in order.
# Same clone: workdir/discourse @ 30d8364f0abba8599fc0b82df0d9017b54d85d21
# Tools: git 2.50.1 (Apple Git-155), cloc 2.10, python3 3.9.4 (stdlib), ripgrep 14.1.1
# Run from the lab root.
# ============================================================================

# 10. Verify pin
git -C workdir/discourse rev-parse HEAD    # 30d8364f0abba8599fc0b82df0d9017b54d85d21

# 11. CCI (windows n50/n200/12mo; Amendment 2 standard pattern + audited service
#     accounts: Discourse Translator Bot, discoursebot; discourse-patch-triage[bot]
#     is caught by the standard \[bot\] pattern)
python3 scripts/git_cci.py --repo workdir/discourse --map data/module-maps/discourse.json \
  --pin-date 2026-07-17 \
  --exclude-authors '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|discourse\.translator\.bot|team@discourse\.org' \
  > data/raw/discourse/cci.json
# n50 0.10 (50), n200 0.135 (200), months12 0.1222 (5376); squash, PR linkage 1.0
# per-PR aggregation = identity under squash (1 commit = 1 PR); per_pr = n50 value

# 12. Actual graph: nesting-aware constant scan + deterministic ownership
#     resolution (reopens; external-root pruning; OmniAuth denylist)
python3 scripts/discourse_graph.py workdir/discourse data/module-maps/discourse.json data/raw/discourse
# -> data/raw/discourse/graph.json (80 edges over 45 nodes; profile plugin->core 40,
#    core->plugin 11, plugin->plugin 29; 1 SCC of 15; newman_q 0.3035 on 17,485
#    file-level edges) and data/raw/discourse/sites.jsonl (7,817 cross-module sites)

# 13. Runtime/string coupling channels (counted, never merged into edges)
python3 scripts/discourse_channels.py workdir/discourse data/module-maps/discourse.json
# -> data/raw/discourse/channels.json

# 14. Supplementary Ember import counts (NOT merged into edges; scope decision in map log)
#     plugin JS -> core import sites:
rg -c "from [\"']discourse/" workdir/discourse/plugins --glob '*.{js,gjs,ts,gts}' \
  --glob '!**/node_modules/**' --glob '!**/test/**' --glob '!**/tests/**' \
  | awk -F: '{s+=$2} END {print s}'                                   # 3685
#     cross-plugin JS imports (source plugin != imported plugin, python filter): 46
#     core -> plugin JS imports: 6 raw hits, all doc comments in
#     frontend/discourse/app/lib/plugin-api.gjs -> 0 real

# 15. Contract stability (two latest repo-global minor tags; path-derived
#     defined-symbol proxy, adapter delta 3 in the map log)
git -C workdir/discourse tag | grep -E '^v[0-9]+\.[0-9]+\.[0-9]+$' | sort -V | tail -3
python3 scripts/discourse_contract_stability.py workdir/discourse data/module-maps/discourse.json \
  v2026.5.0 v2026.6.0 > data/raw/discourse/contract_stability.json      # 0.998

# 16. LOC (canonical, corrected: cloc 2.10 lacks .gjs/.gts; --force-lang added)
cd workdir/discourse && cloc --json --quiet --fullpath \
  --force-lang=JavaScript,gjs --force-lang=TypeScript,gts \
  --not-match-d='(^|/)(vendor|node_modules|public|spec|test|tests|test-support|fixtures|images|log|tmp|dist|locales)(/|$)' . \
  > ../../data/raw/discourse/cloc_app_v2.json && cd ../..
# loc_application = sum of non-data languages = 875,132 (screening summary 875,232
# reproduced within 100 lines; screening cloc_app.json superseded)

# 17. ISI two-stage seeded sample (20 sites; seed 20260718)
python3 - <<'PYEOF'
import json, random
from collections import defaultdict
sites = [json.loads(l) for l in open('data/raw/discourse/sites.jsonl')]
pairs = defaultdict(list)
for s in sites:
    pairs[(s['src_module'], s['dst_module'])].append(s)
rng = random.Random(20260718)
plist = sorted(pairs); weights = [len(pairs[p]) for p in plist]
sample = [rng.choice(pairs[rng.choices(plist, weights=weights, k=1)[0]]) for _ in range(20)]
for i, s in enumerate(sample, 1):
    print(f"S{i:02d} {s['src_module']} -> {s['dst_module']} | {s['file']}:{s['line']} | {s['token']}")
PYEOF
# classifications + snippets: data/raw/discourse/isi-sample.md
# ISI = 10 contract / 19 valid = 0.5263 (1 heredoc-prose false positive excluded)

# 18. Study A adoption evidence
head -30 workdir/discourse/CODEOWNERS                    # 9 entries, no plugins/ paths
ls -d workdir/discourse/plugins/*/db/migrate | wc -l     # 33 of 44 own migrations
ls workdir/discourse/.github/workflows/                  # tests.yml, linting.yml, ...
rg -n "paths-ignore" -A4 workdir/discourse/.github/workflows/tests.yml
rg -il "statsd|prometheus|opentelemetry|datadog" workdir/discourse/lib workdir/discourse/config --glob '*.rb'  # no hits
rg -inE "prometheus|statsd|yabeda|ddtrace|opentelemetry|logster" workdir/discourse/Gemfile
rg -il "outbox|saga" workdir/discourse/app workdir/discourse/lib --glob '*.rb'  # no hits
# -> data/raw/discourse/adoption.json

# 19. Summary of record: data/raw/discourse/metrics.json

# --- smell study eligibility gate (2026-12-05) ---
# Gates G-3 (table ownership) and G-4 (application shell) of analysis/SMELL-RULEBOOKS.md Part 1.
# Structure only; read-only on the clone. python3.13 + tree-sitter-language-pack (ruby grammar).
git -C workdir/discourse rev-parse HEAD   # equals the sha pinned in data/repos.csv
python3.13 scripts/smells_gate_rails.py --selftest
python3.13 scripts/smells_gate_rails.py discourse   # writes data/raw/discourse/smells/gate.json

# --- smell study gate G-6, prospective-test preconditions (2026-12-05) ---
python3.13 scripts/smells_gate.py history discourse
# rerun 2026-12-05 after Amendments 1 to 4 of analysis/SMELL-RULEBOOKS.md: same gate and history commands as above

# rerun 2026-12-06 after Amendments 5 and 6 (analysis/SMELL-RULEBOOKS.md): same gate commands as above; output unchanged unless the amendment text says otherwise

# rerun 2026-12-07 under Amendment 8 (ownership chain)
python3.13 scripts/smells_gate_rails.py discourse
# 2026-12-07 frozen-based smell values (SC1, SC4, BE1, SC2), all corpus repositories in one run
# python3.13 scripts/smells_frozen.py

# rerun 2026-12-07 under Amendment 9 (ownership chain readings)
python3.13 scripts/smells_gate_rails.py discourse
