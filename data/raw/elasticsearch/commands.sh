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
