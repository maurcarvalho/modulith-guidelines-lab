#!/usr/bin/env bash
# Repo: dolibarr/dolibarr
# Clone URL: https://github.com/dolibarr/dolibarr.git
# Pinned SHA: 07db77f07132a55c943bcee6a162ce7b1b9a1d0f
# Clone date: 2026-07-17
# Phase: SCREENING (Phase 2). Blind rule honored: no Study B metrics computed.
# Tools: git 2.x, cloc 2.10, python3 (stdlib). Run from the lab root.

# 1. Clone (full history, no old blobs: gates + merge convention need history)
git clone --filter=blob:none https://github.com/dolibarr/dolibarr.git workdir/dolibarr

cd workdir/dolibarr

# 2. Pin + history gate (first commit 2002-04-29, HEAD 2026-07-17 => ~24.2 years)
git rev-parse HEAD
git log -1 --format='%ci'
git log --reverse --format='%ci' | head -1

# 3. Activity gate: non-merge commits in 24 months, then bot audit (Amendment 2)
git log --no-merges --since="2024-07-17" --oneline | wc -l          # 14406
git log --no-merges --since="2024-07-17" --format='%an' | sort | uniq -c | sort -rn | head -20
git log --no-merges --since="2024-07-17" --format='%an <%ae>' \
  | grep -Ei '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk|precommit|pre-commit|hook|auto' \
  | sort | uniq -c | sort -rn
# github-actions[bot] 93, dependabot[bot] 16 => bot-excluded 14406-109 = 14297

# 4. Merge convention: merge density + squash (#NNNN) suffix share
git log --since="2024-07-17" --oneline | wc -l                      # 18919
git log --since="2024-07-17" --merges --oneline | wc -l             # 4513 (24%)
git log --no-merges --since="2024-07-17" --format='%s' | grep -cE '\(#[0-9]+\)$'  # 4456 (31%)
# => mixed

# 5. LOC gates (cloc 2.10, --fullpath --not-match-d per protocol)
# loc_total: repo minus vendored htdocs/includes => SUM 1,326,012
cloc --json --quiet --fullpath --not-match-d='(^|/)htdocs/includes(/|$)' .
# loc_application scope: additionally exclude locales, placeholder, SQL schema/data,
# doc templates, tests, dev tooling, docs => SUM 1,045,353; application languages
# only (PHP 845072 + JS 57623 + CSS 19105 + SCSS 4758 + LESS 4738 + TS 3313 +
# HTML 446) = 935,055 (JSON/YAML/SVG/Markdown/SQL counted as data assets, excluded)
cloc --json --quiet --fullpath --not-match-d='(^|/)(htdocs/includes|htdocs/langs|htdocs/custom|htdocs/install/mysql|htdocs/install/doctemplates|test|dev|doc)(/|$)' .

# 6. Module-map viability: descriptor enumeration + scripted dir match
ls htdocs/core/modules/ | grep -E '^mod.*\.class\.php$' | wc -l     # 95 descriptors
grep -l 'this->depends = array(' htdocs/core/modules/mod*.class.php | wc -l   # 93
grep -h 'this->depends' htdocs/core/modules/mod*.class.php | grep -cvE 'array\(\s*\)'  # 37 non-empty
# Scripted matching: lowercase(name minus 'mod'), underscores stripped, vs htdocs/
# top-level dirs => 58 auto-matches; 21 alias-mapped (table in module-map .md, each
# target existence-asserted); 16 descriptors core-resident with no dedicated dir.
# Named modules with source dirs: 79. Frozen in data/module-maps/dolibarr.{md,json}.

# 7. Coverage of the frozen map (file-count, longest-glob-wins precedence):
# named 1360 / (1360+1759) in-scope source files = 0.436 (python3 walk, extensions
# php/js/css/scss/less/ts/html, canonical exclusion list from the map JSON)

# 8. Boundary enforcement scan
ls .github/workflows/
grep -riIl 'deptrac\|phparkitect\|arkitect' . --include='*.yml' --include='*.yaml' \
  --include='*.neon*' --include='*.json*' | grep -v includes   # no hits
head -40 phpstan.neon.dist   # PHPStan level 10 = type analysis, not boundaries

