#!/usr/bin/env python3
"""apache/ofbiz-framework: ISI sample-size sensitivity draw (EXTENSION-PLAN.md E3).

Same frame and two-stage design as scripts/ofbiz_isi_sample.py: the site pool
is the logged UNION of cross-component import sites (graph.json) and resolved
string-channel sites (channel-sites-pool.json), minus the residual `root` and
test sites. Stage 1 draws a module pair with probability proportional to its
site weight, stage 2 one uniform site within the pair.

Differences from the original draw, all logged:
  * each pair's site list is sorted first, so the draw does not depend on the
    file-system order in which the pool was scanned;
  * a (file, reference) pair that occurs k times in a file is k sites; the
    j-th copy in the sorted list is the j-th occurrence in the file (`occ`);
  * every site of the frozen sample is excluded with all its occurrences:
    the 20 rows logged in isi-sample.md and the 20 draws in isi-draw.json
    (the two lists differ in stage 2 because the pool order changed between
    runs; excluding both is the conservative reading);
  * duplicates are redrawn.

Scan artifacts found while classifying are listed in REJECTED by their
position in the seeded stream; the stream continues until N sites are
accepted, so a rejection never changes any other draw.

Usage (from the lab root):
  python3 scripts/isi_ext_draw_ofbiz-framework.py \
      > data/raw/ofbiz-framework/isi-draw-ext.json
"""
import json
import random
import re
import sys
from pathlib import Path

import ofbiz_channels as ch

REPO = Path("workdir/ofbiz")
RAW = Path("data/raw/ofbiz-framework")
SEED, N = 20261118, 60

# stream position -> reason (filled during classification; see isi-sample-ext.md)
REJECTED = {
    25: "test site: EntityQueryTestSuite is a test-suite class kept in the main "
        "source tree (org.apache.ofbiz.entity.test); the frame's path filter "
        "(/src/test/, /testdef/) does not catch it and the design samples "
        "non-test sites only",
}

# isi-sample.md rows: (file, substring of the frame reference)
A = "applications/"
F = "framework/"
LOGGED = [
    (A + "workeffort/src/main/java/org/apache/ofbiz/workeffort/workeffort/WorkEffortWorker.java", "entity_ref_code:WorkEffortAssoc"),
    (F + "webtools/src/main/java/org/apache/ofbiz/webtools/artifactinfo/ArtifactInfoFactory.java", ".ExecutionPool"),
    (A + "manufacturing/webapp/manufacturing/WEB-INF/controller.xml", "component_url:party"),
    (A + "accounting/widget/GlSetupForms.xml", "entity_ref_xml:PartyNameView"),
    (A + "accounting/widget/GlForms.xml", "entity_ref_xml:GlAccountClass"),
    (F + "widget/src/main/java/org/apache/ofbiz/widget/model/GridFactory.java", ".UtilCache"),
    (A + "accounting/minilang/ledger/GeneralLedgerServices.xml", "entity_ref_xml:AcctgTransEntry"),
    (A + "product/widget/catalog/ProductScreens.xml", "entity_ref_xml:SupplierProduct"),
    (A + "accounting/src/main/java/org/apache/ofbiz/accounting/invoice/InvoiceServices.java", ".entity.condition.Entity"),
    (A + "accounting/src/main/groovy/org/apache/ofbiz/accounting/reports/BalanceSheet.groovy", ".entity."),
    (F + "webapp/src/main/java/org/apache/ofbiz/webapp/event/SOAPEventHandler.java", ".UtilGenerics"),
    (A + "product/widget/catalog/ProdCatalogForms.xml", "entity_ref_xml:ProductStoreCatalog"),
    (A + "product/servicedef/services_perm.xml", "service_ref_xml:permissionInterface"),
    (A + "content/src/main/java/org/apache/ofbiz/content/blog/BlogRssServices.java", "entity_ref_code:Content"),
    (A + "accounting/src/main/java/org/apache/ofbiz/accounting/payment/GiftCertificateServices.java", "service_dispatch_code:createReturnItem"),
    (F + "widget/src/main/java/org/apache/ofbiz/widget/model/ModelMenuItem.java", ".UtilXml"),
    (A + "content/widget/content/DataResourceForms.xml", "entity_ref_xml:DataResourceType"),
    (A + "content/src/main/java/org/apache/ofbiz/content/survey/PdfSurveyServices.java", ".EntityQuery"),
    (A + "order/src/main/groovy/org/apache/ofbiz/order/entry/catalog/ProductDetail.groovy", ".ServiceUtil"),
    (A + "marketing/src/main/java/org/apache/ofbiz/sfa/vcard/VCard.java", ".ServiceUtil"),
]

