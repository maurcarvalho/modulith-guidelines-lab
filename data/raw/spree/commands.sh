#!/usr/bin/env bash
# Repo: spree/spree
# Clone URL: https://github.com/spree/spree.git
# Pinned SHA: 3b2a8625f1009f9ff9d12468c039702bf2697baf
# Clone date: 2026-07-17
# Phase: SCREENING (Phase 2). Blind rule: no Study B metrics computed.
# Execute from the lab root. Tools: git 2.x, cloc 2.10, python3.

# 1. Clone (full history, no old blobs; corpus subject needs history for gates)
git clone --filter=blob:none https://github.com/spree/spree.git workdir/spree

# 2. Pin + history gate (first commit 2008-02-25 -> ~18.4 years)
git -C workdir/spree rev-parse HEAD
git -C workdir/spree log -1 --format='%ci'
git -C workdir/spree log --reverse --format='%ci' | head -1

# 3. Activity gate: non-merge, bot-excluded commits in 24 months -> 3268
git -C workdir/spree log --no-merges --since=2024-07-17 --format='%an' \
  | grep -Evi '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot' | wc -l
# Bot audit (Amendment 2): mintlify[bot] 147, github-actions[bot] 42, dependabot[bot] 12
git -C workdir/spree log --no-merges --since=2024-07-17 --format='%an <%ae>' \
  | grep -Ei '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|mintlify' | sort | uniq -c

# 4. Merge convention: 99 merges vs 3469 non-merge in 24mo; 86/200 subjects end (#NNNN) -> mixed
git -C workdir/spree log --since=2024-07-17 --merges --oneline | wc -l
git -C workdir/spree log --no-merges -200 --format='%s' | grep -cE '\(#[0-9]+\)$'

# 5. loc_total: repo-wide minus vendored/installed -> SUM code 436388
(cd workdir/spree && cloc . --json --quiet --fullpath \
  --not-match-d='(vendor|node_modules|\.git)')

# 6. loc_application: excludes tests, locales, sample data, fixtures, docs,
#    and non-deployable TS packages (npm SDKs, cli, scaffolder, docs bundle,
#    starter/example). packages/dashboard{,-core,-ui} KEPT: frontend application
#    code served by the deployable (spree_dashboard gem). Sum over source
#    languages only (Ruby, ERB, TypeScript, JavaScript, CSS, HTML; JSON/YAML/
#    Markdown/SVG treated as data assets) -> 136998 (Ruby 62813, TS 51620,
#    ERB 13422, JS 5679, CSS 3437, HTML 27)
(cd workdir/spree && cloc . --json --quiet --fullpath \
  --not-match-d='(vendor|node_modules|\.git|/spec|__tests__|/locales|sample_data|fixtures|^\./docs|packages/(sdk|sdk-core|admin-sdk|cli|create-spree-app|docs|dashboard-starter|dashboard-plugin-example))')

# 7. Module-map coverage: named-module files / mapped files -> 3362/3372 = 0.997
(cd workdir/spree && git ls-files 'spree/**' \
  | grep -vE '/vendor/|/node_modules/|/config/locales/|/db/sample_data/' | wc -l)
(cd workdir/spree && git ls-files 'spree/core/**' 'spree/api/**' 'spree/admin/**' 'spree/dashboard/**' 'spree/emails/**' \
  | grep -vE '/vendor/|/node_modules/|/config/locales/|/db/sample_data/' | wc -l)

