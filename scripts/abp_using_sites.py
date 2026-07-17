#!/usr/bin/env python3
"""Cross-module using-directive site extraction + fixed-seed ISI sampling for ABP.

Usage: python3 scripts/abp_using_sites.py <repo_root> <module_map_json> <out_json> <n_sample> <seed>

A site = one `using X;` line in a non-test/demo/app/host .cs file inside module A
whose namespace X resolves (longest dot-boundary prefix) to a DIFFERENT module B's
namespace root. Namespace roots are hardcoded from the module project naming
convention (Volo.Abp.<Pascal>); the ambiguous prefix Volo.Abp.BackgroundJobs
(shared with framework/src/Volo.Abp.BackgroundJobs*) is excluded.
Two-stage sample: module pairs PPS by site count, then one uniform site per draw.
"""
import json, os, random, re, sys
from collections import defaultdict

repo, map_path, out_path, n_sample, seed = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5])

ROOTS = {
    "account": ["Volo.Abp.Account"],
    "audit-logging": ["Volo.Abp.AuditLogging"],
    # background-jobs excluded: prefix shared with framework runtime packages
    "basic-theme": ["Volo.Abp.AspNetCore.Mvc.UI.Theme.Basic"],
    "blob-storing-database": ["Volo.Abp.BlobStoring.Database"],
    "blogging": ["Volo.Blogging"],
    "client-simulation": ["Volo.ClientSimulation"],
    "cms-kit": ["Volo.CmsKit"],
    "docs": ["Volo.Docs"],
    "feature-management": ["Volo.Abp.FeatureManagement"],
    "identity": ["Volo.Abp.Identity"],
    "identityserver": ["Volo.Abp.IdentityServer"],
    "openiddict": ["Volo.Abp.OpenIddict"],
    "permission-management": ["Volo.Abp.PermissionManagement"],
    "setting-management": ["Volo.Abp.SettingManagement"],
    "tenant-management": ["Volo.Abp.TenantManagement"],
    "users": ["Volo.Abp.Users"],
    "virtual-file-explorer": ["Volo.Abp.VirtualFileExplorer"],
}
# longest-prefix table
prefs = sorted(((r, m) for m, rs in ROOTS.items() for r in rs), key=lambda x: -len(x[0]))
skip = re.compile(r"/(test|demo|app|host)/")
pat = re.compile(r"^using\s+([\w.]+);", re.M)

def resolve(ns):
    for r, m in prefs:
        if ns == r or ns.startswith(r + "."):
            # identityserver root is a prefix-collision superstring of identity: handled by longest-first sort
            return m
    return None

sites = []
for dirpath, dn, fn in os.walk(os.path.join(repo, "modules")):
    dn[:] = [d for d in dn if d not in ("bin", "obj", "node_modules")]
    rel = os.path.relpath(dirpath, repo).replace(os.sep, "/") + "/"
    if skip.search(rel):
        dn[:] = []
        continue
    parts = rel.split("/")
    src_mod = parts[1] if len(parts) > 1 and parts[1] in ROOTS or (len(parts) > 1 and parts[1] == "background-jobs") else None
    if src_mod is None:
        continue
    for f in fn:
        if not f.endswith(".cs"):
            continue
        p = os.path.join(dirpath, f)
        try:
            txt = open(p, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        for m in pat.finditer(txt):
            tgt = resolve(m.group(1))
            if tgt and tgt != src_mod:
                sites.append({"file": os.path.relpath(p, repo).replace(os.sep, "/"),
                              "using": m.group(1), "from": src_mod, "to": tgt})

pairs = defaultdict(list)
for s in sites:
    pairs[(s["from"], s["to"])].append(s)

rng = random.Random(seed)
pair_keys = sorted(pairs)
weights = [len(pairs[k]) for k in pair_keys]
sample = []
seen = set()
tries = 0
while len(sample) < min(n_sample, len(sites)) and tries < 1000:
    tries += 1
    k = rng.choices(pair_keys, weights=weights)[0]
    s = rng.choice(pairs[k])
    key = (s["file"], s["using"])
    if key in seen:
        continue
    seen.add(key)
    sample.append(s)

out = {"total_sites": len(sites),
       "pair_weights": {f"{a}->{b}": len(v) for (a, b), v in sorted(pairs.items())},
       "sample": sample, "seed": seed}
json.dump(out, open(out_path, "w"), indent=2)
print("sites:", len(sites))
print(out["pair_weights"])
for s in sample:
    print(s["from"], "->", s["to"], "|", s["file"], "|", s["using"])
