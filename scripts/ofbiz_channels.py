#!/usr/bin/env python3
"""apache/ofbiz-framework: string-reference (runtime) coupling channels, counted.

Repo: https://github.com/apache/ofbiz-framework.git
Pinned SHA: 2bc6eefafc91857d2de72c968e1b197790f5451d (clone date 2026-07-17)

OFBiz's dominant inter-component wiring is string-based and invisible to the
Java/Groovy import graph:
  1. service invocation by name (dispatcher.runSync/runAsync/... in Java/Groovy;
     `run service:` Groovy DSL; service-name= / invoke= attributes in XML:
     SECAs, controller events, screen actions).
  2. entity access by name (EntityQuery .from("X"), delegator.findOne/makeValue,
     entity-name= attributes in minilang/screens/EECA outside entitydef).
  3. component:// location URLs (screens, forms, controller view-map, FTL).
  4. controller.xml request-map URIs (HTTP-level wiring between webapps).

Each channel is COUNTED (sites), and where the string literal resolves through
the servicedef/entitydef registries to a DEFINING component different from the
referencing component, the site also yields a resolved cross-component channel
edge, reported SEPARATELY from the import graph (never merged, per protocol).

Output: data/raw/ofbiz-framework/channels.json

Usage (from lab root):
  python3 scripts/ofbiz_channels.py --repo workdir/ofbiz \
      --map data/module-maps/ofbiz-framework.json \
      --out data/raw/ofbiz-framework/channels.json
"""
import argparse
import json
import re
from collections import defaultdict
from pathlib import Path

SERVICE_DEF_RE = re.compile(r'<service\s+[^>]*?name="([\w.\-#]+)"')
ENTITY_DEF_RE = re.compile(r'<(?:view-)?entity\s+[^>]*?entity-name="(\w+)"')
DISPATCH_RE = re.compile(
    r'\.(?:runSync|runSyncIgnore|runAsync|runAsyncWait|schedule)\s*\(\s*"([\w.\-#]+)"')
GROOVY_RUN_RE = re.compile(r'\brun\s+service\s*:\s*[\'"]([\w.\-#]+)[\'"]')
XML_SERVICE_ATTR_RE = re.compile(r'\bservice(?:-name)?="([\w.\-#]+)"')
CONTROLLER_EVENT_RE = re.compile(
    r'<event\s+[^>]*?type="(?:service|service-multi)"[^>]*?invoke="([\w.\-#]+)"')
FROM_RE = re.compile(r'\.from\s*\(\s*"(\w+)"\s*\)')
DELEGATOR_RE = re.compile(
    r'\.(?:findOne|findAll|findList|findByAnd|findCountByCondition|makeValue|'
    r'makeValidValue|removeByAnd|storeByCondition|removeByCondition|find)\s*\(\s*"(\w+)"')
