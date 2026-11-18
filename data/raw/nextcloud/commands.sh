#!/usr/bin/env bash
# nextcloud/server — SCREENING (Phase 2) commands, in execution order.
# Clone URL: https://github.com/nextcloud/server.git
# Pinned SHA: 89adeb73423b48d82bca13830b4eca567f75cf3d
# Clone date: 2026-07-17
# Run from the lab root. Blind screening: no Study B metrics computed.
# Tools: git 2.50.1 (Apple Git-155), cloc 2.10, python3 (json summarization only).

# 1. Clone (full history, no old blobs: gates + merge convention need history)
git clone --filter=blob:none https://github.com/nextcloud/server.git workdir/nextcloud

cd workdir/nextcloud

# 2. Pin + history-depth gate (>= 2 years)
git rev-parse HEAD                              # 89adeb73423b48d82bca13830b4eca567f75cf3d
git log --reverse --format=%ci | head -1        # 2010-03-10 -> ~16.4 years
git log -1 --format=%ci                         # 2026-07-18 00:23 UTC

# 3. Bot / service-account audit (Amendment 2) then activity gate (>= 200)
git log --no-merges --since="2024-07-17" --format='%an <%ae>' | sort | uniq -c | sort -rn | head -25
git log --no-merges --since="2024-07-17" --format='%an <%ae>' | sort -u \
  | grep -iE 'bot|command|transifex|automat|action|ci@|noreply@nextcloud'
# per-repo service accounts found: nextcloud-command@users.noreply.github.com (CI compile),
# bot@nextcloud.com (translation sync); copilot-swe-agent[bot] caught by standard pattern
git log --no-merges --since="2024-07-17" --format='%an <%ae>' \
  | grep -vE '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|nextcloud-command|Nextcloud bot' \
  | wc -l                                       # 6735

# 4. Merge convention
git log --merges --since="2024-07-17" --oneline | wc -l          # 4545
git log --no-merges --since="2024-07-17" --oneline | wc -l       # 8989
git log --no-merges --since="2026-01-17" --format='%s' | grep -cE '\(#[0-9]+\)$'  # 0
git log --merges --since="2026-01-17" --format='%s' | head -5    # "Merge pull request #NNNNN ..."
# -> merge-commit convention

# 5. Monolith criterion evidence
ls                                # single deployable: index.php/remote.php/public.php/occ/cron.php,
                                  # one root composer.json; apps loaded in-process (lib/, OC\App)

# 6. Ground truth: apps/*/appinfo/info.xml (module identity) + dependency completeness
for a in apps/*/; do [ -f "$a/appinfo/info.xml" ] || echo "MISSING: $a"; done   # none missing
ls apps/*/appinfo/info.xml | wc -l                                             # 32
grep -l "<dependencies>" apps/*/appinfo/info.xml | wc -l                       # 32
grep -h "<dependencies>" -A15 apps/*/appinfo/info.xml \
  | grep -oE '<(php|nextcloud|lib|owncloud|database|command|backend)[^>]*' | sort | uniq -c
# -> 32x <nextcloud min/max-version>, 2x <lib>, 34x <command>; platform constraints only
grep -rE '<(app|depends)' apps/*/appinfo/info.xml                              # empty: no app-to-app edges

# 7. LOC (canonical exclusion list; cloc --fullpath --not-match-d)
# loc_total: repo-wide minus vendored/generated
cloc --json --quiet --fullpath \
  --not-match-d='(^|/)(3rdparty|dist|vendor-bin|node_modules|\.git)(/|$)|apps/[^/]+/composer' \
  . > ../../data/raw/nextcloud/cloc_total.json
# SUM code = 1284927
# loc_application: additionally exclude tests/l10n/fixtures/build/contribute/apps/testing;
# source languages only (PHP, JavaScript, TypeScript, Vuejs Component, SCSS, CSS, HTML, Bourne Shell)
cloc --json --quiet --fullpath \
  --not-match-d='(^|/)(3rdparty|dist|vendor-bin|node_modules|\.git|tests|__tests__|__mocks__|cypress|l10n|fixtures|vendor|build|contribute)(/|$)|apps/[^/]+/composer|apps/testing' \
  . > ../../data/raw/nextcloud/cloc_app.json
# source-language sum = 352663 (PHP 269680, Vue 48232, TS 23880, JS 5080, SCSS 4694, sh 600, CSS 472, HTML 25)
# apps/testing alone (excluded as test scaffolding): 1649

# 8. Module map viability + coverage (mapped source files, same exclusions)
find apps -type f \( -name '*.php' -o -name '*.js' -o -name '*.ts' -o -name '*.vue' -o -name '*.scss' -o -name '*.css' \) \
  | grep -vE '(^|/)(tests|__tests__|__mocks__|cypress|l10n|fixtures)(/|$)' \
  | grep -v 'apps/[^/]*/composer' | wc -l        # 2378 (incl. apps/testing: 31 -> named modules 2347)
