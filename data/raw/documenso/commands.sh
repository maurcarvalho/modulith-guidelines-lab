#!/usr/bin/env sh
# Screening commands: documenso/documenso
# Clone URL: https://github.com/documenso/documenso.git
# Pinned SHA: 40472bc26c1a78f4c77507e967253a0b2a68d3e7
# Clone date: 2026-07-17
# Phase 2 SCREENING only (blind rule: no dependency graph, no CCI, no ISI).
# Run from the lab root. Tools: git 2.x, cloc 2.10, python3.

# 1. Clone (full history, no old blobs)
git clone --filter=blob:none https://github.com/documenso/documenso.git workdir/documenso

# 2. Pin + history gate (first commit 2022-11-14, HEAD 2026-07-16 => ~3.7 years)
cd workdir/documenso
git rev-parse HEAD
git log --reverse --format='%ad' --date=short | head -1
git log -1 --format='%ad' --date=short

# 3. Activity gate: non-merge, bot-excluded commits in 24 months => 1237
git log --no-merges --since="2024-07-17" --format='%an <%ae>' \
  | grep -Ev '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot' | wc -l
# merge commits in window => 0
git log --merges --since="2024-07-17" --oneline | wc -l
# service-account audit (top authors; only github-actions[bot] found, 30 commits)
git log --no-merges --since="2024-07-17" --format='%an <%ae>' | sort | uniq -c | sort -rn | head -20

# 4. Monolith criterion evidence
head -60 ARCHITECTURE.md          # documented monorepo, single main app (apps/remix)
cat railway.toml render.yaml      # render: ONE web service running @documenso/remix
grep -n 'CMD\|ENTRYPOINT\|apps/' docker/Dockerfile | head   # single image, runs apps/remix

# 5. Size gate: loc_total (repo minus node_modules) => SUM 350600
cloc --json --fullpath --not-match-d 'node_modules' .
# loc_application (apps+packages minus docs site, e2e package, assets, config pkgs,
# translations, migrations/seed, test/story/config files) => TS 165721 + Prisma 968
# + CSS 258 + JS 21 = 166968
cloc --json --fullpath \
  --not-match-d '(node_modules|packages/app-tests|packages/lib/translations|packages/assets|packages/prisma/migrations|packages/prisma/seed|packages/tsconfig|packages/tailwind-config|apps/docs)' \
  --not-match-f '(\.test\.tsx?$|\.spec\.tsx?$|\.stories\.tsx?$|\.config\.(ts|js|cjs|mjs)$)' \
  apps packages
# context sizes of excluded dirs
cloc --json apps/docs             # 23617
cloc --json packages/app-tests    # 38144

# 6. Module-map viability: workspace packages + internal @documenso/* dep declarations
python3 -c "
import json,glob
root=json.load(open('package.json'))
print('workspaces:', root.get('workspaces'))
for p in sorted(glob.glob('apps/*/package.json')+glob.glob('packages/*/package.json')):
    d=json.load(open(p))
    deps=[k for k in list(d.get('dependencies',{}))+list(d.get('devDependencies',{})) if k.startswith('@documenso/')]
    print(p.split('/package.json')[0], '->', d.get('name'), '| internal deps:', deps)
"
# per-module source-file counts (ts/tsx, tests/translations excluded)
for m in apps/remix apps/openpage-api packages/api packages/auth packages/ee packages/email packages/lib packages/prisma packages/signing packages/trpc packages/ui; do
  n=$(find $m -type f \( -name '*.ts' -o -name '*.tsx' \) -not -path '*/translations/*' -not -name '*.test.ts' -not -name '*.spec.ts' | wc -l | tr -d ' ')
  echo "$m $n"
done

# 7. Boundary tooling scan (none found: Biome lint only, no boundary checker)
ls .github/workflows
cat .github/workflows/ci.yml
find . -name '.dependency-cruiser*' -o -name '.eslintrc*' -not -path '*/node_modules/*'
grep -n 'boundaries\|dependency' biome.json

# 8. Merge convention: 0 merge commits; 189/200 recent subjects end in '(#NNNN)' => squash
git log --no-merges -200 --format='%s' | grep -cE '\(#[0-9]+\)$'

# ============================================================================
# PHASE 3 FULL EVALUATION (2026-07-18), from the lab root.
# Tools: git 2.50.1, cloc 2.10, ripgrep 14.1.1, dependency-cruiser 18.1.0
# (global npm install, with typescript 5.6.2 = the repo-pinned version),
# python3 3.9.4 (stdlib-only scripts).
# ============================================================================

