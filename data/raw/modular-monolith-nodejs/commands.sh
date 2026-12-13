#!/usr/bin/env bash
# Repo: mgce/modular-monolith-nodejs
# URL: https://github.com/mgce/modular-monolith-nodejs.git
# SHA: 83adcbcf87f66668b4509c743a8907a7d35a0743
# Clone date: 2026-07-17
# Executed from the lab root. Tool versions: cloc 2.x (homebrew), node v22.9.0,
# npm/npx 10.8.3, dependency-cruiser 16.10.4, typescript 5.x, python3 (stdlib),
# git 2.x. ISI/two-stage sampling seed: 20260717.

# --- clone + pin -------------------------------------------------------------
git clone --filter=blob:none https://github.com/mgce/modular-monolith-nodejs.git workdir/modular-monolith-nodejs
cd workdir/modular-monolith-nodejs
git rev-parse HEAD                      # 83adcbcf87f66668b4509c743a8907a7d35a0743
git log -1 --format='%ci'               # 2022-08-02 (last commit; repo dormant)
git log --format='%ci' | tail -1        # 2021-04-03 (first commit)

# --- LOC ---------------------------------------------------------------------
# loc_total: repo-wide code minus vendored/generated; pnpm-lock.yaml (7123 lines,
# common/config/rush/) subtracted from the YAML count => 12094 - 7123 = 4971
cloc --json --fullpath --not-match-d '(node_modules|build|dist|common/scripts)' .
# loc_application: TS+JS in src/, tests excluded => 3018
cloc --json --fullpath --not-match-d '(node_modules|build|dist)' \
     --not-match-f '\.test\.ts$' --include-lang=TypeScript,JavaScript src
find src -name "*.test.ts" | wc -l      # 3 test files + src/app/travelhoop/src/tests

# --- declared graph (workspace manifests) ------------------------------------
head -60 rush.json                      # 10 projects
for p in src/app/scheduler src/app/travelhoop src/shared/abstract-core \
         src/shared/infrastructure src/shared/kernel src/modules/couch \
         src/modules/user src/modules/review src/modules/booking; do
  python3 -c "import json;d=json.load(open('$p/package.json'));print(d['name'],[k for k in list(d.get('dependencies',{}))+list(d.get('devDependencies',{})) if k.startswith('@travelhoop')])"
done
# => 17 inter-package dependency edges (toolchain devDep excluded)

# --- actual graph (dependency-cruiser, tool-resolved) ------------------------
# Repo tsconfigs extend a node_modules include (not installed); synthetic
# tsconfig.depcruise.json written at repo root with paths @travelhoop/* -> src trees
# (content reproduced in data/module-maps/modular-monolith-nodejs.md notes).
npm install dependency-cruiser@16 typescript@5   # in a scratch prefix
depcruise --no-config --ts-config tsconfig.depcruise.json --ts-pre-compilation-deps \
  --output-type json src > data/raw/modular-monolith-nodejs/depcruise.json
# sensitivity run WITHOUT --ts-pre-compilation-deps: 45 cross-module sites vs 125
# (~64% of cross-module references are type-only / compilation-elided)

# --- module graph + metrics (python3 stdlib over depcruise.json) -------------
# collapse file graph -> module graph via module-maps/modular-monolith-nodejs.json
# prefixes; exclude *.test.ts and */tests/*; compute:
#   edges_actual=13, violations=0, declared_unused=4 (app->user/couch/booking/review,
#   runtime-wired via module.loader.ts), fan-in/out, instability_mean=0.661 over 8
#   connected modules, attraction=6/9=0.667, Tarjan SCC cycles=0,
#   newman_q=0.492 (208 file nodes, 418 undirected edges, module partition),
#   api_boundary_ratio=125/125=1.0 (all cross-module imports via @travelhoop/* barrels)
# outputs: data/raw/modular-monolith-nodejs/module-graph.json

