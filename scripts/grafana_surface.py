#!/usr/bin/env python3
"""grafana/grafana: path-derived exported-symbol surface per module of the frozen map.

Repo: https://github.com/grafana/grafana.git
Pinned SHA: 5342253d0a4b144ab825c8ce055c7cff22fb105e
Clone date: 2026-07-17

Surface (adapter, logged in commands.sh): the set of (file, exported symbol) pairs.
  Go: top-level exported func (methods skipped), type, and var/const names
      (single-line and parenthesized groups) in files outside internal/ trees.
  TS: `export` declarations and `export { a, b }` names (`export *` not expanded).
Canonical exclusions of the map apply (tests, generated, mocks).

Usage (lab root):
  python3.13 scripts/grafana_surface.py --root workdir/grafana            # all modules, HEAD
  python3.13 scripts/grafana_surface.py --old A --new B --modules m1,m2  # stability
"""
import argparse, fnmatch, json, os, re

mm = json.load(open("data/module-maps/grafana.json"))
MODULES, EXCLUDE, RESIDUAL = mm["modules"], mm["exclude"], mm["residual"]


def excluded(p):  # same semantics as scripts/grafana_module_map.py
    for g in EXCLUDE:
        if fnmatch.fnmatch(p, g):
            return True
        if g.endswith("/**") and (p.startswith(g[:-3] + "/") or p == g[:-3]):
            return True
        if g.startswith("**/") and g.endswith("/**"):
            seg = g[3:-3]
            if f"/{seg}/" in p or p.startswith(seg + "/"):
                return True
        if g.startswith("**/") and fnmatch.fnmatch(os.path.basename(p), g[3:]):
            return True
    return False


GO_DECL = re.compile(r"^(?:func|type)\s+([A-Z]\w*)", re.M)
GO_VC1 = re.compile(r"^(?:var|const)\s+([A-Z]\w*)", re.M)
GO_GROUP = re.compile(r"^(?:var|const)\s*\((.*?)^\)", re.M | re.S)
GO_GNAME = re.compile(r"^\t([A-Z]\w*)\b", re.M)
TS_DECL = re.compile(r"^export\s+(?:default\s+)?(?:abstract\s+|declare\s+|async\s+)*"
                     r"(?:const|let|var|function\*?|class|interface|type|enum)\s+([A-Za-z0-9_$]+)", re.M)
TS_LIST = re.compile(r"^export\s+(?:type\s+)?\{([^}]*)\}", re.M)


def symbols(path, rel):
    src = open(path, encoding="utf-8", errors="replace").read()
    if rel.endswith(".go"):
        if "/internal/" in "/" + rel:
            return set()
        out = set(GO_DECL.findall(src)) | set(GO_VC1.findall(src))
        for g in GO_GROUP.findall(src):
            out |= set(GO_GNAME.findall(g))
        return out
    out = set(TS_DECL.findall(src))
    for g in TS_LIST.findall(src):
        for part in g.split(","):
            n = part.strip().split(" as ")[-1].strip()
            if n and n != "type":
                out.add(n.replace("type ", ""))
    return out


def surface(root, wanted):
    res = {}
    for m in wanted:
        s = set()
        for g in MODULES[m]:
            base = os.path.join(root, g[:-3])
            for dp, dn, fn in os.walk(base):
                for f in fn:
                    if not f.endswith((".go", ".ts", ".tsx", ".js", ".jsx")):
                        continue
                    rel = os.path.relpath(os.path.join(dp, f), root)
                    if excluded(rel):
                        continue
                    s |= {(rel, n) for n in symbols(os.path.join(dp, f), rel)}
        res[m] = s
    return res


ap = argparse.ArgumentParser()
ap.add_argument("--root"); ap.add_argument("--old"); ap.add_argument("--new")
ap.add_argument("--modules", default="")
a = ap.parse_args()
wanted = [m for m in a.modules.split(",") if m] or sorted(MODULES)
if a.root:
    sf = {m: len(s) for m, s in surface(a.root, wanted).items()}
    vals = [v for v in sf.values() if v > 0]
    top = max(sf, key=sf.get)
    print(json.dumps({"modules": len(sf), "modules_with_surface": len(vals),
                      "largest": top, "largest_surface": sf[top],
                      "average_surface": round(sum(vals) / len(vals), 2),
                      "complexity_concentration": round(sf[top] / (sum(vals) / len(vals)), 4),
                      "surface": dict(sorted(sf.items()))}, indent=1))
else:
    old, new = surface(a.old, wanted), surface(a.new, wanted)
    per, prev, kept, nc = {}, 0, 0, []
    for m in wanted:
        if not old[m] or not new[m]:
            nc.append(m); continue
        k = len(old[m] & new[m]); prev += len(old[m]); kept += k
        per[m] = {"prev": len(old[m]), "kept": k, "stability": round(k / len(old[m]), 4)}
    print(json.dumps({"prev_symbols": prev, "kept": kept,
                      "contract_stability": round(kept / prev, 4) if prev else None,
                      "modules_nc": nc, "per_module": per}, indent=1))