# 8. Stratification facts evidence
#    boundary_decl = gemspec: spree/{core,api,admin,dashboard,emails}/*.gemspec
grep -E "add_dependency 'spree" workdir/spree/spree/*/*.gemspec workdir/spree/spree/spree.gemspec
#    boundary_enforcement = structural: per-gem isolated bundle + per-gem test-app
#    matrix in CI (each gem's suite runs from its own dir with its own Gemfile)
#    boundary_ci_blocking = true: tests.yml triggers on pull_request for spree/**
grep -nE 'name:|working-directory|matrix|project|bundle' workdir/spree/.github/workflows/tests.yml | head -60
# Packwerk check: none found
grep -ril packwerk workdir/spree/spree --include='Gemfile*' ; ls workdir/spree/packwerk.yml 2>/dev/null

# ============================================================================
# Phase: FULL EVALUATION (Phase 3), 2026-07-18
# Repo: spree/spree | https://github.com/spree/spree.git
# Pinned SHA: 3b2a8625f1009f9ff9d12468c039702bf2697baf | clone date 2026-07-17
# Tools: git 2.50.1 (Apple Git-155), cloc 2.10, python3.13 (3.13.0, unified pin).
# Execute from the lab root; clone already present in workdir/spree (verified:
git -C workdir/spree rev-parse HEAD   # 3b2a8625f1009f9ff9d12468c039702bf2697baf

# 1. LOC re-confirmation at pinned SHA (same canonical invocations as screening)
# loc_total -> SUM code 436388
(cd workdir/spree && cloc . --json --quiet --fullpath --not-match-d='(vendor|node_modules|\.git)')
# loc_application -> 136998 (Ruby 62813, TypeScript 51620, ERB 13422, JavaScript 5679, CSS 3437, HTML 27)
(cd workdir/spree && cloc . --json --quiet --fullpath \
  --not-match-d='(vendor|node_modules|\.git|/spec|__tests__|/locales|sample_data|fixtures|^\./docs|packages/(sdk|sdk-core|admin-sdk|cli|create-spree-app|docs|dashboard-starter|dashboard-plugin-example))')

# 2. Declared graph (gemspecs; meta-gem expansion per data/module-maps/spree.md)
grep -E "add_dependency ['\"]spree" workdir/spree/spree/*/*.gemspec workdir/spree/spree/spree.gemspec
# -> 7 direct declared module edges after expansion; 2 declared-unused

# 3. Actual graph: Zeitwerk-index constant-resolution scan (comment-stripped),
#    module edges + file-level graph for newman_q + cross-module site dump for ISI
python3.13 scripts/spree_graph.py workdir/spree data/raw/spree/xmodule-sites.jsonl > data/raw/spree/graph.json
# -> 9 edges, 0 unresolved of 8310 references (index 3687, ns-fallback 4623),
#    cycle {core,api,admin,emails}, newman_q 0.1964 (1861 nodes / 2560 edges)

# 4. Violation-edge inspection (guarded-idiom audit; results in module map)
python3.13 -c "
import json
sites=[json.loads(l) for l in open('data/raw/spree/xmodule-sites.jsonl')]
for s in sites:
    if (s['src_module'],s['dst_module']) in [('core','admin'),('core','api'),('core','emails'),('admin','emails')]:
        print(s['src_module'],'->',s['dst_module'],'|',s['file']+':'+str(s['line']),'|',s['code'][:150])"

# 5. CCI (Amendment 2 default bot pattern covers mintlify[bot]/github-actions[bot]/
#    dependabot[bot] found at screening; 270 bot commits excluded)
python3.13 scripts/git_cci.py --repo workdir/spree --map data/module-maps/spree.json --pin-date 2026-07-17 > data/raw/spree/cci.json
# -> n50 0.54 (50), n200 0.44 (200), months12 0.3752 (597); layout exists only since:
git -C workdir/spree log --reverse --format='%H %ci' --no-merges -- spree/ | head -1   # 2026-02-22

# 6. Per-PR aggregated CCI, months12 window only (pr_linkage_share 0.5578 >= 0.5;
#    n50 0.44 / n200 0.495 below gate). Group commits by (#NNNN), singletons otherwise.
python3.13 - <<'PYEOF'
import subprocess, re, json, fnmatch, datetime
mm=json.load(open('data/module-maps/spree.json')); mods=mm['modules']
out=subprocess.run(['git','log','--name-only','--no-renames','--no-merges','--pretty=format:@%H|%cI|%an|%ae|%s'],cwd='workdir/spree',capture_output=True,text=True).stdout
bot=re.compile(r'\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot',re.I)
pr=re.compile(r'\(#(\d+)\)'); commits=[]; cur=None
def mmod(p):
    for n,gs in mods.items():
        for g in gs:
            if fnmatch.fnmatch(p,g): return n
for line in out.splitlines():
    if line.startswith('@'):
        sha,date,an,ae,subj=line[1:].split('|',4); cur=(sha,date,subj,set(),an+'|'+ae); commits.append(cur)
    elif line.strip():
        m=mmod(line.strip())
        if m: cur[3].add(m)
