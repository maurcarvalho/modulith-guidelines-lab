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

# ============================================================
# Phase: FULL EVALUATION (Phase 3), 2026-07-18
# Repo: TryGhost/Ghost @ 6e15b9d5bcceffcfef78e488f30692ce370ba928
# Tools: git 2.50.1, python3 3.9.4 (stdlib), node v22.23.1 (standalone),
#        pnpm 11.13.1, dependency-cruiser 18.0.0 (repo-pinned via pnpm)
# All paths relative to the lab root.
# ============================================================

# --- verify pin ---
git -C workdir/ghost rev-parse HEAD    # 6e15b9d5bcceffcfef78e488f30692ce370ba928

# --- toolchain: repo pins node ^22.23.1 + pnpm 11.13.1 (packageManager field);
#     a standalone node v22.23.1 was used to run pnpm 11.13.1 (system node
#     v22.9.0 is below pnpm 11's floor). Install with scripts skipped: ---
# (from workdir/ghost)  pnpm install --ignore-scripts --frozen-lockfile
#   -> Done in 26.3s, pnpm v11.13.1; lockfile supply-chain policies pass

# --- declared + actual graph (own scan; canonical) ---
python3 scripts/ghost_graph.py --repo workdir/ghost \
  --map data/module-maps/ghost.json --out data/raw/ghost/graph.json
# -> files mapped: 3930  declared edges: 58 (40 dep + 18 devDep)
#    actual edges: 53  cross-module sites: 1602
#    violations (actual not declared): 0 ; declared-unused: 5

# --- repo's own boundary lint, re-executed (declared constraints) ---
# (from workdir/ghost)
# node_modules/.bin/depcruise ghost/core/core apps \
#   --config .dependency-cruiser.cjs --output-type err-long
#   -> exit 0: "no dependency violations found (3664 modules, 8101 dependencies cruised)"

# --- tool cross-check graph (dependency-cruiser 18.0.0, measurement config) ---
# (from workdir/ghost)
# node_modules/.bin/depcruise ghost apps koenig packages \
#   --config ../../data/raw/ghost/depcruise-graph.cjs --output-type json > depcruise-full.json
python3 scripts/ghost_depcruise_collapse.py --json workdir/ghost/depcruise-full.json \
  --map data/module-maps/ghost.json --repo workdir/ghost \
  --out data/raw/ghost/depcruise-modules.json
# -> module edges: 39 (all 39 contained in the scan's 53); unresolved 3275/14489
#    (unresolved = @tryghost/* exports pointing at unbuilt dist/es outputs,
#    ember 'ghost-admin/*' self-imports, vite '@/' aliases)

# --- graph metrics (degrees, SCC, instability, attraction, newman_q,
#     api_boundary_ratio, public-surface census) ---
python3 scripts/ghost_metrics.py --repo workdir/ghost \
  --map data/module-maps/ghost.json --graph data/raw/ghost/graph.json \
  --out data/raw/ghost/metrics-graph.json
# -> 34 modules, 53 edges, med fan-in 1.0, med fan-out 0.5, instability 0.3869,
#    attraction 0.1765 (i18n fan-in 6 / 34), cycles 0, newman_q 0.6792 (8019
#    file pairs), api_boundary_ratio 0.9981 (1599 entry / 3 deep / 0 relative),
#    complexity_concentration 18.5144 (shade 409 / avg 22.1, named modules),
#    god (fan-in rule only; fan-out median < 1 inert): admin-x-framework, i18n,
#    kg-default-nodes, shade

# --- CCI (Amendment 2 standard pattern; audit found no extra service accounts) ---
python3 scripts/git_cci.py --repo workdir/ghost --map data/module-maps/ghost.json \
  --pin-date 2026-07-17 > data/raw/ghost/cci.json
# -> n50 0.54, n200 0.345, months12 0.22 (2764 commits), bots excluded 7952

# --- per-PR CCI (squash; PR linkage 0.78 >= 0.5 in n50/n200) ---
python3 scripts/ghost_cci_per_pr.py --repo workdir/ghost --map data/module-maps/ghost.json
# -> n50: 50 units, per_pr 0.54 ; n200: 200 units, per_pr 0.345 (pure squash:
#    every PR unit is one commit)

# --- contract stability: two latest repo-global minor tags (v6.52.0 -> v6.53.0;
#     v6.52.1 patch skipped, no prereleases/path-scoped tags) ---
git -C workdir/ghost worktree add ../ghost-v6.52.0 v6.52.0
git -C workdir/ghost worktree add ../ghost-v6.53.0 v6.53.0
python3 scripts/ghost_contract_stability.py --prev workdir/ghost-v6.52.0 \
  --cur workdir/ghost-v6.53.0 --map data/module-maps/ghost.json \
  --out data/raw/ghost/contract-stability.json
