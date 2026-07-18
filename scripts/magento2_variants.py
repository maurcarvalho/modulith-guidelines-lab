#!/usr/bin/env python3
"""magento/magento2 sensitivity variants for the actual graph.

Repo: https://github.com/magento/magento2.git
Pinned SHA: 515d3dd3f21d961885d965a4dbea36c818ef0779 (clone date 2026-07-17)

Canonical actual graph (scripts/magento2_graph.py) = PHP use statements only.
Variants quantified here (NOT merged into the canonical numbers):
  A: use statements + inline \\Magento\\X\\ FQCN tokens in .php/.phtml
  B: variant A + di.xml cross-module type references (config-wired DI edges)
Each variant reports edge count and violations vs the DIRECT hard declared
graph (per-module composer.json require). Also annotates how many hard-declared
edges unused in the canonical graph carry XML-channel references (di.xml,
layout, events.xml, webapi.xml, graphqls) — "config-only dependencies".

Run from lab root: python3 scripts/magento2_variants.py workdir/magento2
Writes data/raw/magento2/graph-variants.json
"""
import json, os, re, sys
from collections import defaultdict

REPO = sys.argv[1] if len(sys.argv) > 1 else "workdir/magento2"
BASE = os.path.join(REPO, "app/code/Magento")
dirs = sorted(d for d in os.listdir(BASE) if os.path.isdir(os.path.join(BASE, d)))
modules = {f"Magento_{d}" for d in dirs}

declared = defaultdict(set)
pkg2mod = {}
for d in dirs:
    cj = json.load(open(os.path.join(BASE, d, "composer.json")))
    pkg2mod[cj["name"]] = f"Magento_{d}"
for d in dirs:
    cj = json.load(open(os.path.join(BASE, d, "composer.json")))
    for pkg in cj.get("require", {}):
        if pkg in pkg2mod and pkg2mod[pkg] != f"Magento_{d}":
            declared[f"Magento_{d}"].add(pkg2mod[pkg])

USE_RE = re.compile(r'^use\s+\\?Magento\\([A-Za-z0-9_]+)\\[A-Za-z0-9_\\]+'
                    r'(?:\s+as\s+\w+)?\s*;', re.M)
FQCN_RE = re.compile(r'\\Magento\\([A-Za-z0-9_]+)\\[A-Za-z0-9_\\]+')
CLS = re.compile(r'Magento\\([A-Za-z0-9_]+)\\[A-Za-z0-9_\\]+')

useA = defaultdict(set)      # variant A edges
di_edges = defaultdict(set)  # di.xml edges
xml_pairs = set()            # any xml channel pair (src,tgt)
for d in dirs:
    src = f"Magento_{d}"
    for root, subdirs, files in os.walk(os.path.join(BASE, d)):
        subdirs[:] = [s for s in subdirs if s not in ("Test", "i18n")]
        for f in files:
            p = os.path.join(root, f)
            rp = p.replace("\\", "/")
            if f.endswith((".php", ".phtml")):
                text = open(p, encoding="utf-8", errors="replace").read()
                for rx in (USE_RE, FQCN_RE):
                    for m in rx.finditer(text):
                        tgt = f"Magento_{m.group(1)}"
                        if tgt in modules and tgt != src:
                            useA[src].add(tgt)
            elif f.endswith((".xml", ".graphqls")) and (
                    f in ("di.xml", "events.xml", "webapi.xml")
                    or "/layout/" in rp or f.endswith(".graphqls")):
                text = open(p, errors="replace").read()
                for m in CLS.finditer(text):
                    tgt = f"Magento_{m.group(1)}"
                    if tgt in modules and tgt != src:
                        xml_pairs.add((src, tgt))
                        if f == "di.xml":
                            di_edges[src].add(tgt)

def stats(graph):
    edges = [(s, t) for s in graph for t in graph[s]]
    viol = [(s, t) for (s, t) in edges if t not in declared.get(s, ())]
    return {"edges": len(edges), "violations": len(viol),
            "violation_rate": round(len(viol) / len(edges), 4)}

vA = stats(useA)
useB = defaultdict(set, {k: set(v) for k, v in useA.items()})
for s in di_edges:
    useB[s] |= di_edges[s]
vB = stats(useB)

# canonical-unused declared edges with xml-channel evidence
canon = defaultdict(set)
for d in dirs:
    src = f"Magento_{d}"
    for root, subdirs, files in os.walk(os.path.join(BASE, d)):
        subdirs[:] = [s for s in subdirs if s not in ("Test", "i18n")]
        for f in files:
            if f.endswith((".php", ".phtml")):
                text = open(os.path.join(root, f), encoding="utf-8",
                            errors="replace").read()
                for m in USE_RE.finditer(text):
                    tgt = f"Magento_{m.group(1)}"
                    if tgt in modules and tgt != src:
                        canon[src].add(tgt)
unused = [(s, t) for s in declared for t in declared[s] if t not in canon.get(s, ())]
unused_xml = [(s, t) for (s, t) in unused if (s, t) in xml_pairs
              or (s, t) in ((a, b) for a in useA for b in useA[a])]
unused_any_evidence = [(s, t) for (s, t) in unused
                       if (s, t) in xml_pairs or t in useA.get(s, ())]

out = {"variant_A_use_plus_fqcn": vA, "variant_B_plus_di_xml": vB,
       "declared_unused_canonical": len(unused),
       "declared_unused_with_fqcn_or_xml_evidence": len(unused_any_evidence),
       "declared_unused_dead": len(unused) - len(unused_any_evidence)}
json.dump(out, open("data/raw/magento2/graph-variants.json", "w"), indent=1)
print(json.dumps(out, indent=1))
