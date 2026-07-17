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
