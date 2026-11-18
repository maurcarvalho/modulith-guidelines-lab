#!/usr/bin/env python3
"""Sampling, ISI draw, invisible-channel counts, and contract stability for
metabase/metabase. Consumes data/raw/metabase/graph.json + file_edges.tsv
(scripts/metabase_graph.py) and the frozen module map.

Usage (from the lab root):
  python3.13 scripts/metabase_metrics.py sample    # sampled.json + isi_drawn.json
  python3.13 scripts/metabase_metrics.py channels  # channels.json
  python3.13 scripts/metabase_metrics.py stability workdir/metabase-v0.62.1 workdir/metabase-v0.63.1
"""
import csv
import json
import os
import random
import re
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from git_cci import match_module
from metabase_graph import (CONFIG, EXTS, SRC_ROOTS, api_set, kondo_module, ns_refs,
                            public_symbols, read_all, read_ns_form)

REPO = "workdir/metabase"
OUT = "data/raw/metabase"
MAP = "data/module-maps/metabase.json"
SEED = 20261118
HEADER = {"repo": "metabase/metabase", "url": "https://github.com/metabase/metabase.git",
          "sha": "3df32386973f087c532367ed11ecf37739567020", "clone_date": "2026-07-17"}
TOKEN = r"(?<![A-Za-z0-9_.*+!?<>=/'\-])%s/[A-Za-z0-9*+!?<>=_.'\-]+"


def source_files(repo):
    roots = list(SRC_ROOTS)
    drv = os.path.join(repo, "modules/drivers")
    roots += ["modules/drivers/%s/src" % d for d in sorted(os.listdir(drv))
              if os.path.isdir(os.path.join(drv, d, "src"))]
    out = []
    for root in roots:
        for dp, _, fns in os.walk(os.path.join(repo, root)):
            out += [os.path.relpath(os.path.join(dp, f), repo) for f in fns if f.endswith(EXTS)]
    return sorted(out)


def stratum(m):
    return "driver" if m.startswith("driver/") else "enterprise" if m.startswith("enterprise/") else "core"


