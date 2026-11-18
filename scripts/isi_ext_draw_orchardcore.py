#!/usr/bin/env python3
"""ISI sample-size sensitivity draw for orchardcore (analysis/EXTENSION-PLAN.md E3).

Same two-stage design as the original sample in scripts/orchardcore_graph.py:
module pair with probability proportional to its reference-site weight in the
full frame (data/raw/orchardcore/cross_module_sites.json), then one uniform
site within the pair. Seed 20261118. Sites of the original 20-site sample
(graph.json isi_sample) and sites already drawn are redrawn; a site is a
frame row (file, line, target module), so a using directive the scan attributed
to two target modules is two sites, each read against its own pair. A draw listed in REJECTED (scan artifact, found on
reading the source) is logged and replaced by continuing the same seeded
stream, so the accepted set is the first 60 non-rejected draws of one fixed
sequence.

Usage (from lab root):
  python3 scripts/isi_ext_draw_orchardcore.py > data/raw/orchardcore/isi-ext-candidates.json
"""
import json
import random
import sys
from collections import defaultdict

SEED, N = 20261118, 60
RAW = "data/raw/orchardcore"
# (file, line, target module) -> reason; filled in while classifying, never by metric value
_NOT_REMOTE = ("pair attribution artifact: the using resolves to OrchardCore.Deployment "
               "(AddDeployment, Deployment.Abstractions); no Deployment.Remote type is used")
_PLATFORM = "pair attribution artifact: the types used are hosted in platform core, none in the target module"
REJECTED = {
    ("src/OrchardCore.Modules/OrchardCore.AzureAI/Startup.cs", 12, "OrchardCore.Deployment.Remote"): _NOT_REMOTE,
    ("src/OrchardCore.Modules/OrchardCore.Queries/Startup.cs", 4, "OrchardCore.Deployment.Remote"): _NOT_REMOTE,
    ("src/OrchardCore.Modules/OrchardCore.RateLimits/Startup.cs", 7, "OrchardCore.Deployment.Remote"): _NOT_REMOTE,
    ("src/OrchardCore/OrchardCore.Roles.Core/DefaultSystemRoleProvider.cs", 5, "OrchardCore.Security"):
        "intra-module: Role and IRole are hosted in OrchardCore.Roles.Abstractions, the source module itself",
    ("src/OrchardCore.Modules/OrchardCore.Layers/Drivers/LayerSiteSettingsDisplayDriver.cs", 8, "OrchardCore.Settings"): _PLATFORM,
    ("src/OrchardCore.Modules/OrchardCore.ContentLocalization/Drivers/ContentCulturePickerNavbarDisplayDriver.cs", 8, "OrchardCore.Localization"): _PLATFORM,
    ("src/OrchardCore.Modules/OrchardCore.ContentLocalization/Drivers/LocalizationPartDisplayDriver.cs", 9, "OrchardCore.Localization"): _PLATFORM,
    ("src/OrchardCore.Modules/OrchardCore.OpenId/Startup.cs", 36, "OrchardCore.Security"):
        "pair attribution artifact: the types used are hosted in OrchardCore.Roles.Abstractions and platform core, none in the target module",
}

sites = json.load(open(f"{RAW}/cross_module_sites.json"))
pairs = defaultdict(list)
for s in sites:
    pairs[(s["src"], s["dst"])].append(s)
original = {(s["file"], s["line"], s["dst"]) for s in json.load(open(f"{RAW}/graph.json"))["isi_sample"]}
assert len(original) == 20

rng = random.Random(SEED)
keys = sorted(pairs)
weights = [len(pairs[k]) for k in keys]
seen, picked, rejected, attempts = set(original), [], [], 0
while len(picked) < N:
    attempts += 1
    assert attempts < 10000, "frame exhausted"
    k = rng.choices(keys, weights=weights, k=1)[0]
    s = rng.choice(pairs[k])
    key = (s["file"], s["line"], s["dst"])
    if key in seen:
        continue
    seen.add(key)
    site = {"file": s["file"], "line": s["line"], "pair": f"{k[0]} -> {k[1]}",
            "ns": s["ns"], "surface": s["surface"], "text": s["text"]}
    if key in REJECTED:
        rejected.append({**site, "reason": REJECTED[key]})
    else:
        picked.append({"id": f"E{len(picked) + 1}", **site})
assert not {(s["file"], s["line"], s["pair"].split(" -> ")[1]) for s in picked} & original
json.dump({"seed": SEED, "site_frame": len(sites), "pair_frame": len(keys),
           "excluded_original": len(original), "attempts": attempts,
           "rejected": rejected, "sample": picked}, sys.stdout, indent=1)
