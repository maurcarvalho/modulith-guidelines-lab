#!/usr/bin/env bash
# Repo: solidusio/solidus
# Clone URL: https://github.com/solidusio/solidus.git
# Pinned SHA: d4463ad0109036caf507624ad521dd9879406bd9
# Clone date: 2026-07-17
# Phase: SCREENING (Phase 2). Blind rule: no Study B metrics computed.
# Tools: git 2.50.1 (Apple Git-155), cloc 2.10, python3 (stdlib only).
# Execute from the lab root.

# 1. Clone (full history, no old blobs; CCI-capable)
git clone --filter=blob:none https://github.com/solidusio/solidus.git workdir/solidus
cd workdir/solidus
git rev-parse HEAD                                  # d4463ad0109036caf507624ad521dd9879406bd9

# 2. History gate: first and last commit dates
git log -1 --format='%ci'                           # 2026-07-17
git log --reverse --format='%ci' | head -1          # 2008-02-25  -> ~18.4 years

# 3. Activity gate: non-merge commits in 24 months, bot-excluded (Amendment 2)
git log --no-merges --since="2024-07-17" --oneline | wc -l          # 1419
git log --no-merges --since="2024-07-17" --format='%an|%ae' \
  | grep -Ei '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot' \
  | sort | uniq -c                                   # (empty) -> 0 bot commits in window
git log --no-merges --since="2024-07-17" --format='%an|%ae' \
  | grep -Eiv '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot' | wc -l   # 1419
# Service-account audit over full history (only dependabot[bot], 21 commits, pre-window):
git log --format='%an|%ae' | grep -Ei 'bot|ci|auto' | sort | uniq -c | sort -rn | head -15

# 4. Merge convention
git log --since="2024-07-17" --merges --oneline | wc -l             # 375
git log --since="2024-07-17" --merges --format='%s' | head -5       # "Merge pull request #NNNN ..."
git log --no-merges --since="2024-07-17" --format='%s' | grep -Ec '\(#[0-9]+\)$'   # 1
# -> merge-commit convention

# 5. Monolith criterion evidence
ls                                                   # core api backend admin promotions legacy_promotions sample storefront ...
grep -E 'add_dependency' solidus.gemspec             # umbrella meta-gem, single-version platform release
ls .github/workflows                                 # test.yml drives per-gem test_solidus.yml jobs
cat docker-compose.yml Procfile.dev >/dev/null       # single dev app boot

# 6. LOC (canonical invocation)
# loc_total (repo-wide code lines, cloc defaults):
cloc --json --quiet .                                # SUM code = 189287
# loc_application: exclusions + code languages only (SVG/YAML/JSON/Markdown/Text/INI dropped as data):
cloc --json --quiet --fullpath \
  --not-match-d='(^|/)(spec|vendor|node_modules|fixtures|docs)(/|$)|config/locales' .
# -> Ruby 42127, ERB 16355, JavaScript 4912, SCSS 2969, Handlebars 346, CSS 153,
#    Bash 232, Dockerfile 100, sh 24  => loc_application = 67218
# Per-gem loc_application: same invocation per module dir (core 18328, api 3126,
# backend 17297, admin 10168, promotions 6826, legacy_promotions 4670, sample 1229)
# Cross-check spec mass: cloc --quiet --include-lang=Ruby --fullpath --match-d='/spec/' .   # 69083

# 7. Module-map viability + coverage (7 named gems; storefront has no gemspec -> scoped out)
ls */*.gemspec
for f in */*.gemspec; do echo "== $f"; grep -E "add_dependency ['\"]solidus" $f; done
# Coverage: application files (post-exclusions) inside named modules / all such files
python3 - <<'EOF'
import subprocess, re
files = subprocess.run(['git','ls-files'],capture_output=True,text=True).stdout.splitlines()
exts = ('.rb','.erb','.js','.mjs','.scss','.css','.hbs','.handlebars')
def is_app(f):
    if not f.endswith(exts): return False
    if re.search(r'(^|/)(spec|vendor|node_modules|fixtures|docs)/', f): return False
    if 'config/locales' in f: return False
    return True
app = [f for f in files if is_app(f)]
mods = ['core/','api/','backend/','admin/','promotions/','legacy_promotions/','sample/']
named = [f for f in app if any(f.startswith(m) for m in mods)]
print(len(app), len(named), round(len(named)/len(app),3))   # 2085 1907 0.915
EOF

# 8. Stratification facts (boundary_decl/enforcement/ci_blocking)
sed -n 1,60p .github/workflows/test.yml              # per-gem jobs on push+pull_request
sed -n 80,110p .github/workflows/test_solidus.yml    # cd <gem>; rake test_app; rspec (dummy app per gem)
