# hexpm/hexpm — SCREENING (Phase 2) command log
# Clone URL: https://github.com/hexpm/hexpm.git
# Pinned SHA: c8206d75fcceaff6d8531ad859cbfd4dae86672a
# Clone date: 2026-07-17
# Tools: git 2.x, cloc 2.10, python3 (json post-processing only)
# All commands assume execution from the lab root. Screening stopped at the
# first definitive gate failure (gate d, size); no Study B metric was computed.

# 1. Clone (full history, no old blobs; gates and merge convention need history)
git clone --filter=blob:none https://github.com/hexpm/hexpm.git workdir/hexpm

# 2. Pin SHA + gate (a) history depth + gate (b) activity (Amendment 2 bot pattern)
cd workdir/hexpm
git rev-parse HEAD                                   # c8206d75fcceaff6d8531ad859cbfd4dae86672a
git log --reverse --format=%ci | head -1             # 2014-01-23 -> ~12.5 years, PASS
git log -1 --format=%ci                              # 2026-07-17
git log --no-merges --since="2024-07-17" --format='%an <%ae>' \
  | grep -vEi '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot' | wc -l   # 298, PASS
git log --no-merges --since="2024-07-17" --format='%an <%ae>' \
  | grep -Ei '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot' | sort | uniq -c   # 84 dependabot[bot]
git log --no-merges --since="2024-07-17" --format='%an' | sort | uniq -c | sort -rn   # service-account audit: no bots beyond dependabot

# 3. Gate (c) monolith criterion (evidence: single mix.exs at root, no apps/ umbrella,
#    one Dockerfile + docker-compose.yaml, lib/hexpm + lib/hexpm_web single OTP app)
ls            # Dockerfile assets config docker-compose.yaml lib mix.exs mix.lock priv rel test
ls lib lib/hexpm

# 4. Gate (d) size: canonical cloc invocation
#    loc_total: repo-wide minus vendored (assets/vendor = bundled highlight.js)
cloc --json --quiet --fullpath \
  --not-match-d '(^|/)(\.git|deps|_build|node_modules|assets/vendor)(/|$)' .   # SUM 94394
#    loc_application: excludes test/, priv/static (images/data assets),
#    priv/fake (fixture wordlists), assets/vendor (vendored highlight.js),
#    priv/repo/structure.sql (generated pg_dump output), and doc/data languages
#    (Markdown incl. lib/**/templates/docs/*.html.md content pages, Text, YAML,
#    XML, Dockerfile, SVG). Includes lib, assets (app JS/CSS), config, rel,
#    priv/repo/migrations (hand-written .exs source, 4552 LOC).
cloc --json --quiet --fullpath \
  --not-match-d '(^|/)(\.git|deps|_build|node_modules|test|priv/static|priv/fake|assets/vendor)(/|$)' \
  --not-match-f 'structure\.sql' \
  --exclude-lang='Markdown,Text,YAML,XML,Dockerfile,SVG' .
# -> loc_application SUM 49329 (Elixir 36860, Elixir Script 5153, HTML EEx 4564,
#    JavaScript 1607, EEx 616, CSS 529)  < 50000  => FAIL gate (d), STOP
# Sensitivity checks run for honesty (gate is marginal, 98.7% of threshold):
head -12 priv/repo/structure.sql                     # confirms "PostgreSQL database dump" (generated)
find assets -type f                                  # confirms assets/vendor/js/highlight.js is vendored lib code
cloc --quiet --json lib/hexpm/factory.ex lib/hexpm/factory lib/hexpm/fake.ex   # 380 LOC dev/test-support inside lib (still counted)

# 5. Merge convention (for the record)
git log --oneline | wc -l                            # 3113 total
git log --merges --oneline | wc -l                   # 170 merges (~5.5%)
git log --no-merges -30 --format=%s | grep -cE '\(#[0-9]+\)$'   # 30/30 end in (#NNNN) -> squash

# 6. Boundary facts (for the record; group C control)
grep -nE 'boundary|credo|dialyxir' mix.exs mix.lock  # no matches: no boundary lib, no credo
ls .github/workflows                                 # codeql.yml dependency-review.yml dependency-submission.yml main.yml

# 7. Cleanup
rm -rf workdir/hexpm
