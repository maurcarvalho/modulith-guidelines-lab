#!/usr/bin/env bash
# Repo: moodle/moodle
# Clone URL: https://github.com/moodle/moodle.git
# Pinned SHA: 23f47c2e4349231defd8cf56935558e41242ea8e
# Clone date: 2026-07-17
# Phase: SCREENING (Phase 2, blind: no Study B metrics)
# Execute from the lab root. Tools: git 2.x, cloc 2.10, python3 (stdlib only).
set -euo pipefail

# --- 1. Clone and pin -------------------------------------------------------
git clone --filter=blob:none https://github.com/moodle/moodle.git workdir/moodle
git -C workdir/moodle rev-parse HEAD                       # -> 23f47c2e4349231defd8cf56935558e41242ea8e
git -C workdir/moodle log -1 --format='%ci'                # -> 2026-07-14 (HEAD date)
git -C workdir/moodle log --reverse --format='%ci' | head -1   # -> 2001-11-22 (history_years ~ 24.6)

# --- 2. Activity gate + bot audit (Amendment 2) ------------------------------
cd workdir/moodle
git log --no-merges --since="24 months ago" --format='%an <%ae>' | sort | uniq -c | sort -rn | head -25
# service-account audit hit: "AMOS bot <amos@moodle.org>" (126 commits); standard pattern: zero hits
git log --no-merges --since="24 months ago" --oneline | wc -l                       # 4695
git log --no-merges --since="24 months ago" --format='%ae' | grep -civ 'amos@moodle.org'  # 4569 = commits24mo

# --- 3. Merge convention ------------------------------------------------------
git log --since="24 months ago" --oneline | wc -l          # 7421 total
git log --merges --since="24 months ago" --oneline | wc -l # 2726 merges -> merge-commit convention
git log --no-merges --since="24 months ago" --format='%s' | grep -cE '\(#[0-9]+\)$' || true  # 0 squash suffixes

# --- 4. Vendored-code list from Moodle's own thirdpartylibs.xml manifests -----
python3 << 'EOF'
import xml.etree.ElementTree as ET, os, glob, json
locs = []
for xmlf in glob.glob('**/thirdpartylibs.xml', recursive=True):
    base = os.path.dirname(xmlf)
    for lib in ET.parse(xmlf).getroot().findall('library'):
        loc = lib.findtext('location')
        if loc:
            locs.append(os.path.normpath(os.path.join(base, loc)))
json.dump(sorted(locs), open('../../data/raw/moodle/vendored.json', 'w'), indent=1)
print(len(locs), 'vendored locations')   # 124 (92 dirs, 32 files, 41039 files total)
EOF

# --- 5. LOC (list-file method; one canonical exclusion list) ------------------
python3 << 'EOF'
import json, subprocess, re
vend = json.load(open('../../data/raw/moodle/vendored.json'))
import os
vdirs = tuple(v + '/' for v in vend); vfiles = set(vend)
files = subprocess.run(['git', 'ls-files'], capture_output=True, text=True).stdout.splitlines()
total = [f for f in files if f not in vfiles and not f.startswith(vdirs)]
app_excl = re.compile(r'(^|/)(tests|test|fixtures)(/|$)|(^|/)lang/|/amd/build/|/yui/build/|(^|/)node_modules/|public/theme/[^/]+/style/')
app = [f for f in total if not app_excl.search(f)]
open('../../data/raw/moodle/files_total.txt', 'w').write('\n'.join(total))   # 21018 files
open('../../data/raw/moodle/files_app.txt', 'w').write('\n'.join(app))       # 13383 files
EOF
cloc --quiet --json --list-file=../../data/raw/moodle/files_total.txt > ../../data/raw/moodle/cloc_total.json
# SUM.code = 1942598 = loc_total (repo minus vendored)
cloc --quiet --json --list-file=../../data/raw/moodle/files_app.txt > ../../data/raw/moodle/cloc_app.json
# loc_application = sum of code languages only (PHP, JavaScript, CSS, Mustache, SCSS,
# TypeScript, HTML, XSLT, Bourne Shell, Perl) = 1047305
python3 -c "
import json
d = json.load(open('../../data/raw/moodle/cloc_app.json'))
langs = ['PHP','JavaScript','CSS','Mustache','SCSS','TypeScript','HTML','XSLT','Bourne Shell','Perl']
print(sum(d[k]['code'] for k in langs if k in d))"