# -> prev 682 exports, cur 729, retained 672 -> 0.9853
git -C workdir/ghost worktree remove ../ghost-v6.52.0
git -C workdir/ghost worktree remove ../ghost-v6.53.0

# --- ISI sample (two-stage pair-weighted, seed 20260718) ---
python3 scripts/ghost_isi_sample.py --graph data/raw/ghost/graph.json \
  --repo workdir/ghost --seed 20260718 --n 20
# -> 20 sites logged + classified in data/raw/ghost/isi-sample.md ; ISI 17/20 = 0.85

# --- Study A evidence greps (adoption.json) ---
# grep -nE 'affected|nx run|filter' workdir/ghost/.github/workflows/ci.yml   # affected-only CI + blocking boundary lint (line 364-365)
# cat workdir/ghost/.github/CODEOWNERS                                       # e2e/tinybird/parse-email-address only
# python3 -c "...ghost/core/package.json deps..."                            # @tryghost/prometheus-metrics, @sentry/node, @tryghost/metrics
# grep -rn "outbox" workdir/ghost/ghost/core/core ...                        # schema.js:1195 outbox table; no consumer at HEAD
# grep -rni "accept-version" workdir/ghost/ghost workdir/ghost/apps ...      # api-version-compatibility service

# --- string-reference channel counts ---
# grep -rn "DomainEvents.dispatch|domainEvents.dispatch" ghost/core/core --include='*.js' --include='*.ts' | wc -l   # 34
# grep -rn "lib/common/events" ghost/core/core --include='*.js' -l | wc -l                                          # 26
# grep -c "events.emit(" -r ghost/core/core ... | sum                                                               # 11
# grep -rn "getAdapter(" ghost/core/core ... | grep -v test | wc -l                                                 # 18
# grep -rn "@service" ghost/admin/app --include='*.js' | wc -l                                                      # 482
# grep -rn "owner.lookup(|getOwner(this).lookup(" ghost/admin/app --include='*.js' | wc -l                          # 4
# grep -rn "await import(\`http" ghost/admin/app ...                                                                # 4 (koenig UMD via asset URL)
# grep -rn "getFrontendAppConfig(" ghost/core/core/frontend --include='*.js' | grep -v "function" | wc -l           # 5
# grep -rn "extends AdminXComponent" ghost/admin/app --include='*.js' | wc -l                                       # 1

# --- smell study eligibility gate (2026-12-05) ---
# Gates G-3 (table ownership) and G-4 (application shell) of analysis/SMELL-RULEBOOKS.md Part 1.
# Structure only; files are read from the pinned tree, the clone is not modified.
# git -C workdir/ghost rev-parse HEAD                                   # equals the sha in data/repos.csv
# python3.13 scripts/smells_gate_tsjs_a.py --self-check                    # self-check ok
# python3.13 scripts/smells_gate_tsjs_a.py ghost                        # writes data/raw/ghost/smells/gate.json
# (cd workdir/ghost/ghost/core && node -e "console.log(Object.keys(require('./core/server/data/schema/schema.js')).length)")   # 89, cross-check of the table list
# (cd workdir/ghost && cloc --quiet --json <the 7 shell paths of gate.json>)     # code 515, cross-check of loc

# --- smell study gate G-6, prospective-test preconditions (2026-12-05) ---
python3.13 scripts/smells_gate.py history ghost
# rerun 2026-12-05 after Amendments 1 to 4 of analysis/SMELL-RULEBOOKS.md: same gate and history commands as above

# rerun 2026-12-06 after Amendments 5 and 6 (analysis/SMELL-RULEBOOKS.md): same gate commands as above; output unchanged unless the amendment text says otherwise
# rerun 2026-12-07 under Amendment 8 (ownership chain)
python3.13 scripts/smells_gate_tsjs_a.py ghost
# 2026-12-07 frozen-based smell values (SC1, SC4, BE1, SC2), all corpus repositories in one run
# python3.13 scripts/smells_frozen.py
# rerun 2026-12-07 under Amendment 9 (ownership chain readings)
python3.13 scripts/smells_gate_tsjs_a.py --self-check
python3.13 scripts/smells_gate_tsjs_a.py ghost

# 2026-12-13 symbol graph (I2): BE1 symbol reading and EV3
python3.13 scripts/smells_symbols_tsjs_a.py ghost
# 2026-12-13 uniform BE1 (symbol reading) and EV3 values, rulebook Amendment 11; all repositories in one run
# python3.13 scripts/smells_symbols.py
