#!/usr/bin/env bash
# medusajs/medusa — SCREENING (Phase 2) command log
# Repo: https://github.com/medusajs/medusa.git
# Pinned SHA: b15b8522126f094eeb435a0c479d25837a63c260
# Clone date: 2026-07-17
# Evaluator: ts-modularity-evaluator; executed from the lab root.
# Tools: git 2.x, cloc 2.10, python3 (stdlib only)
# Blind rule respected: no dependency graph, no CCI, no ISI computed at screening.

# 1. Clone (full history, no old blobs)
git clone --filter=blob:none https://github.com/medusajs/medusa.git workdir/medusa

# 2. Pin + history bounds (gate a)
git -C workdir/medusa rev-parse HEAD
# -> b15b8522126f094eeb435a0c479d25837a63c260
git -C workdir/medusa log --reverse --format=%ci | head -1   # 2020-01-18 (first commit)
git -C workdir/medusa log -1 --format=%ci                    # 2026-07-17 (HEAD)

# 3. Activity gate (b): non-merge, bot-excluded commits in 24 months (Amendment 2)
git -C workdir/medusa log --no-merges --since="24 months ago" --format='%an|%ae' \
  | grep -Eiv '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot' | wc -l
# -> 4288
# service-account audit: only github-actions[bot] (321) and dependabot[bot] (1) found
git -C workdir/medusa log --no-merges --since="24 months ago" --format='%an <%ae>' \
  | grep -Ei '\[bot\]|bot@|noreply.*action|dependabot|renovate' | sort | uniq -c

# 4. Monolith criterion (c): deployment-model evidence at HEAD
sed -n '1,120p' workdir/medusa/www/apps/book/app/learn/introduction/architecture/page.mdx
sed -n '1,60p'  workdir/medusa/www/apps/book/app/learn/deployment/general/page.mdx
grep -n -i "single\|monolith\|server instance" \
  workdir/medusa/www/apps/book/app/learn/production/worker-mode/page.mdx
# -> single Express-based Medusa server, modules loaded in-process;
#    workerMode default "shared" = one process; production = same artifact in
#    server + worker roles (role-based scaling, not service decomposition)

# 5. Size gates (d): canonical cloc invocations
# loc_total (repo-wide minus vendored/build output)
cloc --json --quiet --fullpath --not-match-d '(node_modules|\.git|dist|\.next)' workdir/medusa
# -> SUM.code 4279168 (incl. 2.36M JSON + 669k YAML doc/reference data under www/)
# loc_application (source code of the deployable: packages/, tests and .d.ts excluded)
cloc --json --quiet --fullpath \
  --not-match-d '(node_modules|\.git|dist|__tests__|__mocks__|__fixtures__|__snapshots__|/www/|/integration-tests/|/thoughts/|/memory/|\.github)' \
  --not-match-f '(\.spec\.|\.test\.|\.d\.ts$)' \
  --include-lang=TypeScript,JavaScript,JSX,TSX \
  workdir/medusa/packages
# -> TypeScript 429228 + JavaScript 1356 = 430584

# 6. Module-map viability (e): named module packages + coverage
ls workdir/medusa/packages/modules | wc -l            # 35 entries = 34 modules + providers/
ls workdir/medusa/packages/modules/providers | wc -l  # 14 provider packages
# per-module source-file counts (ts, tests/dist excluded): see module map log
# coverage: named (824 module + 62 provider files) / 6995 source files in packages/ = 0.127
# find invocations (run from lab root):
#   named:  find workdir/medusa/packages/modules -path .../providers -prune -o -type f \( -name "*.ts" -o -name "*.tsx" -o -name "*.js" \) -print | grep -Ev '__tests__|__mocks__|__fixtures__|\.spec\.|\.test\.|\.d\.ts|/dist/' | wc -l
#   all:    find workdir/medusa/packages -type f \( -name "*.ts" -o -name "*.tsx" -o -name "*.js" \) | grep -Ev '__tests__|__mocks__|__fixtures__|\.spec\.|\.test\.|\.d\.ts|/dist/|/node_modules/' | wc -l

# 7. Merge convention
git -C workdir/medusa log --since="24 months ago" --oneline --merges | wc -l          # 19
git -C workdir/medusa log --no-merges --since="24 months ago" --oneline | wc -l       # 4610
git -C workdir/medusa log --no-merges --since="24 months ago" --pretty=%s \
  | grep -cE '\(#[0-9]+\)$'                                                           # 4441 (96%)
# -> squash