XML_ENTITY_ATTR_RE = re.compile(r'\bentity-name="(\w+)"')
COMPONENT_URL_RE = re.compile(r'component://([\w\-]+)/')
REQUEST_MAP_RE = re.compile(r'<request-map\s+[^>]*?uri="')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--map", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    repo = Path(args.repo)
    mm = json.loads(Path(args.map).read_text())
    prefixes = {}
    for name, globs in mm["modules"].items():
        for g in globs:
            if g.endswith("/**"):
                prefixes[g[:-3] + "/"] = name

    def module_of(rel):
        for pref, name in prefixes.items():
            if rel.startswith(pref):
                return name
        return mm.get("residual")

    def iter_files(exts):
        for ext in exts:
            for p in repo.rglob(ext):
                rel = p.relative_to(repo).as_posix()
                if rel.startswith(("runtime/", "docs/", "lib/", "gradle/",
                                   "spotbugs/", "docker/", ".github/", "buildSrc/")):
                    continue
                yield rel, p

    # ---- registries: service name -> defining component; entity -> component ----
    svc_owner = {}
    ent_owner = {}
    for rel, p in iter_files(("*.xml",)):
        if "/servicedef/" in rel:
            for name in SERVICE_DEF_RE.findall(p.read_text(errors="replace")):
                svc_owner.setdefault(name, module_of(rel))
        if "/entitydef/" in rel:
            for name in ENTITY_DEF_RE.findall(p.read_text(errors="replace")):
                ent_owner.setdefault(name, module_of(rel))

    counts = defaultdict(int)
    xedges = defaultdict(lambda: defaultdict(int))  # channel -> (src,dst) -> sites
    sites_pool = defaultdict(list)  # (src,dst) -> [(rel, "channel:literal")]

    def record(channel, rel, target_mod, literal):
        src = module_of(rel)
        counts[channel] += 1
        if target_mod and target_mod != src:
            xedges[channel][(src, target_mod)] += 1
            sites_pool[(src, target_mod)].append((rel, f"{channel}:{literal}"))

    # ---- Java/Groovy code channels ----
    for rel, p in iter_files(("*.java", "*.groovy")):
        if "/src/test/" in rel or "/testdef/" in rel:
            continue
        text = p.read_text(errors="replace")
        for name in DISPATCH_RE.findall(text):
            record("service_dispatch_code", rel, svc_owner.get(name), name)
        for name in GROOVY_RUN_RE.findall(text):
            record("service_dispatch_code", rel, svc_owner.get(name), name)
        for name in FROM_RE.findall(text):
            record("entity_ref_code", rel, ent_owner.get(name), name)
        for name in DELEGATOR_RE.findall(text):
            record("entity_ref_code", rel, ent_owner.get(name), name)
        for comp in COMPONENT_URL_RE.findall(text):
            record("component_url", rel, comp if comp in mm["modules"] else None, comp)

    # ---- XML channels (minilang, screens, forms, SECAs, controller) ----
    for rel, p in iter_files(("*.xml",)):
        if "/testdef/" in rel or "/src/test/" in rel or "/data/" in rel:
            continue
        text = p.read_text(errors="replace")
        in_servicedef = "/servicedef/" in rel
        for name in XML_SERVICE_ATTR_RE.findall(text):
            # inside servicedef these are SECA/permission wiring, still sites
            record("service_ref_xml", rel, svc_owner.get(name), name)
        for name in CONTROLLER_EVENT_RE.findall(text):
            record("controller_service_event", rel, svc_owner.get(name), name)
        if not in_servicedef and "/entitydef/" not in rel:
            for name in XML_ENTITY_ATTR_RE.findall(text):
                record("entity_ref_xml", rel, ent_owner.get(name), name)
        for comp in COMPONENT_URL_RE.findall(text):
            record("component_url", rel, comp if comp in mm["modules"] else None, comp)
        if rel.endswith("controller.xml"):
            counts["controller_request_maps"] += len(REQUEST_MAP_RE.findall(text))

    # ---- FTL templates: component:// only ----
    for rel, p in iter_files(("*.ftl",)):
        text = p.read_text(errors="replace")
        for comp in COMPONENT_URL_RE.findall(text):
            record("component_url", rel, comp if comp in mm["modules"] else None, comp)

    cross_edge_sets = {ch: sorted({f"{s}->{d}" for (s, d) in m}) for ch, m in xedges.items()}
    union_edges = sorted({e for es in cross_edge_sets.values() for e in es})
    out = {
        "repo": "apache/ofbiz-framework",
        "sha": "2bc6eefafc91857d2de72c968e1b197790f5451d",
        "services_defined": len(svc_owner),
        "entities_defined": len(ent_owner),
        "site_counts": dict(sorted(counts.items())),
        "cross_component_sites_by_channel": {
            ch: sum(m.values()) for ch, m in sorted(xedges.items())},
        "cross_component_edges_by_channel": {
            ch: len(m) for ch, m in sorted(xedges.items())},
        "channel_edge_union_count": len(union_edges),
        "channel_edges": {ch: {f"{s}->{d}": n for (s, d), n in sorted(m.items())}
                          for ch, m in sorted(xedges.items())},
        "isi_channel_pair_sites": {f"{s}->{d}": len(v)
                                   for (s, d), v in sorted(sites_pool.items())},
    }
    Path(args.out).write_text(json.dumps(out, indent=1))
    # site pool for ISI sampling (kept separate, large)
    pool_path = Path(args.out).with_name("channel-sites-pool.json")
    pool_path.write_text(json.dumps(
        {f"{s}->{d}": v for (s, d), v in sorted(sites_pool.items())}))
    print(json.dumps({k: out[k] for k in ("services_defined", "entities_defined",
                                          "site_counts",
                                          "cross_component_sites_by_channel",
                                          "cross_component_edges_by_channel",
                                          "channel_edge_union_count")}, indent=1))


if __name__ == "__main__":
    main()