def sample():
    g = json.load(open(os.path.join(OUT, "graph.json")))
    deg = {m: sum(v) for m, v in g["degrees"].items()}
    central = sorted(deg, key=lambda m: (-deg[m], m))[:10]
    frame = sorted(m for m in deg if m not in central and m not in g["modules_without_source"])
    strata = defaultdict(list)
    for m in frame:
        strata[stratum(m)].append(m)
    # proportional allocation of 10 over the full map composition, largest remainder
    comp = Counter(stratum(m) for m in deg)
    quota = {s: 10 * n / len(deg) for s, n in comp.items()}
    alloc = {s: int(q) for s, q in quota.items()}
    for s in sorted(quota, key=lambda s: -(quota[s] - alloc[s]))[:10 - sum(alloc.values())]:
        alloc[s] += 1
    rng = random.Random(SEED)
    rand = [m for s in ("core", "enterprise", "driver") for m in rng.sample(strata[s], alloc[s])]
    sampled = set(central + rand)

    viol = [v for v in g["violations_detail"] if v["src"] in sampled]
    out_edges = [p for p in g["pairs"] if p[0] in sampled]
    json.dump(dict(HEADER, seed=SEED, central_10=central, random_10_stratified=rand,
                   strata_allocation=alloc, map_composition=dict(comp),
                   random_frame="modules outside the central 10 with >= 1 source file",
                   sampled_out_edges=len(out_edges), sampled_violations=len(viol),
                   sampled_guarded_violations=sum(1 for v in viol if v["guard"]),
                   sampled_violation_rate=round(len(viol) / len(out_edges), 4),
                   sampled_surface={m: g["surface"][m] for m in sorted(sampled)}),
              open(os.path.join(OUT, "sampled.json"), "w"), indent=1)

    # ISI two-stage draw: pair ~ usage-site weight, then one uniform site in the pair
    pairs = sorted((a, b, w) for a, b, _r, w in g["pairs"] if a in sampled or b in sampled)
    rows = defaultdict(list)
    for r in csv.DictReader(open(os.path.join(OUT, "file_edges.tsv")), delimiter="\t"):
        rows[(r["src_module"], r["dst_module"])].append(r)
    cache = {}

    def sites(pair):
        if pair not in cache:
            out = []
            for r in rows[pair]:
                lines = open(os.path.join(REPO, r["src_file"]), errors="replace").read().split("\n")
                hits = []
                if r["alias"]:
                    rx = re.compile(TOKEN % re.escape(r["alias"]))
                    hits = [i + 1 for i, l in enumerate(lines)
                            if i + 1 > int(r["line"]) and not l.lstrip().startswith(";") and rx.search(l)]
                out += [(r["src_file"], n, r["ns"], r["alias"], r["dst_file"]) for n in hits or [int(r["line"])]]
            cache[pair] = sorted(set(out))
        return cache[pair]

    rng = random.Random(SEED)
    drawn, seen = [], set()
    while len(drawn) < 20:
        a, b, _w = rng.choices(pairs, weights=[p[2] for p in pairs])[0]
        f, n, ns, alias, dst = rng.choice(sites((a, b)))
        if (f, n, ns) in seen:
            continue
        seen.add((f, n, ns))
        lines = open(os.path.join(REPO, f), errors="replace").read().split("\n")
        drawn.append({"n": len(drawn) + 1, "src": a, "dst": b, "pair_weight": _w, "file": f, "line": n,
                      "ns": ns, "alias": alias, "dst_file": dst,
                      "snippet": "\n".join(lines[max(0, n - 4):n + 3])})
    json.dump(dict(HEADER, seed=SEED, frame_pairs=len(pairs),
                   frame_site_weight=sum(p[2] for p in pairs), sites=drawn),
              open(os.path.join(OUT, "isi_drawn.json"), "w"), indent=1)
    print(json.dumps({"central": central, "random": rand, "alloc": alloc,
                      "sampled_out_edges": len(out_edges), "sampled_violations": len(viol)}, indent=1))
    for d in drawn:
        print(d["n"], d["src"], "->", d["dst"], d["file"], d["line"], d["ns"])


