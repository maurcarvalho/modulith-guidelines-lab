#!/bin/sh
# Screening commands: liferay/liferay-portal
# Clone URL: https://github.com/liferay/liferay-portal.git
# Pinned SHA: 95cae24eab26962f806ee68250fc9379e76b2a3e
# Clone date: 2026-07-17
# Executed from the lab root. Tools: git 2.x, gh CLI, cloc 2.10, python3.
# Phase 2 SCREENING only (blind rule: no dependency graph, no CCI values, no ISI).
# NOTE: clone is --depth 1 (invocation-directed for this very large repo);
# history/activity gates use the GitHub API instead of local git log.

TMP="$(mktemp -d)"

# --- Clone + pin -------------------------------------------------------------
git clone --depth 1 --filter=blob:none https://github.com/liferay/liferay-portal.git workdir/liferay
git -C workdir/liferay rev-parse HEAD   # 95cae24eab26962f806ee68250fc9379e76b2a3e
git -C workdir/liferay log -1 --format='%ci %an'   # 2026-07-17 11:36:51 -0700 Brian Chan

# --- Gate a: history >= 2 years (GitHub API; depth-1 clone has no history) ---
gh api repos/liferay/liferay-portal --jq '{created_at, pushed_at, size}'
# created_at 2009-09-25T22:55:58Z -> 16.8 years to pin date
gh api "repos/liferay/liferay-portal/commits?until=2010-01-01T00:00:00Z&per_page=1" \
  --jq '.[0].commit.author.date + " " + .[0].sha'
# 2009-12-31T09:26:20Z 9ca829c230b4af08bd6e23b330a201cc9a3ca400 (commits exist before 2010)

# --- Gate b: activity >= 200 non-merge, bot-excluded commits in 24 months ----
# Total count via Link-header pagination (rel="last" page number = commit count at per_page=1):
gh api -i "repos/liferay/liferay-portal/commits?since=2024-07-17T00:00:00Z&per_page=1" | grep -i '^link:'
# -> page=152455 => 152,455 commits since 2024-07-17
# Merge + bot audit on a 400-commit stratified page sample (pages 1, 200, 800, 1520):
gh api "repos/liferay/liferay-portal/commits?since=2024-07-17T00:00:00Z&per_page=100" \
  --jq '[.[] | {a: .commit.author.name, p: (.parents|length)}] | group_by(.p>1) | map({merge: .[0].p>1, n: length})'
for p in 200 800 1520; do
  gh api "repos/liferay/liferay-portal/commits?since=2024-07-17T00:00:00Z&per_page=100&page=$p" \
    --jq '{page: '$p', merges: [.[] | select((.parents|length)>1)] | length,
           bots: [.[].commit.author.name, .[].commit.author.email]
                 | map(select(test("\\[bot\\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|continuous|jenkins|automation";"i"))) | unique}'
done
# -> 0 merges / 400; Amendment-2 bot pattern + service-account audit: zero hits

# --- Merge convention ---------------------------------------------------------
gh api "repos/liferay/liferay-portal/commits?per_page=100" \
  --jq '[.[].commit.message | split("\n")[0]] | {pr_suffix: map(select(test("\\(#[0-9]+\\)$"))) | length, lpd_tickets: map(select(test("^LP[SD]-[0-9]+"))) | length}'
# -> 0 "(#NNNN)" squash suffixes, 98/100 LPD/LPS ticket prefixes, 0 merges => rebase

# --- Gate c: monolith criterion (evidence) ------------------------------------
ls workdir/liferay/build-dist.xml workdir/liferay/app.server.properties
find workdir/liferay/modules -name ".lfrbuild-portal" | wc -l   # 1628 bundles marked for the portal build

# --- Gate d: LOC (cloc 2.10, list-file method) --------------------------------
git -C workdir/liferay ls-files \
  | grep -Ev '^(modules/third-party|lib|node_modules|oss-licenses|LICENSES|classes)/' \
  > "$TMP/lf_total.txt"          # 134,234 files
