#!/usr/bin/env bash
# Repo: elastic/elasticsearch
# Clone URL: https://github.com/elastic/elasticsearch.git
# Pinned SHA: 1ced785cfb634fcaa70eaf653b82b380a70fd837
# Clone date: 2026-07-17
# Stage: Phase 2 SCREENING (blind: no Study B metrics computed)
# Tools: git 2.50.1 (Apple Git-155), cloc 2.10, python3, rg 14.1.1
# Execute from the lab root.

# --- Clone (full history, no old blobs; gates + merge convention need history)
git clone --filter=blob:none https://github.com/elastic/elasticsearch.git workdir/elasticsearch
cd workdir/elasticsearch
git rev-parse HEAD   # 1ced785cfb634fcaa70eaf653b82b380a70fd837

# --- Gate (a) history depth
git log --reverse --format='%ad %H' --date=short | head -1   # 2010-02-08 -> 16.4 years
git rev-list --count HEAD                                    # 103143

# --- Gate (b) activity, 24 months, non-merge, bot-excluded (Amendment 2)
git log --since=2024-07-17 --no-merges --oneline | wc -l     # 22718
git log --since=2024-07-17 --merges --oneline | wc -l        # 455
git log --since=2024-07-17 --no-merges --format='%an <%ae>' | sort | uniq -c | sort -rn | head -25
git log --since=2024-07-17 --no-merges --format='%an <%ae>' \
  | grep -iE '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|machine' \
  | sort | uniq -c | sort -rn
# bots: elasticsearchmachine 4365+330, elastic-renovate-prod[bot] 65,
#       elastic-vault-github-plugin-prod[bot] 21, github-actions[bot] 5  => 4786
# commits24mo = 22718 - 4786 = 17932

# --- Merge convention
git log --no-merges -30 --format='%s' | sed 's/(#[0-9]*)/(#N)/' | grep -c '(#N)$'   # 26/30
# 455 merges vs 22718 non-merge in 24mo => squash

# --- Gate (c) monolith criterion (evidence; judgment in data/module-maps/elasticsearch.md)
rg -n "modules" distribution/build.gradle | head -15
ls distribution/archives          # single tar/zip per OS/arch, one artifact per node
ls .buildkite/pipelines/pull-request
rg -n "checkPart|gradlew" .buildkite/pipelines/pull-request/part-1.yml | head -5

# --- Gate (d) LOC (cloc 2.10)
cloc --json --quiet --git HEAD > cloc_total.json
# SUM code = 5996061 (41145 files); Java 4929229
cloc --json --quiet --fullpath --match-d '/src/main/' --not-match-d '(plugins/examples|/build/)' \
  server libs modules plugins x-pack/plugin x-pack/libs distribution/tools > cloc_app.json
# SUM all langs 2516711; code-only (minus YAML/JSON/CSV/Markdown/Text/Properties/TOML/XML-data)
# = 2212673 (Java 2198386, .st templates 9821, ANTLR 2546, XSD 1499, SQL 285, protobuf 31, shell 65)

# --- Gate (e) module map (mechanical: dirs with own build.gradle under production scopes)
grep -n "addSubProjects" settings.gradle
for base in modules plugins libs x-pack/plugin; do
  find $base -mindepth 2 -maxdepth 2 -name build.gradle | wc -l
done   # modules 33, plugins 16 (incl. examples), libs 32, x-pack/plugin 91
ls x-pack/libs distribution/tools   # 1 + 9
find . -name module-info.java -path '*/src/main/*' | wc -l   # 115 JPMS descriptors
# named modules = 1 server + 32 libs + 33 modules + 15 plugins (minus examples)
#               + 91 xpack + 1 xpack-libs + 9 tools = 182
# map JSON generated mechanically: data/module-maps/elasticsearch.json (python3, os.listdir
# over the seven scopes, keep dirs with build.gradle, skip plugins/examples)

