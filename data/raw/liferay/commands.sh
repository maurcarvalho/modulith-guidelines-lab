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

# =============================================================================
# HELD-OUT REPLICATION (extension E1), full evaluation, 2026-11-18
# Clone URL: https://github.com/liferay/liferay-portal.git
# Pinned SHA: 95cae24eab26962f806ee68250fc9379e76b2a3e   Clone date: 2026-07-17
# Frozen map consumed as-is: data/module-maps/liferay.json (1,696 bundles).
# Tools: git 2.50.1, python3.13 3.13.0 (stdlib only), cloc 2.10 (screening LOC reused).
# =============================================================================

# --- History for CCI (the screening clone is depth 1) -------------------------
git -C workdir/liferay rev-parse HEAD   # 95cae24eab26962f806ee68250fc9379e76b2a3e
git -C workdir/liferay -c gc.auto=0 fetch --depth 600 --filter=blob:none origin 95cae24eab26962f806ee68250fc9379e76b2a3e
git -C workdir/liferay -c gc.auto=0 fetch --shallow-since=2025-07-01 --filter=blob:none origin 95cae24eab26962f806ee68250fc9379e76b2a3e
git -C workdir/liferay rev-list --count HEAD   # 82520; oldest commit 2025-07-02
# One shallow boundary commit, dated before the 12-month cutoff (2025-07-17), so
# its whole-tree "root" diff never enters a reported window.

# --- Declared graph, actual graph, public surface, giant sampling, ISI draw ---
python3.13 scripts/liferay_graph.py
# -> data/raw/liferay/graph.json, sampling.json, isi_candidates.json (seed 20261118)
# Spot verification (scan-verified tier): 6 seeded random edges checked against
# their declaring build.gradle line, plus a negative control showing the
# instrument is not vacuous (1,889 edges would be violations if only project()
# lines counted as declared; 43 edges rest on .iml entries of Ant-built bundles).
python3.13 - <<'PY'
import json, random
g = json.load(open('data/raw/liferay/graph.json'))
r = random.Random(20261118)
for k in r.sample(sorted(g['edge_sites']), 6):
    print(k, g['edge_sites'][k], g['declared_edges'].get(k))
print(sum(1 for k in g['edge_sites'] if not any(x.startswith('gradle-project') for x in g['declared_edges'].get(k, []))))
print(sum(1 for k in g['edge_sites'] if g['declared_edges'].get(k) == ['iml-module']))
PY
# Enforcement evidence: compile classpath is non-transitive for bundle projects
sed -n 2205,2215p workdir/liferay/modules/sdk/gradle-plugins-defaults/src/main/java/com/liferay/gradle/plugins/defaults/LiferayOSGiDefaultsPlugin.java

# --- Runtime-coupling channels (counted, never merged into edges) -------------
python3.13 scripts/liferay_channels.py > data/raw/liferay/channels.json

# --- CCI (Amendment 2 pattern + audited service account liferay-release) ------
git -C workdir/liferay log --no-merges --since=2025-07-17 --format='%an <%ae>' | sort | uniq -c | sort -rn | head -25
git -C workdir/liferay log --no-merges --author='eng-release-team' --oneline | wc -l   # 28 ("Update Translations")
P='\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|liferay-release|eng-release-team'
python3.13 scripts/git_cci.py --repo workdir/liferay --map data/module-maps/liferay.json \
  --pin-date 2026-07-17 --exclude-authors "$P" > data/raw/liferay/cci.json          # headline
python3.13 scripts/git_cci.py --repo workdir/liferay --map data/module-maps/liferay.json \
  --pin-date 2026-07-17 --exclude-authors "$P" --apply-excludes > data/raw/liferay/cci_apply_excludes.json   # sensitivity
# Sensitivity: release-tooling commits identified by SUBJECT under the
# integrator's identity ("artifact:ignore <bundle>", source-formatter "SF").
git -C workdir/liferay log --no-merges --author='brian.chan' --format='%s' | sed -E 's/^LP[DS]-[0-9]+ ?//' | cut -c1-25 | sort | uniq -c | sort -rn | head -8
python3.13 - <<'PY' > data/raw/liferay/cci_releng_sensitivity.json
import json, re, subprocess, sys
sys.path.insert(0, "scripts")
from git_cci import match_module
mm = json.load(open("data/module-maps/liferay.json"))
bot = re.compile(r"\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|liferay-release|eng-release-team", re.I)
releng = re.compile(r"^(LP[DS]-\d+ )?(artifact:\w+|(auto )?SF\b)", re.I)
p = subprocess.Popen(["git", "log", "--name-only", "--no-renames", "--no-merges",
                      "--pretty=format:@%H|%cI|%an|%ae|%s"], cwd="workdir/liferay",
                     stdout=subprocess.PIPE, text=True, errors="replace")
