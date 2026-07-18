# basecamp/fizzy — screening commands (Phase 2, FAIL at size gate)
# Repo: https://github.com/basecamp/fizzy.git
# Pinned SHA: 595ebf58a4cbdce0ea516df649da557929d58288
# Clone date: 2026-07-17
# Tools: git 2.50.1 (Apple Git-155), cloc 2.10 (Homebrew)
# Execute from the lab root. Blind screening: no Study B metrics computed.

# Clone (blob-filtered, full history for gates)
git clone --filter=blob:none https://github.com/basecamp/fizzy.git workdir/fizzy

# Pin SHA + history depth gate (a)
git -C workdir/fizzy rev-parse HEAD
git -C workdir/fizzy log --reverse --format=%ci | head -1   # 2024-06-21
git -C workdir/fizzy log -1 --format=%ci                    # 2026-07-16 -> 2.1 years, PASS

# Activity gate (b): non-merge, bot-excluded commits in 24 months (Amendment 2 pattern)
git -C workdir/fizzy log --no-merges --since="2024-07-18" --format='%an|%ae' \
  | grep -Eiv '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot' | wc -l   # 7982, PASS
# Service-account audit: author frequency list (only dependabot[bot] found, 125 commits, excluded)
git -C workdir/fizzy log --no-merges --since="2024-07-18" --format='%an' | sort | uniq -c | sort -rn | head -20

# Monolith gate (c): single deployable evidence
ls workdir/fizzy/config/deploy.yml workdir/fizzy/Dockerfile   # Kamal single-app deploy, PASS

# Size gate (d): loc_application — app/lib source incl. saas/ overlay, excluding tests/vendor
cloc --quiet --json --fullpath \
  --not-match-d '(^|/)(test|spec|vendor|node_modules|tmp|log|public/assets)(/|$)' \
  workdir/fizzy/app workdir/fizzy/lib workdir/fizzy/saas/app workdir/fizzy/saas/lib
# SUM 28000; application code = Ruby 11626 + CSS 7148 + ERB 5468 + JavaScript 3278 = 27520
# (SVG 291 + JSON 189 excluded as data assets) -> < 50k, FAIL. Screening stopped here.

# loc_total: repo-wide minus vendored/generated
cloc --quiet --json --fullpath --not-match-d '(^|/)(vendor|node_modules|tmp|log)(/|$)' workdir/fizzy
# SUM 56386

# Notes evidence (anti-modular philosophy, recorded after the definitive failure)
grep -il packwerk workdir/fizzy/Gemfile workdir/fizzy/Gemfile.lock   # no match
ls workdir/fizzy/app/models | wc -l                                  # 59 flat entries
head -40 workdir/fizzy/STYLE.md                                      # 37signals vanilla style guide
