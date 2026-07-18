#!/usr/bin/env bash
# Repo: TryGhost/Ghost
# Clone URL: https://github.com/TryGhost/Ghost.git
# Pinned SHA: 6e15b9d5bcceffcfef78e488f30692ce370ba928
# Clone date: 2026-07-17
# Phase: SCREENING (Phase 2, blind: no Study B metrics computed)
# Tools: git 2.50.1 (Apple Git-155), cloc 2.10, python3 (stdlib)
# Execution order as run; all paths relative to the lab root.

# --- clone (full history, blobless) ---
git clone --filter=blob:none https://github.com/TryGhost/Ghost.git workdir/ghost
cd workdir/ghost

# --- pin + history gate (a) ---
git rev-parse HEAD                                   # 6e15b9d5bcceffcfef78e488f30692ce370ba928
git log -1 --format='%ci'                            # 2026-07-17 14:24:34 -0400
git log --reverse --format='%ci' | head -1           # 2013-05-04 04:09:13 -0700  -> 13.2 years

# --- activity gate (b) + bot audit (Amendment 2) ---
git log --no-merges --since="2024-07-17" --oneline | wc -l    # 8664 (all authors)
git log --no-merges --since="2024-07-17" --format='%an <%ae>' \
  | grep -vEi '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot' | wc -l   # 6712 bot-excluded
git log --no-merges --since="2024-07-17" --format='%an <%ae>' | sort | uniq -c | sort -rn | head -30
# service-account sweep beyond the standard pattern (no extra accounts found;
# vershwal.princi@gmail.com is a human, 'ci' substring false positive):
git log --no-merges --since="2024-07-17" --format='%ae' \
  | grep -Ei 'bot|ci@|noreply@ghost|automation' | grep -viE '\[bot\]' | sort | uniq -c | sort -rn

# --- merge convention ---
git log --merges --since="2024-07-17" --oneline | wc -l                     # 55
git log --no-merges --since="2026-01-17" --format='%s' | grep -cE '\(#[0-9]+\)$'   # 2526
git log --no-merges --since="2026-01-17" --format='%s' | wc -l              # 3445  -> squash

# --- monolith gate (c) evidence (read-only) ---
# Dockerfile.production: stages `core` (server + prod deps) and `full` (core +
# built admin) both ship the single Ghost Node deployable; ghost/admin + apps/*
# are built into / served by it (AGENTS.md "Admin Apps Integration").
# pnpm-workspace.yaml: workspace globs ghost/*, apps/*, koenig/*, packages/**.
# .gitmodules: content/themes casper+source submodules (ignore=all, empty in clone).

# --- size gate (d): canonical cloc invocations ---
# loc_total (repo minus vendored/generated):
cloc --json --quiet --fullpath \
  --not-match-d='(^|/)(node_modules|\.nxcache|\.git|dist|build|umd|es|types|coverage|coverage-next|built|content/themes)(/|$)' \
  --not-match-f='pnpm-lock\.yaml' . > ../../data/raw/ghost/cloc_total.json
# SUM.code = 808512

# loc_application (adds tests/fixtures/locales/tooling/docs exclusions; then sum
# source languages JavaScript+TypeScript+JSX+Handlebars+CSS from the JSON):
cloc --json --quiet --fullpath \
  --not-match-d='(^|/)(node_modules|\.nxcache|\.git|dist|build|umd|es|types|coverage|coverage-next|built|content/themes|test|tests|__tests__|__mocks__|mocks|fixtures|e2e|\.github|docs|adr|docker|locales|configs|scripts|\.agents|\.claude|\.codex|\.cursor|\.devcontainer|\.vscode)(/|$)' \
  --not-match-f='(pnpm-lock\.yaml|\.test\.|\.spec\.|\.stories\.)' . > ../../data/raw/ghost/cloc_app.json
# JavaScript 154356 + TypeScript 155132 + JSX 11739 + Handlebars 13773 + CSS 34134
# = loc_application 369134

# --- module-map gate (e): workspace enumeration + coverage ---
find ghost apps koenig packages configs scripts e2e -maxdepth 3 -name package.json -not -path '*/node_modules/*' | sort
# -> 33 named product workspace packages + ghost/core (residual) + tooling
#    (configs/*, scripts, e2e, packages/_template, packages/testing/test-data)
# coverage: git ls-files, source extensions (js|mjs|cjs|ts|mts|cts|jsx|tsx|hbs|css|scss),
# minus the canonical exclusions in data/module-maps/ghost.json, bucketed by the
# module globs (python3 stdlib, inline; logic recorded in data/module-maps/ghost.md):
# named 2721, residual (ghost/core) 1613, unmapped tooling 212
# module_map_coverage = 2721 / (2721 + 1613) = 0.6278

# --- Study A stratification facts (read-only evidence) ---
# boundary_decl: .dependency-cruiser.cjs at root (9 forbidden rules, severity error)
#   + per-package package.json manifests with workspace: deps (pnpm isolated layout)
# boundary_enforcement: dedicated-tool; root package.json:
#   "lint:boundaries": "depcruise ghost/core/core apps --config .dependency-cruiser.cjs"
# boundary_ci_blocking: true; .github/workflows/ci.yml job_lint step "Lint boundaries":
#   pnpm nx run ghost-monorepo:lint:boundaries (error severity fails the job)
