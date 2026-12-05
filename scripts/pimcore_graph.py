#!/usr/bin/env python3.13
"""pimcore/pimcore: actual module graph, graph-health metrics, public surface,
and string-reference channels (held-out replication, extension E1).

Repo: https://github.com/pimcore/pimcore.git
Pinned SHA: 8c45ef1975025a63565cd4766ce259d0301581dd (clone date 2026-07-17)
Run from the lab root: python3.13 scripts/pimcore_graph.py
Contract-stability mode: python3.13 scripts/pimcore_graph.py --surface-diff <prev_tree> <curr_tree>

Module map: data/module-maps/pimcore.json, consumed as frozen (7 named bundles +
residual `core` = lib/ + models/; exclude globs applied before module matching).

Reference discovery: tree-sitter PHP syntax tree, reusing file_refs() of
scripts/ast_crosscheck_php.py: namespace use declarations (`use`) and qualified
names / unqualified names in class position (`code`). Names inside comments and
string literals are never graph edges.

Resolution: a name counts only when it resolves through the root composer.json
PSR-4 map (longest prefix first, falling through like composer) or the classmap
entry (global class `Pimcore` -> lib/Pimcore.php) to a PHP file that exists in
the mapped scope. Unresolvable names (vendor, satellite bundles, functions) drop.

Public surface: the repo's `@internal` docblock convention (class-level, i.e.
`@internal` anywhere before the first class-like declaration of the file).

Channels (counted, never merged into edges):
  service_ids         cross-module references to a Symfony service by id
  event_names         cross-module uses of an event-name string
  string_class_names  cross-module class names written as strings
Each has a yaml and a php component, reported separately in channels.json.

Outputs: data/raw/pimcore/{sites.json,graph.json,channels.json}
"""
import fnmatch
import json
import os
import re
import subprocess
import sys
from collections import defaultdict

from tree_sitter import Query, QueryCursor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ast_crosscheck_php as ax  # noqa: E402  (file_refs, graph_metrics, parser)

REPO = "workdir/pimcore"
SHA = "8c45ef1975025a63565cd4766ce259d0301581dd"
OUT = "data/raw/pimcore"
MAP = json.load(open("data/module-maps/pimcore.json"))
RESIDUAL = MAP["residual"]
HEADER = {"repo": "pimcore/pimcore", "url": MAP["url"], "sha": SHA,
          "clone_date": MAP["clone_date"]}

DECL_RE = re.compile(
    r"^\s*(?:final\s+|abstract\s+|readonly\s+)*(class|interface|trait|enum)\s+(\w+)", re.M)
NS_RE = re.compile(r"^\s*namespace\s+([A-Za-z_\\][A-Za-z0-9_\\]*)\s*;", re.M)
STRING_QUERY = Query(ax.LANG, "(string) @s (encapsed_string) @s")
FQCN_RE = re.compile(r"\\?Pimcore(?:\\{1,2}[A-Za-z_]\w*)+")
EVENT_CONST_RE = re.compile(r"const\s+(?:string\s+)?\w+\s*=\s*['\"]([\w.\-]+)['\"]")
SERVICE_KEY_RE = re.compile(r"^    (['\"]?)([^\s#'\":][^'\":]*)\1:(?:\s|$)")
AT_REF_RE = re.compile(r"@([A-Za-z_][\w.\\\-]*)")


def module_of(rel):
    if any(fnmatch.fnmatch(rel, g) for g in MAP["exclude"]):
        return None
    for name, globs in MAP["modules"].items():
        if any(fnmatch.fnmatch(rel, g) for g in globs):
            return name
    return None


def scan_files(root):
    """{relpath: module} for every file of the mapped scope (all extensions)."""
    out = {}
    for top in ("bundles", "lib", "models"):
        for d, _, names in os.walk(os.path.join(root, top)):
            for n in names:
                rel = os.path.relpath(os.path.join(d, n), root).replace(os.sep, "/")
                mod = module_of(rel)
                if mod:
                    out[rel] = mod
    return out


def psr4_prefixes(root):
    psr4 = json.load(open(os.path.join(root, "composer.json")))["autoload"]["psr-4"]
    return sorted(((p, d.rstrip("/")) for p, d in psr4.items()), key=lambda x: -len(x[0]))