# --- public surface / complexity concentration -------------------------------
# barrel-closure export count per package entrypoint (regex over export statements):
# booking=1 couch=1 review=1 user=1 abstract-core=15 infrastructure=31 shared-kernel=7
# concentration = 31 / mean(8.14) = 3.807

# --- contract stability ------------------------------------------------------
git tag                                  # empty => n/c no-release-tags

# --- CCI ---------------------------------------------------------------------
git log --name-only --no-merges --pretty=format:'@%H|%ci'
# 79 non-merge commits, 66 touching mapped module files (lockfiles/build excluded)
# n50: last 50 mapped commits, 37 touch >=2 modules => CCI=0.740 (mean span 2.76)
# n200: only 66 mapped commits => n/c insufficient-history
# 12mo window anchored 2025-07-17 (clone date - 12mo, pilot convention): 0 commits
#   => n/c insufficient-history
git log --oneline --merges | wc -l       # 0 merges
git log --no-merges --format='%s' | grep -cE '\(#[0-9]+\)$'   # 0 PR suffixes
# => merge_convention=rebase (linear), per-PR CCI n/c no-pr-linkage

# --- string reference channels -----------------------------------------------
grep -rn "asClass(\|asFunction(\|asValue(\|registerAsArray" src --include="*.ts" | grep -v test | wc -l   # 49 DI registrations (awilix)
grep -rn "\.resolve(\|cradle" src --include="*.ts" | grep -v test | wc -l                                  # 4 string resolves
grep -rn -A3 "getSubscribedEvents" src/modules --include="*.ts" | grep "name:"                             # 5 event-name subscriptions
grep -rn "messageBroker.publish\|\.publish(" src --include="*.ts" | grep -v "test\|message-broker.ts\|message-dispatcher"  # 2 publishes
# dynamic module loading: src/app/travelhoop/src/module.loader.ts (readdirSync+require) = 1
# entity-schema glob loading: src/app/travelhoop/src/config/db-config.ts lines 14,17 = 2
grep -rn "httpClient" src/app/scheduler/src --include="*.ts" | grep -v "http.client.ts"                    # 1 internal HTTP call site

# --- adoption evidence -------------------------------------------------------
ls .github/workflows 2>/dev/null; ls -a | grep -iE "travis|circle|gitlab"   # no CI
find src -name "CODEOWNERS"                                                  # none
grep -rln "outbox\|saga\|compensat" src --include="*.ts"                     # none
grep -rln "prom-client\|opentelemetry\|statsd\|dd-trace" src common tools    # none
ls docs/adr                                                                  # 5 ADRs incl. 0005 local event contracts

# --- ISI sampling ------------------------------------------------------------
# python3: seed 20260717; pairs weighted by site count from depcruise.json cross
# sites (non-test), one uniform site per draw, 10 draws; snippets read with head -20;
# classifications in data/raw/modular-monolith-nodejs/isi-sample.md => ISI 5/10 = 0.5

