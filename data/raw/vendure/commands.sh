#!/usr/bin/env bash
# Repo: vendure-ecommerce/vendure
# Clone URL: https://github.com/vendure-ecommerce/vendure.git
# Pinned SHA: 461da1a56a5cf701649fd74d324cec530cad4efb
# Clone date: 2026-07-17
# Phase: SCREENING (Phase 2). Blind rule: no Study B metrics computed.
# Tools: git 2.50.1 (Apple Git-155), cloc 2.10, python3 (stdlib only).
# Execute from the lab root.

# 1. Clone (full history, no old blobs; CCI-capable)
git clone --filter=blob:none https://github.com/vendure-ecommerce/vendure.git workdir/vendure
cd workdir/vendure
git rev-parse HEAD                                  # 461da1a56a5cf701649fd74d324cec530cad4efb

# 2. History gate: first and last commit dates
git log -1 --format='%ci'                           # 2026-07-17
git log --reverse --format='%ci' | head -1          # 2018-05-31  -> ~8.1 years

# 3. Activity gate: non-merge commits in 24 months, bot-excluded (Amendment 2)
git log --no-merges --since="24 months ago" --oneline | wc -l       # 2080
git log --no-merges --since="24 months ago" --format='%an <%ae>' | sort | uniq -c | sort -rn | head -25
#   -> bots in window: github-actions[bot] 123, vendure-ci-automation-bot[bot] 113
#      (vendure-ci-automation-bot[bot] is a per-repo service account; matched by the
#       standard \[bot\] pattern, no extra per-repo pattern needed)
git log --no-merges --since="24 months ago" --format='%an' \
  | grep -vE '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot' | wc -l   # 1844

# 4. Merge convention
git log --merges --since="24 months ago" --oneline | wc -l          # 279
git log --merges --since="24 months ago" --format='%s' | sort | uniq -c | sort -rn | head -5
#   -> merges are release-branch syncs ("Merge ... 'origin/master' into minor" x170, etc.),
#      not PR integration
git log --no-merges -100 --format='%s' | grep -cE '\(#[0-9]+\)$'    # 54 -> squash PRs + direct pushes
# -> mixed (squash-merged PRs + maintainer direct pushes + master<->minor back-merges)

# 5. Monolith criterion evidence
cat lerna.json                                       # packages/* fixed co-versioning at 3.7.1
head -60 package.json                                # single monorepo build/test pipeline (lerna run)
head -30 docker-compose.yml                          # "name: vendure-monorepo": single dev platform services
ls packages/dev-server                               # one dev harness boots the whole platform (index.ts + index-worker.ts)
ls .github/workflows/                                # one build_and_test.yml for the whole platform

# 6. LOC (canonical invocation)
# loc_total (repo-wide minus vendored/dist):
cloc --json --fullpath --not-match-d '(node_modules|/\.git|/dist/)' .
#   -> SUM code = 595922 (TypeScript 358911, Markdown 96136, PO 71788, JSON 35488, ...)
# loc_application: deployable-platform packages only, exclusions + code languages only
# (TypeScript, JavaScript, HTML, SCSS, CSS, Handlebars, GraphQL; JSON/YAML/MD/PO/SVG/Text dropped as data):
cloc --json --fullpath \
  --not-match-d '(node_modules|/\.git|/dist/|/e2e/|/fixtures/|/i18n/|/i18n-messages/|/locales/|/__tests__/|/test-plugins/|/mock-data/)' \
  --not-match-f '(\.spec\.tsx?$|\.test\.tsx?$|generated|\.d\.ts$)' \
  packages/core packages/common packages/admin-ui packages/admin-ui-plugin \
  packages/asset-server-plugin packages/email-plugin packages/graphiql-plugin \
  packages/harden-plugin packages/job-queue-plugin packages/telemetry-plugin \
  packages/dashboard
#   -> TypeScript 211782, HTML 13791, SCSS 7124, GraphQL 4292, JavaScript 1821,
#      Handlebars 236, CSS 145 => loc_application = 239191
# Per-package app LOC: same invocation per packages/<p> (core 103403, common 395,
# admin-ui 63530, dashboard 65593, admin-ui-plugin 872, asset-server-plugin 1313,
# email-plugin 1875, graphiql-plugin 484, harden-plugin 177, job-queue-plugin 1208,
# telemetry-plugin 341; scoped-out tooling: cli 9656, create 2239, dev-server 6301,
# testing 944, ui-devkit 998)