def make_resolver(prefixes, php_files):
    def resolve(fqcn):
        fqcn = fqcn.lstrip("\\")
        if fqcn == "Pimcore":                       # composer classmap entry
            return "lib/Pimcore.php"
        for prefix, base in prefixes:               # composer falls through prefixes
            if fqcn.startswith(prefix):
                path = base + "/" + fqcn[len(prefix):].replace("\\", "/") + ".php"
                if path in php_files:
                    return path
        return None
    return resolve


def is_internal(text):
    m = DECL_RE.search(text)
    return bool(m) and "@internal" in text[:m.start()]


def public_surface(root):
    """Non-@internal class-like FQCNs of the mapped scope: {fqcn: module}."""
    out = {}
    for rel, mod in scan_files(root).items():
        if not rel.endswith(".php"):
            continue
        text = open(os.path.join(root, rel), encoding="utf-8", errors="replace").read()
        m = DECL_RE.search(text)
        if not m or "@internal" in text[:m.start()]:
            continue
        ns = NS_RE.search(text)
        out[((ns.group(1) + "\\") if ns else "") + m.group(2)] = mod
    return out


def newman_q(file_edges, file_module):
    m = len(file_edges)
    deg, intra = defaultdict(int), defaultdict(int)
    for a, b in file_edges:
        deg[file_module[a]] += 1
        deg[file_module[b]] += 1
        if file_module[a] == file_module[b]:
            intra[file_module[a]] += 1
    return sum(intra[c] / m - (deg[c] / (2 * m)) ** 2 for c in deg)


def median(xs):
    xs = sorted(xs)
    n = len(xs)
    return xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2


