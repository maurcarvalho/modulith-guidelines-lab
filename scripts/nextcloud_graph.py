#!/usr/bin/env python3.13
"""Actual module graph, graph-health metrics, string-reference channels, public
surface, and the ISI draw for nextcloud/server (held-out replication, E1).

Reference discovery is a PHP syntax tree (tree-sitter), reusing the query and the
name-resolution helpers of scripts/ast_crosscheck_php.py: namespace use
declarations plus qualified names and class-position names in code. Comments and
string literals are never references. Names resolve through the PSR-4 maps (root
composer.json and apps/<app>/composer/composer.json) to a file, and the file to a
module through the frozen map data/module-maps/nextcloud.json.

Scope: every .php file (plus the extensionless `occ` entry point) that the frozen
map assigns to a module after its exclude globs. The Vue/TS frontend is outside
the PHP graph; its cross-app imports are counted as a channel.

Usage (from the lab root): python3.13 scripts/nextcloud_graph.py
Writes data/raw/nextcloud/{graph.json,cross_sites.csv,isi_candidates.json}.
"""
import csv
import fnmatch
import json
import os
import random
import re
import statistics
import subprocess
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ast_crosscheck_php import (LANG, NOT_A_CLASS, PARSER, QUERY, graph_metrics,
                                resolve_name, text_of, use_clauses)
from tree_sitter import Query, QueryCursor

REPO = "workdir/nextcloud"
OUT = "data/raw/nextcloud"
SEED = 20261118
MM = json.load(open("data/module-maps/nextcloud.json"))
RESIDUAL = MM["residual"]
APPS = [m for m in MM["modules"] if m != RESIDUAL]

CALLS = Query(LANG, """
(member_call_expression) @call
(nullsafe_member_call_expression) @call
(scoped_call_expression) @call
(string) @str
""")
EVENT_LISTEN = {"addListener", "addServiceListener", "registerEventListener"}
EVENT_DISPATCH = {"dispatch", "dispatchTyped"}
APP_CHECK = {"isEnabledForUser", "isEnabledForAnyone", "isInstalled", "isAppLoaded", "isEnabled"}
DI_REGISTER = {"registerService", "registerAlias", "registerParameter"}
CONTAINER_RECV = re.compile(r"container|^\$c$|\$server\b|^\$this->server$", re.I)
SERVER_STATIC = re.compile(r"^\\?OC::\$server$")
STR_FQCN = re.compile(r"^\\{0,2}(OCA?|OCP|NCU)(\\{1,2}[A-Za-z_]\w*)+$")


def module_of_path(rel):
    if any(fnmatch.fnmatch(rel, g) for g in MM["exclude"]):
        return None
    return next((m for m, globs in MM["modules"].items()
                 if any(fnmatch.fnmatch(rel, g) for g in globs)), None)


# ---- PSR-4 (longest prefix first); "" = global legacy classes, file must exist
PSR4 = [("OC\\Core\\", "core/"), ("OC\\", "lib/private/"), ("OCP\\", "lib/public/"),
        ("NCU\\", "lib/unstable/")]
for app in APPS:
    cj = json.load(open(f"{REPO}/apps/{app}/composer/composer.json"))
    for prefix, rel in cj["autoload"]["psr-4"].items():
        PSR4.append((prefix, os.path.normpath(f"apps/{app}/composer/{rel}") + "/"))
PSR4.sort(key=lambda kv: -len(kv[0]))
GLOBAL = {"OC": "lib/OC.php"}


def resolve(fqcn, files):
    """fqcn -> (module, file-or-None). None when the name is outside the map."""
    if "\\" not in fqcn:
        path = GLOBAL.get(fqcn, f"lib/private/legacy/{fqcn}.php")
        return (files[path], path) if path in files else None
    for prefix, base in PSR4:
        if fqcn.startswith(prefix):
            path = base + fqcn[len(prefix):].replace("\\", "/") + ".php"
            if path in files:
                return files[path], path
            # parsed name under a mapped namespace without a PSR-4 file (namespaced
            # function, sub-namespace, removed class): module known, file unknown
            mod = module_of_path(path)
            return (mod, None) if mod else None
    return None