find lib core ocs themes -type f \( -name '*.php' -o -name '*.js' -o -name '*.ts' -o -name '*.vue' -o -name '*.scss' -o -name '*.css' \) \
  | grep -vE '(^|/)(tests|__tests__|__mocks__|cypress|l10n|fixtures|vendor)(/|$)' | wc -l   # 2539
find . -maxdepth 1 -type f -name '*.php' | wc -l # 8 (root entry points)
# coverage = 2347 / (2347 + 2547) = 0.4796

# 9. Boundary enforcement evidence
ls .github/workflows                             # no deptrac/boundary job
grep -l psalm .github/workflows/*.yml            # autocheckers.yml, static-code-analysis.yml
head -40 psalm-ocp.xml                           # OCP public-surface annotation checker (not reference enforcement)
cat autotest-checkers.sh                         # autoloader/translation/htaccess/files checkers only

# =====================================================================================
# HELD-OUT REPLICATION (extension E1), full evaluation, 2026-11-18. Run from the lab root.
# nextcloud/server  https://github.com/nextcloud/server.git
# Pinned SHA 89adeb73423b48d82bca13830b4eca567f75cf3d, clone date 2026-07-17.
# Frozen map data/module-maps/nextcloud.{md,json} consumed unchanged (31 apps + residual core).
# Tools: git 2.50.1, python3.13 3.13.0, tree-sitter 0.26.1 + tree-sitter-language-pack 1.25.2,
# cloc 2.10. The screening commands above this line are unchanged.
# =====================================================================================

# 10. Verify the pin
git -C workdir/nextcloud rev-parse HEAD            # 89adeb73423b48d82bca13830b4eca567f75cf3d

# 11. LOC: screening values reused (same SHA). The stored cloc_total.json sums to 1,942,598
#     and disagrees with the screening record; the documented command was re-run and
#     reproduces loc_total 1,284,927 (language breakdown taken from the re-run).
(cd workdir/nextcloud && cloc --json --quiet --fullpath \
  --not-match-d='(^|/)(3rdparty|dist|vendor-bin|node_modules|\.git)(/|$)|apps/[^/]+/composer' \
  . ) > data/raw/nextcloud/cloc_total_recheck.json

# 12. Actual graph, graph health, public surface, channels, ISI draw (seed 20261118)
#     -> data/raw/nextcloud/{graph.json,cross_sites.csv,isi_candidates.json}
python3.13 scripts/nextcloud_graph.py
# 3937 PHP files, 0 parse errors, 21510 cross-module sites, 97 edges (48 named-only),
# 1 cycle of 20 modules, median fan-in/out 2/2, instability mean 0.6665, Newman Q 0.1406
# (named-only 0.7846), dependency attraction 0.9688, API boundary ratio 0.9127,
# complexity concentration 13.4511, god modules core/dav/files/files_sharing.
# No declared graph (screening): violations, violation_rate, declared_unused_edges,
# edges_declared, guarded_violations = n/c no-declared-graph.

# 13. Edge spot-verification (12 random edges with <= 3 sites, seed 1, plus 6 core->app edges):
#     first site of each read by hand; all 18 are real use statements.
python3.13 - <<'EOF'
import csv, random, collections
bp = collections.defaultdict(list)
for r in csv.DictReader(open("data/raw/nextcloud/cross_sites.csv")):
    bp[(r["src_module"], r["dst_module"])].append(r)
weak = sorted(p for p in bp if len(bp[p]) <= 3)
random.seed(1)
for p in random.sample(weak, 12) + [p for p in bp if p[0] == "core"][:6]:
    r = bp[p][0]; print(p, len(bp[p]), r["file"], r["line"], r["kind"], r["target"])
EOF

# 14. CCI (Amendment 2 pattern + screening service accounts nextcloud-command, bot@nextcloud.com).
#     cci_map.json is derived mechanically from the frozen map: test globs re-admitted
#     (module-owned tests count as module files), generated/vendored excludes kept, lockfiles added.
python3.13 - <<'EOF'
import json
mm = json.load(open('data/module-maps/nextcloud.json'))
readmit = {"tests/**", "__tests__/**", "__mocks__/**", "cypress/**", "**/tests/**", "**/fixtures/**"}
out = {"derived_from": "data/module-maps/nextcloud.json (mechanical: test globs re-admitted so module-owned tests count as module files; generated/vendored excludes kept)",
       "repo": mm["repo"], "url": mm["url"], "sha": mm["sha"], "clone_date": mm["clone_date"],
       "modules": mm["modules"],
       "exclude": [g for g in mm["exclude"] if g not in readmit] + ["**/composer.lock", "**/package-lock.json"]}
json.dump(out, open('data/raw/nextcloud/cci_map.json', 'w'), indent=2)
EOF
GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.commitGraph GIT_CONFIG_VALUE_0=false \
python3.13 scripts/git_cci.py --repo workdir/nextcloud --map data/raw/nextcloud/cci_map.json \
  --pin-date 2026-07-18 --apply-excludes \
  --exclude-authors '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|nextcloud-command|bot@nextcloud\.com' \
  > data/raw/nextcloud/cci.json
