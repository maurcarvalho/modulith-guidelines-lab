#!/bin/bash
# Screening commands: metabase/metabase
# Clone URL: https://github.com/metabase/metabase.git
# Pinned SHA: 3df32386973f087c532367ed11ecf37739567020
# Clone date: 2026-07-17
# Phase 2 SCREENING only (blind rule: no Study B metrics computed).
# Execute from the lab root. Tools: git 2.x, cloc 2.10, python3.

# 1. Clone (full history, no old blobs)
git clone --filter=blob:none https://github.com/metabase/metabase.git workdir/metabase
cd workdir/metabase

# 2. Pin SHA + history depth (gate a)
git rev-parse HEAD                              # 3df32386973f087c532367ed11ecf37739567020
git log --reverse --format=%ci | head -1        # 2015-02-02 -> ~11.5 years
git log -1 --format=%ci                         # 2026-07-17

# 3. Activity gate (b): non-merge commits, 24 months, bot audit (Amendment 2)
git log --no-merges --since="2024-07-17" --oneline | wc -l   # 11481
git log --merges --since="2024-07-17" --oneline | wc -l      # 4
# Amendment 2 pattern + service-account audit:
git log --no-merges --since="2024-07-17" --format='%an|%ae' \
  | grep -iE '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk|automation' \
  | sort | uniq -c | sort -rn
# -> github-automation-metabase 518 (service account), github-actions[bot] 34,
#    metabase-bot[bot] 18, mendral-app[bot] 4, use-tusk[bot] 3  => 577 bot commits
# commits24mo (bot-excluded) = 11481 - 577 = 10904

# 4. Merge convention
git log --no-merges --since="2024-07-17" --format='%s' | grep -cE '\(#[0-9]+\)$'
# -> 11450 of 11481 subjects end in (#NNNN); 4 merge commits total => squash

# 5. Monolith gate (c): single deployable platform
head -40 Dockerfile              # single image; bin/build.sh builds one uberjar,
                                 # MB_EDITION=oss|ee compiles enterprise into the same jar,
                                 # frontend built by bun/rspack into the jar resources
ls bin/build.sh bin/build-drivers.sh src/metabase/plugins  # drivers = plugin jars
                                 # loaded into the same JVM (plugin classloader)

# 6. LOC gate (d): canonical cloc invocations (cloc 2.10), from workdir/metabase
# loc_total: repo-wide minus vendored
cloc --json --quiet --fullpath \
  --not-match-d='(^|/)(\.git|node_modules|\.yarn)(/|$)' . \
  > ../../data/raw/metabase/cloc_total.json    # SUM code = 3345240
# loc_application: source only, minus tests/e2e/locales/resources/docs/tooling
cloc --json --quiet --fullpath \
  --not-match-d='(^|/)(\.git|node_modules|\.yarn|test|tests|test_modules|test_config|test_resources|e2e|dev|docs|locales|resources|snowplow|cross-version|release|bin|hooks|mage|patches|\.github|\.storybook|__tests__|__mocks__|fixtures)(/|$)' \
  --not-match-f='(\.unit\.spec|\.spec|\.stories|_test)\.(js|jsx|mjs|ts|tsx|clj|cljs|cljc)$|(^|/)(bun\.lock|.*\.lock)$' \
  . > ../../data/raw/metabase/cloc_app.json
# loc_application = source languages only (TypeScript 491159, Clojure 239231,
# ClojureC 37970, CSS 18144, JavaScript 6542, ClojureScript 4206, JSX 2086,
# SQL/HTML/Sass remainder) = 799396. The 477k JSON inside app scope is
# frontend/src/**/stories-data chart fixtures (data assets, not source): excluded
# by counting source languages only.

# 7. Module-map gate (e): declared modules in the kondo boundary config
grep -c ':team "' .clj-kondo/config/modules/config.edn        # 194 (undercount:
# some entries lack :team; authoritative count from the parser below = 200)
ls modules/drivers | grep -vE 'deps.edn|README' | wc -l       # 15 driver plugins
ls src/metabase | wc -l                                        # 143 entries
cat src/metabase/DO_NOT_ADD_NEW_FILES_HERE.txt                 # module policy note
grep -n 'metabase/modules' .clj-kondo/config.edn               # linter :warning
sed -n '22,33p' .github/workflows/backend.yml                  # be-linter-clj-kondo job
sed -n '51,65p' mage/src/mage/kondo.clj                        # exit-code passthrough

