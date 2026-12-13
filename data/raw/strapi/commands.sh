# strapi/strapi -- SCREENING (Phase 2) command log
# URL: https://github.com/strapi/strapi.git
# SHA: 878314aff3a80bfd0671ab10875193bf4def82ca
# Clone date: 2026-07-17
# Evaluator: ts-js modularity evaluator; protocol: agents/EVALUATION-PROTOCOL.md (screening mode)
# Tools: git 2.x, cloc 2.10, python3 (stdlib json)
# Execute from the lab root. Blind rule honored: no dependency graph, CCI, or ISI computed.

# 1. Clone (full history, no old blobs)
git clone --filter=blob:none https://github.com/strapi/strapi.git workdir/strapi

# 2. Pin + history gate (first commit 2015-10-01, HEAD 2026-07-17 => ~10.8 years)
cd workdir/strapi
git rev-parse HEAD
git log -1 --format='%ci'
git log --reverse --format='%ci' | head -1

# 3. Activity gate (24 months, non-merge): 2132 total
git log --no-merges --since=2024-07-17 --oneline | wc -l
# Bot exclusion (Amendment 2 standard pattern): 115 commits, all dependabot[bot]
git log --no-merges --since=2024-07-17 --format='%an' | grep -icE '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot'
# Service-account audit (author list + email frequency review): no per-repo service
# accounts found beyond dependabot[bot]
git log --no-merges --since=2024-07-17 --format='%an <%ae>' | sort | uniq -c | sort -rn | head -25
# => commits24mo = 2132 - 115 = 2017

# 4. Merge convention: 473 merge commits (237 'Merge pull request', rest branch-sync),
#    1600/2132 non-merge subjects end in '(#NNNN)' => squash-dominant
git log --merges --since=2024-07-17 --oneline | wc -l
git log --no-merges --since=2024-07-17 --format='%s' | grep -cE '\(#[0-9]+\)$'
git log --merges --since=2024-07-17 --format='%s' | sed -E 's/#[0-9]+/#N/;s/from .*/from X/' | sort | uniq -c | sort -rn | head -8

# 5. Monolith criterion (judgment logged in data/module-maps/strapi.md):
#    docker-compose.dev.yml ships databases only; the deployable is the single
#    Node process assembled by @strapi/strapi (content API + admin panel).
head -40 docker-compose.dev.yml
python3 -c "import json;p=json.load(open('package.json'));print(p.get('workspaces'));print(p.get('packageManager'))"

# 6. Size gate -- loc_total (repo minus vendored/generated): 610862
cloc --json --quiet --fullpath --not-match-d '(\.yarn|node_modules|/dist/|/build/|coverage)' .

# 7. Size gate -- loc_application (packages/ only; excludes tests/mocks/fixtures/e2e,
#    locale translations, test-utility and toolchain packages, .d.ts; code languages
#    only, i.e. JSON/YAML/Markdown/SVG data lines not counted): 237643
cloc --json --quiet --fullpath \
  --not-match-d '(\.yarn|node_modules|/dist/|/build/|coverage|__tests__|__mocks__|/tests/|/test/|/e2e/|translations|/fixtures/|admin-test-utils|api-tests|eslint-config-custom|packages/utils/tsconfig|vitest-config)' \
  --not-match-f '(\.test\.|\.spec\.|\.d\.ts$)' packages
# code languages summed: TypeScript 226447 + JavaScript 8381 + JSX 2256 +
# Handlebars 361 + HTML 198 = 237643 (Bourne Shell 0, SQL 0 in this scope)

