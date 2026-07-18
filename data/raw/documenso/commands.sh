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
