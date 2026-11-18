#!/usr/bin/env bash
# twentyhq/twenty — screening (Phase 2) command log
# Clone URL: https://github.com/twentyhq/twenty.git
# Pinned SHA: dcd6683cac80aa3d0c9ec199372cacc8020b5e64
# Clone date: 2026-07-17
# Tools: git 2.50.1, cloc 2.10, python 3.x (stdlib)
# Execute from the lab root. Blind screening: no dependency graph, no CCI, no ISI.

# 1. Clone (full history, no old blobs; gates + merge convention need history)
git clone --filter=blob:none https://github.com/twentyhq/twenty.git workdir/twenty

# 2. Pin SHA, history depth (gate a), raw commit total
git -C workdir/twenty rev-parse HEAD                                   # dcd6683cac80aa3d0c9ec199372cacc8020b5e64
git -C workdir/twenty log --reverse --format='%ad' --date=short | head -1   # 2022-12-01 -> 3.6 years
git -C workdir/twenty log -1 --format='%ad' --date=short               # 2026-07-17
git -C workdir/twenty rev-list --count HEAD                            # 13699

# 3. Activity gate (b): non-merge, bot-excluded commits in 24 months (Amendment 2)
git -C workdir/twenty log --no-merges --since=2024-07-17 --format='%an <%ae>' | sort | uniq -c | sort -rn | head -30   # bot audit
git -C workdir/twenty log --no-merges --since=2024-07-17 --format='%an <%ae>' \
  | grep -viE '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot' | wc -l   # 8612 (>= 200: PASS)

# 4. Monolith criterion (c): single deployable platform
grep -E "image:|services:|^  [a-z-]+:" workdir/twenty/packages/twenty-docker/docker-compose.yml | head -20
# server + worker both run image twentycrm/twenty:${TAG}; db/redis are infra. PASS.

# 5. Boundary mechanism facts (stratification)
grep -n -i "boundar" workdir/twenty/packages/twenty-server/.oxlintrc.json workdir/twenty/packages/twenty-front/.oxlintrc.json
sed -n '80,140p' workdir/twenty/packages/twenty-server/.oxlintrc.json   # twenty/enforce-module-boundaries "error", scope:backend -> shared|backend
sed -n '125,175p' workdir/twenty/packages/twenty-front/.oxlintrc.json   # scope:frontend -> shared|frontend
ls workdir/twenty/packages/twenty-oxlint-rules/rules                    # enforce-module-boundaries.ts (custom oxlint port of the Nx rule)
head -30 workdir/twenty/packages/twenty-server/project.json             # tags: ["scope:backend"]
grep -nE "lint|affected|changed" workdir/twenty/.github/workflows/ci-server.yaml | head -20  # server-lint-typecheck job, nx-affected, tasks lint,typecheck
grep -nE "lint|affected|changed" workdir/twenty/.github/workflows/ci-front.yaml | head -20   # matrix task lint via nx-affected
grep -c continue-on-error workdir/twenty/.github/workflows/ci-server.yaml   # 0 -> lint job blocks

# 6. Size gate (d): cloc 2.10
# loc_total: repo-wide minus vendored dirs
cloc --json --quiet --fullpath --not-match-d '(node_modules|\.git|dist|build|coverage|vendor)' workdir/twenty
# SUM code = 2223885
# loc_application: deployable closure packages, canonical exclusions, code languages
# (TypeScript, JavaScript, SCSS, CSS, HTML, GraphQL, SQL) summed from the JSON output
cloc --json --quiet --fullpath \
  --not-match-d '(node_modules|dist|build|coverage|generated|generated-metadata|generated-admin|locales|__tests__|__mocks__|__stories__|__fixtures__|testing|test/|\.storybook)' \
  --not-match-f '(\.spec\.|\.test\.|\.integration-spec\.|\.stories\.|\.mock\.)' \
  workdir/twenty/packages/twenty-server workdir/twenty/packages/twenty-front \
  workdir/twenty/packages/twenty-shared workdir/twenty/packages/twenty-ui \
  workdir/twenty/packages/twenty-emails workdir/twenty/packages/twenty-front-component-renderer \
  workdir/twenty/packages/twenty-client-sdk workdir/twenty/packages/twenty-sdk
# code-language sum = 834964 (TypeScript 826913) -> >= 50k: PASS

# 7. Module-map viability (e): named-module enumeration + coverage
# Rule: family dir with >= 1 NestJS *.module.ts, family-qualified name; + 3 backend lib packages.
# Programmatic enumeration and coverage (script inline, stdlib only): walks
# packages/twenty-server/src/{modules,engine/core-modules,engine/metadata-modules},
# names dirs containing *.module.ts, counts non-test .ts files.
# Output: named=146 (17+70+56+3); coverage = 4504/6638 = 0.679
# Frozen map written to data/module-maps/twenty.json + twenty.md

