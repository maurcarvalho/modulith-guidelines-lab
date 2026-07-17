#!/bin/sh
# Reproducibility log: wagtail/wagtail PILOT run, 2026-07-17.
# Every command that produced a recorded value, in execution order.
# Repo dir: workdir/wagtail  Pinned SHA: af68909d2ee1408c1035ac028e7d552d51a605fd
# Tools: git 2.50.1 (Apple Git-155), cloc 2.10, python 3.13.0 (Homebrew),
#        grimp 3.15, networkx 3.6.1, import-linter 2.13 (installed, unused: no config),
#        ripgrep 14.1.1.

LAB=.  # lab repo root (absolute path redacted; run from repo root)
RAW=$LAB/data/raw/wagtail

# --- 1. Clone + pin (full history, no old blobs: CCI needs history) ---
git clone --filter=blob:none https://github.com/wagtail/wagtail.git $LAB/workdir/wagtail
cd $LAB/workdir/wagtail
git rev-parse HEAD                                  # -> af68909d2ee1408c1035ac028e7d552d51a605fd
git log --oneline | wc -l                           # -> 20187 total commits
git log --oneline --since="24 months ago" --no-merges | wc -l   # -> 2574 (activity gate)
git log -1 --format=%ci $(git rev-list --max-parents=0 HEAD | head -1)  # -> 2014-02-06 (history gate)

# --- 2. LOC (application code; exclusions per data/module-maps/wagtail.md) ---
cloc --json --quiet --fullpath \
  --not-match-d='(node_modules|wagtail/project_template|/locale/|/locale$|wagtail/test)' \
  wagtail client > $RAW/cloc-app.json               # -> SUM.code 229121; Python 146192
cloc --json --quiet wagtail/test                    # -> 19006 (test tree, excluded)

# --- 3. Module map evidence ---
find wagtail -name apps.py -maxdepth 3 | sort       # -> 31 AppConfigs; 23 outside test/project_template
grep -rn "importlinter\|import-linter\|import_linter" pyproject.toml setup.cfg tox.ini .importlinter  # -> no matches (no boundary config)
ls wagtail/contrib/                                 # -> +legacy, +typed_table_block (no apps.py)

# --- 4. Study A adoption evidence ---
ls .github/workflows/                               # -> codeql-analysis, latest-deps, test, zizmor
ls .github/CODEOWNERS CODEOWNERS                    # -> none
sed -n 1,50p .github/workflows/test.yml             # -> paths-ignore docs/** only; whole-repo test jobs
head -30 ruff.toml                                  # -> single repo-wide lint config
rg -in "outbox|saga|compensat" wagtail -g '*.py' --glob '!wagtail/test/**'   # -> only mail.outbox in tests
grep -rn "opentelemetry\|prometheus\|statsd\|sentry" --include="*.py" --include="*.toml" --include="*.txt" -l .  # -> no hits
find wagtail -maxdepth 3 -type d -name migrations -not -path '*/test/*' -not -path '*/project_template/*' | sort  # -> 12 per-app migration dirs
ls wagtail/api/                                     # -> v2, v3 (versioned API packages)

# --- 5. Actual module graph + graph metrics (grimp 3.15 + networkx 3.6.1) ---
/opt/homebrew/bin/python3 $RAW/graph_metrics.py $LAB/workdir/wagtail $RAW/graph.json
# -> modules 24, edges_actual 67, fan_in_max 21 (core), fan_out_max 7 (api),
#    fan_in_median 0.5, fan_out_median 2.0, instability_mean 0.7091,
#    cycles 1 (SCC size 11), newman_q 0.3577 (file graph, map partition),
#    dependency_attraction 21/24 = 0.875, god_modules (fan > 3x median) = 10 modules

# --- 6. CCI three windows + per-PR variant + merge-convention evidence ---
/opt/homebrew/bin/python3 $RAW/cci.py $LAB/workdir/wagtail $RAW/cci.json
# -> n50 0.14 (50 commits), n200 0.10 (200), 12mo 0.1286 (412), per-PR(n200) 0.1015 (197 units)
# -> merge evidence: 1 merge commit in 24mo, 15.5% of last 200 subjects have (#NNNN)
#    => convention classified: rebase (fast-forward landing, no squash suffixes)

# --- 7. String-reference channels (counted separately, NOT merged into edges) ---
rg -nU "(ForeignKey|OneToOneField|ManyToManyField)\(\s*\n?\s*['\"](\w+)\.(\w+)['\"]" wagtail \
  -g '*.py' --glob '!wagtail/test/**' --glob '!**/migrations/**' -o -r '$1:$2.$3'
# -> 7 sites; 3 cross-module (redirects->core x2, search_promotions->core x1); 0 new module edges
rg -n "get_model\(" wagtail -g '*.py' --glob '!wagtail/test/**' --glob '!**/migrations/**'
# -> 3 apps.get_model sites w/ string labels (django contenttypes/auth + settings-driven swappable)
rg -c "@receiver|\.connect\(" wagtail -g '*.py' --glob '!wagtail/test/**' --glob '!**/migrations/**' | awk -F: '{s+=$NF} END {print s}'   # -> 89
rg -l "signal_handlers" wagtail -g 'apps.py'        # -> 8 AppConfigs wire signal handlers
rg -c "hooks\.register" wagtail -g '*.py' --glob '!wagtail/test/**' | awk -F: '{s+=$NF} END {print s}'  # -> 134

# --- 8. ISI sample (seeded draw + site lookup; classifications in isi-sample.md) ---
/opt/homebrew/bin/python3 -c "import random,json; edges=json.load(open('$RAW/graph.json'))['edge_list']; random.seed(42); print(random.sample([e.split(' ')[0] for e in edges],10))"
# per-pair site lookup (see isi-sample.md for each rg command's target and snippet), e.g.:
rg -n "wagtail\.api" wagtail/contrib/forms -g '*.py' --glob '!**/tests/**'
rg -n "wagtail\.snippets" wagtail/admin -g '*.py' --glob '!**/tests/**' --glob '!**/tests.py'
rg -n "from wagtail\.models" wagtail/documents wagtail/sites -g '*.py' --glob '!**/tests/**'
rg -n "wagtail\.contrib\.frontend_cache|wagtail\.documents" wagtail/api -g '*.py'
rg -n "from wagtail.users" wagtail/models