# --- 6. Module map: mechanical census from lib/components.json ----------------
python3 << 'EOF'
import json, os
comp = json.load(open('lib/components.json'))     # 45 plugintypes, 80 subsystems (58 with dir)
plugins = {}
for ptype, pdir in comp['plugintypes'].items():
    if not os.path.isdir(pdir): continue
    for name in sorted(os.listdir(pdir)):
        d = os.path.join(pdir, name)
        if os.path.isfile(os.path.join(d, 'version.php')):
            plugins[f'{ptype}_{name}'] = d                    # 326 top-level plugins
for comp_name, d in list(plugins.items()):
    spf = os.path.join(d, 'db', 'subplugins.json')
    if not os.path.isfile(spf): continue
    sp = json.load(open(spf)); entries = {}
    if 'subplugintypes' in sp:
        for stype, rel in sp['subplugintypes'].items(): entries[stype] = os.path.join(d, rel)
    elif 'plugintypes' in sp:
        for stype, rel in sp['plugintypes'].items(): entries[stype] = os.path.join('public', rel)
    for stype, sdir in entries.items():
        if not os.path.isdir(sdir): continue
        for name in sorted(os.listdir(sdir)):
            sd = os.path.join(sdir, name)
            if os.path.isfile(os.path.join(sd, 'version.php')):
                plugins[f'{stype}_{name}'] = sd               # +84 subplugins = 410
subsystems = {f'core_{k}': v for k, v in comp['subsystems'].items() if v}   # 58
vend = json.load(open('../../data/raw/moodle/vendored.json'))
mm = {'modules': {}, 'exclude': [], 'residual': 'core'}
for k, v in sorted(subsystems.items()): mm['modules'][k] = [v + '/**']
for k, v in sorted(plugins.items()): mm['modules'][k] = [v + '/**']
mm['exclude'] = sorted(v + '/**' if os.path.isdir(v) else v for v in vend) + [
    '**/tests/**', '**/test/**', '**/fixtures/**', '**/lang/**',
    '**/amd/build/**', '**/yui/build/**', 'public/theme/boost/style/*.css',
    'public/theme/classic/style/*.css', 'node_modules/**']
json.dump(mm, open('../../data/module-maps/moodle.json', 'w'), indent=1)  # 468 named modules
# coverage on app-scope files, longest-prefix-wins
prefixes = sorted(((v + '/', k) for k, v in {**subsystems, **plugins}.items()), key=lambda x: -len(x[0]))
app = open('../../data/raw/moodle/files_app.txt').read().splitlines()
named = sum(1 for f in app if any(f.startswith(p) for p, _ in prefixes))
print('coverage', round(named / len(app), 4))    # 10625/13383 = 0.7939
EOF

# --- 7. Census reconciliation (zero missing check) -----------------------------
python3 << 'EOF'
import json, glob
mm = json.load(open('../../data/module-maps/moodle.json'))
vend = json.load(open('../../data/raw/moodle/vendored.json'))
vdirs = tuple(v + '/' for v in vend)
mapped = set(g[:-2] for gs in mm['modules'].values() for g in gs)
allvp = set(glob.glob('public/**/version.php', recursive=True)) - {'public/version.php'}
allvp = {v for v in allvp if '/tests/' not in v and '/fixtures/' not in v and not v.startswith(vdirs)}
missing = sorted(allvp - {d + 'version.php' for d in mapped})
print(len(allvp), 'genuine plugin units; missing from map:', missing)  # 410; []
EOF

