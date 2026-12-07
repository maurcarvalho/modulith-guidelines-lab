#!/usr/bin/env bash
# Repo: forem/forem
# Clone URL: https://github.com/forem/forem.git
# Pinned SHA: 37f7fa603dbf924ccdadc5862f4c46f4090ebf6e
# Clone date: 2026-07-17
# Phase: 2 SCREENING (blind rule: no Study B metrics computed)
# Execute from lab root. Tools: git 2.x, cloc 2.10, python3.
set -euo pipefail

# --- Clone (full history, no old blobs; CCI-capable for corpus subjects) ---
git clone --filter=blob:none https://github.com/forem/forem.git workdir/forem
cd workdir/forem
git rev-parse HEAD                      # -> 37f7fa603dbf924ccdadc5862f4c46f4090ebf6e

# --- Gate (a) history depth ---
git log --reverse --format=%ci | head -1   # -> 2018-02-28 (>= 2 years: PASS, ~8.4y)
git log -1 --format=%ci                    # -> 2026-07-17

# --- Gate (b) activity, Amendment 2 bot exclusion + service-account audit ---
git log --no-merges --since="2024-07-17" --format='%an' | sort | uniq -c | sort -rn | head -20
git log --format='%an' | grep -Ei '\[bot\]|dependabot|renovate|github-actions' | sort | uniq -c
# audit found per-repo service account: "Copilot" (21 commits in 24mo) -> excluded
git log --no-merges --since="2024-07-17" --format='%an' \
  | grep -vEi '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|^Copilot$' | wc -l
# -> 1287 (>= 200: PASS)

# --- Merge convention ---
git log --merges --since="2024-07-17" --oneline | wc -l          # -> 0
git log --no-merges -100 --format='%s' | grep -cE '\(#[0-9]+\)$' # -> 95 => squash

# --- Gate (c) monolith criterion ---
head -5 Procfile   # web: puma, sidekiq_worker: sidekiq -> single deployable Rails app: PASS

# --- Gate (d) LOC (cloc 2.10, --fullpath --not-match-d) ---
# loc_total: repo-wide minus vendored
cloc --json --quiet --fullpath --not-match-d '(^|/)(vendor|node_modules|\.git)(/|$)' .
# -> SUM code 434863
# loc_application: code languages (Ruby, JavaScript, JSX, ERB, SCSS, CSS, HTML) after
# excluding tests, e2e, public/static, docs, swagger, db, locales, logs, coverage
cloc --json --quiet --fullpath \
  --not-match-d '(^|/)(vendor|node_modules|\.git|spec|cypress|public|docs|swagger|log|coverage|db|config/locales)(/|$)' \
  --not-match-f '(_spec\.rb|\.test\.jsx?|\.stories\.jsx?)$' .
# -> Ruby 64254 + JavaScript 20856 + JSX 16819 + ERB 34514 + SCSS 20061 + CSS 649 + HTML 11
# -> loc_application = 157164 (>= 50k: PASS)

