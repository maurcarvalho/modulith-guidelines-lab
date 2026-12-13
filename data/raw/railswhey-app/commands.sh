#!/usr/bin/env bash
# Reproducibility log: railswhey/app
# Clone URL: https://github.com/railswhey/app
# Pinned SHA: 8729e33504c722ffb4dd73cb40bcbb66faf87356 (branch main = stage 7D);
#   each of the 28 stage branches is pinned separately in stages.txt
#   (branch, SHA, commit date) and in data/module-maps/railswhey-app.md.
# Clone date: 2026-12-05
# Group: D (supplementary staged reference, added after the calibration verdict
# and the data freeze). One repository, 28 measured systems: branches 1A..7D are
# the same Rails application at increasing designed structure. Per-stage outputs
# in <stage>/; module maps in data/module-maps/railswhey-app-<stage>.json with the
# series log data/module-maps/railswhey-app.md.
# All commands run from the lab root. Tools: git 2.43.0, python3.13 (3.13.18),
# networkx 3.6.1, cloc 2.12, ripgrep 14.1.0 (deviation from the pins logged in
# scripts/ENVIRONMENT.md).
# NOTE: the application was not booted (no bundle install, no autoloader run);
# the reference ships no architecture test or boundary checker to execute.

set -euo pipefail

## 1. Clone (full: 30 single-commit branches) and pin every stage branch
git clone https://github.com/railswhey/app workdir/railswhey-app
git -C workdir/railswhey-app rev-parse HEAD   # 01208b8b... (branch MAP, docs only)
git -C workdir/railswhey-app log --oneline origin/main | wc -l   # 1: one commit per branch
mkdir -p data/raw/railswhey-app workdir/railswhey-stages
git -C workdir/railswhey-app for-each-ref --format='%(refname:short) %(objectname) %(committerdate:short)' refs/remotes/origin \
  | grep -E '^origin/[1-7][A-G]-' | sed 's|^origin/||' > data/raw/railswhey-app/stages.txt   # 28 lines
# Out of scope: 0A, 0B (scaffolding and test tooling), MAP (docs), main (= 7D SHA).

## 2. Extract each stage tree at its pinned SHA (no checkout of the clone)
while read -r b sha d; do
  mkdir -p "workdir/railswhey-stages/$b"
  git -C workdir/railswhey-app archive "$sha" | tar -x -C "workdir/railswhey-stages/$b"
done < data/raw/railswhey-app/stages.txt

## 3. Module maps, from file paths only (frozen and committed before step 5)
python3.13 scripts/railswhey_map.py
# -> data/module-maps/railswhey-app-{1A..7D}.json ; rationale: data/module-maps/railswhey-app.md