# 7. Module-map viability + coverage (11 named workspace packages; tooling scoped out)
ls packages                                          # 16 workspace packages
grep -rl "@VendurePlugin" packages/core/src --include="*.ts" | grep -v spec | head
#   -> decorator defined in packages/core/src/plugin/vendure-plugin.ts; five internal
#      core plugins under packages/core/src/plugin/*-plugin/
# Declared @vendure/* edges per package (transcribed to module-map log, later phases only):
for p in core common admin-ui dashboard admin-ui-plugin asset-server-plugin email-plugin \
         graphiql-plugin harden-plugin job-queue-plugin telemetry-plugin cli create \
         dev-server testing ui-devkit; do
  python3 -c "import json; d=json.load(open('packages/$p/package.json')); print('$p', sorted({k for s in ('dependencies','devDependencies','peerDependencies') for k in d.get(s,{}) if k.startswith('@vendure/')}))"
done
# Coverage: application-code files in named modules / all such files under packages/
find packages/core packages/common packages/admin-ui packages/dashboard packages/admin-ui-plugin \
     packages/asset-server-plugin packages/email-plugin packages/graphiql-plugin packages/harden-plugin \
     packages/job-queue-plugin packages/telemetry-plugin -type f \
     \( -name '*.ts' -o -name '*.tsx' -o -name '*.js' -o -name '*.html' -o -name '*.scss' -o -name '*.css' -o -name '*.graphql' -o -name '*.hbs' \) \
  | grep -vE '/node_modules/|/dist/|/e2e/|/fixtures/|/i18n/|/i18n-messages/|/locales/|/__tests__/|/test-plugins/|/mock-data/|\.spec\.tsx?$|\.test\.tsx?$|generated|\.d\.ts$' | wc -l   # 2700
find packages -type f \( same predicates \) | grep -vE '(same exclusions)' | wc -l               # 2927
#   -> module_map_coverage = 2700/2927 = 0.922

# 8. Stratification facts (boundary_decl / enforcement / ci_blocking)
cat lerna.json                                       # packages/* (manifest boundary declaration)
head -30 packages/core/package.json                  # per-package @vendure/* dependency manifests
head -80 scripts/check-imports.ts                    # deep-import guard (@vendure/{common,core,admin-ui}/src)
grep -n "check-imports" package.json                 # runs in "version" (release) script, not PR CI
sed -n 1,200p .github/workflows/build_and_test.yml   # build + unit-tests + 4x e2e jobs on pull_request
#   -> boundary_decl=manifest; boundary_enforcement=structural (lerna topological
#      per-package tsc builds against declared manifests); ci_blocking=true (build
#      job runs `bun run build` = lerna run build on every PR to master/minor/major)

# ============================================================================
# Phase: FULL EVALUATION (Phase 3), 2026-07-18. Execute from the lab root.
# Tools: git 2.50.1, cloc 2.10 (LOC reused from screening, same SHA),
#        node v22.9.0, dependency-cruiser 18.1.0 + typescript 5.8.2
#        (installed locally under workdir/tools), python3 (stdlib only).
# ============================================================================

# 0. Verify pin
git -C workdir/vendure rev-parse HEAD   # -> 461da1a56a5cf701649fd74d324cec530cad4efb

# 1. LOC: reused from the screening canonical invocations above (same SHA):
#    loc_total 595922, loc_application 239191 (TS 211782, HTML 13791, SCSS 7124,
#    GraphQL 4292, JS 1821, Handlebars 236, CSS 145).

# 2. Graph extraction tooling (local install, no repo mutation)
mkdir -p workdir/tools && cd workdir/tools && npm init -y \
  && npm install --no-audit --no-fund dependency-cruiser@18.1.0 typescript@5.8.2 && cd ../..