CHANNEL_RES = {
    "service_dispatch_code": (ch.DISPATCH_RE, ch.GROOVY_RUN_RE),
    "entity_ref_code": (ch.FROM_RE, ch.DELEGATOR_RE),
    "entity_ref_xml": (ch.XML_ENTITY_ATTR_RE,),
    "service_ref_xml": (ch.XML_SERVICE_ATTR_RE,),
    "controller_service_event": (ch.CONTROLLER_EVENT_RE,),
    "component_url": (ch.COMPONENT_URL_RE,),
}


def site_line(kind, rel, ref, occ):
    """1-based line of the site: occ-th channel match, or first non-import use."""
    text = (REPO / rel).read_text(errors="replace")
    if kind == "channel":
        channel, literal = ref.split(":", 1)
        starts = sorted(m.start(1) for rx in CHANNEL_RES[channel]
                        for m in rx.finditer(text) if m.group(1) == literal)
        return text.count("\n", 0, starts[occ]) + 1
    name = re.compile(r"\b%s\b" % re.escape(ref.rsplit(".", 1)[1]))
    for ln, line in enumerate(text.splitlines(), 1):
        if name.search(line) and not line.strip().startswith(
                ("import ", "package ", "*", "//", "/*")):
            return ln
    return None


def main():
    graph = json.loads((RAW / "graph.json").read_text())
    chan_pool = json.loads((RAW / "channel-sites-pool.json").read_text())
    pool = {}
    for pair, sites in graph["isi_pair_sites"].items():
        pool.setdefault(pair, []).extend(("import", r, i) for r, i in sites)
    for pair, sites in chan_pool.items():
        pool.setdefault(pair, []).extend(("channel", r, i) for r, i in sites)
    pool = {p: sorted(s for s in v
                      if "/src/test/" not in s[1] and "/testdef/" not in s[1])
            for p, v in pool.items()
            if not (p.startswith("root->") or p.endswith("->root"))}
    pool = {p: v for p, v in pool.items() if v}
    for v in pool.values():  # attach the occurrence index to repeated sites
        for i, s in enumerate(v):
            v[i] = s + (i - v.index(s),)

    frame = [s for v in pool.values() for s in v]
    excluded = {(d["kind"], d["file"], d["ref"]) for d in
                json.loads((RAW / "isi-draw.json").read_text())["draws"]}
    for rel, sub in LOGGED:
        hit = {s[:3] for s in frame if s[1] == rel and sub in s[2]}
        assert hit, f"logged site not in frame: {rel} {sub}"
        excluded |= hit

    rng = random.Random(SEED)
    pairs = sorted(pool)
    weights = [len(pool[p]) for p in pairs]
    seen, accepted, rejected, pos = set(), [], [], 0
    while len(accepted) < N:
        pair = rng.choices(pairs, weights=weights, k=1)[0]
        site = rng.choice(pool[pair])
        if site[:3] in excluded or site in seen:
            continue
        seen.add(site)
        pos += 1
        kind, rel, ref, occ = site
        row = {"stream_pos": pos, "pair": pair, "kind": kind, "file": rel,
               "line": site_line(kind, rel, ref, occ), "ref": ref, "occ": occ}
        if pos in REJECTED:
            rejected.append(dict(row, reason=REJECTED[pos]))
        else:
            accepted.append(dict(row, id=f"E{len(accepted) + 1}"))
    assert not set(REJECTED) - {r["stream_pos"] for r in rejected}, "stale REJECTED"
    json.dump({"seed": SEED, "n": N, "frame_sites": len(frame),
               "pairs_in_frame": len(pairs), "excluded_original_keys": len(excluded),
               "rejected": rejected, "draws": accepted}, sys.stdout, indent=1)
    print()


if __name__ == "__main__":
    main()
