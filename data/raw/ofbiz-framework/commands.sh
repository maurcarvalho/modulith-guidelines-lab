#!/usr/bin/env bash
# Repo: apache/ofbiz-framework
# Clone URL: https://github.com/apache/ofbiz-framework.git
# Pinned SHA: 2bc6eefafc91857d2de72c968e1b197790f5451d
# Clone date: 2026-07-17
# Phase: SCREENING (Phase 2). Blind rule honored: no Study B metrics computed.
# Tools: git 2.x, cloc 2.10, python3 (stdlib). Run from the lab root.

# --- Clone (full history, no old blobs: gates + merge convention need history) ---
git clone --filter=blob:none https://github.com/apache/ofbiz-framework.git workdir/ofbiz

cd workdir/ofbiz

# --- Pin + history gate (a) ---
git rev-parse HEAD                              # 2bc6eefafc91857d2de72c968e1b197790f5451d
git log -1 --format=%ci                         # 2026-07-17 15:36:24 +0530
git log --reverse --format=%ci | head -1        # 2006-07-01 19:05:20 +0000  (~20.0 years)

# --- Activity gate (b): 24-month non-merge, bot-excluded (Amendment 2 pattern) ---
git log --no-merges --since="2024-07-17" --format='%an|%ae' \
  | grep -viE '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot' | wc -l
# -> 714 (dependabot[bot] excluded: 106 commits; no per-repo service accounts found)

# --- Bot / service-account audit + merge convention ---
git log --no-merges --since="2024-07-17" --format='%an <%ae>' | sort | uniq -c | sort -rn | head -20
git log --no-merges --since="2024-07-17" --format='%an' | sort -u | grep -iE 'bot|automation|ci|svc'
git log --since="2024-07-17" --merges --oneline | wc -l                     # -> 0
git log --no-merges --since="2024-07-17" --oneline | grep -cE '\(#[0-9]+\)$' # -> 198 of 714
# classification: mixed (squash-suffixed PR commits + direct trunk commits, zero merge commits)

# --- Monolith gate (c): evidence inspected ---
# settings.gradle (single Gradle project), build.gradle sourceSets lines 286-313
# (all active components merged into one source set), Dockerfile (single image),
# .github/workflows/gradle.yml (./gradlew check javadoc on the whole build)