# 3. Aux tsconfigs for dependency-cruiser (path aliases replicated from
#    packages/admin-ui/tsconfig.json and packages/dashboard/tsconfig.json;
#    written into the clone, deleted after the runs, never committed)
cat > workdir/vendure/.dc-tsconfig-adminui.json <<'TSEOF'
{
  "compilerOptions": {
    "baseUrl": "./packages/admin-ui",
    "paths": {
      "@vendure/admin-ui": ["./src/lib/public_api"],
      "@vendure/admin-ui/catalog": ["./src/lib/catalog/src/public_api"],
      "@vendure/admin-ui/core": ["./src/lib/core/src/public_api"],
      "@vendure/admin-ui/customer": ["./src/lib/customer/src/public_api"],
      "@vendure/admin-ui/dashboard": ["./src/lib/dashboard/src/public_api"],
      "@vendure/admin-ui/login": ["./src/lib/login/src/public_api"],
      "@vendure/admin-ui/marketing": ["./src/lib/marketing/src/public_api"],
      "@vendure/admin-ui/order": ["./src/lib/order/src/public_api"],
      "@vendure/admin-ui/react": ["./src/lib/react/src/public_api"],
      "@vendure/admin-ui/settings": ["./src/lib/settings/src/public_api"],
      "@vendure/admin-ui/system": ["./src/lib/system/src/public_api"]
    }
  },
  "files": ["./packages/admin-ui/src/main.ts"]
}
TSEOF
cat > workdir/vendure/.dc-tsconfig-dashboard.json <<'TSEOF'
{
  "compilerOptions": {
    "baseUrl": "./packages/dashboard",
    "jsx": "react-jsx",
    "paths": { "@/vdb/*": ["./src/lib/*"] }
  },
  "files": ["./packages/dashboard/src/app/main.tsx"]
}
TSEOF

# 4. dependency-cruiser runs (canonical exclusion list + /tests/ for the
#    dashboard vite test fixtures; --ts-pre-compilation-deps so type-only
#    imports count as edges)
cd workdir/vendure
DC=../tools/node_modules/.bin/depcruise
EXCL='(\.spec\.tsx?$|\.test\.tsx?$|/e2e/|/__tests__/|/tests/|/fixtures/|/mock-data/|/test-plugins/|/i18n/|/locales/|\.d\.ts$|generated|spec-d\.ts$|karma\.conf)'
$DC --no-config --output-type json --ts-pre-compilation-deps --ts-config tsconfig.json \
  --do-not-follow node_modules --exclude "$EXCL" \
  packages/core/src packages/common/src packages/admin-ui-plugin/src \
  packages/asset-server-plugin/src packages/email-plugin/src packages/graphiql-plugin/src \
  packages/harden-plugin/src packages/job-queue-plugin/src packages/telemetry-plugin/src \
  > ../vendure-dc/dc-backend.json
$DC --no-config --output-type json --ts-pre-compilation-deps --ts-config .dc-tsconfig-adminui.json \
  --do-not-follow node_modules --exclude "$EXCL" packages/admin-ui/src > ../vendure-dc/dc-adminui.json
$DC --no-config --output-type json --ts-pre-compilation-deps --ts-config .dc-tsconfig-dashboard.json \
  --do-not-follow node_modules --exclude "$EXCL" \
  packages/dashboard/src packages/dashboard/plugin packages/dashboard/vite > ../vendure-dc/dc-dashboard.json
cd ../..

# 5. Module graph, violations, cycles, fan/instability, newman_q, ABR, ref sites
python3 scripts/vendure_graph.py \
  --dc workdir/vendure-dc/dc-backend.json workdir/vendure-dc/dc-adminui.json workdir/vendure-dc/dc-dashboard.json \
  --out data/raw/vendure/graph.json --sites-out data/raw/vendure/ref-sites.tsv
# -> edges_actual 17 (all within the declared 19), violations 0, cycles 0,
#    cross-module sites 572, ABR 0.9983 (1 leak: telemetry-plugin ->
#    @vendure/core/dist/common/instrument-decorator), newman_q 0.6378,
#    dependency_attraction 9/11 = 0.8182, declared-unused 2
#    (admin-ui-plugin->admin-ui, harden-plugin->common)