# --- Coverage transparency figure
find . -path ./.git -prune -o -type f -name '*.java' -path '*/src/main/*' -print | wc -l   # 18351
find server libs modules plugins x-pack/plugin x-pack/libs distribution/tools \
  -type f -name '*.java' -path '*/src/main/*' ! -path 'plugins/examples/*' | wc -l          # 17019
# 17019/18351 = 0.927 of repo-wide src/main Java inside named modules; deployable-scope coverage 1.0

# =====================================================================
# Stage: Phase 3 FULL EVALUATION (2026-07-18)
# Repo: elastic/elasticsearch @ 1ced785cfb634fcaa70eaf653b82b380a70fd837
# Tools: git 2.50.1 (Apple Git-155), python3 3.9.4 (stdlib-only scripts,
#        see scripts/ENVIRONMENT.md deviation), rg 14.1.1
# Execute from the lab root. Clone from the screening stage reused
# (verified: git -C workdir/elasticsearch rev-parse HEAD).

# --- Declared graph (Gradle layer + JPMS layer, compared)
python3 scripts/elasticsearch_declared.py --repo workdir/elasticsearch \
  --map data/module-maps/elasticsearch.json > data/raw/elasticsearch/declared.json
# gradle direct edges 465 (incl. 139 implicit compileOnly :server from root
# build.gradle line 317, and 123 esplugin extendedPlugins guarded edges);
# JPMS: 103 production descriptors, 366 edges, 205 overlap, 161 JPMS-only

# --- Actual graph + graph metrics (source-level import parsing, no build)
python3 scripts/elasticsearch_graph.py --repo workdir/elasticsearch \
  --map data/module-maps/elasticsearch.json \
  --declared data/raw/elasticsearch/declared.json > data/raw/elasticsearch/graph.json
# 16760 files, 660 actual edges, 278 violations (275 in declared transitive
# closure), 83 declared-unused, 0 cycles, Q=0.2886

# --- API boundary ratio (JPMS exports convention)
python3 scripts/elasticsearch_api_boundary.py \
  --graph data/raw/elasticsearch/graph.json \
  --declared data/raw/elasticsearch/declared.json \
  --map data/module-maps/elasticsearch.json > data/raw/elasticsearch/api_boundary.json
# coverage 0.9642 of sites, ratio 0.9906

# --- Contract stability (JPMS exports diff, two latest repo-global minors)
git -C workdir/elasticsearch tag | grep -E '^v[0-9]+\.[0-9]+\.[0-9]+$' | sort -V | tail -12
# -> v9.3.0, v9.4.0 are the two latest minors at the pinned SHA
python3 scripts/elasticsearch_contract_stability.py --repo workdir/elasticsearch \
  --old v9.3.0 --new v9.4.0 > data/raw/elasticsearch/contract_stability.json
# 776/782 exports retained = 0.9923

# --- CCI (Amendment 2 pattern + elasticsearchmachine service account)
python3 scripts/git_cci.py --repo workdir/elasticsearch \
  --map data/module-maps/elasticsearch.json --pin-date 2026-07-17 \
  --exclude-authors '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|elasticsearchmachine' \
  > data/raw/elasticsearch/cci.json
# n50 0.28, n200 0.22, 12mo 0.263 (8473 commits), bots excluded 5149

# --- Per-PR aggregated CCI (squash convention, PR linkage 100%/93% in windows)
python3 scripts/elasticsearch_cci_per_pr.py --repo workdir/elasticsearch \
  --map data/module-maps/elasticsearch.json --pin-date 2026-07-17 \
  --exclude-authors '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|elasticsearchmachine' \
  > data/raw/elasticsearch/cci_per_pr.json
# pr50 0.26, pr200 0.22, 12mo 0.2753 (7791 PRs)

# --- Guarded violations, module sampling, ISI two-stage sample (seed 20260718)
# inline python (recorded verbatim in the shell history of the evaluation;
# output frozen in data/raw/elasticsearch/sampling.json):
#   guarded_violations = violations INTERSECT jpms edges = 132
#   central 10 by fan_in+fan_out + random 10 (random.seed(20260718))
#   ISI: pairs drawn proportional to site weight, uniform site within pair
# classifications logged in data/raw/elasticsearch/isi-sample.md (8/8/4/0)

