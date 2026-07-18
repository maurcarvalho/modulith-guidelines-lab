#!/usr/bin/env bash
# discourse/discourse — SCREENING (Phase 2) commands, in execution order.
# Clone URL: https://github.com/discourse/discourse.git
# Pinned SHA: 30d8364f0abba8599fc0b82df0d9017b54d85d21
# Clone date: 2026-07-17
# Run from the lab root. Blind screening: no Study B metrics computed.
# Tools: git 2.50.1 (Apple Git-155), cloc 2.10, python3 (json summarization only).

# 1. Clone (full history, no old blobs: gates + merge convention need history)
git clone --filter=blob:none https://github.com/discourse/discourse.git workdir/discourse

cd workdir/discourse

# 2. Pin + history-depth gate (>= 2 years)
git rev-parse HEAD                              # 30d8364f0abba8599fc0b82df0d9017b54d85d21
git log --reverse --format=%ci | head -1        # 2013-02-05 -> ~13.4 years
git log -1 --format=%ci                         # 2026-07-17

# 3. Bot / service-account audit (Amendment 2) then activity gate (>= 200)
git log --no-merges --since='24 months ago' --format='%an|%ae' | sort | uniq -c | sort -rn | head -25
git log --no-merges --since='24 months ago' --format='%an|%ae' | sort -u \
  | grep -iE 'bot|automation|ci@|actions|discourse\.org.*noreply|translator'
# per-repo service accounts found: discourse.translator.bot@gmail.com, team@discourse.org (discoursebot)
git log --no-merges --since='24 months ago' --format='%an|%ae' \
  | grep -Eiv '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|discourse\.translator\.bot|team@discourse\.org' \
  | wc -l                                       # 9786

# 4. Merge convention
git log --merges --since='24 months ago' --oneline | wc -l          # 6
git log --no-merges --since='24 months ago' --oneline | wc -l       # 11812
git log --no-merges --since='6 months ago' --format='%s' | grep -cE '\(#[0-9]+\)$'  # 3657 of 3827 -> squash

# 5. Monolith criterion evidence
head -20 config.ru        # single Rails deployable: Discourse::Application
ls plugins/               # 44 bundled plugins loaded into the same process (lib/plugin/instance.rb)

# 6. LOC gates (canonical cloc invocations; JSON outputs kept as evidence)
cloc --json --quiet --fullpath --not-match-d='(^|/)(vendor|node_modules|public)(/|$)' . \
  > ../../data/raw/discourse/cloc_total.json
cloc --json --quiet --fullpath \
  --not-match-d='(^|/)(vendor|node_modules|public|spec|test|tests|test-support|fixtures|images|log|tmp|dist|locales)(/|$)' . \
  > ../../data/raw/discourse/cloc_app.json
# loc_total = sum of code lines over all languages in cloc_total.json            = 2,431,676
# loc_application = sum over cloc_app.json EXCLUDING data languages
#   (JSON, YAML, SVG, XML, Markdown, Text, CSV, TOML, INI, Properties, reST)     = 875,232

# 7. Module-map viability gate (>= 3 named domain modules)
ls plugins/*/plugin.rb | wc -l                  # 44 of 44 dirs carry the manifest
ls -d plugins/*/ | sed 's|plugins/||;s|/||'     # names frozen in data/module-maps/discourse.json

# 8. Map coverage (named vs residual), source-file counts under the canonical exclusions
find plugins -type f \( -name '*.rb' -o -name '*.js' -o -name '*.gjs' -o -name '*.ts' -o -name '*.gts' \
  -o -name '*.scss' -o -name '*.erb' -o -name '*.hbs' \) \
  ! -path '*/spec/*' ! -path '*/test/*' ! -path '*/tests/*' ! -path '*/fixtures/*' \
  ! -path '*/locales/*' ! -path '*/vendor/*' ! -path '*/node_modules/*' | wc -l   # 4390
find app lib frontend db config script -type f \( -name '*.rb' -o -name '*.js' -o -name '*.gjs' \
  -o -name '*.ts' -o -name '*.gts' -o -name '*.scss' -o -name '*.erb' -o -name '*.hbs' \) \
  ! -path '*/spec/*' ! -path '*/test/*' ! -path '*/tests/*' ! -path '*/fixtures/*' \
  ! -path '*/locales/*' ! -path '*/vendor/*' ! -path '*/node_modules/*' ! -path '*/dist/*' | wc -l  # 7275
# module_map_coverage = 4390 / (4390 + 7275) = 0.3763

# 9. Boundary-enforcement stratification evidence
grep -iE "boundar|plugin" .rubocop.yml | head   # Discourse/Plugins/* namespace cops on plugins/**
grep -nE "rubocop|pull_request|on:" .github/workflows/linting.yml | head -12  # blocking lint CI; not a reference checker
