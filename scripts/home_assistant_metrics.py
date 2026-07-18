#!/usr/bin/env python3
"""home-assistant/core Phase 3 metrics from graph.json + manifests (group A).

Repo: https://github.com/home-assistant/core.git
Pinned SHA: 57c3b9fc31a609ae1d4028f412b127fd492d6e49 (clone date 2026-07-17)

Inputs (all repo-relative, run from the lab root with python3.13):
  - data/raw/home-assistant/graph.json  (scripts/home_assistant_graph.py, grimp 3.15)
  - data/module-maps/home-assistant.json (frozen map)
  - workdir/home-assistant/homeassistant/components/*/manifest.json (declared graph)
  - workdir/home-assistant/script/hassfest/dependencies.py (allow-lists, ast-parsed)
  - workdir/home-assistant/homeassistant/generated/entity_platforms.py
    (EntityPlatforms enum re-exported as Platform by const.py, ast-parsed)
  - workdir/home-assistant/homeassistant/requirements.py (DISCOVERY_INTEGRATIONS)

Outputs:
  - data/raw/home-assistant/metrics_graph.json (declared vs actual, graph health,
    violation classification against hassfest's own sanctioning rules)
  - data/raw/home-assistant/sampled.json (10 central + 10 stratified random, seed)
  - data/raw/home-assistant/isi_candidates.json (site-weighted pair sample, seed)

Declared-graph reading (module map §guarded-edge annotations): manifest
`dependencies` = hard declared edges; `after_dependencies` = declared but
guarded/optional (setup-ordering hints). Violations = actual named->named import
edges absent from the union; each violation is classified against hassfest's
sanctioning rules (ALLOWED_USED_COMPONENTS, platform-file idiom,
IGNORE_VIOLATIONS, discovery keys, TYPE_CHECKING-only, sign-path exception):
sanctioned ones are the ecosystem's grandfathered/guarded violations.
"""
import ast
import glob
import json
import os
import random
from collections import defaultdict

REPO = "workdir/home-assistant"
SEED = 20260718

graph = json.load(open("data/raw/home-assistant/graph.json"))
mm = json.load(open("data/module-maps/home-assistant.json"))
residual = mm["residual"]
named = set(mm["modules"]) - {residual}

# --- manifests: declared graph + integration_type ---------------------------
hard = set()      # (src, dst) from dependencies
after = set()     # (src, dst) from after_dependencies
itype = {}
for p in sorted(glob.glob(f"{REPO}/homeassistant/components/*/manifest.json")):
    d = os.path.basename(os.path.dirname(p))
    m = json.load(open(p))
    if m.get("integration_type") == "virtual" or d not in named:
        continue
    itype[d] = m.get("integration_type", "unset")
    for t in m.get("dependencies", []):
        hard.add((d, t))
    for t in m.get("after_dependencies", []):
        after.add((d, t))
declared = hard | after
manifest_keys = {}
for p in sorted(glob.glob(f"{REPO}/homeassistant/components/*/manifest.json")):
    d = os.path.basename(os.path.dirname(p))
    if d in named:
        manifest_keys[d] = set(json.load(open(p)).keys())

# --- hassfest sanctioning rules, ast-parsed from the pinned tree ------------
def _set_of_str_constants(node):
    return {e.value for e in ast.walk(node)
            if isinstance(e, ast.Constant) and isinstance(e.value, str)}

dep_src = ast.parse(open(f"{REPO}/script/hassfest/dependencies.py").read())
allowed_used, ignore_pairs, ignore_domains = set(), set(), set()
core_integrations = set()
for node in ast.walk(dep_src):
    if isinstance(node, ast.Assign) and node.targets and \
            isinstance(node.targets[0], ast.Name):
        name = node.targets[0].id
        if name == "ALLOWED_USED_COMPONENTS":
            allowed_used |= _set_of_str_constants(node.value)
        elif name == "CORE_INTEGRATIONS":
            core_integrations |= _set_of_str_constants(node.value)
        elif name == "IGNORE_VIOLATIONS":
            for elt in node.value.elts:
                if isinstance(elt, ast.Tuple):
                    a, b = (e.value for e in elt.elts)
                    ignore_pairs.add((a, b))
                elif isinstance(elt, ast.Constant):
                    ignore_domains.add(elt.value)