# 6. Deep-src imports that scripts/check-imports.ts would catch at release time
#    (hoisting-porosity probe; run over mapped packages, spec/test excluded)
# grep -rE "from '@vendure/(common|core|admin-ui)/src" packages/*/src -> 0 sites
# grep -rE "import type .* from '@vendure/..." -> 0 statement-level type-only
#    cross-package imports (764 total cross-package import lines by grep)

# 7. CCI (Amendment 2 bot exclusion: default pattern; the per-repo service
#    account vendure-ci-automation-bot[bot] matches \[bot\])
python3 scripts/git_cci.py --repo workdir/vendure --map data/module-maps/vendure.json \
  --pin-date 2026-07-17 > data/raw/vendure/cci.json
# -> n50 0.16 (50), n200 0.125 (200), months12 0.1072 (718), 237 bot commits excluded
# Per-PR sensitivity variant (PR-linkage share 0.68/0.795/0.58 >= 0.5 in all
# windows; groups window commits by (#NNNN), non-linked commits are singletons):
# python3 inline (same log parse as git_cci.py; seedless, deterministic)
#   -> data/raw/vendure/cci-per-pr.json: n50 0.1633 (49 units), n200 0.1256 (199),
#      months12 0.1075 (716)

# 8. Public surface (complexity_concentration) + contract stability
NODE_PATH=workdir/tools/node_modules node scripts/vendure_exports.cjs workdir/vendure \
  > data/raw/vendure/exports-head.json
# -> per-module export counts: core 913, common 60, admin-ui 2829, dashboard 1039,
#    admin-ui-plugin 2, asset-server-plugin 19, email-plugin 49, graphiql-plugin 2,
#    harden-plugin 4, job-queue-plugin 6, telemetry-plugin 18
#    complexity_concentration = 2829 / (4941/11) = 6.298
git -C workdir/vendure worktree add ../vendure-v3.6.0 v3.6.0
git -C workdir/vendure worktree add ../vendure-v3.7.0 v3.7.0
NODE_PATH=workdir/tools/node_modules node scripts/vendure_exports.cjs workdir/vendure-v3.6.0 \
  > data/raw/vendure/exports-v3.6.0.json
NODE_PATH=workdir/tools/node_modules node scripts/vendure_exports.cjs workdir/vendure-v3.7.0 \
  > data/raw/vendure/exports-v3.7.0.json
# python3 inline set-diff -> data/raw/vendure/contract-stability.json:
#    retained 4895 / previous 4895 = 1.0 (v3.6.0 -> v3.7.0; two latest minors,
#    patches v3.6.1-5, v3.7.1 skipped per tag rule; prereleases none at repo scope)

# 9. ISI two-stage sample (seed 20260718; pairs by site weight from
#    ref-sites.tsv, then uniform non-test site without replacement in pair)
# python3 inline sampler -> data/raw/vendure/isi-sites.json; classifications in
#    data/raw/vendure/isi-sample.md: contract 13 / functional 7 -> ISI 0.65

# 10. String-reference / runtime channel counts (mapped packages, spec excluded)
# grep -rEc over packages/{core,common,admin-ui-plugin,asset-server-plugin,
#   email-plugin,graphiql-plugin,harden-plugin,job-queue-plugin,telemetry-plugin}/src:
#   eventBus.publish( -> 165; .ofType( -> 18; registerBlockingEventHandler -> 2;
#   @VendurePlugin( -> 19; @Inject( -> 10; 'provide: ' -> 17; apiExtensions -> 5;
#   gql SDL template files -> 7;
#   admin-ui compiled-app runtime serving: DEFAULT_APP_PATH
#   (packages/admin-ui-plugin/src/constants.ts -> path.join(__dirname,
#   '../admin-ui/browser')) -> 1 wiring site (explains the unused declared
#   admin-ui-plugin->admin-ui edge: build-time copy + filesystem serving)

# 11. Cleanup
git -C workdir/vendure worktree remove ../vendure-v3.6.0
git -C workdir/vendure worktree remove ../vendure-v3.7.0
rm workdir/vendure/.dc-tsconfig-adminui.json workdir/vendure/.dc-tsconfig-dashboard.json

# ============================================================================
# Appendix: verbatim inline scripts referenced above (reproducibility contract)
# ============================================================================