# smell study eligibility gate on the calibration reference, 2026-12-06
# Instrument check of gates G-3 (table ownership) and G-4 (application shell) of
# analysis/SMELL-RULEBOOKS.md, Part 1 with Amendments 1 to 4. Executed from the lab
# root. Read-only on the clone; files are read from the pinned tree with
# git ls-tree / git grep / git show. python3.13 with tree-sitter 0.26.1 and
# tree-sitter-language-pack 1.25.2 (typescript grammar).
git -C workdir/modular-monolith-nodejs rev-parse HEAD   # equals the sha of data/raw/modular-monolith-nodejs/metrics.json
python3.13 scripts/smells_gate_tsjs_b.py --self-check
python3.13 scripts/smells_gate_tsjs_b.py modular-monolith-nodejs   # writes data/raw/modular-monolith-nodejs/smells/gate.json
# Cross-check only (not the table source): the migrations create the same 9 tables and drop or rename none.
git -C workdir/modular-monolith-nodejs grep -h -o -E 'create table "[A-Za-z_]+"|drop table|rename to' 83adcbcf87f66668b4509c743a8907a7d35a0743 -- src/app/travelhoop/src/migrations | sort
# The scheduler index.ts counted as shell is an empty file (prints 0).
git -C workdir/modular-monolith-nodejs cat-file -s 83adcbcf87f66668b4509c743a8907a7d35a0743:src/app/scheduler/src/index.ts
# Matcher check: frozen_matcher and the matcher of the gate script agree on all 323 files of the pinned tree (prints 0);
# the 4 test files under src/ are excluded by the map and get no module.
python3.13 -c "
import json, subprocess, sys
sys.path.insert(0, 'scripts')
from smells_gate import frozen_matcher
from git_cci import match_module
mm = json.load(open('data/module-maps/modular-monolith-nodejs.json'))
f = frozen_matcher('modular-monolith-nodejs', mm)
files = subprocess.run(['git', '-C', 'workdir/modular-monolith-nodejs', 'ls-tree', '-r', '--name-only', mm['sha']], capture_output=True, text=True, check=True).stdout.splitlines()
print(sum(f(p) != match_module(p, mm['modules'], tuple(mm['exclude'])) for p in files))
print([p for p in files if p.startswith('src/') and f(p) is None])
"
# Regression of the edited script: the four corpus adapters reproduce their gate.json byte for byte.
for r in n8n outline strapi vendure; do python3.13 scripts/smells_gate_tsjs_b.py $r; done
git diff --stat -- data/raw/n8n/smells data/raw/outline/smells data/raw/strapi/smells data/raw/vendure/smells   # empty

# rerun 2026-12-06 after Amendments 5 and 6 (analysis/SMELL-RULEBOOKS.md): same gate commands as above; output unchanged unless the amendment text says otherwise

# rerun 2026-12-07 under Amendment 8 (ownership chain)
python3.13 scripts/smells_gate_tsjs_b.py --self-check
python3.13 scripts/smells_gate_tsjs_b.py modular-monolith-nodejs   # writes data/raw/modular-monolith-nodejs/smells/gate.json

# rerun 2026-12-07 under Amendment 9 (ownership chain readings)
python3.13 scripts/smells_gate_tsjs_b.py --self-check
python3.13 scripts/smells_gate_tsjs_b.py modular-monolith-nodejs   # writes data/raw/modular-monolith-nodejs/smells/gate.json

# 2026-12-07 data-family extractor (I5)
python3.13 scripts/smells_data_typeorm.py --selftest
python3.13 scripts/smells_data_typeorm.py modular-monolith-nodejs   # writes data/raw/modular-monolith-nodejs/smells/data.json
python3.13 scripts/smells_data.py data/raw/modular-monolith-nodejs/smells   # writes values_data.json (no graph.json, pair rate left empty)
# mutation check (instrument check; <scratch> is a directory outside the repository)
python3.13 scripts/smells_data_typeorm.py --mutate workdir/modular-monolith-nodejs <scratch>/mut-mmn
python3.13 scripts/smells_data_typeorm.py modular-monolith-nodejs --root <scratch>/mut-mmn --out <scratch>/out-mmn

# 2026-12-13 symbol graph (I2): BE1 symbol reading and EV3
python3.13 scripts/smells_symbols_tsjs_b.py --selftest
# mutation check (instrument check; <scratch> is a directory outside the repository)
python3.13 scripts/smells_symbols_tsjs_b.py --mutate workdir/modular-monolith-nodejs <scratch>/symb-mut-mmn
python3.13 scripts/smells_symbols_tsjs_b.py modular-monolith-nodejs --root <scratch>/symb-mut-mmn --out <scratch>/symb-out-mmn
python3.13 scripts/smells_symbols_tsjs_b.py modular-monolith-nodejs   # writes data/raw/modular-monolith-nodejs/smells/symbols.json and values_symbols.json
