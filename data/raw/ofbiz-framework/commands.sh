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
