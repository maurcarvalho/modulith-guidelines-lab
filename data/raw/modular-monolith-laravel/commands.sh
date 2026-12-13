#!/usr/bin/env bash
# Repo: avosalmon/modular-monolith-laravel
# URL: https://github.com/avosalmon/modular-monolith-laravel.git
# SHA: 10fa9e08c58468e5b0edb38a44b175cb542e5e46
# Clone date: 2026-07-17
# Run from the lab root. Tools: git 2.50.1, cloc 2.10, python3.13 (3.13.0), rg 14.1.1.
# deptrac (qossmic/deptrac-shim 0.24, the repo's own dev dependency) could NOT be
# executed: no PHP runtime and no running Docker daemon on the measurement machine.
# The graph was extracted by data/raw/modular-monolith-laravel/graph.py (PSR-4
# use-statement + inline-FQCN scan, comment lines excluded) and edges were manually
# spot-verified -> graph_precision = scan-verified.

set -euo pipefail

# 1. Clone (full history for CCI) and pin
git clone --filter=blob:none https://github.com/avosalmon/modular-monolith-laravel.git workdir/modular-monolith-laravel
git -C workdir/modular-monolith-laravel rev-parse HEAD   # 10fa9e08c58468e5b0edb38a44b175cb542e5e46

# 2. LOC (canonical exclusion list: data/module-maps/modular-monolith-laravel.json)
cd workdir/modular-monolith-laravel
cloc --json --fullpath --not-match-d '(^|/)(vendor|node_modules|storage|public|\.github|docker)(/|$)' . > ../../data/raw/modular-monolith-laravel/cloc-full.json
cloc --json --fullpath --not-match-d '(^|/)(vendor|node_modules|storage|public|\.github|docker|resources|database|config|routes|bootstrap)(/|$)|(^|/)(tests|Tests)(/|$)' app src > ../../data/raw/modular-monolith-laravel/cloc-app.json
cd ../..

# 3. History facts (merge convention, tags, PR linkage)
git -C workdir/modular-monolith-laravel tag                                    # (none) -> contract_stability n/c no-release-tags
git -C workdir/modular-monolith-laravel log --merges --oneline | wc -l         # 0 -> rebase convention
git -C workdir/modular-monolith-laravel log --no-merges --pretty=%s | grep -cE '\(#[0-9]+\)$'  # 4 of 115 -> per_pr n/c no-pr-linkage

# 4. Actual graph, declared-graph violations, graph health, channels
#    (seedless deterministic scan; writes graph.json)
python3.13 data/raw/modular-monolith-laravel/graph.py

# 5. CCI (windows n50/n200/12mo; denominator rule per playbook; writes cci.json)
python3.13 data/raw/modular-monolith-laravel/cci.py

# 6. Study A adoption greps (evidence in adoption.json)
cat workdir/modular-monolith-laravel/.github/workflows/pull-request.yml   # deptrac + pint + pest, blocking, PR-trigger only
ls workdir/modular-monolith-laravel/.github/CODEOWNERS 2>/dev/null || true  # absent
find workdir/modular-monolith-laravel/database workdir/modular-monolith-laravel/src -path '*igration*' -name '*.php'  # per-module migration dirs
grep -ril 'opentelemetry\|prometheus\|statsd\|newrelic\|datadog' --include='*.php' --include='*.json' workdir/modular-monolith-laravel | grep -v vendor || true  # none
grep -rn 'saga\|outbox\|compensat' -ril workdir/modular-monolith-laravel/src workdir/modular-monolith-laravel/app || true  # none

# 7. ISI sample: two-stage draw, seed 42, cap 10 (universe = 8 sites -> census);
#    inline script recorded here for reproduction
python3.13 - <<'EOF'
import random, re
from pathlib import Path
ROOT = Path("workdir/modular-monolith-laravel")
NAMED = ["Inventory","Order","Payment","Shipping"]
USE_RE = re.compile(r"^use\s+([A-Za-z0-9_\\]+)(?:\s+as\s+\w+)?\s*;")
sites=[]
for f in sorted(ROOT.rglob("src/*/**/*.php")):
    rel=f.relative_to(ROOT).as_posix()
    if "/Tests/" in rel: continue
    sm=rel.split("/")[1]
    for i,line in enumerate(f.read_text().splitlines(),1):
        m=USE_RE.match(line.strip())
        if m and m.group(1).startswith("Laracon\\"):
            dm=m.group(1).split("\\")[1]
            if dm in NAMED and dm!=sm:
                sites.append((f"{sm}->{dm}",rel,i,m.group(1)))
pairs={}
for s in sites: pairs.setdefault(s[0],[]).append(s)
rng=random.Random(42)
weights={p:len(v) for p,v in pairs.items()}
chosen=[]; seen=set()
while len(chosen)<10 and len(seen)<len(sites):
    p=rng.choices(list(weights), weights=[weights[k] for k in weights])[0]
    s=rng.choice(pairs[p])
    if (s[1],s[2]) in seen: continue
    seen.add((s[1],s[2])); chosen.append(s)