grep -Ev '^(workspaces|cloud|benchmarks|learn-resources|sql|tools|definitions|nbproject|readme|pr-reviewer|git-commit|support-tomcat|portal-test|\.github|\.claude)/|^modules/(test|sdk|frontend-sdk|aspectj)/|(^|/)(test|testIntegration|__tests__)/|/[^/]*-test(-[^/]*)?/' \
  "$TMP/lf_total.txt" > "$TMP/lf_app.txt"   # 85,522 files
( cd workdir/liferay && cloc --list-file="$TMP/lf_total.txt" --json --quiet ) > data/raw/liferay/cloc-total.json
( cd workdir/liferay && cloc --list-file="$TMP/lf_app.txt"   --json --quiet ) > data/raw/liferay/cloc-application.json
# loc_total = SUM.code of cloc-total.json = 17,755,221
# loc_application = code languages only from cloc-application.json:
#   Java 7,076,764 + TypeScript 330,986 + JavaScript 326,037 + JSP 220,050
#   + SCSS 168,839 + CSS 45,098 + "Freemarker Template" 39,167 + Groovy 747
#   = 8,207,688
python3 -c "
import json
a=json.load(open('data/raw/liferay/cloc-application.json'))
langs=['Java','TypeScript','JavaScript','JSP','SCSS','CSS','Freemarker Template','Groovy']
print(sum(a[k]['code'] for k in langs if k in a))"

# --- Gate e: module map (mechanical bnd.bnd census; freezes the map) ----------
# Census + Bundle-SymbolicName extraction + coverage; writes data/module-maps/liferay.json.
# Named modules: bnd.bnd under modules/{apps,core,dxp,util} minus test-pattern dirs
# (regex '/[^/]*-test(-[^/]*)?/' or segment test/ testIntegration/) = 1,690
# plus 6 top-level bundles (portal-kernel, portal-impl, util-bridges, util-java,
# util-slf4j, util-taglib) = 1,696 named modules.
# Residual 'unbundled-remainder' = portal-web/** + modules/** by longest-prefix-wins.
# Coverage: 77,571 / 85,522 application-scope files in named bundle dirs = 0.907.
python3 - << 'EOF'
import os, re, json, glob, bisect
os.chdir('workdir/liferay')
test_pat = re.compile(r'/[^/]*-test(-[^/]*)?/|(^|/)(test|testIntegration)/')
modules = {}
for root in ('modules/apps','modules/core','modules/dxp','modules/util'):
    for p in sorted(glob.glob(root+'/**/bnd.bnd', recursive=True)):
        if test_pat.search(p): continue
        d = os.path.dirname(p); bsn=None
        for line in open(p, encoding='utf-8', errors='replace'):
            m = re.match(r'Bundle-SymbolicName:\s*(\S+)', line)
            if m: bsn = m.group(1).rstrip('\\').strip(); break
        name = bsn if bsn and not bsn.startswith('${') else d.split('/')[-1]
        if name in modules: name = name + '__' + d.replace('/','.')
        modules[name] = [d + '/**']
for d in ['portal-kernel','portal-impl','util-bridges','util-java','util-slf4j','util-taglib']:
    modules[d] = [d+'/**']
modules['unbundled-remainder'] = ['portal-web/**','modules/**']
exclude = ["modules/third-party/**","lib/**","node_modules/**","oss-licenses/**","LICENSES/**",
 "classes/**","workspaces/**","cloud/**","tools/**","sql/**","definitions/**","benchmarks/**",
 "learn-resources/**","portal-test/**","modules/test/**","modules/sdk/**","modules/frontend-sdk/**",
 "modules/aspectj/**","support-tomcat/**","**/test/**","**/testIntegration/**","**/__tests__/**",
 "**/*-test/**","**/*-test-*/**"]
json.dump({"modules": modules, "exclude": exclude, "residual": "unbundled-remainder"},
          open('../../data/module-maps/liferay.json','w'), indent=1)
EOF

# --- Stratification facts (evidence reads only) --------------------------------
head -12 workdir/liferay/modules/apps/blogs/blogs-api/bnd.bnd        # Bundle-SymbolicName + Export-Package
head -8  workdir/liferay/modules/apps/blogs/blogs-service/build.gradle  # per-bundle dependency list
grep -n "baseline" workdir/liferay/modules/build.gradle | head -3    # com.liferay.baseline (bnd baseline semver check)
