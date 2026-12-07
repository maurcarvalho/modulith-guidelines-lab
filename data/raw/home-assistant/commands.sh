#!/usr/bin/env bash
# Repo: home-assistant/core
# Clone URL: https://github.com/home-assistant/core.git
# Pinned SHA: 57c3b9fc31a609ae1d4028f412b127fd492d6e49
# Clone date: 2026-07-17
# Stage: Phase 2 SCREENING only (blind rule: no dependency graph, no co-change, no ISI)
# Tools: git 2.50.1 (Apple Git-155), cloc 2.10, python3.13 (Homebrew 3.13.0)
# Execute from the lab root.

# --- Clone and pin ---------------------------------------------------------
git clone --filter=blob:none https://github.com/home-assistant/core.git workdir/home-assistant
cd workdir/home-assistant
git rev-parse HEAD                          # 57c3b9fc31a609ae1d4028f412b127fd492d6e49
git log -1 --format='%ci'                   # 2026-07-17 18:45:33 -0400
git log --reverse --format='%ci' | head -1  # 2013-09-17 00:32:51 -0700 -> 12.8 years history

# --- Gate (b): activity, 24 months, non-merge, bot-excluded ----------------
git log --no-merges --since=2024-07-17 --format='%an <%ae>' | wc -l   # 32774
git log --merges   --since=2024-07-17 --oneline | wc -l               # 164
# bot/service-account audit (Amendment 2 pattern + manual scan of top authors):
git log --no-merges --since=2024-07-17 --format='%an <%ae>' \
  | grep -Ei '\[bot\]|dependabot|renovate|github-actions|greenkeeper|snyk-bot|bot@|-bot' \
  | sort | uniq -c | sort -rn
# -> dependabot[bot] 316, renovate[bot] 117; no repo-specific service accounts found
#    (translation/bump commits are human-authored; verified by author breakdown of
#     commits whose subject matches 'translation|auto.?update|bump')
# bot-excluded 24mo commits: 32774 - 433 = 32341

# --- Gate (c): monolith criterion ------------------------------------------
grep -n -A3 '^\[project\]' pyproject.toml   # name = "homeassistant", version 2026.8.0.dev0
grep -rn 'homeassistant' Dockerfile | tail -3  # single image installs ./homeassistant
# frontend is a separate repo consumed as a pip dependency; judgment logged in module map

# --- Gate (d): LOC (canonical cloc invocations) ----------------------------
# loc_total (repo-wide, nothing vendored in-tree):
cloc --json --quiet --fullpath --not-match-d '(^|/)\.git(/|$)' .
# -> SUM code 3608435 (Python 2661041, JSON 876869, YAML 56338, ...)
# loc_application (source only: homeassistant/ minus generated + translations;
# Python is the application language, JSON/YAML in-tree are data assets):
cloc --json --quiet --fullpath --not-match-d '(^|/)(generated|translations)(/|$)' homeassistant
# -> Python code 1100324 over 9785 files  => loc_application = 1100324

# --- Gate (e): module map (mechanical manifest enumeration) ----------------
ls homeassistant/components | wc -l                                   # 1481 (1480 dirs + __init__.py)
find homeassistant/components -maxdepth 2 -name manifest.json | wc -l # 1480
# parse all manifests; type/quality distributions; dependency-key prevalence:
python3.13 - <<'EOF'
import json, glob, collections
types=collections.Counter(); qual=collections.Counter(); dep=adep=0
for p in sorted(glob.glob('homeassistant/components/*/manifest.json')):
    m=json.load(open(p))
    types[m.get('integration_type','(unset)')]+=1
    qual[m.get('quality_scale','(unset)')]+=1
    if m.get('dependencies'): dep+=1
    if m.get('after_dependencies'): adep+=1
print(dict(types)); print(dict(qual)); print('deps',dep,'after_deps',adep)
EOF
# -> 1480 parsed, 0 failures; virtual 125; dependencies 352, after_dependencies 95
# virtual integrations carry no functional code (24 manifest-only, 101 docstring-only __init__.py):
python3.13 - <<'EOF'
import json, glob, os
v=vp=0
for p in sorted(glob.glob('homeassistant/components/*/manifest.json')):
    d=os.path.dirname(p); m=json.load(open(p))
    if m.get('integration_type')=='virtual':
        v+=1
        if any(f.endswith('.py') for _,_,fs in os.walk(d) for f in fs): vp+=1
print('virtual',v,'with py',vp)
EOF
# module map JSON generation + coverage (named py files / mapped py files):
# named modules = 1480 - 125 virtual = 1355 (name -> homeassistant/components/<domain>/**)
# residual 'core' = homeassistant/** remainder; coverage 9485/9683 = 0.980
# (script inline in screening session; output frozen at data/module-maps/home-assistant.json)

# --- Merge convention -------------------------------------------------------
git log --no-merges -200 --format='%s' | grep -cE '\(#[0-9]+\)$'      # 200 of 200
# merge density 164 merges / 32938 commits in 24mo (~0.5%) -> squash