# =====================================================================
# Phase: HELD-OUT REPLICATION, full evaluation (analysis/EXTENSION-PLAN.md E1)
# Repo: dolibarr/dolibarr, https://github.com/dolibarr/dolibarr.git
# Pinned SHA: 07db77f07132a55c943bcee6a162ce7b1b9a1d0f, clone date 2026-07-17
# Evaluation date: 2026-11-18. Run from the lab root. Frozen map consumed as is.
# Tools: git 2.50.1, python3.13 3.13.0 (stdlib only). LOC reused from screening
# (step 5 above); no PHP runtime, no deptrac (no autoload map to feed it).
# =====================================================================
cd ../..   # back to the lab root (the screening block above ends inside workdir/dolibarr)

# 9. Pin check
git -C workdir/dolibarr rev-parse HEAD   # 07db77f07132a55c943bcee6a162ce7b1b9a1d0f

# 10. Reference graph, declared graph ($this->depends), violations, graph health,
# newman_q, surface proxy, channel counts
# => data/raw/dolibarr/graph.json, sites.json, violations.json
python3.13 scripts/dolibarr_graph.py workdir/dolibarr data/module-maps/dolibarr.json data/raw/dolibarr
# Spot verification (30 random cross-module sites read against source, 30/30
# correct => graph_precision scan-verified):
python3.13 - <<'PY'
import json, random
d = json.load(open('data/raw/dolibarr/sites.json'))['sites']
random.seed(7)
for s in random.sample(d, 30):
    l = open('workdir/dolibarr/' + s[0], errors='replace').read().split('\n')[s[1] - 1].strip()[:150]
    print(f"{s[5]}->{s[6]} [{s[2]} {s[3]} => {s[4]}] {s[0]}:{s[1]}\n    {l}")
PY

# 11. CCI (Amendment 2 standard pattern covers both screening bots:
# github-actions[bot], dependabot[bot]). git_cci.py is first-glob-wins, the frozen
# map is longest-glob-wins: reorder only (no glob changed, equivalence asserted).
python3.13 data/raw/dolibarr/build_cci_map.py          # => cci-map.json
python3.13 scripts/git_cci.py --repo workdir/dolibarr --map data/raw/dolibarr/cci-map.json \
  --pin-date 2026-07-17 --apply-excludes > data/raw/dolibarr/cci.json
# per-PR aggregation + span histograms (n50 linkage 0.72, n200 0.535, 12mo 0.371)
python3.13 data/raw/dolibarr/cci_perpr.py > data/raw/dolibarr/cci-perpr.json
# named-only sensitivity variant (residual dropped from the map)
python3.13 - <<'PY'
import json
m = json.load(open('data/raw/dolibarr/cci-map.json')); m['modules'].pop('Core'); m['residual'] = None
json.dump(m, open('data/raw/dolibarr/cci-map-named.json', 'w'), indent=1)
PY
python3.13 scripts/git_cci.py --repo workdir/dolibarr --map data/raw/dolibarr/cci-map-named.json \
  --pin-date 2026-07-17 --apply-excludes > data/raw/dolibarr/cci-named.json

# 12. Contract stability proxy (tags 22.0.0 vs 23.0.0, tree listings only)
python3.13 data/raw/dolibarr/contract_stability.py > data/raw/dolibarr/contract_stability.json

# 13. ISI: two-stage weighted draw, seed 20261118 => isi-drawn.json; snippets and
# classifications in data/raw/dolibarr/isi-sample.md
python3.13 data/raw/dolibarr/isi_draw.py

# 14. Study A adoption evidence => data/raw/dolibarr/adoption.json
cat workdir/dolibarr/.github/CODEOWNERS
ls workdir/dolibarr/.github/workflows/
grep -n "paths\|uses:" workdir/dolibarr/.github/workflows/ci-on-pull_request.yml
grep -n "level\|baseline" workdir/dolibarr/phpstan.neon.dist
ls workdir/dolibarr/htdocs/install/mysql/tables | wc -l      # 749
ls workdir/dolibarr/htdocs/core/triggers
(cd workdir/dolibarr && grep -rilE 'opentelemetry|prometheus|statsd' --include='*.php' htdocs scripts | grep -v '^htdocs/includes')   # no hits
(cd workdir/dolibarr && grep -rliE '\bsaga\b|outbox|compensat' --include='*.php' htdocs | grep -v 'htdocs/includes\|langs')
