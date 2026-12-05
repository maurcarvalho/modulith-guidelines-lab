#!/usr/bin/env python3
"""odoo/odoo Phase 3 metrics from graph.json + manifests (group A, held-out).

Repo: https://github.com/odoo/odoo.git
Pinned SHA: 76573511fd58dac5bc0bcb0944c8ae809e82ea3c (clone date 2026-07-17)

Run from the lab root (python3.13, stdlib only) after scripts/odoo_graph.py:
  python3.13 scripts/odoo_metrics.py

Inputs: data/raw/odoo/graph.json, data/module-maps/odoo.json (frozen),
        workdir/odoo/**/__manifest__.py (declared graph = `depends`).
Outputs (data/raw/odoo/): metrics_graph.json, sampled.json,
        isi_candidates.json, channels.json.

Declared graph: the literal `depends` list of each mapped addon's manifest
(direct). Variants: loader-normalized (odoo/modules/module.py turns an empty
`depends` into ['base']) and the transitive closure. Violations = actual
named->named Python-import edges absent from the direct declared graph.
Guarded violations = violations whose SOURCE addon is `auto_install` glue
(the ecosystem's optional-integration idiom). Registry channels
(env['model'] strings, _inherit, relational comodel strings, XML external
IDs) are counted here and never merged into edges.
"""
import ast
import fnmatch
import json
import random
import re
import subprocess
from collections import Counter, defaultdict

REPO = "workdir/odoo"
SEED = 20261118
D = "data/raw/odoo"
HDR = {"repo": "odoo/odoo", "url": "https://github.com/odoo/odoo.git",
       "sha": "76573511fd58dac5bc0bcb0944c8ae809e82ea3c",
       "clone_date": "2026-07-17"}

mm = json.load(open("data/module-maps/odoo.json"))
excludes, residual = mm["exclude"], mm["residual"]
mod_dir = {name: globs[0][:-3] for name, globs in mm["modules"].items()}
dir_mod = {v: k for k, v in mod_dir.items()}
named = sorted(mod_dir)
graph = json.load(open(f"{D}/graph.json"))
edge_by_pair = {(e["src"], e["dst"]): e for e in graph["edges"]}
actual = set(edge_by_pair)


def module_of(path):
    if any(fnmatch.fnmatch(path, g) for g in excludes):
        return None
    p = path.split("/")
    if p[0] == "addons" and len(p) > 2:
        return dir_mod.get("/".join(p[:2]))
    if p[0] == "odoo" and len(p) > 3 and p[1] == "addons":
        return dir_mod.get("/".join(p[:3]))
    return residual if (p[0] == "odoo" or len(p) == 1) else None


files = subprocess.run(["git", "ls-files"], cwd=REPO, capture_output=True,
                       text=True, check=True).stdout.splitlines()
assign = {f: m for f in files if (m := module_of(f))}

# --- declared graph ----------------------------------------------------------
manifest = {m: ast.literal_eval(open(f"{REPO}/{mod_dir[m]}/__manifest__.py",
                                     encoding="utf-8").read()) for m in named}
direct, out_of_map_deps, empty_depends = set(), [], []
for m in named:
    deps = manifest[m].get("depends", [])
    if not deps and m != "base":
        empty_depends.append(m)
    for d in deps:
        (direct.add((m, d)) if d in mod_dir else out_of_map_deps.append((m, d)))
normalized = direct | {(m, "base") for m in empty_depends}


def closure(edges):
    adj = defaultdict(set)
    for s, d in edges:
        adj[s].add(d)
    out = set()
    for m in named:
        seen, stack = set(), list(adj[m])
        while stack:
            x = stack.pop()
            if x not in seen:
                seen.add(x)
                stack.extend(adj[x])
        out |= {(m, x) for x in seen}
    return out


trans = closure(direct)
trans_norm = closure(normalized)
auto_install = {m for m in named if manifest[m].get("auto_install")}

violations = sorted(actual - direct)
vio_records = [{"src": s, "dst": d, "sites": edge_by_pair[(s, d)]["sites"],
                "in_transitive_closure": (s, d) in trans,
                "in_loader_normalized_direct": (s, d) in normalized,
                "guarded_auto_install_source": s in auto_install,
                "first_site": edge_by_pair[(s, d)]["details"][0]}
               for s, d in violations]
guarded = sum(1 for v in vio_records if v["guarded_auto_install_source"])
unused = sorted(direct - actual)

# --- graph health (named->named, unweighted) --------------------------------


