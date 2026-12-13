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

# ============================================================================
# Phase 3: FULL EVALUATION (2026-07-18). Execute from lab root.
# Tools: python3.13 3.13.0 + grimp 3.15 + networkx 3.6.1, git 2.50.1,
# ripgrep 14.1.1, cloc 2.10 (LOC reused from the screening section above:
# same SHA, canonical invocations; loc_total=522697, loc_application=107228).
# ============================================================================

# --- 1. Actual graph (grimp, tool-resolved) + graph metrics + surface proxy ---
# Map consumed directly from data/module-maps/wagtail.json; precedence rule in the
# script header: exclude globs first, then LONGEST matching module/residual glob
# (core's 'wagtail/*.py' fnmatch catch-all must not steal specific-module or
# residual files). Emits graph.json + graph_sites.json (ISI site frame).
python3.13 scripts/wagtail_graph.py workdir/wagtail data/module-maps/wagtail.json data/raw/wagtail/graph.json
# -> named module edges: 61; cycles: 1 (largest 10); Q=0.3521; attraction=0.9091;
#    cross-module import sites: 685 (643 non-residual, ISI-eligible)

# --- 2. CCI (Amendment 2 bots + per-repo service account bot@github.com) ---
# git_cci.py amendment (2026-07-18, this repo, logged in scripts/ENVIRONMENT.md):
# opt-in --apply-excludes skips paths matching the map's 'exclude' globs before
# module matching; default behavior unchanged for all prior runs.
# cci_map.json is derived MECHANICALLY from the canonical map (transformations per
# the frozen map's own cci notes):
#   (1) module order: 21 specific modules first, core LAST (git_cci is first-match;
#       fnmatch '*' crosses '/', so 'wagtail/*.py' would otherwise swallow all);
#   (2) test files re-admitted (drop **/tests/**, **/tests.py, **/test_*.py,
#       wagtail/test/**, wagtail/tests/**, *.test.*, *.stories.* from excludes;
#       wagtail/test|tests fall to core, the owning root app);
#   (3) residual wagtail/utils/** added to excludes (not a designed module; keeps
#       the core catch-all from absorbing it).
python3.13 - <<'EOF'
import json
mm = json.load(open('data/module-maps/wagtail.json'))
readmit = {"**/tests/**","**/tests.py","**/test_*.py","wagtail/test/**","wagtail/tests/**",
           "**/*.test.js","**/*.test.ts","**/*.test.tsx",
           "**/*.stories.js","**/*.stories.ts","**/*.stories.tsx"}
exclude = [g for g in mm["exclude"] if g not in readmit] + mm["residual_globs"]
modules = {k: v for k, v in mm["modules"].items() if k != "core"}
modules["core"] = mm["modules"]["core"]  # last
out = {"derived_from": "data/module-maps/wagtail.json (mechanical; see commands.sh)",
       "repo": mm["repo"], "sha": mm["sha"], "modules": modules, "exclude": exclude}
json.dump(out, open('data/raw/wagtail/cci_map.json','w'), indent=2)
EOF
python3.13 scripts/git_cci.py --repo workdir/wagtail --map data/raw/wagtail/cci_map.json \
  --pin-date 2026-07-14 --apply-excludes \
  --exclude-authors '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|bot@github\.com' \
  > data/raw/wagtail/cci.json
# -> n50=0.20 (50 counted), n200=0.23, months12=0.2884 (475), all-history 0.1669
#    (10153); per-PR n/c no-pr-linkage (linkage share 0.10-0.155 < 50%);
#    bot commits excluded: 97