# --- 8. Stratification facts ----------------------------------------------------
ls .github/workflows/                                        # push.yml = grunt + jest + phpunit; no boundary job
git ls-files | grep -iE 'deptrac|phpstan|psalm'              # only vendored composer/pcre PHPStan helpers
grep -rl --include=version.php 'plugin->dependencies' public/ | grep -v tests/ | grep -v google2-service | wc -l  # 33 plugins declare deps

# =============================================================================
# Phase: FULL EVALUATION, held-out replication (analysis/EXTENSION-PLAN.md E1)
# Repo: moodle/moodle   Clone URL: https://github.com/moodle/moodle.git
# Pinned SHA: 23f47c2e4349231defd8cf56935558e41242ea8e   Clone date: 2026-07-17
# Evaluation date: 2026-11-18. Execute from the lab root (the screening block
# above ends inside workdir/moodle: `cd ../..` first when replaying in one go).
# Tools: git 2.50.1, python3.13 3.13.0 (stdlib only). No PHP toolchain on the
# measurement host (php, composer, deptrac absent), so the graph is a Python
# token scan graded scan-verified. Frozen map consumed as is; never revised.
# =============================================================================
cd ../..
git -C workdir/moodle rev-parse HEAD      # 23f47c2e4349231defd8cf56935558e41242ea8e

# --- 9. Actual + declared graph, graph health, sampling, ISI frame -------------
python3.13 scripts/moodle_graph.py --selftest      # lexer/reference self-check
python3.13 scripts/moodle_graph.py workdir/moodle data/raw/moodle
# -> metrics_graph.json, graph.json, sites.json, sampled.json, isi_candidates.json
# asserts the map's exclude globs reproduce files_app.txt exactly (13,383 files);
# 8,942 PHP files scanned; 7,469 classes + 3,760 functions indexed (4 + 5
# ambiguous names dropped, 286 class aliases); 21,646 named->named sites.
# edges_actual 1884, edges_declared 127 (43 version.php + 84 subplugin-owner),
# violations 1778 (0.9437; transitive variant identical), declared_unused 21,
# guarded 15, SCCs 3 (75/3/2), median fan-in 0 / fan-out 3, instability 0.8808,
# attraction 0.9979 (core_privacy 467/468), newman_q 0.1406, complexity
# concentration 16.8532 (full map), seed 20261118 for sampling and ISI draw.
# Spot verification (scan-verified tier): 12 random edges (seed 7), one site
# each, read against the source line: 12/12 correct; the 20 ISI sites were read
# in context as well: 20/20 real references to the resolved target.
python3.13 - <<'PY'
import json, random
s = json.load(open('data/raw/moodle/sites.json'))['sites']
r = random.Random(7)
for k in r.sample(sorted(s), 12):
    f, l, kind, sym, t = r.choice(s[k])
    print(k, f, l, kind, sym, '=>', t, '|', open('workdir/moodle/' + f, errors='replace').read().split('\n')[l - 1].strip()[:150])
PY

# --- 10. Runtime-coupling channels (counted, never merged into edges) ----------
python3.13 scripts/moodle_channels.py workdir/moodle data/raw/moodle/channels.json

# --- 11. CCI (Amendment 2: standard bot pattern + AMOS bot service account) ----
# CCI-stage map derived MECHANICALLY from the frozen map: same 468 modules and
# globs, ordered longest-prefix-first (git_cci.py is first-match), residual core
# globs LAST; excludes = map excludes minus the three tests/fixtures globs
# (module-owned tests count for CCI).
python3.13 - <<'PY'
import json
mm = json.load(open('data/module-maps/moodle.json'))
mods = dict(sorted(mm['modules'].items(), key=lambda kv: -len(kv[1][0])))
mods['core'] = ['public/**', 'admin/**', 'scripts/**', 'lib/**', 'index.php', 'config-dist.php']
excl = [g for g in mm['exclude'] if g not in ('**/tests/**', '**/test/**', '**/fixtures/**')]
json.dump({"repo": "moodle/moodle", "url": "https://github.com/moodle/moodle.git",
           "sha": "23f47c2e4349231defd8cf56935558e41242ea8e", "clone_date": "2026-07-17",
           "derived_from": "data/module-maps/moodle.json (order and residual globs only; no module added, removed, or re-scoped)",
           "modules": mods, "exclude": excl, "residual": "core"},
          open('data/raw/moodle/cci_map.json', 'w'), indent=1)