# --- Stratification facts ---------------------------------------------------
# boundary_decl = manifest (homeassistant/components/*/manifest.json)
# boundary_enforcement = structural (hassfest; DICTIONARY.md enum lists hassfest here);
#   note script/hassfest/dependencies.py does AST import validation vs manifest deps
sed -n '381,417p' .github/workflows/ci.yaml   # 'hassfest' job: python -m script.hassfest --requirements --action validate
grep -n 'continue-on-error' .github/workflows/ci.yaml  # none on hassfest job
grep -n -- '- hassfest' .github/workflows/ci.yaml      # lines 759, 895, 1038, 1207: core test jobs need hassfest
# -> boundary_ci_blocking = true

# ============================================================================
# PHASE 3 FULL EVALUATION (2026-07-18) — python-modularity-evaluator
# Repo: https://github.com/home-assistant/core.git
# SHA 57c3b9fc31a609ae1d4028f412b127fd492d6e49 (verified: git rev-parse HEAD)
# All commands run from the lab root unless noted. Tools: python3.13 (3.13.0),
# grimp 3.15, git 2.50.1, ripgrep 14.1.1, cloc 2.10 (screening values reused,
# same SHA).
# ============================================================================

# --- SHA verification -------------------------------------------------------
git -C workdir/home-assistant rev-parse HEAD   # 57c3b9fc31a609ae1d4028f412b127fd492d6e49

# --- Actual graph (grimp, tool-resolved) ------------------------------------
# Two builds: TYPE_CHECKING imports included (canonical) and excluded (hassfest
# ignores TYPE_CHECKING blocks); module-level diff annotates typechecking-only
# edges (result: 0 named->named edges are typechecking-only).
python3.13 scripts/home_assistant_graph.py
# -> data/raw/home-assistant/graph.json: 9,800 py modules (9,683 mapped),
#    4,484 named->named module edges, named->core 1,355, core->named 52,
#    file-level internal edges 54,179, newman_q (file-level, named+residual
#    partition) 0.2039

# --- Declared graph, violations, graph health, sampling, surfaces -----------
# Parses the 1,355 non-virtual manifests (dependencies=hard, after_dependencies
# =guarded declared edges), reimplements hassfest's sanctioning rules from the
# pinned tree (script/hassfest/dependencies.py ALLOWED_USED_COMPONENTS/
# IGNORE_VIOLATIONS ast-parsed; homeassistant/generated/entity_platforms.py
# Platform enum; homeassistant/requirements.py DISCOVERY_INTEGRATIONS),
# classifies every undeclared actual edge, computes SCCs/fans/instability/
# attraction, draws the giant-repo sample (10 central + 10 stratified random,
# seed 20260718) and the ISI candidate sites (two-stage, same seed), and
# computes the complexity-concentration proxy on the 20 sampled modules.
python3.13 scripts/home_assistant_metrics.py
# -> data/raw/home-assistant/metrics_graph.json, sampled.json, isi_candidates.json
# -> edges_declared 641, edges_actual 4484, violations 4022 (ALL sanctioned by
#    hassfest rules: allow-list 3655, platform-file idiom 301, bluetooth wrapper
#    52, IGNORE_VIOLATIONS 13, discovery 1; flagged residue 0, consistent with
#    green hassfest CI), declared_unused 179, SCCs [70,4,2], fan_in_max 769
#    (sensor), median fan-in 0, median fan-out 2, attraction 0.5675,
#    instability_mean 0.932, complexity_concentration (sampled proxy) 2.7984
# Declared-graph acyclicity check (hassfest enforces it) — verified: 0 SCCs in
# hard and hard+after declared graphs (inline python, see metrics_graph notes).

# --- CCI (Amendment 2 bot exclusion; protocol step 7) ------------------------
# CCI-stage map derived MECHANICALLY from the frozen map: per-domain globs plus
# tests/components/<domain>/** (test co-change is co-change), residual core =
# homeassistant/** + tests/** LAST (named globs match first); excludes applied
# via --apply-excludes: homeassistant/generated/**, */translations/** (Lokalise
# sync commits would inflate spans), 125 virtual dirs, tooling test dirs
# (tests/hassfest, tests/pylint, ...). Generator inline (session log), output
# frozen at data/raw/home-assistant/cci_map.json.
python3.13 scripts/git_cci.py --repo workdir/home-assistant \
  --map data/raw/home-assistant/cci_map.json --pin-date 2026-07-17 \
  --apply-excludes > data/raw/home-assistant/cci.json
# -> n50 0.16, n200 0.075, months12 0.0932 (15,734 commits), bots excluded 689,
#    PR linkage 1.0/1.0/0.9912; squash convention; 0 duplicate PR numbers in
#    the last 500 subjects => per-PR grouping is identity: per_pr = n50 = 0.16
git -C workdir/home-assistant log --no-merges -500 --format='%s' \
  | grep -oE '\(#[0-9]+\)$' | sort | uniq -d | wc -l   # 0