# 8. Freeze the module map: parse module names from the kondo config, add drivers
python3 << 'EOF'
import re, os, json
txt = open('.clj-kondo/config/modules/config.edn').read()
lines = [l for l in txt.split('\n') if not l.strip().startswith(';;')]
txt2 = '\n'.join(lines)
mods = re.findall(r'(?:^|\n)\s{1,2}((?:enterprise/)?[a-z][a-z0-9.-]*)\s*\n\s*\{', txt2)
first = re.search(r':metabase/modules\s*\n\s*\{([a-z][a-z0-9.-]*)', txt2)
if first: mods.insert(0, first.group(1))
mods = list(dict.fromkeys(mods))
out = {}
for m in sorted(mods):
    if m.startswith('enterprise/'):
        u = m.split('/',1)[1].replace('-','_')
        out[m] = [f"enterprise/backend/src/metabase_enterprise/{u}/**",
                  f"enterprise/backend/src/metabase_enterprise/{u}.clj*",
                  f"enterprise/backend/test/metabase_enterprise/{u}/**",
                  f"enterprise/backend/test/metabase_enterprise/{u}_test.clj*"]
    else:
        u = m.replace('-','_')
        out[m] = [f"src/metabase/{u}/**", f"src/metabase/{u}.clj*",
                  f"test/metabase/{u}/**", f"test/metabase/{u}_test.clj*"]
drivers = sorted(d for d in os.listdir('modules/drivers') if os.path.isdir('modules/drivers/'+d))
for d in drivers:
    out[f"driver/{d}"] = [f"modules/drivers/{d}/**"]
exclude = [".git/**","node_modules/**",".yarn/**","locales/**","resources/**","docs/**",
           "e2e/**","dev/**","bin/**","hooks/**","mage/**","release/**","snowplow/**",
           "cross-version/**","patches/**",".github/**",".storybook/**",
           "test_config/**","test_resources/**","test_modules/**",
           "bun.lock","**/*.lock"]
json.dump({"modules": out, "exclude": exclude, "residual": None},
          open('../../data/module-maps/metabase.json','w'), indent=1)
print("modules:", len(out))   # 215 = 140 OSS + 60 enterprise + 15 drivers
EOF

# 9. Reconciliation checks (map vs tree)
# - src/metabase dirs (underscore->dash) vs declared OSS modules: 0 undeclared dirs;
#   'connection-pool' declared with no source (find . -name 'connection_pool*' shows
#   only app_db/connection_pool_setup.clj, an app-db-owned namespace)
# - enterprise dirs vs declared enterprise/* modules: 60/60 exact match
# - loose files at src/metabase root: driver.clj, query_processor.clj, util.cljc
#   (owned by declared modules driver / query-processor / util)
# - backend Clojure source files 1823 + driver source files 35; all map by
#   namespace segment => module_map_coverage = 1.0, residual = null

# ==========================================================================
# HELD-OUT REPLICATION, full evaluation (analysis/EXTENSION-PLAN.md E1)
# metabase/metabase, https://github.com/metabase/metabase.git
# Pinned SHA: 3df32386973f087c532367ed11ecf37739567020, clone date 2026-07-17
# Measured 2026-11-18 against the frozen module map (consumed unchanged).
# Execute from the lab root. Tools: git 2.50.1, python3.13.0 + networkx 3.6.1,
# python3 3.9.4 (git_cci.py, stdlib only). LOC: screening cloc outputs reused.
# ==========================================================================

# 10. Verify the clone is at the pinned SHA
git -C workdir/metabase rev-parse HEAD     # 3df32386973f087c532367ed11ecf37739567020

# 11. CCI (shared script; Amendment 2 pattern + the 5 screening bot accounts).
# The wrapper only enlarges the stdlib fnmatch compile cache (256 entries by
# default, this map has 815 globs; the plain invocation thrashes and was
# stopped after 10 CPU minutes). Output is identical to the plain invocation.
python3 -c "
import fnmatch, functools, runpy, sys
fnmatch._compile_pattern = functools.lru_cache(maxsize=None, typed=True)(fnmatch._compile_pattern.__wrapped__)
sys.argv = ['scripts/git_cci.py', '--repo', 'workdir/metabase', '--map', 'data/module-maps/metabase.json',
            '--pin-date', '2026-07-17', '--exclude-authors',
            r'\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|github-automation-metabase|metabase-bot|mendral-app|use-tusk']
