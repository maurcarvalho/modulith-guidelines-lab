# monicahq/monica — SCREENING (Phase 2) command log
# repo: https://github.com/monicahq/monica.git
# sha: e08e91734170b6bbd582cb578532c3948196124e
# clone_date: 2026-07-17
# Result: EXCLUDED at gate (b) fails-activity-gate. Blind rule respected:
# no dependency graph, CCI, or ISI computed. Commands run from lab root.

# Clone (full history, no old blobs)
git clone --filter=blob:none https://github.com/monicahq/monica.git workdir/monica

# Pin + history bounds (gate a)
git -C workdir/monica rev-parse HEAD
git -C workdir/monica log -1 --format='%ci'                       # 2025-08-30 14:11:48 +0200
git -C workdir/monica log --reverse --format='%ci' | head -1      # 2021-12-04 18:26:14 -0500
python3 -c "from datetime import date; print(round((date(2025,8,30)-date(2021,12,4)).days/365.25,1))"  # 3.7 years

# Activity gate (b): non-merge commits, 24 months before pin date, Amendment 2 bot pattern
git -C workdir/monica log --no-merges --since=2024-07-17 --oneline | wc -l   # 157 raw
git -C workdir/monica log --no-merges --since=2024-07-17 --format='%an|%ae' | sort | uniq -c | sort -rn  # author audit
git -C workdir/monica log --no-merges --since=2024-07-17 --format='%an' \
  | grep -Ev '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot' | wc -l   # 79 -> FAIL < 200
# Most generous window (24mo ending at last commit 2025-08-30): still fails
git -C workdir/monica log --no-merges --since=2023-08-30 --until=2025-08-31 --format='%an' \
  | grep -Ev '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot' | wc -l   # 145
# Full author-email audit for other service accounts (only dependabot found)
git -C workdir/monica log --no-merges --since=2024-07-17 --format='%ae' | sort -u | grep -iE 'bot|action|noreply@|service'

# Merge convention (for the record)
git -C workdir/monica log --merges --since=2024-07-17 --oneline | wc -l      # 0
git -C workdir/monica log --no-merges --since=2024-07-17 --format='%s' | grep -Ec '\(#[0-9]+\)$'  # 157/157 -> squash

# Size, run AFTER the stop, for the record only (cloc 2.10)
# loc_total: repo minus vendored/generated
cd workdir/monica && cloc --json --quiet --fullpath \
  --not-match-d '(^|/)(vendor|node_modules|storage|\.git|public/build)(/|$)' \
  --exclude-ext=lock .                                            # SUM 182224
# loc_application: app code excluding tests, lang/i18n, fixtures/seeders, public assets
cloc --json --quiet --fullpath \
  --not-match-d '(^|/)(vendor|node_modules|storage|\.git|tests|lang|public|database/factories|database/seeders)(/|$)' \
  app routes config database resources                            # SUM 77579 (PHP 44483, Vue 32804)
cloc --json --quiet tests                                         # 42258
cloc --json --quiet lang                                          # 57988

# Boundary/stratification facts (for the record)
grep -iE 'deptrac|arkitect|phparkitect' composer.json .github/workflows/*.yml   # no matches
ls .github/workflows   # deploy, docker, lint, lock, release, semantic, static_analysis (phpstan/psalm), tests
ls app app/Domains     # Domains/{Contact,Settings,Vault} + layered app/ (Models, Services, Http, ...)
find app/Domains -name '*.php' | wc -l   # 582
find app -name '*.php' | wc -l           # 747