# 8. Stratification facts (boundary decl / enforcement / CI)
cat workdir/medusa/package.json            # workspaces list (yarn 3 workspace monorepo)
cat workdir/medusa/.yarnrc.yml             # nodeLinker: node-modules (hoisting caveat)
head -40 workdir/medusa/packages/modules/product/package.json   # per-module manifest
sed -n '40,120p' workdir/medusa/.github/workflows/action.yml    # build + lint-medusa + unit-test jobs
grep -rn "lint:medusa" workdir/medusa/package.json
ls workdir/medusa/packages/eslint-plugin/src/rules              # incl. link-no-cross-module-relationship

# ===========================================================================
# FULL EVALUATION, held-out replication (analysis/EXTENSION-PLAN.md E1), 2026-11-18
# Repo: https://github.com/medusajs/medusa.git
# Pinned SHA: b15b8522126f094eeb435a0c479d25837a63c260 (clone date 2026-07-17)
# Frozen map data/module-maps/medusa.{md,json} consumed as is. Run from the lab root.
# Tools: git 2.50.1, python 3.13.0 + tree-sitter 0.26.1 + tree-sitter-language-pack
# 1.25.2 + networkx 3.6.1 (graph), python3 3.9.4 stdlib (CCI, contract stability).
# LOC: screening values reused (same SHA, step 5 above).
# ===========================================================================

# 9. Pin check
git -C workdir/medusa rev-parse HEAD   # b15b8522126f094eeb435a0c479d25837a63c260

# 10. CCI. cci_map.json is derived mechanically from the frozen map: same modules
#     (first match, residual last), exclude list minus the test globs so that
#     module-owned tests count as module files (protocol step 7).
python3 - <<'PYEOF'
import json
mm = json.load(open('data/module-maps/medusa.json'))
readmit = {"**/__tests__/**", "**/__mocks__/**", "**/__fixtures__/**", "**/__snapshots__/**", "**/*.spec.*", "**/*.test.*"}
out = {"derived_from": "data/module-maps/medusa.json (mechanical; see data/raw/medusa/commands.sh)",
       "repo": mm["_header"]["repo"], "url": mm["_header"]["url"], "sha": mm["_header"]["sha"],
       "clone_date": mm["_header"]["clone_date"],
       "modules": mm["modules"], "exclude": [g for g in mm["exclude"] if g not in readmit]}
json.dump(out, open('data/raw/medusa/cci_map.json', 'w'), indent=2)
PYEOF
python3 scripts/git_cci.py --repo workdir/medusa --map data/raw/medusa/cci_map.json \
  --pin-date 2026-07-17 --apply-excludes > data/raw/medusa/cci.json
# -> n50 0.18, n200 0.18, months12 0.1992 (984 commits); 628 bot commits excluded
#    (default Amendment 2 pattern covers the screening bot list); PR linkage 1.0 in
#    n50 (squash: per-PR grouping is the identity, per_pr = 0.18)
# Named-only sensitivity variant (residual dropped)
python3 - <<'PYEOF'
import json
mm = json.load(open('data/raw/medusa/cci_map.json'))
mm["derived_from"] += "; residual framework-core dropped (named-only sensitivity variant)"
mm["modules"].pop("framework-core")
json.dump(mm, open('data/raw/medusa/cci_map_named_only.json', 'w'), indent=2)
PYEOF
python3 scripts/git_cci.py --repo workdir/medusa --map data/raw/medusa/cci_map_named_only.json \
  --pin-date 2026-07-17 --apply-excludes > data/raw/medusa/cci_named_only.json
# -> n50 0.30, n200 0.24, months12 0.2686 (309 commits)

# 11. Module graph, declared graph, violations, graph metrics (syntax-tree discovery)
python3.13 scripts/medusa_graph.py --repo workdir/medusa \
  --map data/module-maps/medusa.json --out-dir data/raw/medusa
# -> graph.json, graph_sites.json, graph_metrics.json
#    6567 files, 23647 specifiers, 6 unresolved (dist / node_modules targets);
#    96 edges actual = 96 declared, 0 violations, 0 declared-unused; all edges have
#    the residual on one side; 1 SCC of 49; dependency_attraction 0.9796;
#    newman_q 0.0889; api_boundary_ratio 1.0 (1045 sites); concentration 44.8713
# Independent cross-check of the edge set (specifier counts inside module packages)
(cd workdir/medusa && grep -rhoE "(from|require\(|import\()\s*['\"]@medusajs/[a-z-]+" packages/modules \
  --include='*.ts' --include='*.js' --exclude-dir=node_modules --exclude-dir=dist \
  --exclude-dir=__tests__ --exclude-dir=__fixtures__ --exclude-dir=__mocks__ \
  | sed -E "s/.*@medusajs/@medusajs/" | sort | uniq -c | sort -rn)
# -> framework 929, types 16, utils 3, deps 2: no module package imports another