# --- 3. String-reference channels (counted, never merged into edges) ---
# Scope = graph scope: wagtail/** minus test/tests/test_*.py/tests.py,
# project_template, migrations, locale, fixtures, contrib/legacy.
cd workdir/wagtail
G='-g wagtail/** -g !wagtail/test/** -g !wagtail/tests/** -g !**/tests/** -g !**/tests.py -g !**/test_*.py -g !wagtail/project_template/** -g !**/migrations/** -g !**/locale/** -g !**/fixtures/** -g !wagtail/contrib/legacy/**'
rg -n ${G} -e 'hooks\.register\(' -e '@hooks\.register' --no-heading | wc -l   # 95
rg -n ${G} -e 'hooks\.get_hooks\(' --no-heading | wc -l                        # 58
rg -n ${G} -e '=\s*Signal\(' --no-heading | wc -l                              # 19
rg -n ${G} -e '\.connect\(' --no-heading | wc -l                               # 30
rg -n ${G} -e '@receiver' --no-heading | wc -l                                 # 6
rg -n ${G} -e "(ForeignKey|OneToOneField|ManyToManyField|ParentalKey)\(\s*[\"']" --no-heading | wc -l  # 0 (string FK)
rg -n ${G} -e 'apps\.get_model\(' --no-heading | wc -l                         # 19
rg -n ${G} -e 'resolve_model_string\(' --no-heading | wc -l                    # 17
rg -n ${G} -e 'WAGTAILIMAGES_IMAGE_MODEL|WAGTAILDOCS_DOCUMENT_MODEL|WAGTAIL_IMAGE_MODEL' --no-heading | wc -l  # 14
rg -n ${G} -e 'get_image_model\(|get_document_model\(|get_image_model_string\(|get_document_model_string\(' --no-heading | wc -l  # 72
rg -n ${G} -e 'import_string\(' --no-heading | wc -l                           # 14
rg -n ${G} -e '^register\(|\bregister\(.*Adapter' --no-heading | wc -l         # 23 (telepath)
# Pilot reconciliation (with-tests scope): hooks.register 126 (pilot said 134),
# signal patterns 109 (pilot said 89); canonical non-test counts above are the record.
# Guarded-edge audit: 14 'except ImportError' sites in scope, all wrapping OPTIONAL
# EXTERNAL deps; zero guard a cross-module wagtail import.
rg -n ${G} -e 'except ImportError' --no-heading | wc -l                        # 14
cd ../..

# --- 4. Contract stability (proxy; adapter delta: no Django export convention) ---
git -C workdir/wagtail worktree add ../wagtail-v7.3 v7.3
git -C workdir/wagtail worktree add ../wagtail-v7.4 v7.4
# Latest two repo-global semver MINOR tags at pin: v7.3, v7.4 (patch releases
# v7.x.y and rc prereleases skipped per protocol step 8).
# Surface = top-level public defined symbols (defs/classes/Name-assigns not '_')
# per (module, file, name) over named-module mapped files; same classifier
# precedence as scripts/wagtail_graph.py. Inline script (verbatim):
python3.13 - <<'EOF'
import ast, fnmatch, json, os
mm = json.load(open('data/module-maps/wagtail.json'))
def classify(path):
    for g in mm["exclude"]:
        if fnmatch.fnmatch(path, g): return None
    best, bl = None, -1
    cands = list(mm["modules"].items()) + [(mm["residual"], mm["residual_globs"])]
    for name, globs in cands:
        for g in globs:
            if fnmatch.fnmatch(path, g) and len(g) > bl:
                best, bl = name, len(g)
    return best
def surface(root):
    syms = set()
    for dp, dns, fns in os.walk(os.path.join(root, 'wagtail')):
        dns[:] = [d for d in dns if d != '__pycache__']
        for f in fns:
            if not f.endswith('.py'): continue
            p = os.path.relpath(os.path.join(dp, f), root).replace(os.sep, '/')
            mod = classify(p)
            if mod is None or mod == mm["residual"]: continue
            try: tree = ast.parse(open(os.path.join(dp, f), encoding='utf8').read())
            except SyntaxError: continue
            for node in tree.body:
                names = []
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    names = [node.name]
                elif isinstance(node, ast.Assign):
                    names = [t.id for t in node.targets if isinstance(t, ast.Name)]
                syms.update((mod, p, n) for n in names if not n.startswith('_'))
    return syms
prev = surface('workdir/wagtail-v7.3'); cur = surface('workdir/wagtail-v7.4')
ret = prev & cur
out = {"tags": ["v7.3","v7.4"], "prev_symbols": len(prev), "cur_symbols": len(cur),
       "retained": len(ret), "stability": round(len(ret)/len(prev), 4),
       "proxy": "top-level public defined-symbol surface (no Django export convention; adapter delta)"}
json.dump(out, open('data/raw/wagtail/contract_stability.json','w'), indent=2)
EOF
# -> stability = 1.0 (2017/2017 retained, 18 added)
git -C workdir/wagtail worktree remove ../wagtail-v7.3
git -C workdir/wagtail worktree remove ../wagtail-v7.4