allowed_used |= core_integrations

# Platform enum: const.py re-exports homeassistant/generated/entity_platforms.py
# (EntityPlatforms) at this SHA; parse the generated enum directly.
const_src = ast.parse(
    open(f"{REPO}/homeassistant/generated/entity_platforms.py").read())
platforms = set()
for node in const_src.body:
    if isinstance(node, ast.ClassDef) and node.name == "EntityPlatforms":
        for st in node.body:
            if isinstance(st, ast.Assign) and isinstance(st.value, ast.Constant):
                platforms.add(st.value.value)
allowed_used |= platforms

req_src = ast.parse(open(f"{REPO}/homeassistant/requirements.py").read())
discovery = {}
for node in req_src.body:
    if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) \
            and node.target.id == "DISCOVERY_INTEGRATIONS":
        for k, v in zip(node.value.keys, node.value.values):
            discovery[k.value] = tuple(e.value for e in v.elts)

# --- violation classification (hassfest semantics) --------------------------
edges = graph["edges"]
actual = {(e["src"], e["dst"]) for e in edges}
edge_by_pair = {(e["src"], e["dst"]): e for e in edges}
violations = sorted(actual - declared)

def hassfest_sanction(src, dst, e):
    """Return reason if hassfest would NOT flag this undeclared edge."""
    if e["typechecking_only"]:
        return "typechecking-only (hassfest ignores TYPE_CHECKING blocks)"
    if src in ignore_domains:
        return "IGNORE_VIOLATIONS (whole source domain grandfathered)"
    if (src, dst) in ignore_pairs:
        return "IGNORE_VIOLATIONS (grandfathered pair)"
    if dst in allowed_used:
        return "ALLOWED_USED_COMPONENTS (blanket allow-list)"
    if dst == "bluetooth" and (src, "bluetooth_adapters") in declared:
        return "bluetooth_adapters wrapper rule"
    if dst in discovery and any(k in manifest_keys.get(src, ())
                                for k in discovery[dst]):
        return "discovery-key rule (manifest declares discovery)"
    # platform-file idiom
    comp = f"{REPO}/homeassistant/components/{src}"
    sites = e["details"]
    def file_part(imp):
        parts = imp.split(".")
        return parts[3] if len(parts) > 3 else "__init__"
    if all(file_part(s["importer"]) == dst for s in sites) or \
            os.path.isfile(f"{comp}/{dst}.py") or os.path.isdir(f"{comp}/{dst}"):
        # hassfest: importing file named after the target integration, or the
        # source hosts a platform file/dir for the target
        if all(file_part(s["importer"]) in {dst} | named or
               os.path.isfile(f"{comp}/{dst}.py") or os.path.isdir(f"{comp}/{dst}")
               for s in sites):
            return "platform-file idiom"
    if dst == "http" and all("async_sign_path" in s["line_contents"] for s in sites):
        return "http.auth async_sign_path exception"
    return None

vio_records, guarded, flagged = [], 0, 0
for src, dst in violations:
    e = edge_by_pair[(src, dst)]
    reason = hassfest_sanction(src, dst, e)
    if reason:
        guarded += 1
    else:
        flagged += 1
    vio_records.append({"src": src, "dst": dst, "sites": e["sites"],
                        "typechecking_only": e["typechecking_only"],
                        "hassfest_sanction": reason})

declared_unused = sorted(declared - actual)
hard_unused = sorted(hard - actual)
after_covered_only = sorted((actual & after) - hard)

# --- graph health on named->named actual graph ------------------------------
fan_out = defaultdict(set)
fan_in = defaultdict(set)
for s, d in actual:
    fan_out[s].add(d)
    fan_in[d].add(s)