commits, cur = [], None
for line in p.stdout:
    line = line.rstrip("\n")
    if line.startswith("@"):
        sha, date, an, ae, subj = line[1:].split("|", 4)
        cur = (date, subj, set(), an + "|" + ae)
        commits.append(cur)
    elif line.strip():
        m = match_module(line.strip(), mm["modules"])
        if m:
            cur[2].add(m)
commits = [c for c in commits if not bot.search(c[3])]
dropped = [c for c in commits if releng.search(c[1])]
q = [c for c in commits if c[2] and not releng.search(c[1])]
cut = "2025-07-17"
def cci(w):
    span = [len(c[2]) for c in w]
    return {"commits_counted": len(w), "multi_module": sum(s >= 2 for s in span),
            "cci": round(sum(s >= 2 for s in span) / len(w), 4),
            "mean_span": round(sum(span) / len(w), 3)}
print(json.dumps({"repo": "liferay/liferay-portal", "url": "https://github.com/liferay/liferay-portal.git",
  "sha": "95cae24eab26962f806ee68250fc9379e76b2a3e", "clone_date": "2026-07-17",
  "subject_pattern_dropped": releng.pattern, "releng_commits_dropped": len(dropped),
  "releng_dropped_by_kind": {"artifact": sum("artifact:" in c[1] for c in dropped),
                             "sf": sum("artifact:" not in c[1] for c in dropped)},
  "n50": cci(q[:50]), "n200": cci(q[:200]),
  "months12": cci([c for c in q if c[0][:10] >= cut])}, indent=1))
PY

# --- Contract stability (two latest quarterly release tags at or before pin) --
TMP="$(mktemp -d)"
git -C workdir/liferay ls-remote --tags origin | grep -v '\^{}' | awk '{print $2}' | sed 's#refs/tags/##' > "$TMP/tags.txt"
grep -E '^20[0-9]{2}\.q' "$TMP/tags.txt"   # 2026.q1.0 2026.q2.0 2026.q3.0 (q3 postdates the pin)
git -C workdir/liferay -c gc.auto=0 fetch --depth 1 --filter=blob:none --no-tags origin \
  refs/tags/2026.q1.0:refs/tags/2026.q1.0 refs/tags/2026.q2.0:refs/tags/2026.q2.0
git -C workdir/liferay rev-list --count HEAD   # still 82520 (tags sit on release branches, not ancestors of HEAD)
for t in 2026.q1.0 2026.q2.0; do
  git -C workdir/liferay ls-tree -r $t | grep -E '(/bnd\.bnd|/packageinfo)$' \
    | grep -E '	(modules/(apps|core|dxp|util)/|portal-kernel/|portal-impl/|util-)' | awk '{print $3}'
done | sort -u > "$TMP/blobs.txt"
git -C workdir/liferay -c gc.auto=0 -c fetch.negotiationAlgorithm=noop fetch origin --no-tags \
  --no-write-fetch-head --recurse-submodules=no --filter=blob:none --stdin < "$TMP/blobs.txt"
python3.13 scripts/liferay_contract_stability.py > data/raw/liferay/contract_stability.json

# --- Study A evidence reads -> data/raw/liferay/adoption.json -----------------
wc -l workdir/liferay/.github/CODEOWNERS; grep -c "@liferay" workdir/liferay/.github/CODEOWNERS
git -C workdir/liferay ls-files | grep -c '/service\.xml$'      # 146
git -C workdir/liferay ls-files | grep -c 'packageinfo$'         # 2975
git -C workdir/liferay ls-files | grep -Ec '/upgrade/registry/[A-Za-z]*UpgradeStepRegistrator\.java$'   # 224
grep -rn "Liferay-Require-SchemaVersion" --include=bnd.bnd workdir/liferay/modules | wc -l   # 123
grep -n "relevant.engine.enabled\|modules-compile-rule\|modules-semantic-versioning-rule" workdir/liferay/test.properties
grep -rlE "class \w*(Saga|Outbox|Compensat)\w*" --include='*.java' workdir/liferay/modules/apps workdir/liferay/modules/dxp workdir/liferay/portal-kernel/src workdir/liferay/portal-impl/src | head
grep -rn "opentelemetry\|micrometer\|prometheus" --include=build.gradle workdir/liferay/modules/apps workdir/liferay/modules/dxp | head -5
grep -n "amespace" workdir/liferay/portal-kernel/src/com/liferay/portal/kernel/monitoring/DataSample.java

# --- ISI: 20 seeded sites (isi_candidates.json) classified with the rulebook
# decision tree incl. the Section 4 utility convention; LLM first pass, logged
# per site in data/raw/liferay/isi-sample.md (verified_share 0.0).

# --- Assemble the record of superset -----------------------------------------
python3.13 scripts/liferay_metrics.py   # -> data/raw/liferay/metrics.json + summary.json (protocol summary)