# n50 0.16 (50), n200 0.11 (200), months12 0.1308 (2775), all history 0.1036 (41825);
# 6756 bot commits excluded; PR linkage share 0.0 -> per-PR n/c no-pr-linkage (merge-commit convention)

# 15. Contract stability: OCP class files (lib/public) between the two latest minor lines
#     tagged on or before the pinned commit (v33.0.0 -> v34.0.0); tree listings only, no blobs.
python3.13 - <<'EOF'
import subprocess, json, re
R = "workdir/nextcloud"
git = lambda *a: subprocess.run(["git", "-C", R, *a], capture_output=True, text=True, check=True).stdout
pin = git("log", "-1", "--format=%cI").strip()
tags = []
for line in git("for-each-ref", "--format=%(refname:short) %(creatordate:iso-strict)", "refs/tags").splitlines():
    t, d = line.split()
    m = re.fullmatch(r"v(\d+)\.(\d+)\.(\d+)", t)          # prereleases (rc/beta) and scoped tags skipped
    if m and d[:10] <= pin[:10]:
        tags.append((tuple(map(int, m.groups())), t, d))
minors = {}
for v, t, d in sorted(tags):
    minors.setdefault(v[:2], (v, t, d))                    # first (x.y.0) release of each minor line
(prev, cur) = sorted(minors.values())[-2:]
ls = lambda tag: {f for f in git("ls-tree", "-r", "--name-only", tag, "--", "lib/public").splitlines() if f.endswith(".php")}
a, b = ls(prev[1]), ls(cur[1])
out = {"repo": "nextcloud/server", "url": "https://github.com/nextcloud/server.git", "sha": git("rev-parse", "HEAD").strip(), "clone_date": "2026-07-17",
       "rule": "two latest repo-global semver minor lines with a tag dated on or before the pinned commit; prereleases skipped; first release of each line compared",
       "surface": "OCP public namespace: PSR-4 class files under lib/public (one class-like per file); file lists from git ls-tree, no blob fetch",
       "previous": prev[1], "current": cur[1], "previous_surface": len(a), "retained": len(a & b), "removed": sorted(a - b), "added": len(b - a),
       "contract_stability": round(len(a & b) / len(a), 4)}
json.dump(out, open("data/raw/nextcloud/contract_stability.json", "w"), indent=1)
EOF
# 1023 of 1029 retained -> 0.9942

# 16. Study A adoption evidence -> data/raw/nextcloud/adoption.json
cd workdir/nextcloud
wc -l .github/CODEOWNERS                                               # 111
grep -cE '^/apps/[a-z_0-9]+' .github/CODEOWNERS                        # 41 rules
grep -E '^/apps/' .github/CODEOWNERS | awk '{print $1}' | cut -d/ -f3 | sort -u | wc -l   # 28 apps
ls build/psalm-baseline*.xml psalm*.xml; grep -c "<file " build/psalm-baseline.xml        # 473, one global baseline
ls -d apps/*/lib/Migration | wc -l; ls core/Migrations | wc -l         # 21 apps; 94
grep -ln "paths-filter" .github/workflows/*.yml | wc -l                # 34
grep -n "psalm\|continue-on-error\|name:" .github/workflows/static-code-analysis.yml
grep -rliE "opentelemetry|prometheus|statsd|openmetrics" --include='*.php' lib core apps | grep -v /tests/
grep -rn "openmetrics" apps/*/appinfo/info.xml                         # comments, files_sharing
grep -rliE "saga|compensat|outbox" --include='*.php' lib core apps | grep -v "/tests/\|l10n\|composer/"   # CalDAV outbox only
grep -rnE "schemaVersion|SCHEMA_VERSION|event_version|EventVersion|payloadVersion" --include='*.php' lib core apps | grep -v /tests/   # none
cd ../..

# 17. Channel count cross-checks (grep, line-based; the recorded counts are the syntax-tree ones)
(cd workdir/nextcloud && grep -rnE "(addListener|addServiceListener|registerEventListener)\(" --include='*.php' apps lib core | grep -v /tests/ | grep -v "function " | wc -l)   # 342 vs 363 tree
(cd workdir/nextcloud && grep -rnE "Server::get\(" --include='*.php' apps lib core ocs *.php | grep -v /tests/ | wc -l)                                                          # 1615 vs 1627 tree

# 18. ISI: the 20 sites drawn in step 12 (two-stage weighted, seed 20261118) classified with the
#     decision tree of analysis/ISI_Classification_Rulebook.md (Section 4 utility convention);
#     LLM first pass, verified_share 0.0 -> data/raw/nextcloud/isi-sample.md (19 contract, 1 functional; 0.95)

# 19. metrics.json assembled from graph.json, cci.json, contract_stability.json, the screening
#     record, and the ISI classification -> data/raw/nextcloud/metrics.json