# --- Ground truth: component descriptors ---
find . -name ofbiz-component.xml -not -path './runtime/*' | sort
# -> 35 files; 32 real components (12 applications, 14 framework, 6 themes);
#    2 test fixtures under framework/base/src/test/..., 1 scaffolding template
#    under framework/resources/templates.
grep -c 'depends-on' applications/*/ofbiz-component.xml framework/*/ofbiz-component.xml themes/*/ofbiz-component.xml
# -> 0 everywhere: descriptors declare identity/resources, NOT a dependency graph.
grep -ri 'archunit' build.gradle common.gradle dependencies.gradle   # -> no hits

# --- Size gate (d): canonical cloc invocations (cloc 2.10) ---
# loc_total (repo minus vendored/runtime): 863,997
cloc --json --quiet --fullpath --not-match-d '(^|/)(runtime|lib|gradle|\.git)(/|$)' .

# loc_application scope (canonical excludes + LOC-only filters: tests, testdef,
# data/ fixtures, label i18n XML, buildSrc): summed over code languages
# Java, XML(DSL), FTL, Groovy, CSS, XSD, JS, LESS, SQL, JSP -> 568,872
cloc --json --quiet --fullpath \
  --not-match-d '(^|/)(runtime|docs|gradle|lib|spotbugs|docker|\.github|\.git|buildSrc)(/|$)|/src/test/|/testdef(/|$)|/data(/|$)' \
  --not-match-f '(UiLabels|Labels)\.xml$' .

# --- Module-map coverage: git ls-files minus canonical excludes, files under the
#     32 named component dirs / all mapped files -> 6251/6332 = 0.987 (residual 81) ---
# (python3 stdlib script; logic recorded in data/module-maps/ofbiz-framework.md)

cd ../..

# --- Frozen artifacts written ---
# data/module-maps/ofbiz-framework.md
# data/module-maps/ofbiz-framework.json
# data/screening/ofbiz-framework.json

# ============================================================================
# Phase: FULL EVALUATION (Phase 3), 2026-07-18. Run from the lab root.
# Tools: git 2.x, python3.13 3.13.0 (stdlib only; pinned interpreter per scripts/ENVIRONMENT.md). LOC values reused from the
# screening cloc invocations above (same SHA, same canonical exclusion list).
# ============================================================================

# --- Verify pin ---
git -C workdir/ofbiz rev-parse HEAD   # 2bc6eefafc91857d2de72c968e1b197790f5451d

# --- Actual graph: Java+Groovy import scan on the merged classpath ---
# (single Gradle sourceSet => imports resolved via package->component map built
# from the mapped sources; same-package cross-component sibling scan: 0 spanning
# packages found, 0 sites). Output: data/raw/ofbiz-framework/graph.json
python3.13 scripts/ofbiz_graph.py --repo workdir/ofbiz \
    --map data/module-maps/ofbiz-framework.json \
    --out data/raw/ofbiz-framework/graph.json
# -> 1543 files, 159 edges, 7197 cross-module import sites, 2 SCCs (10, 5),
#    newman_q 0.119, attraction 25/26=0.9615 (variant 25/32=0.7813),
#    complexity_concentration 4.0974, god: base/entity/service

# --- String-reference channels (counted, never merged into edges_actual) ---
python3.13 scripts/ofbiz_channels.py --repo workdir/ofbiz \
    --map data/module-maps/ofbiz-framework.json \
    --out data/raw/ofbiz-framework/channels.json
# -> registries: 3472 services, 1116 entities; 9193 resolved cross-component
#    string sites over a 171-edge union; site pool: channel-sites-pool.json

# --- CCI (Amendment 2 bot exclusion; module-map excludes applied) ---
python3.13 scripts/git_cci.py --repo workdir/ofbiz \
    --map data/module-maps/ofbiz-framework.json \
    --pin-date 2026-07-17 --apply-excludes \
    > data/raw/ofbiz-framework/cci.json
# -> n50 0.24, n200 0.24, months12 0.2366 (465 commits); PR-linkage share
#    0.27-0.33 < 50% => per-PR CCI n/c no-pr-linkage; 166 bot commits excluded

# --- Contract stability: two latest minor trains (18.12 -> 24.09; no 22.01 tags)
git -C workdir/ofbiz worktree add ../ofbiz-2409 release24.09.07
git -C workdir/ofbiz worktree add ../ofbiz-1812 release18.12.19
# public top-level Java types outside test trees, FQCN sets compared (inline
# python in this evaluation; logic identical to scripts/ofbiz_graph.py PUBLIC_TYPE_RE):
# prev 1607, cur 1613, retained 1547 -> contract_stability 0.9627
git -C workdir/ofbiz worktree remove ../ofbiz-2409
git -C workdir/ofbiz worktree remove ../ofbiz-1812

# --- ISI sample (seed 20260718) + load-order declared-graph variant ---
python3.13 scripts/ofbiz_isi_sample.py --seed 20260718
# -> data/raw/ofbiz-framework/isi-draw.json (20 sites; frame = imports UNION
#    resolved channel sites, decision logged in isi-sample.md);
#    load-order-variant.json: 24/159 edges invert the component-load order (207 sites)
# Classification: data/raw/ofbiz-framework/isi-sample.md -> ISI 6/20 = 0.30

# --- Adoption checklist evidence (Study A) ---
grep -ric archunit workdir/ofbiz/build.gradle workdir/ofbiz/common.gradle workdir/ofbiz/dependencies.gradle   # 0
grep -riE "micrometer|opentelemetry|prometheus|dropwizard|statsd" \
    workdir/ofbiz/dependencies.gradle workdir/ofbiz/build.gradle workdir/ofbiz/common.gradle   # none
ls workdir/ofbiz/.github/workflows   # gradle.yml runs ./gradlew check javadoc (whole repo)
grep -o 'component-location="[^"]*"' \
    workdir/ofbiz/applications/component-load.xml workdir/ofbiz/framework/component-load.xml

# --- smell study eligibility gate (2026-12-05) ---
# G-3 table ownership and G-4 application shell (analysis/SMELL-RULEBOOKS.md Part 1); clone read only
git -C workdir/ofbiz rev-parse HEAD   # 2bc6eefafc91857d2de72c968e1b197790f5451d = data/repos.csv
python3.13 scripts/smells_gate_jvm.py --selftest
python3.13 scripts/smells_gate_jvm.py ofbiz-framework   # writes data/raw/ofbiz-framework/smells/gate.json
# element counts for the hand check: 842 entity (1 inside an XML comment), 274 view-entity (1 commented), 13 extend-entity
git -C workdir/ofbiz grep -h -o -E '<(entity|view-entity|extend-entity)([[:space:]]|$)' -- '*/entitydef/*.xml' | sort | uniq -c

# --- smell study gate G-6, prospective-test preconditions (2026-12-05) ---
python3.13 scripts/smells_gate.py history ofbiz-framework
# rerun 2026-12-05 after Amendments 1 to 4 of analysis/SMELL-RULEBOOKS.md: same gate and history commands as above

# rerun 2026-12-06 after Amendments 5 and 6 (analysis/SMELL-RULEBOOKS.md): same gate commands as above; output unchanged unless the amendment text says otherwise

# rerun 2026-12-07 under Amendment 8 (ownership chain)
python3.13 scripts/smells_gate_jvm.py --selftest
python3.13 scripts/smells_gate_jvm.py ofbiz-framework   # writes data/raw/ofbiz-framework/smells/gate.json
# 2026-12-07 frozen-based smell values (SC1, SC4, BE1, SC2), all corpus repositories in one run
# python3.13 scripts/smells_frozen.py

# rerun 2026-12-07 under Amendment 9 (ownership chain readings)
python3.13 scripts/smells_gate_jvm.py --selftest
python3.13 scripts/smells_gate_jvm.py ofbiz-framework   # writes data/raw/ofbiz-framework/smells/gate.json

# 2026-12-07 data-family extractor (I5)
python3.13 scripts/smells_data_jvm.py --selftest
# mutation check on a scratch copy outside the repository ($S = a scratch directory);
# only the injected sites and the totals are compared with the unmutated run
python3.13 scripts/smells_data_jvm.py --mutate workdir/ofbiz $S/ofbiz-mut
python3.13 scripts/smells_data_jvm.py ofbiz-framework --tree $S/ofbiz-mut $S/ofbiz-mut-out
python3.13 scripts/smells_data_jvm.py ofbiz-framework --tree workdir/ofbiz $S/ofbiz-base-out
python3.13 scripts/smells_data_jvm.py ofbiz-framework   # writes data/raw/ofbiz-framework/smells/data.json
# 2026-12-13 data-family rates from data.json and gate.json
# python3.13 scripts/smells_data.py data/raw/ofbiz-framework/smells data/raw/ofbiz-framework/graph.json