# 8. Merge convention
git -C workdir/twenty log --since=2024-07-17 --oneline | wc -l          # 10288
git -C workdir/twenty log --since=2024-07-17 --merges --oneline | wc -l # 0
git -C workdir/twenty log --no-merges --since=2024-07-17 --format='%s' | grep -cE '\(#[0-9]+\)$'  # 10193 -> squash

# =====================================================================
# Held-out replication, full evaluation (analysis/EXTENSION-PLAN.md E1)
# twentyhq/twenty  https://github.com/twentyhq/twenty.git
# Pinned SHA dcd6683cac80aa3d0c9ec199372cacc8020b5e64, clone date 2026-07-17
# Evaluation date 2026-11-18. Frozen map consumed as is. Execute from the lab root.
# Tools: git 2.50.1, cloc 2.10, node 26.9.0, dependency-cruiser 18.1.0 +
# typescript 5.6.2 (global npm), python 3.9.4 (stdlib only).
# =====================================================================

# 9. Verify the clone
git -C workdir/twenty rev-parse HEAD    # dcd6683cac80aa3d0c9ec199372cacc8020b5e64

# 10. Application LOC by language (same invocation as step 6; code-language sum 834964)
cloc --json --quiet --fullpath \
  --not-match-d '(node_modules|dist|build|coverage|generated|generated-metadata|generated-admin|locales|__tests__|__mocks__|__stories__|__fixtures__|testing|test/|\.storybook)' \
  --not-match-f '(\.spec\.|\.test\.|\.integration-spec\.|\.stories\.|\.mock\.)' \
  workdir/twenty/packages/twenty-server workdir/twenty/packages/twenty-front \
  workdir/twenty/packages/twenty-shared workdir/twenty/packages/twenty-ui \
  workdir/twenty/packages/twenty-emails workdir/twenty/packages/twenty-front-component-renderer \
  workdir/twenty/packages/twenty-client-sdk workdir/twenty/packages/twenty-sdk > data/raw/twenty/cloc_app.json

# 11. Actual graph (dependency-cruiser per mapped package with its tsconfig) +
#     package-tier declared-versus-actual comparison
python3 scripts/twenty_graph.py --repo workdir/twenty --map data/module-maps/twenty.json \
  --raw-out workdir/twenty-depcruise --out data/raw/twenty/graph.json \
  --sites-out data/raw/twenty/graph_sites.jsonl
# -> 38079 deps; 28049 tool-resolved, 3284 workspace specifiers resolved by package
#    name, 6513 external npm, 232 node builtins, 1 unresolved local (prebuilt .mjs);
#    15965 cross-module sites (16.25% type-only), 1736 module edges, 31194 file edges
# -> package tier: 21 actual / 20 manifest-declared edges, 2 undeclared (template
#    payloads), 1 declared unused; boundary rule replica: 0 reported sites

# 12. Graph metrics
python3 scripts/twenty_metrics.py --repo workdir/twenty --map data/module-maps/twenty.json \
  --graph data/raw/twenty/graph.json > data/raw/twenty/graph_metrics.json
# -> 1 cycle of 130/147, fan medians 6/9, instability 0.5825, attraction 0.9048,
#    newman_q 0.3653, complexity_concentration 44.0225, 27 god modules

# 13. CCI (Amendment 2 pattern covers the 4 screening bots, all "[bot]" accounts)
python3 - <<'PYEOF'
import json
mm=json.load(open('data/module-maps/twenty.json'))
mm['exclude']=[g for g in mm['exclude'] if not any(t in g for t in ('spec','test','__tests__','__mocks__','testing','stories','storybook'))]
mm['derivation']='mechanical copy of data/module-maps/twenty.json; exclude list reduced to its non-test globs so that module-owned test files count for CCI (protocol step 7) while generated/locales/build dirs stay excluded'
json.dump(mm,open('data/raw/twenty/cci_map.json','w'),indent=1)
PYEOF
python3 scripts/git_cci.py --repo workdir/twenty --map data/raw/twenty/cci_map.json \
  --apply-excludes --pin-date 2026-07-17 > data/raw/twenty/cci.json
# -> n50 0.48, n200 0.525, months12 0.5434 (2683 commits); 1704 bot commits excluded
# per-PR check: duplicate (#NNNN) suffixes among the latest 200 non-bot commits
git -C workdir/twenty log --no-merges --pretty='%an|%ae|%s' -n 400 -- packages/twenty-server/src \
  packages/twenty-shared/src packages/twenty-emails/src packages/twenty-client-sdk/src \
  | grep -viE '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot' | head -200 \
  | grep -oE '\(#[0-9]+\)$' | sort | uniq -d | wc -l    # 0 -> per-PR = per-commit