def channels():
    mm = json.load(open(MAP))["modules"]
    g = json.load(open(os.path.join(OUT, "graph.json")))
    graph_pairs = {(a, b) for a, b, *_ in g["pairs"]}
    files = source_files(REPO)
    texts, owner, alias_mod, nsmod = {}, {}, {}, {}
    for f in files:
        t = open(os.path.join(REPO, f), errors="replace").read()
        form, end = read_ns_form(t)
        texts[f] = (t, end)
        owner[f] = match_module(f, mm)
        nsmod[str(form[1])] = owner[f]
        alias_mod[f] = {r["alias"]: r["ns"] for r in ns_refs(form) if r["alias"]}
    c = Counter()
    model_owner = {}
    for f, (t, _e) in texts.items():
        for m in re.finditer(r"t2/table-name\s+:model/([\w\-]+)", t):
            model_owner.setdefault(m.group(1), owner[f])
    model_pairs, defm_target = set(), Counter()
    for f, (t, end) in texts.items():
        body = "\n".join(l for l in t[end:].split("\n") if not l.lstrip().startswith(";"))
        a = owner[f]
        c["requiring_resolve"] += len(re.findall(r"\brequiring-resolve\b", body))
        c["dynamic_require_resolve"] += len(re.findall(
            r"\((?:classloader/)?require\s+['`(\[]|\((?:ns-)?resolve\s+['`]|\(find-ns\b", body))
        c["defenterprise"] += len(re.findall(r"^\(defenterprise(?:-schema)?\s", body, re.M))
        c["defsetting"] += len(re.findall(r"^\((?:[\w.\-]+/)?defsetting\s", body, re.M))
        c["events_publish"] += len(re.findall(r"\bpublish-event!", body))
        c["events_topic_derive"] += len(re.findall(r"\(derive\s+\S+\s+:metabase/event\)", body))
        for m in re.finditer(r"^\((?:[\w.\-]+/)?defmethod\s+([\w.\-*+!?<>=]+)/", body, re.M):
            b = nsmod.get(alias_mod[f].get(m.group(1), m.group(1)))
            if b and b != a:
                c["defmethod_foreign_multimethod"] += 1
                defm_target[b] += 1
        for m in re.finditer(r":model/([\w\-]+)", body):
            b = model_owner.get(m.group(1))
            if b and b != a:
                c["toucan_model_keyword_cross_module"] += 1
                model_pairs.add((a, b))
    c["toucan_models_with_owner"] = len(model_owner)
    c["toucan_model_module_pairs"] = len(model_pairs)
    c["toucan_model_module_pairs_absent_from_ns_graph"] = len(model_pairs - graph_pairs)
    c["defmethod_on_driver_module_multimethods"] = defm_target["driver"]
    drv = os.path.join(REPO, "modules/drivers")
    ymls = [os.path.join(drv, d, "resources/metabase", d, "metabase-plugin.yaml") for d in sorted(os.listdir(drv))]
    ymls = [y for y in ymls if os.path.exists(y)]
    c["plugin_manifests"] = len(ymls)
    c["plugin_manifest_parent_declarations"] = sum(len(re.findall(r"^\s+parent:", open(y).read(), re.M)) for y in ymls)
    c["plugin_manifest_init_steps"] = sum(len(re.findall(r"^\s*-\s*step:", open(y).read(), re.M)) for y in ymls)
    out = dict(HEADER, channels=dict(sorted(c.items())),
               defmethod_foreign_top_targets=dict(defm_target.most_common(10)),
               scope="non-test backend sources (%d files), ns form and ;-comment lines excluded" % len(files))
    json.dump(out, open(os.path.join(OUT, "channels.json"), "w"), indent=1)
    print(json.dumps(out, indent=1))


def surface_of(tree):
    top = read_all(open(os.path.join(tree, CONFIG)).read())[0]
    cfg = {str(k): v for k, v in top[":metabase/modules"].items()}
    surf = defaultdict(set)
    for f in source_files(tree):
        t = open(os.path.join(tree, f), errors="replace").read()
        form, _ = read_ns_form(t)
        if form is None:
            continue
        ns = str(form[1])
        mod = "driver/" + f.split("/")[2] if f.startswith("modules/drivers/") else kondo_module(ns)
        aset = None if mod.startswith("driver/") else api_set(cfg, mod)
        if aset is None or ns in aset:
            surf[mod] |= {(ns, s) for s in public_symbols(t)}
    return surf


def stability(prev_tree, curr_tree):
    prev, curr = surface_of(prev_tree), surface_of(curr_tree)
    curr_all = set().union(*curr.values())
    per = {m: [len(s), len(s & curr_all)] for m, s in sorted(prev.items()) if s}
    total, kept = sum(v[0] for v in per.values()), sum(v[1] for v in per.values())
    out = dict(HEADER, tags=[os.path.basename(prev_tree).replace("metabase-", ""),
                             os.path.basename(curr_tree).replace("metabase-", "")],
               unit="(namespace, public symbol) in the module's :api namespaces at each tag's own config",
               prev_symbols=total, kept=kept, contract_stability=round(kept / total, 4),
               modules_prev=len(per), modules_removed=sorted(m for m in per if m not in curr),
               modules_added=sorted(m for m in curr if m not in prev),
               mean_per_module=round(sum(k / n for n, k in per.values()) / len(per), 4),
               least_stable={m: v for m, v in sorted(per.items(), key=lambda kv: kv[1][1] / kv[1][0])[:15]})
    json.dump(out, open(os.path.join(OUT, "contract_stability.json"), "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    {"sample": sample, "channels": channels, "stability": stability}[sys.argv[1]](*sys.argv[2:])
