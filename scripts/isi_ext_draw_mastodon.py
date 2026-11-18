#!/usr/bin/env python3
"""ISI sample-size sensitivity draw for mastodon (analysis/EXTENSION-PLAN.md, E3).

Same two-stage design as data/raw/mastodon/isi_draw.py: stage 1 draws a module
pair with probability proportional to its cross-module reference-site count
(data/raw/mastodon/graph.json 'sites', with replacement), stage 2 draws one
uniform non-test site within the pair. New seed 20261118. The 20 sites of the
original sample (data/raw/mastodon/isi-drawn.json) are excluded; so are
duplicates and the scan artifacts listed in REJECTED, each replaced by the
next draw of the same seeded stream.

Usage (lab root): python3 scripts/isi_ext_draw_mastodon.py
Writes data/raw/mastodon/isi-ext-drawn.json.
"""
import json
import random

SEED, N = 20261118, 60
# (pair, file, line) -> reason; filled in while reading the sites
REJECTED = {
    ("activitypub->core", "app/services/activitypub/fetch_remote_account_service.rb", 9):
        "constant matched inside a log-message string",
    ("admin->core", "app/controllers/admin/rules_controller.rb", 3):
        "namespace declaration, not a reference",
}

sites = json.load(open("data/raw/mastodon/graph.json"))["sites"]
pairs = sorted(sites)
weights = [len(sites[p]) for p in pairs]
original = {(d["pair"], d["file"], d["line"])
            for d in json.load(open("data/raw/mastodon/isi-drawn.json"))}
assert len(original) == 20

rng = random.Random(SEED)
seen, drawn, rejected = set(original), [], []
while len(drawn) < N:
    pr = rng.choices(pairs, weights=weights, k=1)[0]
    f, ln, txt = rng.choice(sites[pr])
    if f.startswith("spec/") or "/spec/" in f:
        continue
    key = (pr, f, ln)
    if key in seen:
        continue
    seen.add(key)
    rec = {"pair": pr, "file": f, "line": ln, "text": txt}
    if key in REJECTED:
        rejected.append({**rec, "reason": REJECTED[key]})
        continue
    drawn.append(rec)
assert not any((d["pair"], d["file"], d["line"]) in original for d in drawn)
json.dump({"seed": SEED, "drawn": drawn, "rejected": rejected},
          open("data/raw/mastodon/isi-ext-drawn.json", "w"), indent=1)
print(f"drawn {len(drawn)}, rejected {len(rejected)}")