q=[c for c in commits if c[3] and not bot.search(c[4])]
w=[c for c in q if datetime.date.fromisoformat(c[1][:10])>=datetime.date(2025,7,17)]
units={}; order=[]
for c in w:
    m=pr.search(c[2]); key=('pr',m.group(1)) if m else ('sha',c[0])
    if key not in units: units[key]=set(); order.append(key)
    units[key]|=c[3]
multi=sum(1 for k in order if len(units[k])>=2)
print(json.dumps({'units':len(order),'multi':multi,'per_pr_cci':round(multi/len(order),4)}))
PYEOF
# -> per_pr_cci 0.3742 (596 units, 223 multi)

# 7. Study A adoption evidence
grep -nE 'paths|pull_request|matrix' workdir/spree/.github/workflows/tests.yml | head -20
ls workdir/spree/.github/workflows/
ls workdir/spree/spree/core/db/migrate | wc -l                      # 169; only core has db/
find workdir/spree -name '.rubocop*' -not -path '*/node_modules/*'  # none
find workdir/spree -name 'CODEOWNERS'                               # none
grep -rlEi 'prometheus|statsd|opentelemetry|yabeda|ddtrace|datadog|new_relic|sentry' \
  workdir/spree/spree/*/Gemfile workdir/spree/spree/*/*.gemspec workdir/spree/Gemfile  # none
grep -rEli 'saga|outbox|compensat' workdir/spree/spree/*/app workdir/spree/spree/*/lib # svg icons only

# 8. Invisible-channel counts (zsh: setopt shwordsplit; grep -v /spec/ -v /vendor/)
# over spree/{core,api,admin,dashboard,emails}/{app,lib}:
#   class_name(:| =>) ['"]Spree                 -> 355
#   \.(safe_)?constantize\b|const_get           -> 54
#   Spree\.dependencies|Spree::Dependencies     -> 85
#   Rails\.application\.config\.spree           -> 82
#   Spree(::Events|\.events)\.publish|ActiveSupport::Notifications\.instrument -> 7
#   Spree(::Events|\.events)\.(subscribe|register) -> 8
#   queue_webhooks_requests|emit_webhook|WebhookDelivery -> 19

# 9. Contract stability proxy: defined-constant surface v5.4.0 -> v5.5.0
#    (two latest repo-global semver minors; worktrees, then removed)
git -C workdir/spree log -1 --format='%ci' v5.4.0   # 2026-04-08
git -C workdir/spree log -1 --format='%ci' v5.5.0   # 2026-06-18
# python3.13 surface-diff script (const_from_path logic of scripts/spree_graph.py)
# -> data/raw/spree/contract_stability.json: 1020/1037 = 0.9836

# 10. ISI two-stage seeded sample (seed 20260718): pair draw weighted by site
#     count, uniform site within pair, validity filter for scan artifacts
#     (3 rejected/replaced; log + classifications in data/raw/spree/isi-sample.md)
python3.13 - <<'PYEOF'
import json, random, re
from collections import defaultdict
sites=[json.loads(l) for l in open('data/raw/spree/xmodule-sites.jsonl')]
by_pair=defaultdict(list)
for s in sites: by_pair[(s['src_module'],s['dst_module'])].append(s)
pairs=sorted(by_pair); weights=[len(by_pair[p]) for p in pairs]
rng=random.Random(20260718)
def valid(s):
    if re.match(r'^(module|class)\s+Spree\b\s*$', s['code']): return False
    if s['const']=='Spree' and re.search(r"['\"][^'\"]*Spree-", s['code']): return False
    return True
sample=[]
while len(sample)<20:
    p=rng.choices(pairs,weights=weights)[0]; s=rng.choice(by_pair[p])
    if valid(s): sample.append(s)
for i,s in enumerate(sample,1): print(i, s['file'], s['line'], s['const'])
PYEOF
# -> ISI = 14 contract / 20 = 0.70