def main():
    head = subprocess.run(["git", "-C", REPO, "rev-parse", "HEAD"], capture_output=True,
                          text=True, check=True).stdout.strip()
    assert head == SHA, f"HEAD {head} != pinned {SHA}"

    files = scan_files(REPO)
    php = {f: m for f, m in files.items() if f.endswith(".php")}
    yaml = {f: m for f, m in files.items() if f.endswith((".yaml", ".yml"))}
    resolve = make_resolver(psr4_prefixes(REPO), php)
    modules = list(MAP["modules"])
    named = [m for m in modules if m != RESIDUAL]

    text_of, internal = {}, {}
    for rel in php:
        text_of[rel] = open(os.path.join(REPO, rel), "rb").read()
        internal[rel] = is_internal(text_of[rel].decode("utf-8", "replace"))

    # ---- event-name and service-id ownership (for the channel counts) -------
    event_owner = {}                                  # event string -> module
    for rel, mod in php.items():
        if rel.endswith("Events.php"):
            for name in EVENT_CONST_RE.findall(text_of[rel].decode("utf-8", "replace")):
                if "." in name:
                    event_owner.setdefault(name, mod)
    service_owner, class_service_defs = {}, 0         # named service id -> module
    yaml_text = {}
    for rel, mod in yaml.items():
        yaml_text[rel] = open(os.path.join(REPO, rel), encoding="utf-8", errors="replace").read()
        in_services = False
        for line in yaml_text[rel].split("\n"):
            if re.match(r"^\S", line):
                in_services = line.startswith("services:")
            m = SERVICE_KEY_RE.match(line) if in_services else None
            if not m or m.group(2) in ("_defaults", "_instanceof"):
                continue
            sid = m.group(2).strip()
            if resolve(sid) or "\\" in sid:
                class_service_defs += 1
            else:
                service_owner.setdefault(sid, mod)

    # ---- syntax-tree references ----------------------------------------------
    sites, parse_errors = [], 0
    file_edges = set()
    chan = defaultdict(lambda: defaultdict(int))      # channel -> component -> sites
    chan_pairs = defaultdict(lambda: defaultdict(int))
    chan_samples = defaultdict(list)

    def channel(name, comp, src, dst, where):
        chan[name][comp] += 1
        chan_pairs[name][f"{src} -> {dst}"] += 1
        if len(chan_samples[name + "." + comp]) < 8:
            chan_samples[name + "." + comp].append(where)

    for rel in sorted(php):
        src_mod = php[rel]
        try:
            refs = ax.file_refs(text_of[rel])
            strings = QueryCursor(STRING_QUERY).captures(
                ax.PARSER.parse(text_of[rel]).root_node).get("s", [])
        except Exception:                             # recorded, never silent
            parse_errors += 1
            continue
        for kind, candidates, line in refs:
            if kind == "doc":
                continue
            dst_file = resolve(candidates[0])
            if dst_file is None or dst_file == rel:
                continue
            file_edges.add(tuple(sorted((rel, dst_file))))
            if php[dst_file] != src_mod:
                sites.append({"file": rel, "line": line, "kind": kind,
                              "fqcn": candidates[0].lstrip("\\"), "src_module": src_mod,
                              "dst_module": php[dst_file], "dst_file": dst_file,
                              "dst_internal": internal[dst_file]})
        for node in strings:
            raw = node.text.decode("utf-8", "replace")[1:-1].replace("\\\\", "\\")
            where = f"{rel}:{node.start_point[0] + 1} {raw[:80]}"
            lit = raw[1:] if raw.startswith("@") else raw
            if lit in service_owner and service_owner[lit] != src_mod:
                channel("service_ids", "php", src_mod, service_owner[lit], where)
            elif raw in event_owner and event_owner[raw] != src_mod:
                channel("event_names", "php", src_mod, event_owner[raw], where)
            elif FQCN_RE.fullmatch(raw):
                dst_file = resolve(raw)
                if dst_file and php[dst_file] != src_mod:
                    channel("string_class_names", "php", src_mod, php[dst_file], where)

    for rel in sorted(yaml):
        src_mod = yaml[rel]
        for i, line in enumerate(yaml_text[rel].split("\n"), 1):
            if line.lstrip().startswith("#"):
                continue
            where = f"{rel}:{i} {line.strip()[:80]}"
            at_spans = []
            for m in AT_REF_RE.finditer(line):
                sid = m.group(1).rstrip(".")
                dst_file = resolve(sid.replace("\\\\", "\\"))
                owner = php[dst_file] if dst_file else service_owner.get(sid)
                if owner:
                    at_spans.append(m.span())
                    if owner != src_mod:
                        channel("service_ids", "yaml", src_mod, owner, where)
            for m in FQCN_RE.finditer(line):
                if any(a <= m.start() < b for a, b in at_spans):
                    continue
                dst_file = resolve(m.group(0).replace("\\\\", "\\"))
                if dst_file and php[dst_file] != src_mod:
                    channel("string_class_names", "yaml", src_mod, php[dst_file], where)
            for name, owner in event_owner.items():
                if owner != src_mod and re.search(r"(?<![\w.])" + re.escape(name) + r"(?![\w.])", line):
                    channel("event_names", "yaml", src_mod, owner, where)

    # ---- module graph + metrics ------------------------------------------------
    pair_sites = defaultdict(int)
    for s in sites:
        pair_sites[(s["src_module"], s["dst_module"])] += 1
    edges = set(pair_sites)
    gm = ax.graph_metrics(edges, len(modules), lambda e: None)
    fan_in = {m: sum(1 for s, t in edges if t == m) for m in modules}
    fan_out = {m: sum(1 for s, t in edges if s == m) for m in modules}
    inst = [fan_out[m] / (fan_in[m] + fan_out[m]) for m in modules if fan_in[m] + fan_out[m]]

    surface = defaultdict(int)
    for fq, mod in public_surface(REPO).items():
        surface[mod] += 1
    surf = [surface[m] for m in modules]
    surf_named = [surface[m] for m in named]
    pub = sum(1 for s in sites if not s["dst_internal"])
    named_sites = [s for s in sites if RESIDUAL not in (s["src_module"], s["dst_module"])]
    named_edges = {e for e in edges if RESIDUAL not in e}
    gm_named = ax.graph_metrics(named_edges, len(named), lambda e: None)
    event_const_sites = sum(1 for s in sites if s["dst_file"].endswith("Events.php"))

    graph = dict(HEADER, **{
        "extractor": "tree-sitter PHP syntax tree (scripts/ast_crosscheck_php.py file_refs) "
                     "+ composer PSR-4 file-existence resolution",
        "files_scanned": len(php), "parse_errors": parse_errors,
        "files_per_module": {m: sum(1 for v in php.values() if v == m) for m in modules},
        "module_map_coverage": round(sum(1 for v in php.values() if v != RESIDUAL) / len(php), 4),
        "cross_module_sites": len(sites),
        "sites_by_kind": {k: sum(1 for s in sites if s["kind"] == k) for k in ("use", "code")},
        "module_edge_sites": {f"{a} -> {b}": n for (a, b), n in sorted(pair_sites.items())},
        "edges_actual": len(edges),
        "cycles": gm["cycles"], "largest_cycle_size": gm["largest_cycle_size"],
        "fan_in": fan_in, "fan_out": fan_out,
        "fan_in_max": max(fan_in.values()), "fan_in_median": median(fan_in.values()),
        "fan_out_max": max(fan_out.values()), "fan_out_median": median(fan_out.values()),
        "instability_mean": round(sum(inst) / len(inst), 4),
        "dependency_attraction": gm["dependency_attraction"],
        "file_graph_edges": len(file_edges),
        "newman_q": round(newman_q(file_edges, php), 4),
        "public_surface": dict(zip(modules, surf)),
        "internal_files": sum(internal.values()),
        "complexity_concentration": round(max(surf) / (sum(surf) / len(surf)), 4),
        "api_boundary_ratio": round(pub / len(sites), 4),
        "api_boundary_sites": {"public": pub, "internal": len(sites) - pub},
        "event_constant_sites_in_graph": event_const_sites,
        "named_only_variant": {          # residual endpoints removed; descriptive only
            "edges_actual": len(named_edges), "cross_module_sites": len(named_sites),
            "edges": sorted(f"{a} -> {b}" for a, b in named_edges),
            "cycles": gm_named["cycles"],
            "dependency_attraction": gm_named["dependency_attraction"],
            "complexity_concentration": round(max(surf_named) / (sum(surf_named) / len(surf_named)), 4),
            "api_boundary_ratio": (round(sum(1 for s in named_sites if not s["dst_internal"])
                                         / len(named_sites), 4) if named_sites else None),
        },
    })
    channels = dict(HEADER, **{
        "rule": "counted separately, never merged into graph edges; cross-module only",
        "definitions": {"named_service_ids": len(service_owner),
                        "class_named_service_definitions": class_service_defs,
                        "event_name_strings": len(event_owner),
                        "yaml_files": len(yaml)},
        "string_reference_channels": {k: sum(chan[k].values())
                                      for k in ("service_ids", "event_names", "string_class_names")},
        "by_component": {k: dict(chan[k]) for k in ("service_ids", "event_names", "string_class_names")},
        "by_module_pair": {k: dict(sorted(v.items())) for k, v in chan_pairs.items()},
        "samples": dict(chan_samples),
    })
    os.makedirs(OUT, exist_ok=True)
    for name, obj in (("sites.json", dict(HEADER, sites=sites)), ("graph.json", graph),
                      ("channels.json", channels)):
        with open(os.path.join(OUT, name), "w") as fh:
            json.dump(obj, fh, indent=1)
            fh.write("\n")
    print(json.dumps({k: v for k, v in graph.items() if k not in ("module_edge_sites",)}, indent=1))
    print(json.dumps(channels["string_reference_channels"]), json.dumps(channels["by_component"]))


def surface_diff(prev_tree, curr_tree):
    prev, curr = set(public_surface(prev_tree)), set(public_surface(curr_tree))
    print(json.dumps(dict(HEADER, **{
        "prev_tree": os.path.basename(prev_tree), "curr_tree": os.path.basename(curr_tree),
        "surface": "non-@internal class-like FQCNs in the mapped scope",
        "prev_public": len(prev), "curr_public": len(curr), "retained": len(prev & curr),
        "removed": len(prev - curr), "added": len(curr - prev),
        "contract_stability": round(len(prev & curr) / len(prev), 4),
        "removed_sample": sorted(prev - curr)[:20]}), indent=1))


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--surface-diff":
        surface_diff(sys.argv[2], sys.argv[3])
    else:
        main()