# 7b. Per-PR aggregated CCI (writes data/raw/vendure/cci-per-pr.json)
python3 - <<'PYEOF'
import json, re, subprocess, datetime, fnmatch, functools
mm=json.load(open('data/module-maps/vendure.json')); modules=mm["modules"]
out=subprocess.run(["git","log","--name-only","--no-renames","--no-merges",
    "--pretty=format:@%H|%cI|%an|%ae|%s"],cwd="workdir/vendure",
    capture_output=True,text=True,check=True).stdout
@functools.lru_cache(maxsize=None)
def match(rel):
    for name,globs in modules.items():
        for g in globs:
            if fnmatch.fnmatch(rel,g): return name
    return None
commits=[];cur=None
for line in out.splitlines():
    if line.startswith("@"):
        sha,date,an,ae,subj=line[1:].split("|",4)
        cur=(sha,date,subj,set(),an+"|"+ae); commits.append(cur)
    elif line.strip():
        m=match(line.strip())
        if m: cur[3].add(m)
bot=re.compile(r"\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot",re.I)
q=[c for c in commits if not bot.search(c[4]) and c[3]]
pr=re.compile(r"\(#(\d+)\)")
def per_pr(window):
    units={};order=[]
    for c in window:
        m=pr.search(c[2])
        key=("pr",m.group(1)) if m else ("c",c[0])
        if key not in units: units[key]=set(); order.append(key)
        units[key]|=c[3]
    n=len(order); multi=sum(1 for k in order if len(units[k])>=2)
    return {"units":n,"multi":multi,"cci":round(multi/n,4)}
pin=datetime.date(2026,7,17); cutoff=pin.replace(year=2025)
w12=[c for c in q if datetime.date.fromisoformat(c[1][:10])>=cutoff]
res={"per_pr_n50":per_pr(q[:50]),"per_pr_n200":per_pr(q[:200]),"per_pr_months12":per_pr(w12)}
json.dump(res,open('data/raw/vendure/cci-per-pr.json','w'),indent=1)
PYEOF

# 8b. Contract stability set-diff (writes data/raw/vendure/contract-stability.json)
python3 - <<'PYEOF'
import json
a=json.load(open('data/raw/vendure/exports-v3.6.0.json'))
b=json.load(open('data/raw/vendure/exports-v3.7.0.json'))
tot_prev=0; tot_ret=0; per={}
for m in a:
    A=set(a[m]['exports']); B=set(b[m].get('exports',[]))
    if not A: per[m]=None; continue
    ret=len(A&B); per[m]={'prev':len(A),'retained':ret,'stab':round(ret/len(A),4),'removed':sorted(A-B)[:8]}
    tot_prev+=len(A); tot_ret+=ret
json.dump({'per_module':per,'aggregate':round(tot_ret/tot_prev,4),'prev':tot_prev,
           'retained':tot_ret,'tags':['v3.6.0','v3.7.0']},
          open('data/raw/vendure/contract-stability.json','w'),indent=1)
PYEOF

# 9b. ISI two-stage sampler, seed 20260718 (writes data/raw/vendure/isi-sites.json)
python3 - <<'PYEOF'
import csv, random, json
from collections import defaultdict
rows=list(csv.DictReader(open('data/raw/vendure/ref-sites.tsv'),delimiter='\t'))
assert not any('/tests/' in r['from_file'] for r in rows)
pairs=defaultdict(list)
for r in rows: pairs[(r['from_module'],r['to_module'])].append(r)
rng=random.Random(20260718)
pairlist=sorted(pairs)
weights=[len(pairs[p]) for p in pairlist]
used=defaultdict(set); chosen=[]
for i in range(20):
    p=rng.choices(pairlist,weights=weights,k=1)[0]
    cand=[j for j in range(len(pairs[p])) if j not in used[p]]
    if not cand: cand=list(range(len(pairs[p])))
    j=rng.choice(cand); used[p].add(j)
    chosen.append(pairs[p][j])
json.dump(chosen,open('data/raw/vendure/isi-sites.json','w'),indent=1)
PYEOF