# --- Invisible channel counts (production scopes, qa/examples excluded)
find workdir/elasticsearch/server workdir/elasticsearch/libs workdir/elasticsearch/modules \
  workdir/elasticsearch/plugins workdir/elasticsearch/x-pack/plugin workdir/elasticsearch/x-pack/libs \
  workdir/elasticsearch/distribution/tools \
  -path '*/src/main/resources/META-INF/services/*' -type f -not -path '*/qa/*' -not -path '*examples*' | wc -l   # 95
# rg -c per pattern over the same scopes, filtered to /src/main/, minus /qa/:
#   'new NamedWriteableRegistry\.Entry\('  -> 914
#   'new NamedXContentRegistry\.Entry\('   -> 232
#   'Class\.forName\('                     -> 30
#   'ServiceLoader\.load\('                -> 15
# esplugin extendedPlugins edges           -> 123 (declared.json)

# --- Adoption evidence greps (pointers in adoption.json)
grep -n "compileOnly project" workdir/elasticsearch/build.gradle       # line 317 implicit :server
ls workdir/elasticsearch/.buildkite/pipelines/pull-request/            # part-1..part-6 checkPartN
grep -cE "^(x-pack/plugin|modules/|libs/|plugins/)[a-z-]+/? " workdir/elasticsearch/.github/CODEOWNERS  # 13
ls workdir/elasticsearch/server/src/main/resources/transport/definitions/referable | wc -l              # 455

# --- smell study eligibility gate (2026-12-05) ---
# G-3 table ownership and G-4 application shell (analysis/SMELL-RULEBOOKS.md Part 1); clone read only
git -C workdir/elasticsearch rev-parse HEAD   # 1ced785cfb634fcaa70eaf653b82b380a70fd837 = data/repos.csv
python3.13 scripts/smells_gate_jvm.py --selftest
python3.13 scripts/smells_gate_jvm.py elasticsearch   # writes data/raw/elasticsearch/smells/gate.json
# manual confirmation of the no-relational-schema scan (run inside the script as well)
git -C workdir/elasticsearch grep -l -E 'import (jakarta|javax)\.persistence'   # no file
git -C workdir/elasticsearch grep -l -i -E 'create table'                       # 14 files, all under x-pack/plugin/sql/qa (excluded test fixtures)

# --- smell study gate G-6, prospective-test preconditions (2026-12-05) ---
python3.13 scripts/smells_gate.py history elasticsearch
# rerun 2026-12-05 after Amendments 1 to 4 of analysis/SMELL-RULEBOOKS.md: same gate and history commands as above

# rerun 2026-12-06 after Amendments 5 and 6 (analysis/SMELL-RULEBOOKS.md): same gate commands as above; output unchanged unless the amendment text says otherwise

# rerun 2026-12-07 under Amendment 8 (ownership chain)
python3.13 scripts/smells_gate_jvm.py --selftest
python3.13 scripts/smells_gate_jvm.py elasticsearch   # writes data/raw/elasticsearch/smells/gate.json
# 2026-12-07 frozen-based smell values (SC1, SC4, BE1, SC2), all corpus repositories in one run
# python3.13 scripts/smells_frozen.py

# rerun 2026-12-07 under Amendment 9 (ownership chain readings)
python3.13 scripts/smells_gate_jvm.py --selftest
python3.13 scripts/smells_gate_jvm.py elasticsearch   # writes data/raw/elasticsearch/smells/gate.json

# 2026-12-13 symbol graph (I2): BE1 symbol reading and EV3
python3.13 scripts/smells_symbols_jvm.py --selftest
python3.13 scripts/smells_symbols_jvm.py elasticsearch   # writes data/raw/elasticsearch/smells/symbols.json and values_symbols.json
# 2026-12-13 uniform BE1 (symbol reading) and EV3 values, rulebook Amendment 11; all repositories in one run
# python3.13 scripts/smells_symbols.py