for s in chosen: print(s)
EOF

# smell study eligibility gate on the calibration reference, 2026-12-06
# G-3 table ownership and G-4 application shell (analysis/SMELL-RULEBOOKS.md, Part 1,
# Amendments 1 to 4). Instrument check only: the reference is not a corpus repository.
# Run from the lab root; the clone is read only, files are read with git show at the SHA.
git -C workdir/modular-monolith-laravel rev-parse HEAD   # equals the sha in data/raw/modular-monolith-laravel/metrics.json
python3.13 scripts/smells_gate_php.py --selftest
python3.13 scripts/smells_gate_php.py modular-monolith-laravel   # -> data/raw/modular-monolith-laravel/smells/gate.json
# regression: the four corpus adapters are byte-identical after the adapter was added
for r in koel sylius shopware magento2; do python3.13 scripts/smells_gate_php.py "$r"; done
git diff --stat data/raw/koel/smells data/raw/sylius/smells data/raw/shopware/smells data/raw/magento2/smells   # empty
# matcher check: the generic matcher of the gate against the scan scope and
# module_of_path of data/raw/modular-monolith-laravel/graph.py, file by file
python3.13 - <<'EOF'
import sys, json, subprocess, collections
sys.path.insert(0, 'scripts')
from smells_gate import frozen_matcher
stem = 'modular-monolith-laravel'
mm = json.load(open(f'data/module-maps/{stem}.json'))
f = frozen_matcher(stem, mm)
files = subprocess.check_output(['git', '-C', f'workdir/{stem}', 'ls-tree', '-r', '--name-only', mm['sha']], text=True).split()
NAMED = ["Inventory", "Order", "Payment", "Shipping"]
def graph_py(p):
    if not p.endswith('.php') or not p.startswith(('src/', 'app/')) or '/Tests/' in p:
        return None
    if p.startswith('src/'):
        m = p.split('/')[1]
        return m if m in NAMED else None
    return 'Common'
diff = [(p, f(p), graph_py(p)) for p in files if f(p) != graph_py(p)]
print('files', len(files), 'differ', len(diff), 'php differ', sum(d[0].endswith('.php') for d in diff))
print(collections.Counter(f(p) for p in files if p.endswith('.php')))
EOF
# -> files 201 differ 43 php differ 0 (the 43 are .gitkeep placeholders, which graph.py does not scan);
#    PHP files per module 17 / 36 / 7 / 8 / 18, as in data/module-maps/modular-monolith-laravel.md

# rerun 2026-12-06 after Amendments 5 and 6 (analysis/SMELL-RULEBOOKS.md): same gate commands as above; output unchanged unless the amendment text says otherwise

# rerun 2026-12-07 under Amendment 8 (ownership chain)
python3.13 scripts/smells_gate_php.py --selftest
python3.13 scripts/smells_gate_php.py modular-monolith-laravel   # -> data/raw/modular-monolith-laravel/smells/gate.json

# rerun 2026-12-07 under Amendment 9 (ownership chain readings)
python3.13 scripts/smells_gate_php.py --selftest
python3.13 scripts/smells_gate_php.py modular-monolith-laravel   # -> data/raw/modular-monolith-laravel/smells/gate.json

# 2026-12-07 data-family extractor (I5)
python3.13 scripts/smells_data_php_orm.py --selftest
python3.13 scripts/smells_data_php_orm.py modular-monolith-laravel   # -> data/raw/modular-monolith-laravel/smells/data.json
python3.13 scripts/smells_data.py data/raw/modular-monolith-laravel/smells data/raw/modular-monolith-laravel/graph.json   # -> values_data.json
# mutation check on a copy outside the lab tree ($SCRATCH is any empty directory)
python3.13 scripts/smells_data_php_orm.py --mutate workdir/modular-monolith-laravel $SCRATCH/modular-monolith-laravel
python3.13 scripts/smells_data_php_orm.py modular-monolith-laravel --root $SCRATCH/modular-monolith-laravel
# 2026-12-13 symbol graph (I2): BE1 symbol reading and EV3
python3.13 scripts/smells_symbols_php.py --selftest
python3.13 scripts/smells_symbols_php.py --mutate workdir/modular-monolith-laravel $SCRATCH/symphp-laravel-mut   # mutated copy outside workdir/
python3.13 scripts/smells_symbols_php.py modular-monolith-laravel --root $SCRATCH/symphp-laravel-mut   # mutation check (a)(b)(c)
python3.13 scripts/smells_symbols_php.py modular-monolith-laravel --list-bypassing   # -> data/raw/modular-monolith-laravel/smells/symbols.json, values_symbols.json
# the five commands above were repeated after the unresolved-reference rule was narrowed (same results)
