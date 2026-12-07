#!/bin/bash
# Screening commands: instructure/canvas-lms
# Clone URL: https://github.com/instructure/canvas-lms.git
# Pinned SHA: 1c9f0bb8013ed69c4f2efe11fd483025469b7e6c
# Clone date: 2026-07-17
# Phase 2 SCREENING only (blind rule: no Study B metrics computed).
# Execute from the lab root. Tools: git 2.x, cloc 2.10, python3.

# 1. Clone (full history, no old blobs)
git clone --filter=blob:none https://github.com/instructure/canvas-lms.git workdir/canvas-lms
cd workdir/canvas-lms

# 2. Pin SHA + history depth (gate a)
git rev-parse HEAD                              # 1c9f0bb8013ed69c4f2efe11fd483025469b7e6c
git log --reverse --format=%ci | head -1        # 2011-01-31 -> ~15.2 years
git log -1 --format=%ci                         # 2026-04-30

# 3. Activity gate (b): non-merge commits, 24 months, bot audit (Amendment 2)
git log --no-merges --since="24 months" --oneline | wc -l          # 15752
git log --no-merges --since="24 months" --format='%an|%ae' \
  | grep -icE '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk|svc\.|jenkins|service'
# -> only Jenkins|svc.cloudjenkins@instructure.com, 3566 commits (translation sync)
# commits24mo (bot-excluded) = 15752 - 3566 = 12186

# 4. Monolith gate (c): single Rails deployable
head config.ru                                   # run Rails.application
ls Gemfile.d/                                    # gems path-loaded into one process
ls docker-compose.yml Dockerfile.production      # one deployable image

# 5. LOC gates (d): canonical cloc invocations (cloc 2.10)
# loc_total: repo-wide minus vendored
cloc --json --quiet --fullpath \
  --not-match-d='(^|/)(vendor|node_modules|\.git|tmp|log)(/|$)' . \
  > cloc_total.json   # SUM code = 4486505 (YAML locales dominate: 1.71M)
# loc_application: source only, minus tests/locales/assets/docs/public
cloc --json --quiet --fullpath \
  --not-match-d='(^|/)(vendor|node_modules|\.git|tmp|log|public|doc|spec|__tests__|__mocks__|fixtures)(/|$)|config/locales|packages/translations' \
  --not-match-f='(_spec|\.test|\.spec)\.(rb|js|jsx|ts|tsx)$|Gemfile\.lock|yarn\.lock' . \
  > cloc_app.json
# loc_application = source languages only (Ruby 300509 + ERB 43136 +
# TypeScript 378547 + JavaScript 153541 + JSX 119028 + SCSS 39075 + CSS 1520 +
# Handlebars 9005 + GraphQL 6386) = 1050747
# NOTE: the two cloc runs must be sequential; concurrent runs interfered
# (empty/truncated JSON) on first attempt and were re-run.

# 6. Module-map gate (e): 52 gems with gemspecs + 6 plugin engines = 58 named
for d in gems/*/; do n=$(basename $d); [ "$n" = "plugins" ] && continue; \
  ls $d*.gemspec >/dev/null 2>&1 && echo "$n"; done | wc -l          # 52
for d in gems/plugins/*/; do ls $d*.gemspec >/dev/null 2>&1 && basename $d; done  # 6
find . -maxdepth 2 -name "packwerk.yml" -o -maxdepth 2 -name "package.yml"        # none

# 7. module_map_coverage (named / mapped, Ruby backend rb+erb, tests excluded)
find gems -type f \( -name '*.rb' -o -name '*.erb' \) \
  | grep -vE '(^|/)(spec|spec_canvas|test)(/|$)' | wc -l             # 420
find app lib config db script -type f \( -name '*.rb' -o -name '*.erb' \) \
  | grep -vE '(^|/)(spec|test)(/|$)' | wc -l                         # 3568
# coverage = 420 / (420+3568) = 0.105

# 8. Merge convention
git log --since="24 months" --oneline --merges | wc -l               # 0 -> rebase
git log -5 --format='%b' | grep -c Change-Id                         # 5 (Gerrit)

# 9. Enforcement evidence
grep -n "vendored" Jenkinsfile                    # line 603: /Canvas/test-suites/vendored-gems
cat build/new-jenkins/test-gems.sh                # errexit -> gems/test_all_gems.sh
cat gems/test_all_gems.sh                         # per-gem isolated test.sh, non-zero on failure
cat gems/bookmarked_collection/Gemfile            # path: deps between gems (declared edges)
ls .github/workflows                              # frontend.yml, claude*.yml, stale.yml only

# ============================================================================
# Phase 3 FULL EVALUATION commands (2026-07-18), executed from the lab root.
# Repo: https://github.com/instructure/canvas-lms.git
# Pinned SHA: 1c9f0bb8013ed69c4f2efe11fd483025469b7e6c (clone date 2026-07-17)
# Tools: git 2.50.1 (Apple Git-155), cloc 2.10, python3 3.9.4 (stdlib only), BSD grep.
# ============================================================================