def first_arg(call):
    args = call.child_by_field_name("arguments")
    arg = next((c for c in args.children if c.type == "argument"), None) if args else None
    node = arg.children[-1] if arg and arg.children else None
    if node is None:
        return "none", None
    if node.type in ("string", "encapsed_string"):
        return "string", node.text.decode("utf-8", "replace").strip("'\"")
    if node.type == "class_constant_access_expression" and text_of(node).endswith("::class"):
        return "class", text_of(node.children[0])
    return "dynamic", None


def analyze(source):
    """One parse: (refs [(kind, fqcn, line)], channel hits [(channel, argkind, value, line)])."""
    root = PARSER.parse(source).root_node
    caps = QueryCursor(QUERY).captures(root)
    namespaces = sorted((n.start_byte, text_of(n)) for n in caps.get("ns", []))
    aliases, refs = {}, []
    for decl in caps.get("use", []):
        for fqcn, alias, is_class in use_clauses(decl):
            if is_class:
                aliases[alias.lower()] = fqcn
            refs.append(("use", fqcn, decl.start_point[0] + 1))

    def ns_at(byte):
        cur = ""
        for start, name in namespaces:
            if start <= byte:
                cur = name
        return cur

    def fq(name, byte):
        return resolve_name(name, ns_at(byte), aliases)

    seen = set()
    for node in caps.get("ref", []):
        if node.id in seen or node.parent.type == "namespace_use_clause":
            continue
        seen.add(node.id)
        name = text_of(node)
        if name.lower() not in NOT_A_CLASS:
            refs.append(("code", fq(name, node.start_byte), node.start_point[0] + 1))

    hits = []
    ccaps = QueryCursor(CALLS).captures(root)
    for call in ccaps.get("call", []):
        name_node = call.child_by_field_name("name")
        if name_node is None or name_node.type != "name":
            continue
        method, line = text_of(name_node), call.start_point[0] + 1
        recv_node = call.child_by_field_name("object") or call.child_by_field_name("scope")
        recv = text_of(recv_node) if recv_node is not None else ""
        kind, val = first_arg(call)
        if kind == "class":
            val = fq(val, call.start_byte) if val.lower() not in NOT_A_CLASS else None
        scoped = call.type == "scoped_call_expression"
        scope_fq = fq(recv, call.start_byte) if scoped and recv_node.type in ("name", "qualified_name") else ""
        if method in EVENT_LISTEN:
            hits.append(("event_listener_registration", kind, val, line))
        elif method in EVENT_DISPATCH and (method == "dispatchTyped" or kind in ("string", "class")):
            hits.append(("event_dispatch_typed" if method == "dispatchTyped"
                         else "event_dispatch_named", kind, val, line))
        elif method in APP_CHECK and (not scoped or scope_fq in ("OC_App", "OCP\\App")) and kind == "string":
            hits.append(("app_manager_check", kind, val, line))
        elif method == "connectHook" and kind == "string":
            hits.append(("legacy_hook_connect", kind, None, line))      # Util::connectHook('OC_X', 'signal', ...)
        elif method in ("emit", "listen") and kind == "string":
            hits.append((f"named_signal_{method}", kind, None, line))   # OC_Hook::emit / PublicEmitter
        elif method in DI_REGISTER:
            hits.append(("di_registration", kind, val, line))
        elif SERVER_STATIC.match(recv):
            hits.append(("di_lookup_oc_server", kind, val, line))       # \OC::$server->get*/query
        elif scoped and scope_fq in ("OCP\\Server", "OC\\Server") and method == "get":
            hits.append(("di_lookup_server_get", kind, val, line))      # Server::get(X::class)
        elif method in ("get", "query") and kind in ("string", "class") and CONTAINER_RECV.search(recv):
            hits.append(("di_lookup_container", kind, val, line))
    for s in ccaps.get("str", []):
        body = s.text.decode("utf-8", "replace")[1:-1]
        if STR_FQCN.match(body):
            hits.append(("php_string_fqcn", "string", body.replace("\\\\", "\\").lstrip("\\"),
                         s.start_point[0] + 1))
    return refs, hits