# --- Gate (e) module-map viability (domain-namespace rule, see data/module-maps/forem.md) ---
grep -i packwerk Gemfile || true   # -> no packwerk (no boundary tool; group C expected)
# enumerate namespaces appearing under >= 2 layer dirs:
for layer in models services controllers workers queries serializers policies liquid_tags decorators forms helpers views mailers; do
  for d in app/$layer/*/; do basename "$d"; done
done 2>/dev/null | grep -v concerns | sort | uniq -c | sort -rn
# -> 26 domain/feature namespaces qualify (rule in module map .md): PASS
# coverage: files in named modules / all mapped .rb+.erb in graph scope
total=$(find app lib -name '*.rb' -o -name '*.erb' | grep -v 'app/javascript\|app/assets\|lib/data_update_scripts' | wc -l)  # -> 1945
# per-module find over the 26 namespaces (see module map) -> 712 files
# coverage = 712/1945 = 0.366

# --- Stratification facts (Study A pointers only; screening scope) ---
ls .github/workflows/    # ci.yml (rspec jobs), pr.yml, cd.yml, ... no boundary-check job
# boundary_decl=none, boundary_enforcement=none, boundary_ci_blocking=null

# ============================================================================
# Phase: 3 FULL EVALUATION (2026-07-18)
# Repo: forem/forem @ 37f7fa603dbf924ccdadc5862f4c46f4090ebf6e (clone 2026-07-17)
# Tools: git 2.50.1, cloc 2.10, python3 3.9.4 (stdlib), ripgrep 14.1.1
# Execute from lab root.
# ============================================================================

git -C workdir/forem rev-parse HEAD   # -> 37f7fa603dbf924ccdadc5862f4c46f4090ebf6e (verified)

# --- LOC (canonical invocations re-run, raw JSON stored) ---
cloc --json --quiet --fullpath --not-match-d '(^|/)(vendor|node_modules|\.git)(/|$)' \
  workdir/forem > data/raw/forem/cloc_total.json          # SUM code 434863
cloc --json --quiet --fullpath \
  --not-match-d '(^|/)(vendor|node_modules|\.git|spec|cypress|public|docs|swagger|log|coverage|db|config/locales)(/|$)' \
  --not-match-f '(_spec\.rb|\.test\.jsx?|\.stories\.jsx?)$' \
  workdir/forem > data/raw/forem/cloc_app.json
# app languages Ruby+JS+JSX+ERB+SCSS+CSS+HTML -> 157164 (matches screening)

# --- Actual graph (constant-resolution scan; consumes frozen map JSON) ---
python3 scripts/forem_graph.py --repo workdir/forem --map data/module-maps/forem.json \
  --out data/raw/forem/graph.json --sites-out data/raw/forem/ref-sites.tsv
# -> 1945 files, 1155 defined constants, 84 module edges, 1 SCC of 24,
#    median fan 2/2, instability_mean 0.5329, newman_q 0.0593 (1396 nodes/3850 edges)
# spot verification (scan-verified grade): all <=2-site edges + 12 random sites:
python3 -c "import json;g=json.load(open('data/raw/forem/graph.json'));[print(e) for e in g['edges_actual'] if e['sites']<=2]"
python3 -c "
import random
lines=open('data/raw/forem/ref-sites.tsv').read().splitlines()
random.seed(42)
[print(l) for l in random.sample(lines,12)]"
grep -E '^(admin	events|admin	tags|admin	podcasts|core	tags|core	events|notifications	users|broadcasts	settings|comments	articles|admin	credits|discover	settings)	' data/raw/forem/ref-sites.tsv

# --- CCI (Amendment 2 bots + per-repo service accounts; spec mirrors added) ---
python3 - <<'PYEOF'
import json
mm=json.load(open('data/module-maps/forem.json'))
aug=dict(mm)
aug["modules"]={m:(gl+[f"spec/*/{m}/**"]) for m,gl in mm["modules"].items()}
aug["_note"]="CCI variant of the frozen map: adds spec/*/<module>/** mirrors per protocol step 7 (module-owned test files count as module files for CCI). Derived mechanically; not a map revision."
json.dump(aug,open('data/raw/forem/cci-map.json','w'),indent=1)
PYEOF
python3 scripts/git_cci.py --repo workdir/forem --map data/raw/forem/cci-map.json \
  --pin-date 2026-07-17 \
  --exclude-authors '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|depfu|copilot|exe-dev-github-integration' \
  > data/raw/forem/cci.json
# -> n50 0.34, n200 0.26, months12 0.2383 (298 commits), 3474 bot commits excluded
# per-PR sensitivity variant (squash => identity; groups window commits by (#NNNN)):
python3 - <<'PYEOF'
import json, re, subprocess, datetime, fnmatch
mm=json.load(open('data/raw/forem/cci-map.json')); modules=mm["modules"]
out=subprocess.run(["git","log","--name-only","--no-renames","--no-merges",
    "--pretty=format:@%H|%cI|%an|%ae|%s"],cwd="workdir/forem",
    capture_output=True,text=True,check=True).stdout
def match(rel):
    for name,globs in modules.items():
        for g in globs:
            if fnmatch.fnmatch(rel,g): return name
commits=[];cur=None
for line in out.splitlines():
    if line.startswith("@"):
        sha,date,an,ae,subj=line[1:].split("|",4)
        cur=(sha,date,subj,set(),an+"|"+ae); commits.append(cur)
    elif line.strip():
        m=match(line.strip())
        if m: cur[3].add(m)
bot=re.compile(r"\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|depfu|copilot|exe-dev-github-integration",re.I)
q=[c for c in commits if not bot.search(c[4]) and c[3]]
pr=re.compile(r"\(#(\d+)\)")
def per_pr(window):
    units={}; order=[]
    for c in window:
        m=pr.search(c[2]); key=("pr",m.group(1)) if m else ("sha",c[0])
        if key not in units: units[key]=set(); order.append(key)
        units[key]|=c[3]
    n=len(order); multi=sum(1 for k in order if len(units[k])>=2)
    return {"units":n,"multi":multi,"cci":round(multi/n,4)}
res={"n50":per_pr(q[:50]),"n200":per_pr(q[:200])}
res["months12"]=per_pr([c for c in q if datetime.date.fromisoformat(c[1][:10])>=datetime.date(2025,7,17)])
c=json.load(open('data/raw/forem/cci.json')); c["per_pr"]=res
c["per_pr"]["note"]="squash convention: PR grouping near-identity with per-commit windows"
json.dump(c,open('data/raw/forem/cci.json','w'),indent=2)
print(res)
PYEOF
# -> per_pr n50 0.34 (50 units, identical to per-commit)

# --- Contract stability: tag audit ---
git -C workdir/forem tag | tail -20   # 10 'stable.YYYYMMDD.N' tags, newest 2021 -> n/c no-release-tags

# --- Study A adoption evidence ---
grep -nEi "ddtrace|datadog|honeycomb|prometheus|statsd|yabeda|opentelemetry" workdir/forem/Gemfile
head -40 workdir/forem/.github/CODEOWNERS
sed -n 1,60p workdir/forem/.github/workflows/ci.yml
grep -nE "name:|paths|rubocop|eslint" workdir/forem/.github/workflows/pr.yml
ls workdir/forem/.rubocop.yml workdir/forem/.rubocop_todo.yml && grep -c . workdir/forem/.rubocop_todo.yml  # 20 lines, repo-wide
ls workdir/forem/db/schema.rb            # single schema -> no schema separation
rg -li "saga|outbox|compensat" workdir/forem/app workdir/forem/lib --glob '*.rb'   # only a 2021 data-update script
rg -ln "schema_version|event_version|avro|protobuf" workdir/forem/app workdir/forem/lib --glob '*.rb'  # empty
grep -nE "service|instrument" workdir/forem/config/initializers/datadog.rb
rg -c "ForemStatsClient" workdir/forem/app workdir/forem/lib --glob '*.rb' | awk -F: '{s+=$2} END {print NR, s}'  # 32 files, 49 sites

# --- String-reference channels (counted, never merged into edges) ---
rg -c 'class_name:' workdir/forem/app workdir/forem/lib --glob '*.rb' | awk -F: '{s+=$NF} END {print s+0}'                       # 68
rg -c '\.constantize\b|\.safe_constantize\b' workdir/forem/app workdir/forem/lib --glob '*.rb' | awk -F: '{s+=$NF} END {print s+0}'  # 34
rg -c 'const_get' workdir/forem/app workdir/forem/lib --glob '*.rb' | awk -F: '{s+=$NF} END {print s+0}'                          # 2
rg -c 'register_tag' workdir/forem/app workdir/forem/lib workdir/forem/config --glob '*.rb' | awk -F: '{s+=$NF} END {print s+0}'  # 74
rg -c '"class"\s*=>|Sidekiq::Client\.push' workdir/forem/app workdir/forem/lib --glob '*.rb' | awk -F: '{s+=$NF} END {print s+0}' # 0
rg -c 'polymorphic:\s*true' workdir/forem/app/models --glob '*.rb' | awk -F: '{s+=$NF} END {print s+0}'                           # 21

# --- ISI two-stage sample (seed 42, n=20; classifications in isi-sample.md) ---
python3 scripts/forem_isi_sample.py --sites data/raw/forem/ref-sites.tsv \
  --n 20 --seed 42 --repo workdir/forem
# -> data/raw/forem/isi-sample.md: contract 0 / model 17 / functional 2 / intrusive 1

# --- smell study eligibility gate (2026-12-05) ---
# Gates G-3 (table ownership) and G-4 (application shell) of analysis/SMELL-RULEBOOKS.md Part 1.
# Structure only; read-only on the clone. python3.13 + tree-sitter-language-pack (ruby grammar).
git -C workdir/forem rev-parse HEAD   # equals the sha pinned in data/repos.csv
python3.13 scripts/smells_gate_rails.py --selftest
python3.13 scripts/smells_gate_rails.py forem   # writes data/raw/forem/smells/gate.json

# --- smell study gate G-6, prospective-test preconditions (2026-12-05) ---
python3.13 scripts/smells_gate.py history forem
# rerun 2026-12-05 after Amendments 1 to 4 of analysis/SMELL-RULEBOOKS.md: same gate and history commands as above

# rerun 2026-12-06 after Amendments 5 and 6 (analysis/SMELL-RULEBOOKS.md): same gate commands as above; output unchanged unless the amendment text says otherwise

# rerun 2026-12-07 under Amendment 8 (ownership chain)
python3.13 scripts/smells_gate_rails.py forem
# 2026-12-07 frozen-based smell values (SC1, SC4, BE1, SC2), all corpus repositories in one run
# python3.13 scripts/smells_frozen.py

# rerun 2026-12-07 under Amendment 9 (ownership chain readings)
python3.13 scripts/smells_gate_rails.py forem
