#!/usr/bin/env bash
# Repo: wagtail/wagtail
# Clone URL: https://github.com/wagtail/wagtail.git
# Pinned SHA: af68909d2ee1408c1035ac028e7d552d51a605fd
# Clone date: 2026-07-17
# Phase: SCREENING (Phase 2; fresh clone, Phase 0 pilot outputs discarded).
# Blind rule honored: no dependency graph, no CCI values, no ISI computed.
# Execute from the lab root. Tools: git 2.x, cloc 2.10, python3 (stdlib).

# --- Clone and pin ---
git clone --filter=blob:none https://github.com/wagtail/wagtail.git workdir/wagtail
git -C workdir/wagtail rev-parse HEAD                     # af68909d2ee1408c1035ac028e7d552d51a605fd
git -C workdir/wagtail log -1 --format='%ci'              # 2026-07-14 (HEAD date)
git -C workdir/wagtail log --reverse --format='%ci' | head -1   # 2014-01-22 -> history 12.5y (gate a PASS)

# --- Activity gate (b): non-merge commits in 24 months, bots excluded (Amendment 2) ---
git -C workdir/wagtail log --no-merges --since="24 months ago" --oneline | wc -l   # 2574 raw
git -C workdir/wagtail log --no-merges --since="24 months ago" --format='%an <%ae>' | sort -u \
  | grep -iE 'bot|renovate|dependabot|actions'            # audit: dependabot[bot], renovate[bot], GitHub Gamification Bot <bot@github.com>
git -C workdir/wagtail log --no-merges --since="24 months ago" \
  --perl-regexp --author='^(?!.*(\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|bot@github\.com)).*$' \
  --oneline | wc -l                                       # 2522 bot-excluded (gate b PASS)

# --- Merge convention ---
git -C workdir/wagtail log --since="24 months ago" --oneline --merges | wc -l          # 1 merge commit
git -C workdir/wagtail log --no-merges --since="24 months ago" --pretty='%s' | grep -cE '\(#[0-9]+\)$'   # 312 of 2574 squash-suffixed
# -> classified: rebase (merge commits absent; only 12% of subjects carry (#NNNN))

# --- Monolith gate (c): judgment evidence ---
ls workdir/wagtail/setup.py workdir/wagtail/pyproject.toml         # single Python distribution
grep -n "INSTALLED_APPS" -A 20 workdir/wagtail/wagtail/project_template/project_name/settings/base.py
# all wagtail.* apps composed into ONE Django process; no service decomposition (gate c PASS, judgment logged in screening JSON)

# --- Size gate (d): canonical cloc invocations ---
cloc --json --quiet --fullpath --not-match-d='(^|/)(\.git|node_modules)(/|$)' \
  workdir/wagtail > data/raw/wagtail/cloc_total.json      # SUM.code = 522697 (loc_total)
cloc --json --quiet --fullpath \
  --not-match-d='(^|/)(\.git|node_modules|docs|locale|migrations|fixtures|test|tests|project_template)(/|$)' \
  --not-match-f='(\.test\.(js|ts|tsx)$|\.stories\.(js|ts|tsx)$|^test_|_test\.py$)' \
  workdir/wagtail > data/raw/wagtail/cloc_app.json
# loc_application = Python+JavaScript+TypeScript+HTML+SCSS+CSS = 107228 (gate d PASS)
# NOTE: 'locale' dirs (gettext) excluded; 'locales' (the wagtail.locales app) kept.
python3 -c "
import json
a=json.load(open('data/raw/wagtail/cloc_app.json'))
src=['Python','JavaScript','TypeScript','HTML','SCSS','CSS']
print(sum(a[l]['code'] for l in src if l in a))"          # 107228

# --- Module-map gate (e): boundary artifact + coverage ---
find workdir/wagtail/wagtail -name apps.py -not -path '*/test/*' -not -path '*/tests/*' | sort
# 22 named app modules frozen in data/module-maps/wagtail.{md,json}; residual=shared (wagtail/utils)
python3 - <<'EOF'
import os
named_sub=["admin","api","documents","embeds","images","locales","search","sites","snippets","users",
 "contrib/forms","contrib/frontend_cache","contrib/redirects","contrib/routable_page","contrib/search_promotions",
 "contrib/settings","contrib/simple_translation","contrib/sitemaps","contrib/styleguide","contrib/table_block",
 "contrib/typed_table_block"]
excl=("wagtail/test/","wagtail/tests/","wagtail/project_template/","wagtail/contrib/legacy/")
def skip(p):
    b=os.path.basename(p)
    return any(p.startswith("workdir/wagtail/"+e) for e in excl) or "/locale/" in p \
        or "/migrations/" in p or "/tests/" in p or b.startswith("test_") or b=="tests.py"
named=shared=core=0
for root,dirs,files in os.walk("workdir/wagtail/wagtail"):
    dirs[:]=[d for d in dirs if d!="__pycache__"]
    for f in files:
        if not f.endswith(".py"): continue
        p=os.path.join(root,f).replace(os.sep,"/")
        if skip(p): continue
        rest=p[len("workdir/wagtail/wagtail/"):]
        if any(rest.startswith(s+"/") for s in named_sub): named+=1
        elif rest.startswith("utils/"): shared+=1
        else: core+=1
tot_named=named+core
print("named:",tot_named,"residual:",shared,"coverage:",round(tot_named/(tot_named+shared),4))
EOF
# named: 589  residual: 15  coverage: 0.9752 (gate e PASS: 22 named >= 3)

# --- Study A stratification facts ---
ls workdir/wagtail/.importlinter 2>/dev/null; grep -in "import.linter\|import_linter" \
  workdir/wagtail/pyproject.toml workdir/wagtail/setup.py workdir/wagtail/tox.ini \
  workdir/wagtail/ruff.toml workdir/wagtail/Makefile 2>/dev/null   # none found
ls workdir/wagtail/.github/workflows                               # codeql-analysis.yml latest-deps.yml test.yml zizmor.yml
# boundary_decl=manifest (Django AppConfig, identity only); boundary_enforcement=none; ci_blocking=null