# 10b. Channel-count greps (run from workdir/vendure; spec/test lines excluded)
# P = packages/{core,common,admin-ui-plugin,asset-server-plugin,email-plugin,
#              graphiql-plugin,harden-plugin,job-queue-plugin,telemetry-plugin}/src
# for pat in 'eventBus\.publish\(' '\.ofType\(' 'registerBlockingEventHandler' \
#            '@VendurePlugin\(' '@Inject\(' 'provide: ' 'apiExtensions'; do
#   grep -rE "$pat" $P --include='*.ts' | grep -vE '\.spec\.|\.test\.' | wc -l
# done   # -> 165, 18, 2, 19, 10, 17, 5
# grep -rlE 'gql`' $P --include='*.ts' | grep -v '\.spec\.' | wc -l   # -> 7
# grep -n "DEFAULT_APP_PATH" packages/admin-ui-plugin/src/constants.ts  # -> 1 site

# --- smell study eligibility gate (2026-12-05) ---
# Gates G-3 (table ownership) and G-4 (application shell) of analysis/SMELL-RULEBOOKS.md.
# Read-only on the clone; files are read from the pinned tree with git show / git grep.
git -C workdir/vendure rev-parse HEAD   # equals the sha of data/repos.csv
python3.13 scripts/smells_gate_tsjs_b.py --self-check
python3.13 scripts/smells_gate_tsjs_b.py vendure   # writes data/raw/vendure/smells/gate.json

# --- smell study gate G-6, prospective-test preconditions (2026-12-05) ---
python3.13 scripts/smells_gate.py history vendure
# rerun 2026-12-05 after Amendments 1 to 4 of analysis/SMELL-RULEBOOKS.md: same gate and history commands as above

# rerun 2026-12-06 after Amendments 5 and 6 (analysis/SMELL-RULEBOOKS.md): same gate commands as above; output unchanged unless the amendment text says otherwise

# rerun 2026-12-07 under Amendment 8 (ownership chain)
python3.13 scripts/smells_gate_tsjs_b.py --self-check
python3.13 scripts/smells_gate_tsjs_b.py vendure   # writes data/raw/vendure/smells/gate.json
# 2026-12-07 frozen-based smell values (SC1, SC4, BE1, SC2), all corpus repositories in one run
# python3.13 scripts/smells_frozen.py

# rerun 2026-12-07 under Amendment 9 (ownership chain readings)
python3.13 scripts/smells_gate_tsjs_b.py --self-check
python3.13 scripts/smells_gate_tsjs_b.py vendure   # writes data/raw/vendure/smells/gate.json

# 2026-12-13 symbol graph (I2): BE1 symbol reading and EV3
python3.13 scripts/smells_symbols_tsjs_b.py --selftest
python3.13 scripts/smells_symbols_tsjs_b.py vendure   # writes data/raw/vendure/smells/symbols.json and values_symbols.json
# Cross-check of the surface extraction against the frozen export lists (exports-head.json):
# exported names of the exposed files per module. Prints one line per module and the totals
# (frozen 4941, instrument 4959, common 4941; 10 of 11 modules identical, core has 18 more
# names, re-exported from the common package).
python3.13 -c "
import json, sys
from collections import Counter
sys.path.insert(0, 'scripts')
import smells_symbols_tsjs_b as S
from smells_gate import frozen_matcher
mm = json.load(open('data/module-maps/vendure.json'))
g = S.Graph('workdir/vendure', mm, frozen_matcher('vendure', mm), S.REPOS['vendure']['scope'], S.REPOS['vendure']['exports'])
frozen = json.load(open('data/raw/vendure/exports-head.json'))
tot = Counter()
for m in g.named:
    mine = set().union(*[g.exported(f) for f in g.entries(m)])
    fr = set(frozen[m]['exports'])
    tot.update(frozen=len(fr), instrument=len(mine), common=len(fr & mine), identical=fr == mine)
    print(m, len(fr), len(mine), sorted(fr - mine)[:8], sorted(mine - fr)[:8])
print(dict(tot))
"
# 2026-12-13 uniform BE1 (symbol reading) and EV3 values, rulebook Amendment 11; all repositories in one run
# python3.13 scripts/smells_symbols.py
