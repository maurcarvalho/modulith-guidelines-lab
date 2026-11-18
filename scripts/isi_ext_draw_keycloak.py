#!/usr/bin/env python3
"""keycloak/keycloak: ISI sample-size sensitivity draw (EXTENSION-PLAN.md E3).

Same frame and two-stage design as scripts/keycloak_isi_sample.py: stage 1
draws a module pair with probability proportional to its cross-module
reference-site weight (data/raw/keycloak/graph.json), stage 2 draws one
uniform site within the pair. The 20 sites of the frozen sample (replayed
here with the original seed 20260718) are excluded, duplicates are redrawn.

Scan artifacts found while classifying are listed in REJECTED by their
position in the seeded stream; the stream simply continues until N sites are
accepted, so a rejection never changes any other draw.

Usage (from the lab root):
  python3 scripts/isi_ext_draw_keycloak.py > data/raw/keycloak/isi-draw-ext.json
"""
import json
import random
import re
import sys
from collections import defaultdict
from pathlib import Path

REPO = Path("workdir/keycloak")
GRAPH = Path("data/raw/keycloak/graph.json")
SEED, N = 20261118, 60
ORIG_SEED, ORIG_N = 20260718, 20

# stream position -> reason (filled during classification; see isi-sample-ext.md)
REJECTED = {}


def stream(by_pair, seed, seen):
    """Yield unique sites in seeded two-stage order, skipping keys in seen."""
    rng = random.Random(seed)
    pairs = sorted(by_pair)
    weights = [len(by_pair[p]) for p in pairs]
    while True:
        pair = rng.choices(pairs, weights=weights, k=1)[0]
        site = rng.choice(by_pair[pair])
        key = (site["src_file"], site["ref"])
        if key not in seen:
            seen.add(key)
            yield site


def usage_line(site):
    """1-based line of the first non-import use of the referenced simple name."""
    name = re.compile(r"\b%s\b" % re.escape(site["ref"].rsplit(".", 1)[1]))
    text = (REPO / site["src_file"]).read_text(errors="replace").splitlines()
    for ln, line in enumerate(text, 1):
        if name.search(line) and not line.strip().startswith(
                ("import ", "package ", "*", "//", "/*")):
            return ln
    return None


def main():
    by_pair = defaultdict(list)
    for s in json.loads(GRAPH.read_text())["cross_module_sites"]:
        by_pair[(s["src_mod"], s["dst_mod"])].append(s)

    seen = set()
    orig = stream(by_pair, ORIG_SEED, seen)
    original = [next(orig) for _ in range(ORIG_N)]
    assert len(seen) == ORIG_N
    excluded = set(seen)

    accepted, rejected = [], []
    for pos, s in enumerate(stream(by_pair, SEED, seen), 1):
        assert (s["src_file"], s["ref"]) not in excluded
        row = {"stream_pos": pos, "pair": f'{s["src_mod"]}->{s["dst_mod"]}',
               "kind": s["kind"], "file": s["src_file"], "line": usage_line(s),
               "ref": s["ref"], "dst_file": s["dst_file"]}
        if pos in REJECTED:
            rejected.append(dict(row, reason=REJECTED[pos]))
            continue
        accepted.append(dict(row, id=f"E{len(accepted) + 1}"))
        if len(accepted) == N:
            break
    assert not set(REJECTED) - {r["stream_pos"] for r in rejected}, "stale REJECTED"
    json.dump({"seed": SEED, "n": N, "excluded_original": len(original),
               "rejected": rejected, "draws": accepted}, sys.stdout, indent=1)
    print()


if __name__ == "__main__":
    main()
