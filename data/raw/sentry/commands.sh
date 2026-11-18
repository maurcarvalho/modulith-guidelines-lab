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

# ==============================================================================
# HELD-OUT REPLICATION, FULL EVALUATION (2026-11-18), executed from the lab root
# Repo: getsentry/sentry   URL: https://github.com/getsentry/sentry
# SHA:  cd97a3d139ee7bbd1f8c983824435d574fd0d578   Clone date: 2026-07-17
# Tools: git 2.50.1, python3.13 3.13.0, grimp 3.15, networkx 3.6.1, ripgrep 14.1.1
# Frozen map consumed as is: data/module-maps/sentry.json (36 named + sentry_core)
# LOC: reused from the screening cloc runs above (same SHA); not recomputed.
# ==============================================================================

# --- 11. verify pin ------------------------------------------------------------
git -C workdir/sentry rev-parse HEAD   # cd97a3d139ee7bbd1f8c983824435d574fd0d578

# --- 12. actual graph (grimp, tool-resolved) + graph metrics --------------------
# The script builds a shadow copy of src/sentry/**/*.py in workdir/sentry-shadow and
# adds 98 empty __init__.py files: grimp skips implicit namespace subpackages and
# would drop 542 of the 4,556 mapped files. Synthetic nodes are removed again.
python3.13 scripts/sentry_graph.py workdir/sentry data/module-maps/sentry.json \
  data/raw/sentry/graph.json workdir/sentry-shadow
# -> files 4556 (named 2608, coverage 0.5724); 37-node partition: 276 module edges,
#    1 SCC of 36, median fan-in 5 / fan-out 6, instability_mean 0.5446,
#    attraction 0.973 (sentry_core), Q 0.2485, complexity_concentration 17.2631,
#    13,336 cross-module import sites (graph_sites.json). Named-only: 206 edges,
#    SCC of 23, attraction 0.5278 (users), Q 0.6131, concentration 6.3311.

# --- 13. CCI (Amendment 2 pattern + the screening service accounts) -------------
# cci-map.json / cci-named-map.json derived mechanically from the frozen map:
# module-owned tests mirrored (tests/sentry/<app>/**), residual last (first-match),
# canonical excludes kept except tests/**.
python3.13 - <<'PY'
import json
mm = json.load(open('data/module-maps/sentry.json'))
def with_tests(globs):
    return globs + [g.replace('src/sentry/', 'tests/sentry/', 1) for g in globs]
exclude = [g for g in mm['exclude'] if g != 'tests/**']
named = {k: with_tests(v) for k, v in mm['modules'].items()}
hdr = {"derived_from": "data/module-maps/sentry.json (mechanical; see commands.sh)",
       "repo": mm["repo"], "url": mm["url"], "sha": mm["sha"], "clone_date": mm["clone_date"]}
full = dict(named); full[mm['residual']] = with_tests(mm['residual_globs'])
json.dump({**hdr, "modules": full, "exclude": exclude}, open('data/raw/sentry/cci-map.json', 'w'), indent=1)
json.dump({**hdr, "variant": "named-apps-only (residual dropped)", "modules": named, "exclude": exclude},
          open('data/raw/sentry/cci-named-map.json', 'w'), indent=1)
PY
BOTS='\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|getsentry-bot|bot@sentry\.io|bot@getsentry\.com'
python3.13 scripts/git_cci.py --repo workdir/sentry --map data/raw/sentry/cci-map.json \
  --pin-date 2026-07-17 --apply-excludes --exclude-authors "$BOTS" > data/raw/sentry/cci.json
# -> n50 0.40, n200 0.33, months12 0.2661 (8741), all-history 0.1673 (48926); 1820 bot commits excluded
python3.13 scripts/git_cci.py --repo workdir/sentry --map data/raw/sentry/cci-named-map.json \
  --pin-date 2026-07-17 --apply-excludes --exclude-authors "$BOTS" > data/raw/sentry/cci-named.json
# -> named-apps-only: n50 0.22, n200 0.195, months12 0.1838 (5288), all-history 0.1632 (17518)
PYTHONPATH=scripts python3.13 scripts/sentry_cci_per_pr.py workdir/sentry data/raw/sentry/cci-map.json \
  2026-07-17 "$BOTS" > data/raw/sentry/cci-per-pr.json
# -> per-PR == per-commit (squash, 1 PR per commit): n50 0.40, n200 0.33, months12 0.2661

# --- 14. runtime channels (counted, never merged into edges) --------------------
PYTHONPATH=scripts python3.13 scripts/sentry_channels.py workdir/sentry data/module-maps/sentry.json \
  data/raw/sentry/graph_sites.json > data/raw/sentry/channels.json
# -> string FK 367 sites / 91 cross-module; HybridCloudForeignKey 72 / 50; signals:
#    58 @receiver, 163 connect, 91 send; tasks: 295 definitions, 290 name strings,
#    145 import strings, 60 schedule strings; silo decorators 1134; RPC: 36 services,
#    243 methods, 95 DTO classes; outbox 117 category refs

# --- 15. contract stability (two latest repo-global minor tags) -----------------
git -C workdir/sentry tag | grep -E '^[0-9]+\.[0-9]+\.[0-9]+$' | sort -V | tail -5   # ... 26.6.0 26.7.0
for t in 26.6.0 26.7.0; do mkdir -p workdir/sentry-$t; \
  git -C workdir/sentry archive $t -- ':(glob)src/sentry/**/*.py' | tar -x -C workdir/sentry-$t; done
PYTHONPATH=scripts python3.13 scripts/sentry_contract_stability.py data/module-maps/sentry.json \
  workdir/sentry-26.6.0 workdir/sentry-26.7.0 26.6.0 26.7.0 > data/raw/sentry/contract-stability.json
# -> 17601 / 17845 retained = 0.9863 (named-only 0.9905)
rm -rf workdir/sentry-26.6.0 workdir/sentry-26.7.0

# --- 16. ISI sample (two-stage weighted, seed 20261118) -------------------------
python3.13 scripts/sentry_isi_sample.py data/raw/sentry/graph_sites.json data/raw/sentry/isi-drawn.json
# -> 20 sites; classification in data/raw/sentry/isi-sample.md:
#    contract 9 / model 9 / functional 2 / intrusive 0 -> ISI 0.45 (unverified first pass)

# --- 17. Study A adoption evidence (data/raw/sentry/adoption.json) --------------
grep -cE '^/src/sentry/[a-z_]+/' workdir/sentry/.github/CODEOWNERS                    # 317
ls -d workdir/sentry/src/sentry/*/migrations | wc -l                                  # 16
grep -n 'paths-filter\|Selective testing' workdir/sentry/.github/workflows/backend.yml
grep -n -iE 'statsd|datadog|prometheus|sentry-sdk' workdir/sentry/pyproject.toml
grep -n 'version bits' workdir/sentry/src/sentry/hybridcloud/rpc/service.py           # line 792
