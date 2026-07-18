#!/usr/bin/env bash
# Repo: forem/forem
# Clone URL: https://github.com/forem/forem.git
# Pinned SHA: 37f7fa603dbf924ccdadc5862f4c46f4090ebf6e
# Clone date: 2026-07-17
# Phase: 2 SCREENING (blind rule: no Study B metrics computed)
# Execute from lab root. Tools: git 2.x, cloc 2.10, python3.
set -euo pipefail

# --- Clone (full history, no old blobs; CCI-capable for corpus subjects) ---
git clone --filter=blob:none https://github.com/forem/forem.git workdir/forem
cd workdir/forem
git rev-parse HEAD                      # -> 37f7fa603dbf924ccdadc5862f4c46f4090ebf6e

# --- Gate (a) history depth ---
git log --reverse --format=%ci | head -1   # -> 2018-02-28 (>= 2 years: PASS, ~8.4y)
git log -1 --format=%ci                    # -> 2026-07-17

# --- Gate (b) activity, Amendment 2 bot exclusion + service-account audit ---
git log --no-merges --since="2024-07-17" --format='%an' | sort | uniq -c | sort -rn | head -20
git log --format='%an' | grep -Ei '\[bot\]|dependabot|renovate|github-actions' | sort | uniq -c
# audit found per-repo service account: "Copilot" (21 commits in 24mo) -> excluded
git log --no-merges --since="2024-07-17" --format='%an' \
  | grep -vEi '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|^Copilot$' | wc -l
# -> 1287 (>= 200: PASS)

# --- Merge convention ---
git log --merges --since="2024-07-17" --oneline | wc -l          # -> 0
git log --no-merges -100 --format='%s' | grep -cE '\(#[0-9]+\)$' # -> 95 => squash

# --- Gate (c) monolith criterion ---
head -5 Procfile   # web: puma, sidekiq_worker: sidekiq -> single deployable Rails app: PASS

# --- Gate (d) LOC (cloc 2.10, --fullpath --not-match-d) ---
# loc_total: repo-wide minus vendored
cloc --json --quiet --fullpath --not-match-d '(^|/)(vendor|node_modules|\.git)(/|$)' .
# -> SUM code 434863
# loc_application: code languages (Ruby, JavaScript, JSX, ERB, SCSS, CSS, HTML) after
# excluding tests, e2e, public/static, docs, swagger, db, locales, logs, coverage
cloc --json --quiet --fullpath \
  --not-match-d '(^|/)(vendor|node_modules|\.git|spec|cypress|public|docs|swagger|log|coverage|db|config/locales)(/|$)' \
  --not-match-f '(_spec\.rb|\.test\.jsx?|\.stories\.jsx?)$' .
# -> Ruby 64254 + JavaScript 20856 + JSX 16819 + ERB 34514 + SCSS 20061 + CSS 649 + HTML 11
# -> loc_application = 157164 (>= 50k: PASS)

# --- Gate (e) module-map viability (domain-namespace rule, see data/module-maps/forem.md) ---
grep -i packwerk Gemfile || true   # -> no packwerk (no boundary tool; group C expected)
# enumerate namespaces appearing under >= 2 layer dirs:
for layer in models services controllers workers queries serializers policies liquid_tags decorators forms helpers views mailers; do
  for d in app/$layer/*/; do basename "$d"; done
done 2>/dev/null | grep -v concerns | sort | uniq -c | sort -rn
# -> 26 domain/feature namespaces qualify (rule in module map .md): PASS
# coverage: files in named modules / all mapped .rb+.erb in graph scope
total=$(find app lib -name '*.rb' -o -name '*.erb' | grep -v 'app/javascript\|app/assets\|lib/data_update_scripts' | wc -l)  # -> 1945
# per-module find over the 26 namespaces (see module map) -> 712 files
# coverage = 712/1945 = 0.366

# --- Stratification facts (Study A pointers only; screening scope) ---
ls .github/workflows/    # ci.yml (rspec jobs), pr.yml, cd.yml, ... no boundary-check job
# boundary_decl=none, boundary_enforcement=none, boundary_ci_blocking=null
