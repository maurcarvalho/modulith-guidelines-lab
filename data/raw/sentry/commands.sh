#!/bin/sh
# Repo: getsentry/sentry
# URL:  https://github.com/getsentry/sentry
# SHA:  cd97a3d139ee7bbd1f8c983824435d574fd0d578
# Clone date: 2026-07-17
# Stage: SCREENING (blind: no dependency graph, no co-change, no ISI)
# Run from the lab root. Tools: git 2.x, cloc 2.10, python3.
# NOTE: repo carries .python-version=3.13.1; pyenv users must run python3 from the
# lab root (not inside workdir/sentry) or the shim fails.

# --- clone + pin ---------------------------------------------------------------
git clone --filter=blob:none https://github.com/getsentry/sentry.git workdir/sentry
git -C workdir/sentry rev-parse HEAD
# -> cd97a3d139ee7bbd1f8c983824435d574fd0d578

# --- gate (a) history depth ----------------------------------------------------
git -C workdir/sentry log --reverse --format='%ad' --date=short | head -1   # 2008-05-12
git -C workdir/sentry log -1 --format='%ad' --date=short                    # 2026-07-17
# -> 18.2 years

# --- gate (b) activity, 24 months, non-merge, bot-excluded ---------------------
git -C workdir/sentry rev-list --count --no-merges --since=2024-07-17 HEAD  # 35454
# bot audit (Amendment 2 pattern + service-account audit):
git -C workdir/sentry log --no-merges --since=2024-07-17 --format='%an <%ae>' \
  | grep -Ei '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|getsentry-bot|sentry-bot|bot@' \
  | sort | uniq -c | sort -rn
# -> 898 bot commits (14 bot identities; NOTE the pattern 'bot@' false-positives one
#    human, Scott Talbot <stalbot@scentregroup.com>, 1 commit, kept as human)
# commits24mo = 35454 - 898 = 34556

# --- gate (c) monolith criterion (evidence reads) ------------------------------
sed -n '1,40p'  workdir/sentry/self-hosted/Dockerfile          # single "Sentry runtime image"
grep -n -A3 'console_scripts' workdir/sentry/setup.cfg         # sentry = sentry.__main__:main
head -30 workdir/sentry/src/apigw/README.md                    # SaaS routing sidecar (silo/cell arch)
ls workdir/sentry/src                                          # sentry + apigw/flagpole + 4 vendored forks

# --- gate (d) size gate (canonical cloc invocations) ---------------------------
# loc_total: repo-wide minus vendored
cloc --json --quiet --fullpath \
  --not-match-d='(^|/)(\.git|node_modules|src/bitfield|src/django_picklefield|src/social_auth|src/sudo)(/|$)' \
  workdir/sentry
# -> SUM code = 3674638 (Python 1300034, TypeScript 1219043, PO 907979, ...)

# loc_application: app scope, code languages only
cloc --json --quiet --fullpath \
  --not-match-d='(^|/)(node_modules|src/sentry/locale|src/sentry/static|src/sentry/migrations|src/sentry/testutils|fixtures|__fixtures__|__stories__)(/|$)' \
  --not-match-f='\.(spec|stories|snapshots)\.(t|j)sx?$|\.figma\.tsx$' \
  workdir/sentry/src/sentry workdir/sentry/src/apigw workdir/sentry/src/flagpole \
  workdir/sentry/static/app workdir/sentry/static/gsApp workdir/sentry/static/gsAdmin \
  workdir/sentry/static/less
# loc_application = sum of code languages {Python 551940, TypeScript 782962, HTML 8929,
#   LESS 6003, peg.js 599, JavaScript 180} = 1350613
#   (JSON/Markdown/Text/YAML/Lua/reST excluded as data/docs/embedded-scripts)

# --- gate (e) module map -------------------------------------------------------
sed -n '453,507p' workdir/sentry/src/sentry/conf/server.py     # INSTALLED_APPS: 36 sentry-owned apps
# per-app .py file counts + coverage (script inline in screening session):
#   named files 2608 / mapped src/sentry .py files 4556 (minus locale/static/migrations/testutils)
#   -> module_map_coverage 0.572; map frozen at data/module-maps/sentry.{md,json}

# --- import-linter re-verification (seed instruction) --------------------------
grep -rn -i 'lint-imports\|import_linter\|importlinter\|grimp' \
  --include='*.py' --include='*.toml' --include='*.cfg' --include='*.txt' \
  --include='*.yml' --include='*.yaml' workdir/sentry | grep -v node_modules
# -> no hits at HEAD
git -C workdir/sentry log --oneline --all -S importlinter -- pyproject.toml setup.cfg .importlinter
# -> no hits

# --- boundary practice (stratification facts) ----------------------------------
grep -n 'boundaries' workdir/sentry/eslint.config.ts                  # eslint-plugin-boundaries
sed -n '1190,1420p' workdir/sentry/eslint.config.ts                   # zones + strict rules ('error')
grep -n 'eslint\|continue-on-error' workdir/sentry/.github/workflows/frontend.yml
head -60 workdir/sentry/tools/flake8_plugin.py                        # S005/S007/S017 custom rules

# --- merge convention ----------------------------------------------------------
git -C workdir/sentry log -2000 --format='%H %P' | awk 'NF>2' | wc -l   # 2 merge commits / 2000
git -C workdir/sentry log --no-merges -500 --format='%s' | grep -cE '\(#[0-9]+\)$'  # 491/500
# -> squash