## 4. LOC per stage (cloc 2.12). loc_total = whole tree minus vendored/runtime
##    dirs; loc_application = Ruby + ERB + JavaScript outside tests, docs, db,
##    config, bin, e2e, public (templates count toward the size number although
##    the module graph scopes them out). scripts/cloc_stable.py drops cloc's timing
##    header fields so the stored record is byte-stable.
for d in workdir/railswhey-stages/*/; do
  c=$(basename "$d" | cut -d- -f1); mkdir -p "data/raw/railswhey-app/$c"
  cloc --json --quiet --fullpath --not-match-d '/(node_modules|vendor|storage|tmp|log)(/|$)' "$d" \
    | python3.13 scripts/cloc_stable.py > "data/raw/railswhey-app/$c/cloc-full.json"
  cloc --json --quiet --fullpath --include-lang=Ruby,ERB,JavaScript \
    --not-match-d '/(node_modules|vendor|storage|tmp|log|test|docs|db|config|bin|e2e|public|script)(/|$)' "$d" \
    | python3.13 scripts/cloc_stable.py > "data/raw/railswhey-app/$c/cloc-app.json"
done

## 5. Actual graph, documented-prohibition check, graph health, Newman Q, channels
##    (identical instrument across all 28 stages)
python3.13 scripts/railswhey_graph.py
# -> data/raw/railswhey-app/<stage>/graph.json

## 6. Scan verification (graph_precision: scan-verified)
##    (a) 18 randomly drawn resolved sites (6 each from stages 6G, 7C, 7D) plus the 40
##        ISI sites read against the source: 58 of 58 resolve to the correct owner file.
##    (b) independent grep for the stage 7D zero-violation result (all three empty):
S=workdir/railswhey-stages/7D-shared-kernel
rg -n "\b(User|Workspace)\b" $S/app/models/account $S/app/models/account.rb $S/app/mailers/account || true
rg -n "\b(Account|Workspace)\b" $S/app/models/user $S/app/models/user.rb || true
rg -n "\b(Account|User)\b" $S/app/models/workspace $S/app/models/workspace.rb $S/app/mailers/workspace || true
##    (c) kernel-to-engine references outside the map (composition root, guarded):
rg -n "Web::|API::" $S/app $S/lib -g '*.rb' || true           # empty
rg -n "defined\?\((Web|API)::Engine\)" $S/config/routes.rb    # 2 guarded mount lines

## 7. ISI sampling (protocol step 9, seed 42, two-stage) at stages 6G and 7D
python3.13 scripts/railswhey_isi.py 6G 7D
# -> <stage>/isi-drawn.json ; classifications recorded in isi-classified.json
#    6G: 1 contract, 18 model, 1 functional of 20 ; 7D: 2 contract, 15 model, 3 functional of 20

## 8. Study A adoption evidence at the representative stage -> 7D/adoption.json
grep -n -i "otel\|opentelemetry\|prometheus\|statsd\|yabeda\|ddtrace\|packwerk\|path:" $S/Gemfile
cat $S/config/ci.rb
grep -n "database:\|migrations_paths" $S/config/database.yml
ls $S/db/*schema.rb
cat $S/lib/orchestrator.rb
ls $S/.github $S/CODEOWNERS 2>&1 || true                       # both absent
for c in 7A 7B 7C; do ls workdir/railswhey-stages/$c-*/db/*schema.rb; done

## 9. CCI: NOT computed. Every stage branch holds exactly one commit, so no
##    window exists: {"nc": "insufficient-history"} in every metrics.json.
##    Contract stability: no tags -> {"nc": "no-release-tags"}.
git -C workdir/railswhey-app tag | wc -l                       # 0

## 10. Assemble metrics.json per stage, the ISI logs, and the series table
python3.13 scripts/railswhey_metrics.py
# -> <stage>/metrics.json (28), 6G/isi-sample.md, 7D/isi-sample.md, series.json, series-table.md

## 11. Syntax-tree cross-check of the stage graphs (same method as extension E2,
##     outside its pre-registered scope): tree-sitter 0.26.1, tree-sitter-language-pack 1.25.2
python3.13 scripts/railswhey_ast_crosscheck.py
# -> ast-crosscheck.json ; 24 of 24 stages: control reproduces the stored edges,
#    edge sets, site counts and all compared metrics identical; 0 parse errors in 1,775 file reads

## 12. Monotonicity report -> data/raw/railswhey-app/monotonicity.md (prose over series-table.md)

# smell study eligibility gate on the calibration reference, 2026-12-06
# (analysis/SMELL-RULEBOOKS.md Part 1: G-3 table ownership and G-4 application
# shell only; instrument check, the reference is not a corpus repository).
# The clone of step 1 was recreated with the same command; all 28 pinned SHAs
# of stages.txt are present and still equal to their branch heads:
git clone https://github.com/railswhey/app workdir/railswhey-app
while read -r b sha d; do git -C workdir/railswhey-app cat-file -e "$sha^{commit}"; done < data/raw/railswhey-app/stages.txt
# Every file is read with git show at the stage SHA (no checkout, no stage tree).
python3.13 scripts/smells_gate_rails.py --selftest
for s in $(cut -d- -f1 data/raw/railswhey-app/stages.txt); do
  python3.13 scripts/smells_gate_rails.py railswhey-app "$s"
done
# -> data/raw/railswhey-app/<stage>/smells/gate.json (28)

# rerun 2026-12-06 after Amendments 5 and 6 (analysis/SMELL-RULEBOOKS.md): same gate commands as above; output unchanged unless the amendment text says otherwise

# rerun 2026-12-07 under Amendment 8 (ownership chain)
python3.13 scripts/smells_gate_rails.py --selftest
for s in $(cut -d- -f1 data/raw/railswhey-app/stages.txt); do
  python3.13 scripts/smells_gate_rails.py railswhey-app "$s"
done

# rerun 2026-12-07 under Amendment 9 (ownership chain readings)
python3.13 scripts/smells_gate_rails.py --selftest
for s in $(cut -d- -f1 data/raw/railswhey-app/stages.txt); do
  python3.13 scripts/smells_gate_rails.py railswhey-app "$s"
done

# 2026-12-07 data-family extractor (I5)
python3.13 scripts/smells_data_rails.py --selftest
for s in 5C 6G 7D; do
  python3.13 scripts/smells_data_rails.py railswhey-app "$s"
  python3.13 scripts/smells_data.py "data/raw/railswhey-app/$s/smells" "data/raw/railswhey-app/$s/graph.json"
done
# mutation check (instrument check; trees live outside the repository, $T is a scratch directory)
# git -C workdir/railswhey-app archive 2c10b67abbe7c47805df517dfda1c6630f7b536e | tar -x -C "$T/src-5C"
# git -C workdir/railswhey-app archive 8729e33504c722ffb4dd73cb40bcbb66faf87356 | tar -x -C "$T/src-7D"
# python3.13 scripts/smells_data_rails.py railswhey-app 5C --mutate "$T/src-5C" "$T/dst-5C"
# python3.13 scripts/smells_data_rails.py railswhey-app 7D --mutate "$T/src-7D" "$T/dst-7D"