# 8. Module-map viability: workspace package census (37 named modules)
ls packages packages/core packages/plugins packages/providers packages/cli packages/generators packages/utils
for p in packages/core/*/package.json; do python3 -c "import json;print(json.load(open('$p'))['name'])"; done

# 9. Boundary declaration / enforcement evidence
cat nx.json                      # task-runner config only; no project tags, no enforce-module-boundaries
grep -rl 'enforce-module-boundaries\|dependency-cruiser\|depcruise' . --include='*.json' --include='*.js' --include='*.mjs' --include='*.yml' --include='*.cjs' -s | grep -v node_modules
grep -rn 'no-extraneous-dependencies' packages/utils/eslint-config-custom
find packages -maxdepth 3 -name '.eslintrc*' | wc -l   # 37 package-level configs extend the shared config
sed -n '1,30p'  .github/workflows/tests.yml   # triggers: every PR + main/develop/v4
grep -n 'affected --target=lint' .github/workflows/tests.yml
sed -n '625,660p' .github/workflows/tests.yml # aggregate test_result exits 1 if lint fails

# ============================================================================
# strapi/strapi -- PHASE 3 (full evaluation) command log, 2026-07-18
# URL: https://github.com/strapi/strapi.git
# SHA: 878314aff3a80bfd0671ab10875193bf4def82ca (verified below)
# Evaluator: ts-js modularity evaluator; protocol: agents/EVALUATION-PROTOCOL.md
# Tools: git 2.50.1, cloc 2.10, python3 3.9.4 (stdlib), node v22.9.0,
#        dependency-cruiser 18.1.0 + typescript 5.9.3 (local prefix, see step 12)
# Execute from the lab root.
# ============================================================================

# 10. Verify pin
git -C workdir/strapi rev-parse HEAD    # 878314aff3a80bfd0671ab10875193bf4def82ca

# 11. LOC (canonical screening invocations re-run, JSON persisted this time)
( cd workdir/strapi && cloc --json --quiet --fullpath \
    --not-match-d '(\.yarn|node_modules|/dist/|/build/|coverage)' . \
    > ../../data/raw/strapi/cloc_total.json )
# loc_total = SUM.code = 610339 (23 lines fewer than screening's 610862 read on
# the same tree: cloc duplicate-file heuristics; screening value kept in repos.csv,
# Phase 3 records this rerun)
( cd workdir/strapi && cloc --json --quiet --fullpath \
    --not-match-d '(\.yarn|node_modules|/dist/|/build/|coverage|__tests__|__mocks__|/tests/|/test/|/e2e/|translations|/fixtures/|admin-test-utils|api-tests|eslint-config-custom|packages/utils/tsconfig|vitest-config)' \
    --not-match-f '(\.test\.|\.spec\.|\.d\.ts$)' packages \
    > ../../data/raw/strapi/cloc_app.json )
# loc_application = code languages: TypeScript 226447 + JavaScript 8381 + JSX 2256
#                   + Handlebars 361 + HTML 198 = 237643

# 12. Graph extraction: dependency-cruiser with TS 5 in a repo-relative prefix
#     (machine-global typescript is 7.0.2, unsupported by dependency-cruiser 18)
npm install --prefix workdir/.depcruise-tools dependency-cruiser@18.1.0 typescript@5.9.3
( cd workdir/strapi && ../.depcruise-tools/node_modules/.bin/depcruise \
    --config ../../data/raw/strapi/depcruise.config.cjs \
    --output-type json --no-progress packages \
    > ../../data/raw/strapi/depcruise.json 2> ../../data/raw/strapi/depcruise.err )
# 3110 files parsed vs 3079 by the find census (delta = extensionless bin scripts
# depcruise picked up); cross-workspace imports left unresolved by design and
# resolved in step 13 against manifest names + exports maps.

# 13. Module graph, declared-vs-actual, cycles, fans, instability, newman_q,
#     API boundary ratio, sites frame (writes graph.json + sites.jsonl)
python3 scripts/strapi_graph.py

# 14. CCI (canonical windows, Amendment 2 bot exclusion)
python3 scripts/git_cci.py --repo workdir/strapi --map data/module-maps/strapi.json \
    --pin-date 2026-07-17 > data/raw/strapi/cci.json
# 15. per-PR aggregated CCI + span stats + release-bump sensitivity variant
python3 data/raw/strapi/cci_perpr.py    # writes data/raw/strapi/cci-perpr.json

# 16. Public surface at HEAD (complexity_concentration)
python3 scripts/strapi_surface.py --root workdir/strapi --out data/raw/strapi/surface_head.json
# max 158 (admin) / mean 11.027 over 37 modules = 14.3284

# 17. Contract stability: two latest repo-global minors v5.49.0 -> v5.50.0
#     (patch releases 5.50.1/5.50.2 skipped; prereleases none at these tags)
git -C workdir/strapi tag | grep -E '^v?[0-9]+\.[0-9]+\.[0-9]+$' | sort -V | tail -8
( cd workdir/strapi && git worktree add --no-checkout --detach ../strapi-v5.49.0 v5.49.0 )
( cd workdir/strapi-v5.49.0 && git sparse-checkout set --no-cone \
    'packages/*/*/package.json' 'packages/*/*/src/**' 'packages/*/*/admin/src/**' \
    'packages/*/*/server/src/**' 'packages/*/*/shared/**' 'packages/*/*/_internal/**' \
    'packages/*/*/ee/**' && git checkout )
( cd workdir/strapi && git worktree add --no-checkout --detach ../strapi-v5.50.0 v5.50.0 )
( cd workdir/strapi-v5.50.0 && git sparse-checkout set --no-cone \
    'packages/*/*/package.json' 'packages/*/*/src/**' 'packages/*/*/admin/src/**' \
    'packages/*/*/server/src/**' 'packages/*/*/shared/**' 'packages/*/*/_internal/**' \
    'packages/*/*/ee/**' && git checkout )
python3 scripts/strapi_surface.py --root workdir/strapi-v5.49.0 --out data/raw/strapi/surface_v5.49.0.json
python3 scripts/strapi_surface.py --root workdir/strapi-v5.50.0 --out data/raw/strapi/surface_v5.50.0.json
python3 - <<'PYEOF'
import json
a=json.load(open('data/raw/strapi/surface_v5.49.0.json'))
b=json.load(open('data/raw/strapi/surface_v5.50.0.json'))
prev=ret=0
for m,syms in a['surfaces'].items():
    if syms is None: continue
    sa=set(syms); sb=set(b['surfaces'].get(m) or [])
    prev+=len(sa); ret+=len(sa&sb)
print('prev',prev,'retained',ret,'stability',round(ret/prev,4))  # 383 383 1.0
PYEOF
( cd workdir/strapi && git worktree remove --force ../strapi-v5.49.0 \
                    && git worktree remove --force ../strapi-v5.50.0 )

# 18. ISI two-stage sample, seed 20260718 (writes isi-drawn.json; classification
#     logged in data/raw/strapi/isi-sample.md)
python3 - <<'PYEOF'
import json, random
from collections import defaultdict
sites=[json.loads(l) for l in open('data/raw/strapi/sites.jsonl')]
pairs=defaultdict(list)
for s in sites: pairs[(s['src_mod'],s['dst_mod'])].append(s)
plist=sorted(pairs); weights=[len(pairs[p]) for p in plist]
rng=random.Random(20260718)
drawn=[]; used=set()
while len(drawn)<20:
    p=rng.choices(plist,weights=weights,k=1)[0]
    cand=[s for s in pairs[p] if id(s) not in used]
    if not cand: continue
    s=rng.choice(cand); used.add(id(s)); drawn.append(s)
json.dump(drawn, open('data/raw/strapi/isi-drawn.json','w'), indent=1)
PYEOF

# 19. Runtime string-reference channels (counted, never merged into edges):
#     uid_admin 640, uid_plugin 492, uid_api 38, registry_getService 679,
#     strapi.plugin( 202, strapi.service( 79, eventhub 48 emit + 8 listen, ...
python3 data/raw/strapi/channels_count.py

# 20. Adoption evidence (Study A)
ls workdir/strapi/.github/CODEOWNERS                      # absent
grep -n 'affected --target' workdir/strapi/.github/workflows/tests.yml
grep -l -E '"(prom-client|@opentelemetry/[a-z-]+|hot-shots|node-statsd|dd-trace)"' \
    workdir/strapi/packages/*/package.json workdir/strapi/packages/*/*/package.json  # none