# 12. Contract stability: two latest repo-global minor tags (v2.16.0, v2.17.0)
git -C workdir/medusa tag -l 'v2.*' | sort -V | tail -8
for t in 2.16.0 2.17.0; do
  git -C workdir/medusa worktree add --no-checkout ../medusa-tag-$t v$t
  git -C workdir/medusa-tag-$t sparse-checkout set --cone packages
  git -C workdir/medusa-tag-$t checkout -q v$t
done
python3 scripts/medusa_contract_stability.py --old workdir/medusa-tag-2.16.0 \
  --new workdir/medusa-tag-2.17.0 --map data/module-maps/medusa.json \
  > data/raw/medusa/contract_stability.json
# -> 0.9973 (12239/12272 pairs, 49 units); named modules only 0.9982
git -C workdir/medusa worktree remove --force ../medusa-tag-2.16.0
git -C workdir/medusa worktree remove --force ../medusa-tag-2.17.0

# 13. ISI sample (seed 20261118, two-stage pair-weighted; frame graph_sites.json)
python3 - <<'PYEOF' > data/raw/medusa/isi_sites.json
import json,random
from collections import defaultdict
sites=json.load(open('data/raw/medusa/graph_sites.json'))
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
# classification logged in data/raw/medusa/isi-sample.md -> ISI 18/20 = 0.90
# (LLM first pass with the rulebook decision tree; verified_share 0.0)

# 14. Study A adoption evidence (pointers in data/raw/medusa/adoption.json)
head -30 workdir/medusa/CODEOWNERS
sed -n '1,84p' workdir/medusa/.github/workflows/action.yml
grep -n '"lint\|"build\|"test' workdir/medusa/package.json
head -30 workdir/medusa/turbo.json
ls -d workdir/medusa/packages/modules/*/src/migrations | wc -l                      # 25
find workdir/medusa/packages/modules/link-modules/src/definitions -name '*.ts' ! -name index.ts | wc -l   # 36
git -C workdir/medusa grep -l -E "compensat|StepResponse\([^)]*,[^)]" -- 'packages/core/core-flows/src' | wc -l   # 235
git -C workdir/medusa grep -n -E "version" -- packages/core/types/src/event-bus/common.ts   # no hit
sed -n '130,215p' workdir/medusa/packages/medusa/src/instrumentation/index.ts

# 15. String and DI channels (occurrence counts; packages/ at the pinned tree, tests
#     and excluded packages removed; counted, never merged into edges)
(cd workdir/medusa
P=(-- 'packages/*.ts' 'packages/*.tsx' 'packages/*.js' ':!packages/generated' ':!packages/plugins' ':!packages/medusa-test-utils' ':!*/__tests__/*' ':!*/__mocks__/*' ':!*/__fixtures__/*' ':!*/__snapshots__/*' ':!*.spec.*' ':!*.test.*' ':!*.d.ts' ':!*/integration-tests/*')
c(){ printf "%-45s %s\n" "$1" "$(git grep -h -o -E "$2" "${P[@]}" | wc -l | tr -d ' ')"; }
c container_resolve_sites 'container\.resolve(<[^>]*>)?\('                 # 786
c container_register_sites 'container\.register\('                         # 68
c container_registration_key_refs 'ContainerRegistrationKeys\.[A-Z_]+'     # 489
c module_key_refs 'Modules\.[A-Z_]{2,}'                                    # 1425
c inject_decorator_sites '@Inject(Manager|TransactionManager|SharedContext)\('   # 585
c module_link_servicename_refs 'serviceName: *(Modules|LINKS)\.'           # 216
c define_link_sites 'defineLink\('                                         # 5
c link_runtime_op_sites '(remoteLink|link)\.(create|dismiss|delete|restore)\('   # 47
c workflow_create_step_sites 'createStep\('                                # 479
c workflow_create_workflow_sites 'createWorkflow\('                        # 348
c workflow_run_as_step_sites '\.runAsStep\('                               # 193
c workflow_hook_sites 'createHook\('                                       # 87
c event_emit_step_sites 'emitEventStep\('                                  # 112
c eventbus_emit_sites '(eventBus[A-Za-z_]*|eventBusModuleService_?|eventBusService_?)\.emit\('   # 7
c event_name_constant_refs '[A-Za-z]+(WorkflowEvents|Events)\.[A-Z_]{3,}'  # 461
c event_key_declarations 'event: *[A-Z\[`"'"'"']'                          # 50
c query_graph_sites 'query\.graph\('                                       # 132
c use_query_graph_step_sites 'useQueryGraphStep\('                         # 128
c use_remote_query_step_sites 'useRemoteQueryStep\('                       # 213
c remote_query_call_sites 'remoteQuery\('                                  # 184
c remote_query_object_from_string_sites 'remoteQueryObjectFromString\('    # 175
c module_package_require_resolve_sites 'require\.resolve\("@medusajs/'     # 53
)
# module_link_definition_files = 36 (find in step 14)
