# repo: redmine/redmine
# clone URL: https://github.com/redmine/redmine.git
# pinned SHA: 6f3e103efa044c3c35c1f2e438b97de08bf4ba62
# clone date: 2026-07-17
# phase: SCREENING only (blind rule: no Study B metrics computed)
# tools: git 2.x, cloc 2.10
# execution dir: lab root; repo cloned to workdir/redmine

# clone (full history, no old blobs; corpus screening needs history gates)
git clone --filter=blob:none https://github.com/redmine/redmine.git workdir/redmine

cd workdir/redmine

# pin + history depth (gate a): first commit 2006-06-28, HEAD 2026-07-15 -> ~20.1 years
git rev-parse HEAD
git log -1 --format='%ci'
git log --reverse --format='%ci' | head -1

# activity gate (b): non-merge commits in 24 months before pin date -> 1297
git log --no-merges --since="2024-07-17" --oneline | wc -l
# bot/service-account audit (Amendment 2): only two human committers, no bots
git log --no-merges --since="2024-07-17" --format='%an' | sort | uniq -c | sort -rn

# merge convention: 4 merge commits in 20 years; SVN-heritage linear history -> rebase
git log --merges --oneline | wc -l

# loc_total (gate d context): repo minus vendored/generated/runtime dirs -> SUM 239193
# (includes test/ Ruby and config/locales YAML)
cloc --json --quiet --fullpath --not-match-d '(^|/)(vendor|tmp|log|files|node_modules)(/|$)' .

# loc_application (gate d): additionally exclude test/; count code languages only
# (Ruby 48155 + ERB 17685 + JavaScript 6636 + CSS 4373 + HTML 36 = 76885;
#  YAML 77709 is config/locales i18n data -> excluded; SVG/Text/Perl/Python ancillary -> excluded)
cloc --json --quiet --fullpath --not-match-d '(^|/)(test|vendor|tmp|log|files|public/assets|node_modules)(/|$)' .
# verify YAML mass is locale data: config/locales alone = 75878 of 77709
cloc --json --quiet --include-lang=YAML config/locales

# module-map viability (gate e) evidence:
ls plugins/                             # -> README only ("Put your Redmine plugins here."); zero plugins at HEAD
find app/models -type d                 # -> flat; only repository/ (STI subclasses) + concerns/
find app/controllers -type d            # -> flat; only context_menus/
grep -n "project_module" lib/redmine/preparation.rb   # -> 10 feature toggles (permission maps), not code partitions
grep -il packwerk Gemfile               # -> no packwerk
# no engines/gemspecs in tree, no config/bounded_contexts.yml
# DECISION: no defensible module map (>=3 named domain modules); exclusion no-defensible-module-map
