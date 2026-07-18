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