# 9b. Contract-stability surface-diff, full script (reproducibility contract;
#     produces data/raw/spree/contract_stability.json used in step 9)
git -C workdir/spree worktree add /tmp/spree-v540 v5.4.0
git -C workdir/spree worktree add /tmp/spree-v550 v5.5.0
python3.13 - <<'PYEOF'
import os, re, json
LAYER_RE = re.compile(r"^app/[^/]+/(?:concerns/)?")
ACR={"api":"Api"}
def camel(seg): return "".join(ACR.get(p, p.capitalize() if p and not p[0].isupper() else p) for p in seg.split("_"))
def cfp(rel):
    if rel.startswith("app/"):
        r2=LAYER_RE.sub("",rel)
        if r2==rel: return None
    elif rel.startswith("lib/"): r2=rel[4:]
    else: return None
    if not r2.endswith(".rb"): return None
    return "::".join(camel(s) for s in r2[:-3].split("/"))
def surface(root):
    out={}
    for m in ["core","api","admin","dashboard","emails"]:
        s=set()
        for base in ("app","lib"):
            for dp,dn,fn in os.walk(os.path.join(root,"spree",m,base)):
                dn[:]=[x for x in dn if x not in ("spec","vendor","node_modules","fixtures")]
                for f in fn:
                    if f.endswith(".rb"):
                        c=cfp(os.path.relpath(os.path.join(dp,f),os.path.join(root,"spree",m)))
                        if c: s.add(c)
        out[m]=s
    return out
a=surface("/tmp/spree-v540"); b=surface("/tmp/spree-v550")
allA=set().union(*a.values()); allB=set().union(*b.values())
ret=len(allA & allB)
res={"repo":"spree/spree","url":"https://github.com/spree/spree.git",
     "sha":"3b2a8625f1009f9ff9d12468c039702bf2697baf","clone_date":"2026-07-17",
     "method":"defined-constant surface proxy (Zeitwerk path camelization, scripts/spree_graph.py const_from_path logic) diffed between the two latest repo-global semver minor tags",
     "prev_tag":"v5.4.0","next_tag":"v5.5.0","prev_constants":len(allA),"retained":ret,
     "contract_stability":round(ret/len(allA),4),
     "per_module":{m:{"prev":len(a[m]),"retained":len(a[m]&b[m]),
                      "stability":round(len(a[m]&b[m])/len(a[m]),4) if a[m] else None} for m in a}}
open("data/raw/spree/contract_stability.json","w").write(json.dumps(res,indent=1))
print(res["contract_stability"])   # 0.9836
PYEOF
git -C workdir/spree worktree remove /tmp/spree-v540 --force
git -C workdir/spree worktree remove /tmp/spree-v550 --force

# --- smell study eligibility gate (2026-12-05) ---
# Gates G-3 (table ownership) and G-4 (application shell) of analysis/SMELL-RULEBOOKS.md Part 1.
# Structure only; read-only on the clone. python3.13 + tree-sitter-language-pack (ruby grammar).
git -C workdir/spree rev-parse HEAD   # equals the sha pinned in data/repos.csv
python3.13 scripts/smells_gate_rails.py --selftest
python3.13 scripts/smells_gate_rails.py spree   # writes data/raw/spree/smells/gate.json

# --- smell study gate G-6, prospective-test preconditions (2026-12-05) ---
python3.13 scripts/smells_gate.py history spree
# rerun 2026-12-05 after Amendments 1 to 4 of analysis/SMELL-RULEBOOKS.md: same gate and history commands as above

# rerun 2026-12-06 after Amendments 5 and 6 (analysis/SMELL-RULEBOOKS.md): same gate commands as above; output unchanged unless the amendment text says otherwise

# rerun 2026-12-07 under Amendment 8 (ownership chain)
python3.13 scripts/smells_gate_rails.py spree
# 2026-12-07 frozen-based smell values (SC1, SC4, BE1, SC2), all corpus repositories in one run
# python3.13 scripts/smells_frozen.py

# rerun 2026-12-07 under Amendment 9 (ownership chain readings)
python3.13 scripts/smells_gate_rails.py spree

# 2026-12-07 data-family extractor (I5)
python3.13 scripts/smells_data_rails.py spree
# 2026-12-13 data-family rates from data.json and gate.json
# python3.13 scripts/smells_data.py data/raw/spree/smells data/raw/spree/graph.json