# 0. Verify pin
git -C workdir/canvas-lms rev-parse HEAD   # 1c9f0bb8013ed69c4f2efe11fd483025469b7e6c

# 1. LOC re-verification (identical invocations to the screening block above;
#    reproduced loc_total=4486505, loc_application=1050747; language breakdowns
#    extracted from cloc_total.json / cloc_app.json into metrics.json)

# 2. CCI (canonical: residual included as a module; Amendment 2 pattern extended
#    with the svc.cloudjenkins service account found at screening)
python3 - <<'PYEOF'
import json
mm = json.load(open("data/module-maps/canvas-lms.json"))
aug = {"modules": dict(mm["modules"]), "note": "generated from data/module-maps/canvas-lms.json: canonical 58 named modules + residual canvas-core added as a module for CCI (host<->gem co-change is the boundary signal)"}
aug["modules"]["canvas-core"] = mm["residual_globs"]
json.dump(aug, open("data/raw/canvas-lms/cci-map.json", "w"), indent=1)
PYEOF
python3 scripts/git_cci.py --repo workdir/canvas-lms --map data/raw/canvas-lms/cci-map.json \
  --pin-date 2026-07-17 \
  --exclude-authors '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|svc\.cloudjenkins' \
  > data/raw/canvas-lms/cci-with-residual.json
# -> n50=0.0 n200=0.07 months12=0.0636 (2971 commits); pr_linkage 0.0006 -> per_pr n/c
# Sensitivity variant: named gems only (frozen map as-is)
python3 scripts/git_cci.py --repo workdir/canvas-lms --map data/module-maps/canvas-lms.json \
  --pin-date 2026-07-17 \
  --exclude-authors '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|svc\.cloudjenkins' \
  > data/raw/canvas-lms/cci-named-only.json
# -> n50=0.52 n200=0.53 months12=0.5547 (274 commits)

# 3. Actual + declared dependency graph (constant-resolution scan; method and
#    precision limits in the script docstring; development-time fixes and edge
#    spot-verification logged in data/module-maps/canvas-lms.md Phase 3 addendum)
python3 scripts/canvas_graph.py workdir/canvas-lms data/module-maps/canvas-lms.json \
  > data/raw/canvas-lms/graph.json
# -> 86 actual edges (49 host->gem / 13 gem->host / 24 gem->gem), 98 declared,
#    19 violations (1+13+5), 31 declared-unused, newman_q 0.036, 1 SCC size 12

# 4. Module-graph metrics (fan/instability/attraction/SCC/god/CC proxy) computed
#    from graph.json with the stdlib snippet stored in scripts/ENVIRONMENT.md
#    conventions; full snippet preserved below for reproduction
python3 - <<'PYEOF'
import json, statistics
from collections import defaultdict
g = json.load(open("data/raw/canvas-lms/graph.json"))
mods = g["modules"]; R = "canvas-core"
E = set((e["src"], e["dst"]) for e in g["edges"])
def metrics(nodes, E):
    fi = {m: 0 for m in nodes}; fo = {m: 0 for m in nodes}
    for s, d in E:
        if s in fi and d in fi: fo[s] += 1; fi[d] += 1
    med_fi = statistics.median(sorted(fi.values())); med_fo = statistics.median(sorted(fo.values()))
    inst = [fo[m]/(fi[m]+fo[m]) for m in nodes if fi[m]+fo[m] > 0]
    adj = defaultdict(list); radj = defaultdict(list)
    for s, d in E: adj[s].append(d); radj[d].append(s)
    seen, order = set(), []
    for n in nodes:
        if n in seen: continue
        stack = [(n, iter(adj[n]))]; seen.add(n)
        while stack:
            v, it = stack[-1]; adv = False
            for w in it:
                if w not in seen: seen.add(w); stack.append((w, iter(adj[w]))); adv = True; break
            if not adv: order.append(stack.pop()[0])
    comp = {}; c = 0
    for n in reversed(order):
        if n in comp: continue
        stack = [n]; comp[n] = c
        while stack:
            v = stack.pop()
            for w in radj[v]:
                if w not in comp: comp[w] = c; stack.append(w)
        c += 1
    members = defaultdict(list)
    for n, ci in comp.items(): members[ci].append(n)
    sccs = [m for m in members.values() if len(m) > 1]
    gods = [m for m in nodes if med_fi >= 1 and fi[m] > 3*med_fi]
    return dict(med_fi=med_fi, med_fo=med_fo, fi_max=max(fi.values()), fo_max=max(fo.values()),
                inst_mean=round(sum(inst)/len(inst), 4) if inst else None,
                attraction=round(max(fi.values())/len(nodes), 4), gods=gods,
                cycles=len(sccs), largest=max((len(m) for m in sccs), default=0),
                scc_list=[sorted(m) for m in sccs])