# --- Contract stability (two latest minor tags: 2026.6.0 vs 2026.7.0) -------
# CalVer tags are semver-parseable; patch releases (2026.7.1/.2, 2026.6.2-4)
# skipped per playbook §4 tag rule. Sparse worktrees fetch only the 20 sampled
# module dirs (blobless clone, on-demand blobs); worktree contents verified
# against `git show <tag>:<path>` by shasum for 5 files.
git -C workdir/home-assistant worktree add --no-checkout ../ha-tag-2026.6.0 2026.6.0
git -C workdir/home-assistant worktree add --no-checkout ../ha-tag-2026.7.0 2026.7.0
# per worktree: git sparse-checkout set --no-cone <20 sampled dirs>; then
# git checkout <tag> -- <dir> per dir (llm absent at both tags -> module n/c)
# symbol = (file, top-level non-underscore def/class/assign name), same proxy
# as complexity concentration (adapter delta in module map); inline python,
# output frozen at data/raw/home-assistant/contract_stability.json
# -> contract_stability 0.9983 (prev 1171 symbols, kept 1169; modules_nc: [llm])
git -C workdir/home-assistant worktree remove ../ha-tag-2026.6.0 --force
git -C workdir/home-assistant worktree remove ../ha-tag-2026.7.0 --force

# --- ISI (seed 20260718, two-stage site-weighted; protocol step 9) ----------
# Candidates drawn by scripts/home_assistant_metrics.py (isi_candidates.json);
# every site inspected in source context; classification log:
# data/raw/home-assistant/isi-sample.md -> 17 contract / 1 model / 2 functional
# / 0 intrusive = ISI 0.85, verified_share 1.0

# --- String-reference channels (counted, never merged into edges) -----------
cd workdir/home-assistant
rg "hass\.data\[" homeassistant | wc -l                     # 1790
rg "hass\.data\.setdefault\(" homeassistant | wc -l         # 112  (sum 1902)
rg "\.bus\.(async_fire|fire)\(" homeassistant | wc -l       # 168
rg "services\.(async_call|call)\(" homeassistant | wc -l    # 243
rg "async_forward_entry_setups?\(" homeassistant | wc -l    # 873
rg "async_get_integration\(|import_module\(" homeassistant | wc -l  # 53
rg "async_dispatcher_(send|connect)" homeassistant | wc -l  # 1534
cd ../..

# --- Study A adoption evidence ----------------------------------------------
grep -vc "^#\|^$" workdir/home-assistant/.strict-typing               # 649
ls workdir/home-assistant/homeassistant/components/*/quality_scale.yaml | wc -l  # 329
grep -c "homeassistant/components" workdir/home-assistant/CODEOWNERS  # 1083
sed -n '70,140p' workdir/home-assistant/.github/workflows/ci.yaml     # per-integration paths-filter generation
# hassfest job blocking: screening evidence re-verified (ci.yaml line 381 +
# 'needs: hassfest' on test jobs); full field-by-field pointers in
# data/raw/home-assistant/adoption.json

# --- smell study eligibility gate (2026-12-05) ---
# G-3 table ownership and G-4 application shell (analysis/SMELL-RULEBOOKS.md, Part 1).
# Structure only; the clone is read, never changed. python3.13, stdlib only.
git -C workdir/home-assistant rev-parse HEAD   # -> 57c3b9fc31a609ae1d4028f412b127fd492d6e49 (equals the sha in data/repos.csv)
git -C workdir/home-assistant status --porcelain --untracked-files=no   # -> empty
python3.13 scripts/smells_gate_python.py --selftest
python3.13 scripts/smells_gate_python.py home-assistant   # -> data/raw/home-assistant/smells/gate.json
# interpreter cross-check: python3.13 cannot parse 335 files that use newer syntax;
# python3.14 parses all of them and yields identical table_ownership and app_shell
python3.14 scripts/smells_gate_python.py home-assistant
python3.13 scripts/smells_gate_python.py home-assistant   # committed output

# --- smell study gate G-6, prospective-test preconditions (2026-12-05) ---
python3.13 scripts/smells_gate.py history home-assistant
# rerun 2026-12-05 after Amendments 1 to 4 of analysis/SMELL-RULEBOOKS.md: same gate and history commands as above

# rerun 2026-12-06 after Amendments 5 and 6 (analysis/SMELL-RULEBOOKS.md): same gate commands as above; output unchanged unless the amendment text says otherwise

# rerun 2026-12-07 under Amendment 8 (ownership chain)
python3.13 scripts/smells_gate_python.py home-assistant
# 2026-12-07 frozen-based smell values (SC1, SC4, BE1, SC2), all corpus repositories in one run
# python3.13 scripts/smells_frozen.py

# rerun 2026-12-07 under Amendment 9 (ownership chain readings)
python3.13 scripts/smells_gate_python.py home-assistant