find workdir/strapi/packages -type d -name content-types -not -path '*node_modules*' -not -path '*dist*'
find workdir/strapi/packages -type d -name migrations -not -path '*node_modules*' -not -path '*dist*'
# saga/compensat/outbox grep over non-test package sources: 0 hits

# --- smell study eligibility gate (2026-12-05) ---
# Gates G-3 (table ownership) and G-4 (application shell) of analysis/SMELL-RULEBOOKS.md.
# Read-only on the clone; files are read from the pinned tree with git show / git grep.
git -C workdir/strapi rev-parse HEAD   # equals the sha of data/repos.csv
python3.13 scripts/smells_gate_tsjs_b.py --self-check
python3.13 scripts/smells_gate_tsjs_b.py strapi   # writes data/raw/strapi/smells/gate.json

# --- smell study gate G-6, prospective-test preconditions (2026-12-05) ---
python3.13 scripts/smells_gate.py history strapi
# rerun 2026-12-05 after Amendments 1 to 4 of analysis/SMELL-RULEBOOKS.md: same gate and history commands as above

# rerun 2026-12-06 after Amendments 5 and 6 (analysis/SMELL-RULEBOOKS.md): same gate commands as above; output unchanged unless the amendment text says otherwise

# rerun 2026-12-07 under Amendment 8 (ownership chain)
python3.13 scripts/smells_gate_tsjs_b.py --self-check
python3.13 scripts/smells_gate_tsjs_b.py strapi   # writes data/raw/strapi/smells/gate.json
# 2026-12-07 frozen-based smell values (SC1, SC4, BE1, SC2), all corpus repositories in one run
# python3.13 scripts/smells_frozen.py

