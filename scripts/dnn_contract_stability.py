#!/usr/bin/env python3
"""Contract stability for dnnsoftware/Dnn.Platform: retained public types of the
named modules between the two latest repo-global semver MINOR tags.

Repo: https://github.com/dnnsoftware/Dnn.Platform.git (pinned cd16387d02cbb224fd187f68efa034b352b09c8d)
Surface = namespace-qualified top-of-file `public` type declarations in .cs files
of each named module (frozen map data/module-maps/dnn.json), read from the tag
tree with `git show` (missing blobs of the partial clone are fetched in bulk first).

Run from the lab root: python3 scripts/dnn_contract_stability.py v10.2.0 v10.3.0
"""
import fnmatch
import json
import os
import re
import subprocess
import sys

REPO = "workdir/dnn"
MAP = json.load(open("data/module-maps/dnn.json"))
prev_tag, last_tag = sys.argv[1], sys.argv[2]

PUB = re.compile(
    r"^\s*public\s+(?:(?:static|sealed|abstract|partial|readonly|ref|unsafe|new)\s+)*"
    r"(?:(?:class|interface|struct|enum|record(?:\s+(?:class|struct))?)\s+([A-Za-z_]\w*)"
    r"|delegate\s+[\w<>\[\],.?\s]+?\s+([A-Za-z_]\w*)\s*[<(])", re.M)
NS = re.compile(r"^\s*namespace\s+([\w.]+)", re.M)
COMMENT = re.compile(r"//[^\n]*|/\*.*?\*/", re.S)


def git(*a, **kw):
    return subprocess.run(["git", "-C", REPO, *a], capture_output=True, check=True, **kw).stdout


def module_of(rel):
    if any(fnmatch.fnmatch(rel, g) for g in MAP["exclude"]):
        return None
    for name, globs in MAP["modules"].items():
        if any(fnmatch.fnmatch(rel, g) for g in globs):
            return name
    return None


def surface(tag):
    entries = []
    for line in git("ls-tree", "-r", "-z", tag).decode("utf-8", "replace").split("\0"):
        if not line:
            continue
        meta, path = line.split("\t", 1)
        if path.endswith(".cs") and module_of(path):
            entries.append((meta.split()[2], path, module_of(path)))
    # bulk-fetch blobs missing from the blob:none clone
    env = dict(os.environ, GIT_NO_LAZY_FETCH="1")
    chk = subprocess.run(["git", "-C", REPO, "cat-file", "--batch-check"],
                         input="\n".join(e[0] for e in entries).encode(),
                         capture_output=True, env=env).stdout.decode().splitlines()
    missing = [l.split()[0] for l in chk if l.endswith("missing")]
    if missing:  # same invocation git uses internally for a promisor lazy fetch, batched
        subprocess.run(["git", "-C", REPO, "-c", "fetch.negotiationAlgorithm=noop", "fetch",
                        "origin", "--no-tags", "--no-write-fetch-head",
                        "--recurse-submodules=no", "--filter=blob:none", "--stdin", "--quiet"],
                       input="\n".join(missing).encode(), check=True)
    out = subprocess.run(["git", "-C", REPO, "cat-file", "--batch"],
                         input="\n".join(e[0] for e in entries).encode(),
                         capture_output=True, check=True).stdout
    surf, pos = {}, 0
    for oid, path, mod in entries:
        nl = out.index(b"\n", pos)
        size = int(out[pos:nl].split()[2])
        text = COMMENT.sub(" ", out[nl + 1:nl + 1 + size].decode("utf-8", "replace"))
        pos = nl + 1 + size + 1
        ns = NS.search(text)
        ns = ns.group(1) if ns else ""
        for m in PUB.finditer(text):
            surf.setdefault(mod, set()).add(ns + "." + (m.group(1) or m.group(2)))
    return surf, len(missing)


prev, miss_prev = surface(prev_tag)
last, miss_last = surface(last_tag)
per_module, tot_prev, tot_ret = {}, 0, 0
for mod in MAP["modules"]:
    p, l = prev.get(mod, set()), last.get(mod, set())
    kept = p & l
    tot_prev += len(p)
    tot_ret += len(kept)
    per_module[mod] = {"prev": len(p), "retained": len(kept), "added": len(l - p),
                       "removed": sorted(p - l),
                       "stability": round(len(kept) / len(p), 4) if p else None}
vals = [v["stability"] for v in per_module.values() if v["stability"] is not None]
result = {
    "_meta": {"repo": "dnnsoftware/Dnn.Platform",
              "url": "https://github.com/dnnsoftware/Dnn.Platform.git",
              "sha": "cd16387d02cbb224fd187f68efa034b352b09c8d", "clone_date": "2026-07-17",
              "script": "scripts/dnn_contract_stability.py"},
    "tags": [prev_tag, last_tag],
    "public_types_prev": tot_prev, "retained": tot_ret,
    "contract_stability": round(tot_ret / tot_prev, 4),
    "contract_stability_mean_per_module": round(sum(vals) / len(vals), 4),
    "blobs_fetched": miss_prev + miss_last,
    "per_module": per_module,
}
json.dump(result, open("data/raw/dnn/contract_stability.json", "w"), indent=1)
print(json.dumps({k: v for k, v in result.items() if k != "per_module"}, indent=1))
print({m: (v["prev"], v["retained"]) for m, v in per_module.items() if v["prev"] != v["retained"]})