PY
python3.13 scripts/git_cci.py --repo workdir/moodle --map data/raw/moodle/cci_map.json \
  --pin-date 2026-07-17 --apply-excludes \
  --exclude-authors '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|amos@moodle\.org|AMOS bot' \
  > data/raw/moodle/cci.json
# -> n50 0.36, n200 0.32, months12 0.2574 (1,958 commits); 1,226 bot commits
#    excluded; PR linkage 0.0 in every window => per_pr n/c no-pr-linkage.
# Path check for the 12-month window (tree moved under public/ on 2025-07-12,
# before the window): no pre-restructure module paths appear in the window.
git -C workdir/moodle log --since=2025-07-17 --no-merges --no-renames --name-only --pretty=format: \
  | grep -v '^$' | awk -F/ '{print ($1=="public"?"public":$1"/"$2)}' | sort | uniq -c | sort -rn | head -25

# --- 12. Contract stability (two latest minor tags: v5.1.0 vs v5.2.0) ----------
git -C workdir/moodle tag --sort=-v:refname | grep -E '^v[0-9]+\.[0-9]+\.[0-9]+$' | head -8
# patch releases (v5.2.1, v5.1.1-5) skipped per playbook tag rule. Sparse
# worktrees fetch only the 20 sampled module directories.
DIRS=$(python3.13 -c "
import json
s=json.load(open('data/raw/moodle/sampled.json'))['sampled']; m=json.load(open('data/module-maps/moodle.json'))['modules']
print(' '.join(m[x][0][:-3] for x in s))")
for T in v5.1.0 v5.2.0; do
  git -C workdir/moodle worktree add --no-checkout ../moodle-tag-$T $T
  git -C workdir/moodle-tag-$T sparse-checkout set --no-cone $(for d in $DIRS; do echo "/$d/"; done)
  git -C workdir/moodle-tag-$T checkout -q $T
done
python3.13 scripts/moodle_contract_stability.py workdir/moodle-tag-v5.1.0 workdir/moodle-tag-v5.2.0 \
  data/raw/moodle/sampled.json data/raw/moodle/contract_stability.json    # 923/955 = 0.9665
for T in v5.1.0 v5.2.0; do git -C workdir/moodle worktree remove --force ../moodle-tag-$T; done

# --- 13. Study A adoption evidence (data/raw/moodle/adoption.json) -------------
ls workdir/moodle/.github workdir/moodle/.github/workflows
git -C workdir/moodle ls-files | grep -iE 'codeowners' || true                 # none
git -C workdir/moodle grep -liE 'opentelemetry|prometheus|statsd' -- 'public/*.php' composer.json config-dist.php
git -C workdir/moodle grep -n -iE 'setAttribute|component' -- public/lib/classes/telemetry.php || true   # none
git -C workdir/moodle grep -liE '\bsaga\b|outbox|compensat' -- 'public/*.php' | grep -vE '/tests/|/lang/'
git -C workdir/moodle ls-files 'public/*db/install.xml' | grep -v tests | wc -l   # 83
git -C workdir/moodle ls-files 'public/*db/upgrade.php' | grep -v tests | wc -l   # 130
cat workdir/moodle/phpcs.xml.dist

# --- 14. ISI (seed 20261118, two-stage site-weighted; protocol step 9) ---------
# Candidates: data/raw/moodle/isi_candidates.json (step 9 above). Each site read
# in context and classified with the rulebook decision tree (Section 2) and the
# Section 4 utility convention -> data/raw/moodle/isi-sample.md:
# 14 contract / 5 model / 1 functional / 0 intrusive = ISI 0.70; verified_share 0.0.

# --- 15. Assemble metrics.json ---------------------------------------------------
python3.13 data/raw/moodle/assemble_metrics.py