def health(edges):
    fo, fi = defaultdict(set), defaultdict(set)
    for s, d in edges:
        fo[s].add(d)
        fi[d].add(s)
    fin = {m: len(fi[m]) for m in named}
    fou = {m: len(fo[m]) for m in named}

    def median(xs):
        xs = sorted(xs)
        n = len(xs)
        return (xs[n // 2 - 1] + xs[n // 2]) / 2 if n % 2 == 0 else xs[n // 2]

    # iterative Tarjan SCC
    idx, low, on, st, sccs, c = {}, {}, set(), [], [], 0
    for root in named:
        if root in idx:
            continue
        work = [(root, iter(sorted(fo[root])))]
        idx[root] = low[root] = c; c += 1; st.append(root); on.add(root)
        while work:
            v, it = work[-1]
            for w in it:
                if w not in idx:
                    idx[w] = low[w] = c; c += 1; st.append(w); on.add(w)
                    work.append((w, iter(sorted(fo[w]))))
                    break
                if w in on:
                    low[v] = min(low[v], idx[w])
            else:
                work.pop()
                if work:
                    low[work[-1][0]] = min(low[work[-1][0]], low[v])
                if low[v] == idx[v]:
                    comp = []
                    while True:
                        w = st.pop(); on.discard(w); comp.append(w)
                        if w == v:
                            break
                    if len(comp) > 1:
                        sccs.append(sorted(comp))
    sccs.sort(key=len, reverse=True)
    inst = [fou[m] / (fin[m] + fou[m]) for m in named if fin[m] + fou[m]]
    mx_in, mx_out = max(named, key=lambda m: fin[m]), max(named, key=lambda m: fou[m])
    return fin, fou, {
        "edges": len(edges), "cycles": len(sccs),
        "scc_sizes": [len(s) for s in sccs], "largest_cycle": sccs[0] if sccs else [],
        "fan_in_max": fin[mx_in], "fan_in_max_module": mx_in,
        "fan_out_max": fou[mx_out], "fan_out_max_module": mx_out,
        "fan_in_median": median(fin.values()), "fan_out_median": median(fou.values()),
        "instability_mean": round(sum(inst) / len(inst), 4),
        "instability_modules_with_edges": len(inst),
        "dependency_attraction": round(fin[mx_in] / len(named), 4)}


fi, fo, h_actual = health(actual)
_, _, h_declared = health(direct)
god = sorted((m for m in named if fi[m] > 3 * h_actual["fan_in_median"]
              or fo[m] > 3 * h_actual["fan_out_median"]),
             key=lambda m: -(fi[m] + fo[m]))

# --- sampling: 10 central + 10 stratified random ----------------------------


def stratum(m):
    if m.startswith("l10n_"):
        return "l10n"
    cat = manifest[m].get("category", "")
    return "hidden_glue" if cat == "Hidden" or cat.startswith("Hidden/") else "rest"


central = sorted(named, key=lambda m: -(fi[m] + fo[m]))[:10]
pool = [m for m in named if m not in central]
comp = defaultdict(list)
for m in pool:
    comp[stratum(m)].append(m)
quotas = {t: 10 * len(ms) / len(pool) for t, ms in comp.items()}
alloc = {t: int(q) for t, q in quotas.items()}
for t in sorted(quotas, key=lambda t: -(quotas[t] - alloc[t]))[:10 - sum(alloc.values())]:
    alloc[t] += 1
rng = random.Random(SEED)
randoms = []
for t in sorted(alloc):
    randoms += rng.sample(sorted(comp[t]), alloc[t])
sampled = central + randoms

# --- one ast pass over mapped python: surface proxy + registry channels -----
trees = {}
for f, m in assign.items():
    if f.endswith(".py"):
        trees[f] = ast.parse(open(f"{REPO}/{f}", encoding="utf-8").read())

surface = Counter({m: 0 for m in named})
for f, tree in trees.items():
    m = assign[f]
    if m == residual or f.endswith("__manifest__.py"):
        continue
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            surface[m] += not node.name.startswith("_")
        elif isinstance(node, ast.Assign):
            surface[m] += sum(isinstance(t, ast.Name) and not t.id.startswith("_")
                              for t in node.targets)
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            surface[m] += not node.target.id.startswith("_")
cc_full = max(surface.values()) / (sum(surface.values()) / len(named))
s_s = {m: surface[m] for m in sampled}
cc_sampled = max(s_s.values()) / (sum(s_s.values()) / len(s_s))


def strs(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return [node.value]
    if isinstance(node, (ast.List, ast.Tuple)):
        return [e.value for e in node.elts
                if isinstance(e, ast.Constant) and isinstance(e.value, str)]
    return []


# model ownership: the addon whose class sets `_name = X` without X in _inherit
classes = []  # (file, module, name, inherits, classnode)
owner = {}
for f, tree in sorted(trees.items()):
    for node in ast.walk(tree):
        if not isinstance(node, ast.ClassDef):
            continue
        attrs = {}
        for st in node.body:
            if isinstance(st, ast.Assign) and len(st.targets) == 1 \
                    and isinstance(st.targets[0], ast.Name) \
                    and st.targets[0].id in ("_name", "_inherit"):
                attrs[st.targets[0].id] = strs(st.value)
        if not attrs:
            continue
        name = (attrs.get("_name") or [None])[0]
        inh = attrs.get("_inherit", [])
        if name and name not in inh:
            owner.setdefault(name, assign[f])
        classes.append((f, assign[f], name, inh, node))


def scope(src, dst_owner):
    if dst_owner is None:
        return "owner_unknown"
    if dst_owner == src:
        return "same_addon"
    if dst_owner == residual or src == residual:
        return "framework_core"
    if (src, dst_owner) in normalized:
        return "cross_declared_direct"
    if (src, dst_owner) in trans_norm:
        return "cross_declared_transitive"
    return "cross_undeclared"


ch = {k: Counter() for k in ("env_model_string_refs", "inherit_extension",
                             "relational_comodel_strings", "xml_external_ids")}
per_mod_cross = defaultdict(Counter)
undeclared_examples = defaultdict(list)


def note(channel, src, sc, example):
    ch[channel][sc] += 1
    if sc.startswith("cross"):
        per_mod_cross[src][channel] += 1
    if sc == "cross_undeclared" and len(undeclared_examples[channel]) < 40:
        undeclared_examples[channel].append(example)


super_calls = 0
for f, m, name, inh, node in classes:
    if m == residual:
        continue
    crossed = False
    for target in inh:
        if target == name:
            sc = scope(m, owner.get(target))
        else:
            sc = scope(m, owner.get(target))
        note("inherit_extension", m, sc, f"{f}:{node.lineno} _inherit {target}")
        crossed |= sc.startswith("cross")
    if crossed:
        super_calls += sum(isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
                           and n.func.id == "super" for n in ast.walk(node))

REL = {"Many2one", "One2many", "Many2many"}
for f, tree in trees.items():
    m = assign[f]
    if m == residual:
        continue
    for n in ast.walk(tree):
        if isinstance(n, ast.Subscript) and (
                (isinstance(n.value, ast.Attribute) and n.value.attr == "env")
                or (isinstance(n.value, ast.Name) and n.value.id == "env")):
            for model in strs(n.slice)[:1]:
                note("env_model_string_refs", m, scope(m, owner.get(model)),
                     f"{f}:{n.lineno} env[{model!r}]")
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) \
                and n.func.attr in REL:
            arg = n.args[0] if n.args else next(
                (k.value for k in n.keywords if k.arg == "comodel_name"), None)
            for model in strs(arg)[:1] if arg is not None else []:
                note("relational_comodel_strings", m, scope(m, owner.get(model)),
                     f"{f}:{n.lineno} {n.func.attr}({model!r})")

# XML external IDs `module.xml_id` in server-side XML (static/ = frontend QWeb)
XID = r"([a-z][a-z0-9_]*)\.[A-Za-z_][\w.]*"
PATS = [re.compile(r'(?<![-\w])(?:ref|inherit_id|parent|action|t-call|t-call-assets)="' + XID + '"'),
        re.compile(r"\bref\(\s*['\"]" + XID + r"['\"]"),
        re.compile(r"%\(" + XID + r"\)[ds]"),
        ]
GROUPS = re.compile(r'(?<![-\w])groups="([^"]+)"')
xml_files = 0
for f, m in sorted(assign.items()):
    if not f.endswith(".xml") or "/static/" in f or m == residual:
        continue
    xml_files += 1
    text = open(f"{REPO}/{f}", encoding="utf-8", errors="replace").read()
    mods = [x.group(1) for p in PATS for x in p.finditer(text)]
    for g in GROUPS.finditer(text):
        mods += [x.strip().lstrip("!").split(".")[0] for x in g.group(1).split(",")
                 if "." in x]
    for target in mods:
        if target in mod_dir:  # only prefixes that are mapped addons count
            note("xml_external_ids", m, scope(m, target), f"{f} -> {target}.*")

channels = {
    "env_model_string_refs": sum(ch["env_model_string_refs"].values()),
    "inherit_extension": sum(ch["inherit_extension"].values()),
    "relational_comodel_strings": sum(ch["relational_comodel_strings"].values()),
    "xml_external_ids": sum(ch["xml_external_ids"].values()),
    "super_calls_in_cross_addon_inherit_classes": super_calls,
    "auto_install_glue_addons": len(auto_install),
}

# --- ISI candidates: pairs proportional to site weight, one site per pair ---
rng2 = random.Random(SEED)
avail = [((e["src"], e["dst"]), len(e["details"])) for e in graph["edges"]]
isi_sites = []
for _ in range(20):
    r = rng2.uniform(0, sum(w for _, w in avail))
    acc = 0
    for i, (p, w) in enumerate(avail):
        acc += w
        if r <= acc:
            avail.pop(i)
            det = edge_by_pair[p]["details"]
            isi_sites.append({"src": p[0], "dst": p[1], "pair_sites": len(det),
                              "declared_direct": p in direct, **rng2.choice(det)})
            break

json.dump({**HDR,
    "edges_declared": len(direct),
    "edges_declared_loader_normalized": len(normalized),
    "addons_with_empty_depends": empty_depends,
    "depends_on_out_of_map_targets": out_of_map_deps,
    "edges_declared_transitive_closure": len(trans),
    "edges_actual": len(actual),
    "violations": len(violations),
    "violation_rate": round(len(violations) / len(actual), 4),
    "violations_vs_loader_normalized": len(actual - normalized),
    "violations_vs_transitive_closure": len(actual - trans),
    "violation_rate_vs_transitive_closure": round(len(actual - trans) / len(actual), 4),
    "violations_vs_transitive_closure_loader_normalized": len(actual - trans_norm),
    "guarded_violations": guarded,
    "auto_install_addons": len(auto_install),
    "declared_unused_edges": len(unused),
    "actual_graph": h_actual,
    "declared_graph_health_variant": h_declared,
    "god_modules_3x_median_rule": {"count": len(god), "top": god[:25]},
    "newman_q_file_level": graph["newman_q_file_level"],
    "complexity_concentration_full_611": round(cc_full, 4),
    "complexity_concentration_max_module": max(surface, key=surface.get),
    "complexity_concentration_sampled_20": round(cc_sampled, 4),
    "surface_proxy": "top-level non-underscore defined symbols in mapped .py files (manifest excluded)",
    "surfaces_sampled": s_s,
    "surface_total": sum(surface.values()),
    "violations_detail": vio_records,
    "declared_unused_detail": unused,
}, open(f"{D}/metrics_graph.json", "w"), indent=1)

json.dump({**HDR, "seed": SEED,
    "criteria": "protocol step 10 (611 modules > 200): 10 most central by unweighted "
                "degree (fan-in + fan-out) in the actual named import graph + 10 random, "
                "central excluded from the pool, stratified by the frozen map's "
                "composition notes (l10n_* prefix; else manifest category Hidden or "
                "Hidden/*; else rest), largest-remainder allocation",
    "central": central, "pool_strata_sizes": {t: len(v) for t, v in comp.items()},
    "random_allocation": alloc, "random": randoms,
    "cross_addon_channel_sites_per_sampled_module":
        {m: dict(per_mod_cross[m]) for m in sampled},
}, open(f"{D}/sampled.json", "w"), indent=1)

json.dump({**HDR, "seed": SEED,
    "design": "two-stage: pair drawn without replacement proportional to import-site "
              "weight over all named->named edges, then one uniform site within the "
              "pair; sites are non-test by construction (tests excluded from the graph)",
    "frame_pairs": len(graph["edges"]),
    "frame_sites": sum(len(e["details"]) for e in graph["edges"]),
    "sites": isi_sites}, open(f"{D}/isi_candidates.json", "w"), indent=1)

json.dump({**HDR,
    "rule": "counts of wiring sites in mapped, non-excluded files of the 611 named "
            "addons; never merged into graph edges. Scope buckets use the "
            "loader-normalized declared graph; model owner = addon whose class sets "
            "_name without listing it in _inherit; owner_unknown = model not defined "
            "in the mapped tree (dynamic name or outside the repo).",
    "string_reference_channels": channels,
    "by_scope": {k: dict(v) for k, v in ch.items()},
    "models_indexed": len(owner), "xml_files_scanned": xml_files,
    "cross_undeclared_examples": undeclared_examples,
}, open(f"{D}/channels.json", "w"), indent=1)

print(json.dumps({
    "declared": len(direct), "normalized": len(normalized), "actual": len(actual),
    "violations": len(violations), "vs_transitive": len(actual - trans),
    "vs_trans_norm": len(actual - trans_norm), "guarded": guarded,
    "unused": len(unused), "actual_graph": {k: v for k, v in h_actual.items() if k != "largest_cycle"},
    "declared_variant": {k: v for k, v in h_declared.items() if k != "largest_cycle"},
    "god_count": len(god), "cc_full": round(cc_full, 4), "cc_sampled": round(cc_sampled, 4),
    "central": central, "alloc": alloc, "random": randoms,
    "channels": channels, "by_scope": {k: dict(v) for k, v in ch.items()},
    "out_of_map_deps": out_of_map_deps[:10], "empty_depends": empty_depends,
}, indent=1))