# --- 5. ISI sample (protocol step 9, seed 20260718) ---
# Stage 1: pair drawn w.p. proportional to import-site weight; stage 2: uniform
# site within pair; site frame = data/raw/wagtail/graph_sites.json (non-residual,
# non-test by construction). Inline sampler (verbatim):
python3.13 - <<'EOF'
import json, random
from collections import defaultdict
sites = json.load(open('data/raw/wagtail/graph_sites.json'))
by_pair = defaultdict(list)
for s in sites: by_pair[s['pair']].append(s)
pairs = sorted(by_pair); weights = [len(by_pair[p]) for p in pairs]
rng = random.Random(20260718)
chosen, seen = [], set()
while len(chosen) < 20:
    p = rng.choices(pairs, weights=weights)[0]
    s = rng.choice(by_pair[p])
    key = (s['importer'], s['line'])
    if key in seen: continue
    seen.add(key); chosen.append(s)
json.dump(chosen, open('data/raw/wagtail/isi_sample_sites.json','w'), indent=2)
EOF
# -> 20 sites frozen in isi_sample_sites.json; classifications in isi-sample.md
#    (contract 4 / model 6 / functional 9 / intrusive 1; ISI = 0.20)

# --- 6. Study A adoption evidence (see data/raw/wagtail/adoption.json) ---
ls workdir/wagtail/.github/workflows                        # test/codeql/latest-deps/zizmor; no boundary job
grep -n "paths" -A3 workdir/wagtail/.github/workflows/test.yml | head   # only paths-ignore: docs/** -> whole-repo CI
grep -in "telemetry\|prometheus\|statsd\|sentry\|opentelemetry\|datadog" workdir/wagtail/pyproject.toml  # none
rg -in "saga|outbox|compensat" workdir/wagtail/wagtail/ -g '!**/tests/**' -g '!**/test_*.py' -g '!**/tests.py' -g '!**/locale/**'  # no app hits
ls workdir/wagtail/.github/CODEOWNERS workdir/wagtail/CODEOWNERS  # absent
grep -n "per-file-ignores" -A6 workdir/wagtail/ruff.toml    # test-scope relaxations only
ls -d workdir/wagtail/wagtail/*/migrations workdir/wagtail/wagtail/contrib/*/migrations | wc -l  # 11 per-app migration dirs
ls workdir/wagtail/wagtail/api                              # conf.py v2 v3 (versioned API surfaces)
grep -n "semgrep" -A8 workdir/wagtail/.pre-commit-config.yaml; head -20 workdir/wagtail/.semgrep.yml  # translation-string rules, not boundaries

# --- smell study eligibility gate (2026-12-05) ---
# G-3 table ownership and G-4 application shell (analysis/SMELL-RULEBOOKS.md, Part 1).
# Structure only; the clone is read, never changed. python3.13, stdlib only.
git -C workdir/wagtail rev-parse HEAD   # -> af68909d2ee1408c1035ac028e7d552d51a605fd (equals the sha in data/repos.csv)
git -C workdir/wagtail status --porcelain --untracked-files=no   # -> empty
python3.13 scripts/smells_gate_python.py --selftest
python3.13 scripts/smells_gate_python.py wagtail   # -> data/raw/wagtail/smells/gate.json

# --- smell study gate G-6, prospective-test preconditions (2026-12-05) ---
python3.13 scripts/smells_gate.py history wagtail
# rerun 2026-12-05 after Amendments 1 to 4 of analysis/SMELL-RULEBOOKS.md: same gate and history commands as above

# rerun 2026-12-06 after Amendments 5 and 6 (analysis/SMELL-RULEBOOKS.md): same gate commands as above; output unchanged unless the amendment text says otherwise

# rerun 2026-12-07 under Amendment 8 (ownership chain)
python3.13 scripts/smells_gate_python.py wagtail
# 2026-12-07 frozen-based smell values (SC1, SC4, BE1, SC2), all corpus repositories in one run
# python3.13 scripts/smells_frozen.py

# rerun 2026-12-07 under Amendment 9 (ownership chain readings)
python3.13 scripts/smells_gate_python.py wagtail

# 2026-12-07 data-family extractor (I5)
python3.13 scripts/smells_data_django.py wagtail
# 2026-12-13 data-family rates from data.json and gate.json
# python3.13 scripts/smells_data.py data/raw/wagtail/smells data/raw/wagtail/graph.json