def median(xs):
    xs = sorted(xs)
    n = len(xs)
    return (xs[n // 2 - 1] + xs[n // 2]) / 2 if n % 2 == 0 else xs[n // 2]

all_mods = sorted(named)
fi = {m: len(fan_in[m]) for m in all_mods}
fo = {m: len(fan_out[m]) for m in all_mods}
med_fi, med_fo = median(list(fi.values())), median(list(fo.values()))
max_fi_mod = max(fi, key=fi.get)
inst = [fo[m] / (fi[m] + fo[m]) for m in all_mods if fi[m] + fo[m] > 0]

# Tarjan SCC on named graph
adj = {m: sorted(fan_out[m]) for m in all_mods}
index, low, onstack, stack, sccs = {}, {}, set(), [], []
counter = [0]
import sys
sys.setrecursionlimit(100000)
def strongconnect(v):
    index[v] = low[v] = counter[0]; counter[0] += 1
    stack.append(v); onstack.add(v)
    for w in adj[v]:
        if w not in index:
            strongconnect(w)
            low[v] = min(low[v], low[w])
        elif w in onstack:
            low[v] = min(low[v], index[w])
    if low[v] == index[v]:
        comp = []
        while True:
            w = stack.pop(); onstack.discard(w); comp.append(w)
            if w == v:
                break
        if len(comp) > 1:
            sccs.append(sorted(comp))
for v in all_mods:
    if v not in index:
        strongconnect(v)
sccs.sort(key=len, reverse=True)

god_threshold_in, god_threshold_out = 3 * med_fi, 3 * med_fo
god = sorted([m for m in all_mods
              if fi[m] > god_threshold_in or fo[m] > god_threshold_out],
             key=lambda m: -(fi[m] + fo[m]))

# --- sampling: 10 central + 10 stratified random (seed) ---------------------
central = sorted(all_mods, key=lambda m: -(fi[m] + fo[m]))[:10]
pool = [m for m in all_mods if m not in central]
comp = defaultdict(list)
for m in pool:
    comp[itype.get(m, "unset")].append(m)
# largest-remainder allocation of 10 across integration_type strata
quotas = {t: 10 * len(ms) / len(pool) for t, ms in comp.items()}
alloc = {t: int(q) for t, q in quotas.items()}
rem = 10 - sum(alloc.values())
for t in sorted(quotas, key=lambda t: -(quotas[t] - alloc[t]))[:rem]:
    alloc[t] += 1
rng = random.Random(SEED)
randoms = []
for t in sorted(alloc):
    if alloc[t]:
        randoms += rng.sample(sorted(comp[t]), alloc[t])
sampled = central + randoms

# --- complexity concentration proxy on the 20 sampled modules ---------------
# Adapter delta (module map log): no public-surface convention exists for HA
# integrations; proxy = top-level non-underscore defined symbols (functions,
# classes, assigned names) across the module's .py files.
def surface(domain):
    n = 0
    for f in glob.glob(f"{REPO}/homeassistant/components/{domain}/**/*.py",
                       recursive=True):
        try:
            tree = ast.parse(open(f).read())
        except SyntaxError:
            continue
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef,
                                 ast.ClassDef)):
                if not node.name.startswith("_"):
                    n += 1
            elif isinstance(node, ast.Assign):
                for t in node.targets:
                    if isinstance(t, ast.Name) and not t.id.startswith("_"):
                        n += 1
            elif isinstance(node, ast.AnnAssign) and \
                    isinstance(node.target, ast.Name) and \
                    not node.target.id.startswith("_"):
                n += 1
    return n

surfaces = {m: surface(m) for m in sampled}
cc = max(surfaces.values()) / (sum(surfaces.values()) / len(surfaces))

# --- ISI candidate sample: pairs weighted by site count, then one site ------
pairs = [(e["src"], e["dst"]) for e in edges if e["details"]]
weights = [len(edge_by_pair[p]["details"]) for p in pairs]
rng2 = random.Random(SEED)
chosen_pairs = []
avail = list(zip(pairs, weights))
for _ in range(20):
    total = sum(w for _, w in avail)
    r = rng2.uniform(0, total)
    acc = 0
    for i, (p, w) in enumerate(avail):
        acc += w
        if r <= acc:
            chosen_pairs.append(p)
            avail.pop(i)
            break