full = metrics(mods, E)
named = metrics([m for m in mods if m != R], set((s, d) for s, d in E if s != R and d != R))
cs = g["constants_per_module"]
ncs = {m: v for m, v in cs.items() if m != R}
print(json.dumps({"full": full, "named": named,
                  "cc_named": round(max(ncs.values())*len(ncs)/sum(ncs.values()), 4),
                  "cc_with_residual": round(max(cs.values())*len(cs)/sum(cs.values()), 4)}, indent=1))
PYEOF

# 5. ISI two-stage sample (seed 42, 20 sites; classification in isi-sample.md)
python3 scripts/canvas_isi_sample.py workdir/canvas-lms data/module-maps/canvas-lms.json 42 20

# 6. Study A adoption evidence
grep -n "path:" workdir/canvas-lms/Gemfile.d/*.rb                 # host-declared gem edges
sed -n '118,175p' workdir/canvas-lms/Gemfile.d/app.rb             # path "../gems" block (46 gems)
cat workdir/canvas-lms/Gemfile.d/plugins.rb                       # inline_plugins %w[] (6 engines)
grep -n "Vendored Gems" workdir/canvas-lms/Jenkinsfile            # blocking gate, line 595
head -30 workdir/canvas-lms/config/code_ownership.yml             # skip_codeowners_validation: true
grep -c "^/gems" workdir/canvas-lms/CODEOWNERS                    # 0 (frontend-only ownership)
grep -rn "inst_statsd\|datadog" workdir/canvas-lms/Gemfile.d/app.rb
grep -rniE "filesChanged|git diff" workdir/canvas-lms/build/new-jenkins/*.sh  # path-filtered CI
find workdir/canvas-lms/gems -type d -name migrate                # empty -> no schema separation
git -C workdir/canvas-lms tag | wc -l                             # 34029; release/DATE.N -> no semver

# 7. Channel counts (string_reference_channels in metrics.json)
cd workdir/canvas-lms
grep -rE "\.constantize|\.safe_constantize|const_get" app lib --include="*.rb" | grep -v "^\s*#" | wc -l   # 81
grep -rE "\.constantize|\.safe_constantize|const_get" gems --include="*.rb" | grep -v spec | grep -v "^\s*#" | wc -l  # 19
grep -rE "^\s*acts_as_list" app --include="*.rb" | wc -l          # 21
grep -rE "^\s*has_attachment" app --include="*.rb" | wc -l        # 4
grep -rE "^\s*simply_versioned" app --include="*.rb" | wc -l      # 12
grep -rE "^\s*(has_a_broadcast_policy|set_broadcast_policy)" app --include="*.rb" | wc -l  # 64
grep -rE "suspend_callbacks" app lib --include="*.rb" | grep -v "#" | wc -l   # 36
grep -rE "^\s*acts_as_url" app --include="*.rb" | wc -l           # 1
grep -rE "^\s*add_crumb" app/controllers --include="*.rb" | wc -l # 154
grep -rE "^\s*set_policy" app --include="*.rb" | wc -l            # 74
grep -rE "^\s*workflow do" app --include="*.rb" | wc -l           # 83
grep -rn "Canvas::Plugin\.register" gems/plugins --include="*.rb" | grep -v spec_canvas | wc -l  # 4
# class_name cross-module (2), defined? guards (4), monkey-patch reopens (80):
# from graph.json fields classname_string_sites / guarded_sites / monkey_patch_defs
cd ../..

# --- smell study eligibility gate (2026-12-05) ---
# Gates G-3 (table ownership) and G-4 (application shell) of analysis/SMELL-RULEBOOKS.md Part 1.
# Structure only; read-only on the clone. python3.13 + tree-sitter-language-pack (ruby grammar).
git -C workdir/canvas-lms rev-parse HEAD   # equals the sha pinned in data/repos.csv
python3.13 scripts/smells_gate_rails.py --selftest
python3.13 scripts/smells_gate_rails.py canvas-lms   # writes data/raw/canvas-lms/smells/gate.json

# --- smell study gate G-6, prospective-test preconditions (2026-12-05) ---
python3.13 scripts/smells_gate.py history canvas-lms
# rerun 2026-12-05 after Amendments 1 to 4 of analysis/SMELL-RULEBOOKS.md: same gate and history commands as above

# rerun 2026-12-06 after Amendments 5 and 6 (analysis/SMELL-RULEBOOKS.md): same gate commands as above; output unchanged unless the amendment text says otherwise

# rerun 2026-12-07 under Amendment 8 (ownership chain)
python3.13 scripts/smells_gate_rails.py canvas-lms
# 2026-12-07 frozen-based smell values (SC1, SC4, BE1, SC2), all corpus repositories in one run
# python3.13 scripts/smells_frozen.py

# rerun 2026-12-07 under Amendment 9 (ownership chain readings)
python3.13 scripts/smells_gate_rails.py canvas-lms
