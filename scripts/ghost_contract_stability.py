#!/usr/bin/env python3
"""Contract stability for TryGhost/Ghost between the two latest minor releases.

Self-contained subject reference:
  Repo: TryGhost/Ghost  https://github.com/TryGhost/Ghost.git
  Pinned SHA: 6e15b9d5bcceffcfef78e488f30692ce370ba928  (clone date 2026-07-17)
  Tags compared: v6.52.0 (2026-07-09) -> v6.53.0 (2026-07-17); prereleases and
  path-scoped tags absent; patch releases (v6.52.1) skipped per playbook rule.

Definition: retained exports / previous exports, where exports = the
(module, symbol) pairs of every mapped workspace package's public surface,
extracted by the same entrypoint census as scripts/ghost_metrics.py (imported).
Run each tag in a git worktree (workdir/ghost-v6.52.0, workdir/ghost-v6.53.0).

Usage:
  python3 scripts/ghost_contract_stability.py --prev workdir/ghost-v6.52.0 \
      --cur workdir/ghost-v6.53.0 --map data/module-maps/ghost.json \
      --out data/raw/ghost/contract-stability.json
"""
import argparse
import importlib.util
import json
import os

spec = importlib.util.spec_from_file_location(
    "ghost_metrics", os.path.join(os.path.dirname(__file__), "ghost_metrics.py"))
gm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gm)


def surfaces(repo, modules):
    out = {}
    for name, globs in modules.items():
        pkgdir = globs[0].rstrip("*").rstrip("/")
        if not os.path.isdir(os.path.join(repo, pkgdir)):
            continue
        syms = set()
        for ef in gm.entry_files(repo, pkgdir):
            syms |= gm.surface_of(repo, ef)
        out[name] = syms
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prev", required=True)
    ap.add_argument("--cur", required=True)
    ap.add_argument("--map", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    modules = json.load(open(args.map))["modules"]
    prev = surfaces(args.prev, modules)
    cur = surfaces(args.cur, modules)
    prev_pairs = {(m, s) for m, ss in prev.items() for s in ss}
    cur_pairs = {(m, s) for m, ss in cur.items() for s in ss}
    retained = prev_pairs & cur_pairs
    removed = sorted(prev_pairs - cur_pairs)
    added = sorted(cur_pairs - prev_pairs)
    out = {
        "prev_tag": "v6.52.0", "cur_tag": "v6.53.0",
        "prev_exports": len(prev_pairs), "cur_exports": len(cur_pairs),
        "retained": len(retained),
        "contract_stability": round(len(retained) / len(prev_pairs), 4),
        "removed": [list(x) for x in removed],
        "added_count": len(added),
    }
    json.dump(out, open(args.out, "w"), indent=1)
    print(json.dumps({k: out[k] for k in ("prev_exports", "cur_exports",
                                          "retained", "contract_stability")},
                     indent=1))
    print("removed:", removed[:20])


if __name__ == "__main__":
    main()