isi_sites = []
for p in chosen_pairs:
    det = edge_by_pair[p]["details"]
    site = rng2.choice(det)
    isi_sites.append({"src": p[0], "dst": p[1], "pair_sites": len(det), **site})

hdr = {"repo": "home-assistant/core",
       "url": "https://github.com/home-assistant/core.git",
       "sha": "57c3b9fc31a609ae1d4028f412b127fd492d6e49",
       "clone_date": "2026-07-17"}

json.dump({**hdr,
    "edges_declared": len(declared), "edges_declared_hard": len(hard),
    "edges_declared_after": len(after), "edges_actual": len(actual),
    "violations": len(violations), "violation_rate": round(len(violations) / len(actual), 4),
    "guarded_violations_hassfest_sanctioned": guarded,
    "hassfest_flagged_residue": flagged,
    "violation_sanction_breakdown": {
        r: sum(1 for v in vio_records if (v["hassfest_sanction"] or "UNSANCTIONED") == r)
        for r in sorted({(v["hassfest_sanction"] or "UNSANCTIONED") for v in vio_records})},
    "declared_unused_edges": len(declared_unused),
    "declared_unused_hard_only": len(hard_unused),
    "actual_edges_covered_only_by_after_dependencies": len(after_covered_only),
    "cycles": len(sccs), "scc_sizes": [len(s) for s in sccs],
    "largest_cycle": sccs[0] if sccs else [],
    "fan_in_max": fi[max_fi_mod], "fan_in_max_module": max_fi_mod,
    "fan_out_max": max(fo.values()),
    "fan_out_max_module": max(fo, key=fo.get),
    "fan_in_median": med_fi, "fan_out_median": med_fo,
    "instability_mean": round(sum(inst) / len(inst), 4),
    "instability_modules_with_edges": len(inst),
    "dependency_attraction": round(fi[max_fi_mod] / len(all_mods), 4),
    "newman_q_file_level": graph["newman_q_file_level"],
    "god_modules_count": len(god), "god_modules_top": god[:25],
    "god_rule": f"fan_in > {god_threshold_in} or fan_out > {god_threshold_out} (3x medians)",
    "complexity_concentration_sampled": round(cc, 4),
    "complexity_concentration_max_module": max(surfaces, key=surfaces.get),
    "surfaces_sampled": surfaces,
    "violations_detail": vio_records,
    "declared_unused_detail": declared_unused,
   }, open("data/raw/home-assistant/metrics_graph.json", "w"), indent=1)

json.dump({**hdr, "seed": SEED,
    "criteria": "protocol step 10 (1,355 modules > 200): 10 most central by "
                "unweighted degree in the actual named graph + 10 random "
                "stratified by manifest integration_type proportional to map "
                "composition (largest-remainder allocation), central excluded "
                "from the pool",
    "central": central,
    "random_allocation": alloc,
    "random": randoms}, open("data/raw/home-assistant/sampled.json", "w"), indent=1)

json.dump({**hdr, "seed": SEED,
    "design": "two-stage: pair drawn w/o replacement proportional to import-site "
              "weight, then one uniform site within pair; sites are non-test by "
              "construction (graph covers homeassistant/ package only)",
    "sites": isi_sites}, open("data/raw/home-assistant/isi_candidates.json", "w"),
    indent=1)

print(json.dumps({"edges_declared": len(declared), "edges_actual": len(actual),
                  "violations": len(violations), "guarded": guarded,
                  "flagged_residue": flagged, "declared_unused": len(declared_unused),
                  "cycles": len(sccs), "scc_sizes": [len(s) for s in sccs][:5],
                  "fan_in_max": fi[max_fi_mod], "max_fi_mod": max_fi_mod,
                  "med_fi": med_fi, "med_fo": med_fo,
                  "attraction": round(fi[max_fi_mod] / len(all_mods), 4),
                  "instability_mean": round(sum(inst) / len(inst), 4),
                  "god_count": len(god), "cc": round(cc, 4),
                  "central": central}, indent=2))