# rerun 2026-12-07 under Amendment 9 (ownership chain readings)
python3.13 scripts/smells_gate_tsjs_b.py --self-check
python3.13 scripts/smells_gate_tsjs_b.py strapi   # writes data/raw/strapi/smells/gate.json

# 2026-12-07 data-family extractor (I5)
python3.13 scripts/smells_data_strapi_knex.py --selftest
# mutation check on a copy outside workdir/ (<scratch> is a temporary directory)
# python3.13 scripts/smells_data_strapi_knex.py --mutate workdir/strapi <scratch>/mut_sk_strapi
# python3.13 scripts/smells_data_strapi_knex.py strapi --tree <scratch>/mut_sk_strapi
python3.13 scripts/smells_data_strapi_knex.py strapi   # writes data/raw/strapi/smells/data.json
# 2026-12-13 data-family rates from data.json and gate.json
# python3.13 scripts/smells_data.py data/raw/strapi/smells data/raw/strapi/graph.json

# 2026-12-13 symbol graph (I2): BE1 symbol reading and EV3
python3.13 scripts/smells_symbols_tsjs_b.py --selftest
python3.13 scripts/smells_symbols_tsjs_b.py strapi   # writes data/raw/strapi/smells/symbols.json and values_symbols.json
# The first run was repeated once after a reader fix that its unresolved count exposed (a
# default import of a file without a default export is read as a namespace binding). Selftest
# and the mutation check on the calibration reference were re-run before the second run.
# Cross-check of the surface extraction against the frozen export lists (surface_head.json):
# exported names of the non-wildcard entry files per module. Prints the modules that differ
# and the totals (frozen 408, instrument 558, common 390; 33 of 37 modules identical).
python3.13 -c "
import json, sys
from collections import Counter
sys.path.insert(0, 'scripts')
import smells_symbols_tsjs_b as S
from smells_gate import frozen_matcher
mm = json.load(open('data/module-maps/strapi.json'))
g = S.Graph('workdir/strapi', mm, frozen_matcher('strapi', mm), S.REPOS['strapi']['scope'])
frozen = json.load(open('data/raw/strapi/surface_head.json'))['surfaces']
tot = Counter()
for m in g.named:
    mine = set().union(*[g.exported(f) for f, via in g.entries(m).items() if via == 'entry'])
    fr = set(frozen.get(m) or [])
    tot.update(frozen=len(fr), instrument=len(mine), common=len(fr & mine), identical=fr == mine)
    if fr != mine: print(m, len(fr), len(mine), sorted(fr - mine)[:8], sorted(mine - fr)[:8])
print(dict(tot))
"
# 2026-12-13 uniform BE1 (symbol reading) and EV3 values, rulebook Amendment 11; all repositories in one run
# python3.13 scripts/smells_symbols.py