# 14. Contract stability: v2.8.0 vs v2.9.0 (two latest repo-global minors)
git -C workdir/twenty tag -l | sort -V | tail -25
for t in v2.8.0 v2.9.0; do
  git -C workdir/twenty merge-base --is-ancestor $t HEAD && echo "$t ancestor"
  mkdir -p workdir/twenty-tag-$t
  git -C workdir/twenty archive $t packages/twenty-server/src packages/twenty-shared/src \
    packages/twenty-emails/src packages/twenty-client-sdk/src | tar -x -C workdir/twenty-tag-$t
done
python3 scripts/twenty_contract_stability.py --old workdir/twenty-tag-v2.8.0 \
  --new workdir/twenty-tag-v2.9.0 --map data/module-maps/twenty.json > data/raw/twenty/contract_stability.json
# -> 0.9801 (8058/8222 pairs, 138 modules present in both tags)
rm -rf workdir/twenty-tag-v2.8.0 workdir/twenty-tag-v2.9.0

# 15. ISI sample (seed 20261118, two-stage pair-weighted; frame graph_sites.jsonl)
python3 - <<'PYEOF' > data/raw/twenty/isi_sites.json
import json,random
from collections import defaultdict
sites=[json.loads(l) for l in open('data/raw/twenty/graph_sites.jsonl')]
pairs=defaultdict(list)
for s in sites: pairs[(s['src'],s['dst'])].append(s)
rng=random.Random(20261118)
keys=sorted(pairs.keys()); weights=[len(pairs[k]) for k in keys]
sample=[]; seen=set()
while len(sample)<20:
    k=rng.choices(keys,weights=weights)[0]; s=rng.choice(pairs[k])
    sid=(s['src_file'],s['specifier'])
    if sid in seen: continue
    seen.add(sid); sample.append(s)
print(json.dumps(sample,indent=1))
PYEOF
# classification logged in data/raw/twenty/isi-sample.md -> ISI 11/20 = 0.55 (unverified)

# 16. Runtime-coupling channels (counts; packages/twenty-server/src, non-test source)
S=workdir/twenty/packages/twenty-server/src
c(){ grep -rE --include='*.ts' --include='*.tsx' --exclude='*.spec.ts' --exclude='*.integration-spec.ts' \
  --exclude='*.test.ts' --exclude-dir=__tests__ --exclude-dir=__mocks__ --exclude-dir=testing \
  --exclude-dir=generated --exclude-dir=locales -o "$1" $S | wc -l; }
c '@Inject\('                          # 51
c '@InjectRepository\('                # 449
c 'forwardRef\('                       # 2
c 'moduleRef\.(get|resolve)\('         # 2
c '@InjectObjectMetadataRepository\('  # 6
c '\.getRepository(<[^(]*>)?\('        # 284 (146 pass a string object name: multi-line count below)
c '@Processor\('                       # 87
c '@Process\('                         # 87
c '@InjectMessageQueue\('              # 103
c '\.add<[^(]*>\('                     # 94
c '@OnDatabaseBatchEvent\('            # 47
c '@OnCustomBatchEvent\('              # 12
c 'emit(Database|Custom)BatchEvent\('  # 14
c '@(Resolver|CoreResolver|MetadataResolver)\('  # 93
c "await import\([^'\"]"               # 1
grep -c "Queue = '" $S/engine/core-modules/message-queue/message-queue.constants.ts   # 17
python3 - <<'PYEOF'
import os,re
n=m=0
for root,d,fs in os.walk('workdir/twenty/packages/twenty-server/src'):
    d[:]=[x for x in d if x not in('__tests__','__mocks__','testing','generated','locales')]
    for f in fs:
        if not f.endswith('.ts') or re.search(r'\.(spec|integration-spec|test)\.ts$',f): continue
        t=open(os.path.join(root,f)).read()
        for mt in re.finditer(r"\.getRepository\s*(<[^;]{0,200}?>)?\s*\(([^;]{0,200}?)\)",t,re.S):
            n+=1
            if re.search(r"['\"][a-zA-Z]+['\"]",mt.group(2)): m+=1
print(n,m)   # 284 146
PYEOF

# 17. Study A evidence (pointers in data/raw/twenty/adoption.json)
grep -vE '^\s*(#|$)' workdir/twenty/.github/CODEOWNERS | awk '{print $1}'      # 6 CI/config paths only
grep -n "affected" workdir/twenty/.github/actions/nx-affected/action.yaml
grep -n "lint\|typecheck\|nx-affected" workdir/twenty/.github/workflows/ci-server.yaml
grep -nE '"@opentelemetry|"prom-client|"hot-shots|"dd-trace|"@sentry' workdir/twenty/packages/twenty-server/package.json
find workdir/twenty/packages/twenty-server/src -type d -name migrations
grep -rniE "saga|outbox|compensat" --include='*.ts' -l workdir/twenty/packages/twenty-server/src
grep -rnE "eventVersion|schemaVersion|version:\s*[0-9]" workdir/twenty/packages/twenty-server/src --include='*.ts'
