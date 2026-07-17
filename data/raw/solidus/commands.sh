#!/bin/bash
# Reproducibility log — solidusio/solidus (PILOT), executed 2026-07-17, in order.
# All paths relative to the lab root. Tool versions: scripts/ENVIRONMENT.md.

# 1. Clone (full history, no old blobs) + pin SHA
git clone --filter=blob:none https://github.com/solidusio/solidus.git workdir/solidus
cd workdir/solidus && git rev-parse HEAD
# -> d4463ad0109036caf507624ad521dd9879406bd9

# 2. LOC (cloc 2.06 via npx; excludes vendor, node_modules, spec, fixtures)
# -> total code 99921; Ruby 42127, ERB 16355, YAML 12775, SVG 11435, Markdown 5242,
#    JavaScript 4912, Text 3229, SCSS 2969
npx --yes cloc --json --quiet --exclude-dir=vendor,node_modules,spec,fixtures .

# Per-module LOC (total/Ruby): core 20901/17271, api 10379/3126, backend 17320/3260,
# admin 14617/6896, promotions 7512/5085, legacy_promotions 5083/3105, sample 1242/1229
for g in core api backend admin promotions legacy_promotions sample; do
  npx --yes cloc --json --quiet --exclude-dir=vendor,node_modules,spec,fixtures $g
done

# 3. Ground truth: gemspecs + declared internal edges
ls */*.gemspec *.gemspec
for g in core api backend admin promotions legacy_promotions sample; do
  grep -E "add_(runtime_)?dependency" $g/solidus_*.gemspec
done
# -> declared graph: api->core; backend->api,core; admin->backend,core;
#    promotions->core; legacy_promotions->api,core; sample->core  (9 edges)

# 4. Merge convention: 434 merges in last 2000 commits, subjects 'Merge pull request #N'
#    -> merge-commit
git log --max-count=2000 --pretty='%P|%s' | awk -F'|' '{n=split($1,a," "); if(n>1) m++} END {print m}'
git log --merges --max-count=5 --pretty='%s'

# 5. Activity gates
git log --since="24 months ago" --no-merges --oneline | wc -l   # -> 1419
git log --oneline | wc -l                                       # -> 29336

# 6. Actual graph + module-graph metrics (constant-resolution scan)
# -> data/raw/solidus/graph.json (edges, fan-in/out, SCC, instability, newman_q)
python3 scripts/solidus_graph.py workdir/solidus > data/raw/solidus/graph.json

# 7. Violation spot-checks (undeclared edges are real; core->backend/api mostly
#    defined?()-guarded soft references in generators/installer)
grep -rnE "Spree::Admin|Spree::Backend" core/app core/lib | head -12
grep -rnE "Spree::Api" core/app core/lib | head -8

# 8. CCI (N=50, N=200, 12 months, per-PR over last 50 PR merges)
python3 scripts/solidus_cci.py workdir/solidus > data/raw/solidus/cci.json
# -> n50 0.0455 (22 counted), n200 0.144 (125), months12 0.1104 (308), per_pr 0.1778 (45)

# 9. Study A evidence greps
cat .github/CODEOWNERS                                          # -> '* @solidusio/core-team'
grep -riE "packwerk|import-linter|deptrac" --include="*.yml" --include="*.rb" -l .   # -> none
grep -riE "prometheus|statsd|ddtrace|opentelemetry|yabeda|newrelic|datadog" Gemfile */solidus_*.gemspec  # -> none
grep -rnEil "saga|outbox|compensat" core/app core/lib api/app   # -> none
ls */db                                                          # -> migrate dirs in core, api, legacy_promotions, promotions
sed -n '1,80p' .github/workflows/test.yml                        # per-gem jobs, no path filters
grep -nE "lib_name|run:|cd " .github/workflows/test_solidus.yml  # 'cd <lib_name>' isolated per-gem test
ls */.rubocop.yml .rubocop.yml                                   # root + storefront only

# 10. Contract stability (v4.6.0 -> v4.7.0, constant surface per module)
git tag --sort=-creatordate | head -12
git worktree add ../solidus-v4.6.0 v4.6.0
git worktree add ../solidus-v4.7.0 v4.7.0
# inline python (same camelization as solidus_graph.py) diffing per-module constant sets
# -> overall 938/939 = 0.9989; promotions 110/111 = 0.991; all other modules 1.0

# 11. ISI sample sites (see data/raw/solidus/isi-sample.md for snippets + classification)
grep -rnE "Spree::[A-Z]" backend/app/controllers/spree/admin/orders_controller.rb | head -2
grep -rnE "Spree::[A-Z]" promotions/app/models/solidus_promotions/promotion.rb | head -3
grep -rnE "Spree::[A-Z]" legacy_promotions/app/models/spree/promotion.rb | head -3
grep -rnE "Spree::[A-Z]" admin/app/components/solidus_admin/orders/index/component.rb | head -2
grep -rnE "Spree::[A-Z]" api/app/controllers/spree/api/orders_controller.rb | head -3
grep -rnE "Spree::Promotion\b|SolidusLegacyPromotions" promotions/app promotions/lib | grep -v spec | head -4
grep -rnE "SolidusAdmin" legacy_promotions/app legacy_promotions/lib | head -4
grep -rnE "SolidusAdmin" promotions/app promotions/lib | head -4
grep -rnE "Spree::Admin|Spree::Backend" legacy_promotions/app legacy_promotions/lib | head -4
grep -rnE "Spree::Admin|Spree::Backend" core/app core/lib | grep -vE "templates|generators|#" | head -4

# 12. Cleanup
git worktree remove ../solidus-v4.6.0 --force
git worktree remove ../solidus-v4.7.0 --force