runpy.run_path('scripts/git_cci.py', run_name='__main__')
" > data/raw/metabase/cci.json
# -> n50 0.44 (50), n200 0.50 (200), months12 0.4717 (2300), bots excluded 602
# per-PR check: duplicate PR numbers in the last 1500 non-merge subjects
git -C workdir/metabase log --no-merges -n 1500 --format='%s' | grep -oE '\(#[0-9]+\)$' | sort | uniq -d | wc -l   # 1

# 12. Declared + actual graph, violations, graph health, API boundary ratio,
# public-surface proxy -> graph.json, file_edges.tsv
python3.13 scripts/metabase_graph.py --repo workdir/metabase \
  --map data/module-maps/metabase.json --out data/raw/metabase
# linter facts used by the script's rules
sed -n 1,116p workdir/metabase/.clj-kondo/src/hooks/common/modules.clj   # uses / api / friends semantics
grep -n 'clojure.core/ns ' workdir/metabase/.clj-kondo/config.edn        # hook registered for clojure.core/ns only
grep -n -A30 ':kondo/all' workdir/metabase/deps.edn                      # modules/drivers/*/src are linted (as module `driver`)
grep -rn 'clj-kondo/ignore' workdir/metabase/src workdir/metabase/enterprise/backend/src workdir/metabase/modules/drivers \
  --include='*.clj' --include='*.cljc' --include='*.cljs' | grep -c 'metabase/modules'   # 11 inline markers
# spot verification (scan-verified): the 2 unguarded violation edges
sed -n 58,66p workdir/metabase/src/metabase/lib/js.cljs

# 13. Giant sampling (215 modules): 10 central + 10 stratified random, and the
# two-stage ISI draw, seed 20261118 -> sampled.json, isi_drawn.json
python3.13 scripts/metabase_metrics.py sample
# classification of the 20 drawn sites: data/raw/metabase/isi-sample.md
# (evaluator first pass with analysis/ISI_Classification_Rulebook.md; unverified)

# 14. Invisible channels -> channels.json
python3.13 scripts/metabase_metrics.py channels

# 15. Contract stability: two latest minor lines (first GA tag of each is vX.Y.1)
git -C workdir/metabase tag | grep -E '^v0\.(5[5-9]|6[0-9])\.[0-9]+$' | sort -V | tail -8
for t in v0.62.1 v0.63.1; do
  git -C workdir/metabase worktree add --no-checkout --detach ../metabase-$t $t
  git -C workdir/metabase-$t sparse-checkout set --cone src/metabase \
    enterprise/backend/src/metabase_enterprise .clj-kondo/config/modules modules/drivers
  git -C workdir/metabase-$t checkout --detach $t
done
python3.13 scripts/metabase_metrics.py stability workdir/metabase-v0.62.1 workdir/metabase-v0.63.1
# -> contract_stability.json: 5490 of 5545 public symbols retained = 0.9901
for t in v0.62.1 v0.63.1; do git -C workdir/metabase worktree remove --force ../metabase-$t; done

# 16. Study A adoption evidence -> adoption.json (pointers inside the file)
grep -c ':team' workdir/metabase/.clj-kondo/config/modules/config.edn      # 200
grep -c . workdir/metabase/.github/CODEOWNERS                              # 42
sed -n 1,20p workdir/metabase/src/metabase/mq/queue/outbox.clj             # transactional outbox
grep -n 'driver-decisions' workdir/metabase/.github/workflows/drivers.yml  # module-graph CI selection
grep -n 'paths-filter' workdir/metabase/.github/workflows/run-tests.yml
grep -n 'opentelemetry\|iapetos' workdir/metabase/deps.edn
grep -n ':version' workdir/metabase/src/metabase/events/schema.clj         # payload field only
ls workdir/metabase/resources/migrations | head -3                         # one repo-global migration tree

# 17. metrics.json assembled from graph.json, cci.json, channels.json,
# contract_stability.json, sampled.json, cloc_app.json and the ISI labels in
# isi-sample.md (17 contract, 3 model of 20).