def newman_q(file_edges, files):
    m = len(file_edges)
    intra, deg = defaultdict(int), defaultdict(int)
    for a, b in file_edges:
        ma, mb = files[a], files[b]
        deg[ma] += 1
        deg[mb] += 1
        if ma == mb:
            intra[ma] += 1
    return sum(intra[c] / m - (deg[c] / (2 * m)) ** 2 for c in deg) if m else None


def main():
    head = subprocess.run(["git", "-C", REPO, "rev-parse", "HEAD"], capture_output=True,
                          text=True, check=True).stdout.strip()
    assert head == MM["sha"], (head, MM["sha"])

    files = {}
    for root, dirs, names in os.walk(REPO):
        dirs[:] = [d for d in dirs if d not in (".git", "node_modules")]
        for n in names:
            rel = os.path.relpath(os.path.join(root, n), REPO).replace(os.sep, "/")
            if n.endswith(".php") or rel == "occ":
                mod = module_of_path(rel)
                if mod:
                    files[rel] = mod

    sites = []                                   # cross-module reference sites
    file_edges = set()
    chan = defaultdict(lambda: defaultdict(int))
    chan_samples = defaultdict(list)
    app_checks = defaultdict(set)                # src file -> app ids checked
    parse_errors = unresolved_file_sites = intra_sites = 0
    for rel in sorted(files):
        src_mod = files[rel]
        try:
            refs, hits = analyze(open(os.path.join(REPO, rel), "rb").read())
        except Exception as exc:                 # recorded, never silent
            parse_errors += 1
            print("parse error", rel, exc, file=sys.stderr)
            continue
        for kind, fqcn, line in refs:
            r = resolve(fqcn, files)
            if r is None:
                continue
            dst_mod, dst_file = r
            if dst_file and dst_file != rel:
                file_edges.add(tuple(sorted((rel, dst_file))))
            if dst_mod == src_mod:
                intra_sites += 1
                continue
            unresolved_file_sites += dst_file is None
            sites.append((src_mod, dst_mod, rel, line, kind, fqcn))
        for channel, argkind, val, line in hits:
            if channel == "php_string_fqcn" and rel.startswith("lib/composer/"):
                continue                         # generated autoload class maps
            chan[channel]["total"] += 1
            chan[channel][f"arg_{argkind}"] += 1
            target = None
            if channel == "app_manager_check":
                app_checks[rel].add(val)
                target = val if val in APPS else "<external-app>"
                chan[channel]["names_app_in_map" if val in APPS else "names_app_outside_map"] += 1
            elif val and (argkind == "class" or channel == "php_string_fqcn"):
                r = resolve(val, files)
                target = r[0] if r else None
            if target and target != src_mod and target != "<external-app>":
                chan[channel]["cross_module"] += 1
                if len(chan_samples[channel]) < 5:
                    chan_samples[channel].append(f"{rel}:{line} {val}")

    # ---- info.xml string class references (background jobs, commands, repair steps, ...)
    for app in APPS:
        xml = open(f"{REPO}/apps/{app}/appinfo/info.xml", encoding="utf-8").read()
        for m in re.finditer(r">\s*\\?((?:OCA?|OCP)(?:\\[A-Za-z_]\w*)+)\s*<", xml):
            chan["info_xml_class_refs"]["total"] += 1
            r = resolve(m.group(1), files)
            if r and r[0] != app:
                chan["info_xml_class_refs"]["cross_module"] += 1

    # ---- frontend relative imports that cross a module boundary (outside the PHP graph)
    imp = re.compile(r"""(?:from|import)\s*\(?\s*['"](\.{1,2}/[^'"]+)['"]""")
    for root, dirs, names in os.walk(REPO):
        dirs[:] = [d for d in dirs if d not in (".git", "node_modules")]
        for n in names:
            if not n.endswith((".ts", ".js", ".vue", ".tsx", ".mjs")):
                continue
            rel = os.path.relpath(os.path.join(root, n), REPO).replace(os.sep, "/")
            src_mod = module_of_path(rel)
            if not src_mod:
                continue
            text = open(os.path.join(root, n), encoding="utf-8", errors="replace").read()
            for m in imp.finditer(text):
                target = os.path.normpath(os.path.join(os.path.dirname(rel), m.group(1)))
                dst = next((mod for mod, globs in MM["modules"].items()
                            if any(fnmatch.fnmatch(target + "/x", g) or fnmatch.fnmatch(target, g)
                                   for g in globs)), None)
                chan["frontend_relative_imports"]["total"] += 1
                if dst and dst != src_mod:
                    chan["frontend_relative_imports"]["cross_module"] += 1

    # ---- module graph
    weight = defaultdict(int)
    for s in sites:
        weight[(s[0], s[1])] += 1
    edges = set(weight)
    mods = list(MM["modules"])
    fan_in = {m: sum(1 for s, t in edges if t == m) for m in mods}
    fan_out = {m: sum(1 for s, t in edges if s == m) for m in mods}
    inst = [fan_out[m] / (fan_in[m] + fan_out[m]) for m in mods if fan_in[m] + fan_out[m]]
    med_in, med_out = statistics.median(fan_in.values()), statistics.median(fan_out.values())
    gm = graph_metrics(edges, len(mods), lambda e: None)
    named_edges = {e for e in edges if RESIDUAL not in e}
    gm_named = graph_metrics(named_edges, len(APPS), lambda e: None)
    god = sorted(m for m in mods if fan_in[m] > 3 * med_in or fan_out[m] > 3 * med_out) \
        if len(mods) >= 8 and min(med_in, med_out) >= 1 else {"nc": "metric-degenerate"}

    # guarded-edge annotation: app->app edges with an app-manager check naming the
    # target app in a referencing file
    guarded = sorted({f"{s[0]} -> {s[1]}" for s in sites
                      if s[1] != RESIDUAL and s[1] in app_checks.get(s[2], ())})

    # ---- public surface: OCP namespace (lib/public) is the declared surface
    def share(pred, pool):
        pool = list(pool)
        return round(sum(1 for s in pool if pred(s)) / len(pool), 4) if pool else None
    is_ocp = lambda s: s[5].startswith("OCP\\")
    to_core = [s for s in sites if s[1] == RESIDUAL]
    api = {
        "cross_module_sites": len(sites),
        "ocp_sites": sum(map(is_ocp, sites)),
        "api_boundary_ratio": share(is_ocp, sites),
        "variant_app_to_core_only": share(is_ocp, to_core),
        "variant_ocp_plus_ncu_public": share(lambda s: s[5].startswith(("OCP\\", "NCU\\")), sites),
        "sites_app_to_core": len(to_core),
        "sites_app_to_app": sum(1 for s in sites if RESIDUAL not in s[:2]),
        "sites_core_to_app": sum(1 for s in sites if s[0] == RESIDUAL),
        "app_to_core_by_namespace": dict(sorted(
            ((k, sum(1 for s in to_core if s[5].split("\\")[0] == k))
             for k in {s[5].split("\\")[0] for s in to_core}), key=lambda kv: -kv[1])),
    }
    surface = {RESIDUAL: sum(1 for f in files if f.startswith("lib/public/"))}
    for app in APPS:
        surface[app] = sum(1 for f in files if f.startswith(f"apps/{app}/lib/"))
    defined = dict(surface)
    defined[RESIDUAL] = sum(1 for f, m in files.items() if m == RESIDUAL
                            and f.startswith(("lib/public/", "lib/private/", "lib/unstable/", "core/"))
                            and not f.startswith("lib/private/legacy/") and "/templates/" not in f)
    cc = lambda d: round(max(d.values()) / (sum(d.values()) / len(d)), 4)

    # ---- ISI draw: two-stage, pair weighted by site count, then one uniform site
    rng = random.Random(SEED)
    pairs = sorted(weight)
    by_pair = defaultdict(list)
    for s in sorted(sites):
        by_pair[(s[0], s[1])].append(s)
    drawn, taken = [], set()
    while len(drawn) < min(20, len(set(sites))):
        pair = rng.choices(pairs, weights=[weight[p] for p in pairs])[0]
        site = rng.choice(by_pair[pair])
        if site in taken:
            continue
        taken.add(site)
        lines = open(os.path.join(REPO, site[2]), encoding="utf-8", errors="replace").read().split("\n")
        short = site[5].rsplit("\\", 1)[-1]
        uses = [f"{i + 1}: {l.strip()}" for i, l in enumerate(lines)
                if re.search(rf"\b{re.escape(short)}\b", l) and i + 1 != site[3]][:8]
        lo, hi = max(0, site[3] - 4), min(len(lines), site[3] + 4)
        drawn.append({"n": len(drawn) + 1, "pair": f"{site[0]} -> {site[1]}", "file": site[2],
                      "line": site[3], "kind": site[4], "target": site[5],
                      "pair_sites": weight[pair],
                      "snippet": "\n".join(f"{i + 1}: {lines[i]}" for i in range(lo, hi)),
                      "other_uses_in_file": uses})

    header = {"repo": MM["repo"], "url": MM["url"], "sha": head, "clone_date": MM["clone_date"]}
    graph = {
        **header,
        "extractor": "tree-sitter PHP syntax tree (scripts/nextcloud_graph.py); use declarations + "
                     "qualified and class-position names; comments and strings never count",
        "php_files_scanned": len(files), "parse_errors": parse_errors,
        "files_per_module": {m: sum(1 for v in files.values() if v == m) for m in mods},
        "cross_module_sites": len(sites), "intra_module_sites": intra_sites,
        "cross_sites_by_kind": {k: sum(1 for s in sites if s[4] == k) for k in ("use", "code")},
        "cross_sites_without_psr4_file": unresolved_file_sites,
        "modules": len(mods), "edges_actual": len(edges),
        "edges": [{"from": s, "to": t, "sites": w} for (s, t), w in sorted(weight.items())],
        "fan_in": fan_in, "fan_out": fan_out,
        "median_fan_in": med_in, "median_fan_out": med_out,
        "fan_in_max": max(fan_in.values()), "fan_out_max": max(fan_out.values()),
        "instability_mean": round(sum(inst) / len(inst), 4),
        "cycles": gm["cycles"], "largest_cycle_size": gm["largest_cycle_size"],
        "dependency_attraction": gm["dependency_attraction"],
        "god_modules": god,
        "file_graph": {"nodes": len({f for e in file_edges for f in e}), "edges": len(file_edges)},
        "newman_q": round(newman_q(file_edges, files), 4),
        "named_only": {
            "edges_actual": len(named_edges), "cycles": gm_named["cycles"],
            "largest_cycle_size": gm_named["largest_cycle_size"],
            "dependency_attraction": gm_named["dependency_attraction"],
            "newman_q": round(newman_q({e for e in file_edges
                                        if RESIDUAL not in (files[e[0]], files[e[1]])}, files), 4),
        },
        "guarded_edge_annotations": guarded,
        "api_boundary": api,
        "public_surface": {"per_module": surface, "complexity_concentration": cc(surface),
                           "named_only_complexity_concentration":
                               cc({k: v for k, v in surface.items() if k != RESIDUAL}),
                           "defined_symbol_variant": {"per_module": defined,
                                                      "complexity_concentration": cc(defined)}},
        "string_reference_channels": {k: dict(v) for k, v in sorted(chan.items())},
        "channel_cross_module_samples": dict(chan_samples),
        "isi_frame": {"seed": SEED, "site_frame": len(sites), "pair_frame": len(pairs)},
    }
    with open(f"{OUT}/graph.json", "w") as fh:
        json.dump(graph, fh, indent=1)
        fh.write("\n")
    with open(f"{OUT}/cross_sites.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["src_module", "dst_module", "file", "line", "kind", "target"])
        w.writerows(sorted(sites))
    with open(f"{OUT}/isi_candidates.json", "w") as fh:
        json.dump({**header, "seed": SEED, "design": "two-stage: pair weighted by site count, "
                   "then one uniform site within the pair, deduplicated", "sites": drawn}, fh, indent=1)
        fh.write("\n")
    print(json.dumps({k: v for k, v in graph.items()
                      if k not in ("edges", "fan_in", "fan_out", "files_per_module", "public_surface",
                                   "channel_cross_module_samples")}, indent=1))


if __name__ == "__main__":
    main()
