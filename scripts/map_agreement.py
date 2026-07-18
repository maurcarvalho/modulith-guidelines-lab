#!/usr/bin/env python3
"""Module-map reliability: file-level agreement between the frozen first-pass maps
and the independent second passes in data/map-reliability/.

For each repo: assign every in-scope source file to a module label under each map
(matching module globs; unmatched -> its map's residual label or __unmapped__).
Report percent agreement (same-partition-cell: both named-and-same, both-residual,
or both-unmapped) and Cohen's kappa over the alignment of second-pass labels onto
first-pass labels via best-overlap matching (labels differ across passes, so kappa
uses the binary named-vs-residual assignment plus the matched-label refinement).
Output: data/derived/map_agreement.json + printed table.
"""
from __future__ import annotations

import fnmatch
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAIRS = {
    "mastodon": "workdir/mastodon",
    "home-assistant": "workdir/home-assistant",
    "magento2": "workdir/magento2",
    "sylius": "workdir/sylius",
    "plausible": "workdir/plausible",
}
SRC_EXT = {".rb": ["mastodon"], ".py": ["home-assistant"], ".php": ["magento2", "sylius"],
           ".ex": ["plausible"], ".exs": ["plausible"]}


def load_map(path: Path):
    j = json.loads(path.read_text())
    return j["modules"], j.get("exclude", []), j.get("residual")


def compile_map(modules: dict):
    """Prefix table for the dominant 'dir/**' glob form; fallback list for the rest."""
    prefixes, fallback = {}, []
    for name, globs in modules.items():
        for g in globs:
            if g.endswith("/**") and "*" not in g[:-3]:
                prefixes[g[:-2]] = name          # keep trailing slash
            elif g.endswith("**") and "*" not in g[:-2]:
                prefixes[g[:-2]] = name
            else:
                fallback.append((name, g))
    return prefixes, fallback


def assign_fast(f: str, prefixes, fallback, exclude, residual):
    for g in exclude:
        if fnmatch.fnmatch(f, g):
            return None
    parts = f.split("/")
    for i in range(len(parts), 0, -1):
        p = "/".join(parts[:i]) + "/"
        if p in prefixes:
            return prefixes[p]
    for name, g in fallback:
        if fnmatch.fnmatch(f, g):
            return name
    return residual if residual else "__unmapped__"


def main() -> None:
    out = {}
    for repo, wd in PAIRS.items():
        m1, e1, r1 = load_map(ROOT / "data" / "module-maps" / f"{repo}.json")
        m2, e2, r2 = load_map(ROOT / "data" / "map-reliability" / f"{repo}-secondpass.json")
        exts = [ext for ext, repos in SRC_EXT.items() if repo in repos]
        files = subprocess.run(["git", "-C", str(ROOT / wd), "ls-files"],
                               capture_output=True, text=True, check=True).stdout.splitlines()
        files = [f for f in files if any(f.endswith(x) for x in exts)
                 and "/test" not in f.lower() and not f.lower().startswith("test")
                 and "/spec" not in f.lower() and not f.lower().startswith("spec")
                 and not f.startswith(".github/")]
        p1, fb1 = compile_map(m1)
        p2, fb2 = compile_map(m2)
        rows = []
        for f in files:
            a = assign_fast(f, p1, fb1, e1, r1)
            b = assign_fast(f, p2, fb2, e2, r2)
            if a is None and b is None:
                continue
            rows.append((a or "__excl__", b or "__excl__"))
        n = len(rows)
        # best-overlap label matching second->first
        from collections import Counter, defaultdict
        overlap = defaultdict(Counter)
        for a, b in rows:
            overlap[b][a] += 1
        b2a = {b: c.most_common(1)[0][0] for b, c in overlap.items()}
        agree = sum(1 for a, b in rows if b2a.get(b) == a)
        po = agree / n if n else 0.0
        # kappa over first-pass label distribution vs mapped second-pass labels
        ca = Counter(a for a, _ in rows)
        cb = Counter(b2a.get(b) for _, b in rows)
        pe = sum((ca[k] / n) * (cb.get(k, 0) / n) for k in ca) if n else 0.0
        kappa = (po - pe) / (1 - pe) if pe < 1 else 1.0
        out[repo] = {"files": n,
                     "modules_pass1": len(m1), "modules_pass2": len(m2),
                     "percent_agreement": round(po, 4), "kappa": round(kappa, 4),
                     "map_method_note": "explicit-config" if repo in
                     ("home-assistant", "magento2", "sylius") else "structural"}
        print(f"{repo}: n={n} p1={len(m1)} p2={len(m2)} "
              f"agree={po:.3f} kappa={kappa:.3f}")
    (ROOT / "data" / "derived" / "map_agreement.json").write_text(
        json.dumps(out, indent=2) + "\n")


if __name__ == "__main__":
    main()
