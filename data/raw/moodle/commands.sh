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