# 9. Verify pin
cd workdir/documenso && git rev-parse HEAD   # 40472bc26c1a78f4c77507e967253a0b2a68d3e7

# 10. LOC (canonical exclusion list from data/module-maps/documenso.json)
cd workdir/documenso
cloc --json --quiet --fullpath --not-match-d 'node_modules' . \
  > ../../data/raw/documenso/cloc-total.json          # SUM 350600
cloc --json --quiet --fullpath \
  --not-match-d '(node_modules|packages/app-tests|packages/lib/translations|packages/assets|packages/prisma/migrations|packages/prisma/seed|packages/tsconfig|packages/tailwind-config|apps/docs)' \
  --not-match-f '(\.test\.tsx?$|\.spec\.tsx?$|\.stories\.tsx?$|\.config\.(ts|js|cjs|mjs)$)' \
  apps packages > ../../data/raw/documenso/cloc-app.json
# loc_application = TS 165721 + Prisma 968 + CSS 258 + JS 21 = 166968

# 11. Workspace symlink farm (replicates npm workspaces hoisting for resolution
# without a full npm ci; this hoisting is exactly the porosity being measured)
cd workdir/documenso && mkdir -p node_modules/@documenso
for d in packages/* apps/*; do
  n=$(python3 -c "import json;print(json.load(open('$d/package.json'))['name'])" 2>/dev/null)
  case "$n" in @documenso/*) ln -sfn "../../$d" "node_modules/$n";; esac
done

# 12. Minimal alias tsconfigs (the shipped app tsconfigs fail dependency-cruiser's
# input scan with TS18003; only the ~/* and @/* aliases are needed, everything
# else resolves through the symlink farm). Created at workdir/documenso/:
#   tsconfig.depcruise-remix.json    { paths: { "~/*": ["apps/remix/app/*"] }, include: apps/remix/** }
#   tsconfig.depcruise-openpage.json { paths: { "@/*": ["apps/openpage-api/*"] }, include: apps/openpage-api/** }
# (full contents in the git history of this file's producing session; both are
#  8-line compilerOptions wrappers with baseUrl "." and the include glob)

# 13. dependency-cruiser 18.1.0 (config: data/raw/documenso/depcruise-config.cjs)
cd workdir/documenso
depcruise --config ../../data/raw/documenso/depcruise-config.cjs \
  --ts-config tsconfig.depcruise-remix.json --output-type json apps/remix \
  > ../../data/raw/documenso/depcruise-remix.json
depcruise --config ../../data/raw/documenso/depcruise-config.cjs \
  --ts-config tsconfig.depcruise-openpage.json --output-type json apps/openpage-api \
  > ../../data/raw/documenso/depcruise-openpage.json
depcruise --config ../../data/raw/documenso/depcruise-config.cjs --output-type json \
  packages/api packages/auth packages/ee packages/email packages/lib \
  packages/prisma packages/signing packages/trpc packages/ui \
  > ../../data/raw/documenso/depcruise-packages.json

# 14. Collapse to module graph + declared graph + all graph metrics
# (declared graph re-extracted live from workspace package.jsons: 20 direct edges
#  among the 11 mapped modules; corrects the screening note's "13")
python3 scripts/documenso_graph.py    # -> data/raw/documenso/graph.json

# 15. CCI (Amendment 2 standard bot pattern; github-actions[bot] = crowdin sync)
python3 scripts/git_cci.py --repo workdir/documenso \
  --map data/module-maps/documenso.json --pin-date 2026-07-17 \
  > data/raw/documenso/cci.json
# per-PR variant: group n50/n200 window commits by (#NNNN); identical to
# per-commit (pure squash, 92% linkage in n50): n50 0.38, n200 0.425

# 16. Contract stability: two latest repo-global minor tags v2.14.0 -> v2.15.0
# exported named declarations per module via `git grep -nE '^export ' <tag>`,
# tests/translations excluded; retained/previous aggregated
# -> data/raw/documenso/contract-stability.json (0.9975)
# (first attempt hit a truncated git grep on the blobless clone mid-fetch; rerun
#  with returncode assertion after blobs cached)

# 17. Study A adoption evidence
ls workdir/documenso/.github/workflows && cat workdir/documenso/.github/workflows/ci.yml
rg -l "opentelemetry|prom-client|dd-trace|hot-shots|statsd" workdir/documenso --glob '!node_modules' -g '!package-lock.json'   # no hits
ls workdir/documenso/.github/CODEOWNERS workdir/documenso/CODEOWNERS               # absent
rg -in "compensat|saga|outbox" workdir/documenso/packages --type ts               # comments only
ls workdir/documenso/packages/prisma                                              # single schema.prisma
rg -n "version:" workdir/documenso/packages/lib/jobs/definitions --type ts | wc -l  # 30

# 18. String-reference channels (counted, never merged into edges)
cd workdir/documenso
find packages/lib/jobs/definitions -name '*.ts' ! -name '*.handler.ts' | wc -l    # 30 definitions
rg -n "triggerJob\(" packages apps --type ts | grep -v "packages/lib/jobs/client" | wc -l   # 46
rg -n "triggerWebhook|executeWebhook|ZWebhookEvent|WebhookTriggerEvents\." packages apps --type ts | wc -l  # 86
rg -c "\.query\(|\.mutation\(" packages/trpc -g '!*.test.*' | awk -F: '{s+=$2} END {print s}'  # 272
grep -c "Router," packages/trpc/server/router.ts                                  # 15 subrouters

# 19. ISI two-stage sample (seed 20260718, n=20 over 5189 sites / 39 pairs)
python3 scripts/documenso_isi_sample.py   # -> site list; log in data/raw/documenso/isi-sample.md

# --- smell study eligibility gate (2026-12-05) ---
# Gates G-3 (table ownership) and G-4 (application shell) of analysis/SMELL-RULEBOOKS.md Part 1.
# Structure only; files are read from the pinned tree, the clone is not modified.
# git -C workdir/documenso rev-parse HEAD                                   # equals the sha in data/repos.csv
# python3.13 scripts/smells_gate_tsjs_a.py --self-check                    # self-check ok
# python3.13 scripts/smells_gate_tsjs_a.py documenso                        # writes data/raw/documenso/smells/gate.json
# grep -rhoE 'CREATE TABLE "_[A-Za-z]+"' workdir/documenso/packages/prisma/migrations | sort -u     # none: no implicit join table (table names only)

# --- smell study gate G-6, prospective-test preconditions (2026-12-05) ---
python3.13 scripts/smells_gate.py history documenso
# rerun 2026-12-05 after Amendments 1 to 4 of analysis/SMELL-RULEBOOKS.md: same gate and history commands as above

# rerun 2026-12-06 after Amendments 5 and 6 (analysis/SMELL-RULEBOOKS.md): same gate commands as above; output unchanged unless the amendment text says otherwise
# rerun 2026-12-07 under Amendment 8 (ownership chain)
python3.13 scripts/smells_gate_tsjs_a.py documenso
# 2026-12-07 frozen-based smell values (SC1, SC4, BE1, SC2), all corpus repositories in one run
# python3.13 scripts/smells_frozen.py
# rerun 2026-12-07 under Amendment 9 (ownership chain readings)
python3.13 scripts/smells_gate_tsjs_a.py --self-check
python3.13 scripts/smells_gate_tsjs_a.py documenso

# 2026-12-13 symbol graph (I2): BE1 symbol reading and EV3
python3.13 scripts/smells_symbols_tsjs_a.py --selftest
# mutation check on a copy outside workdir/ (destination: a new scratch directory)
python3.13 scripts/smells_symbols_tsjs_a.py --mutate workdir/documenso "$SCRATCH/mut_tsjs_a_documenso_1"
python3.13 scripts/smells_symbols_tsjs_a.py documenso
# reader fix (one package per module: the manifest at the module root), then selftest, mutation check and run repeated
python3.13 scripts/smells_symbols_tsjs_a.py --selftest
python3.13 scripts/smells_symbols_tsjs_a.py --mutate workdir/documenso "$SCRATCH/mut_tsjs_a_documenso_2"
python3.13 scripts/smells_symbols_tsjs_a.py documenso
# kibana module assignment changed in the adapter (deepest module directory); selftest and mutation check repeated, values unchanged
python3.13 scripts/smells_symbols_tsjs_a.py --selftest
python3.13 scripts/smells_symbols_tsjs_a.py --mutate workdir/documenso "$SCRATCH/mut_tsjs_a_documenso_3"
python3.13 scripts/smells_symbols_tsjs_a.py documenso
# 2026-12-13 uniform BE1 (symbol reading) and EV3 values, rulebook Amendment 11; all repositories in one run
# python3.13 scripts/smells_symbols.py
