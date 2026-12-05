#!/usr/bin/env python3
"""ISI sample-size sensitivity draw for forem (analysis/EXTENSION-PLAN.md, E3).

Same two-stage design as scripts/forem_isi_sample.py: stage 1 draws a module
pair with probability proportional to its reference-site count (with
replacement), stage 2 draws one uniform site within the pair (the frame
data/raw/forem/ref-sites.tsv holds no test files). New seed 20261118. The 20
sites of the original seed-42 sample are re-derived here and excluded; so are
duplicates and the scan artifacts listed in REJECTED, each replaced by the
next draw of the same seeded stream.

Usage (lab root): python3 scripts/isi_ext_draw_forem.py
Writes data/raw/forem/isi-ext-drawn.json.
"""
import json
import random
from collections import defaultdict

SEED, N = 20261118, 60
# (path, tsv line, constant) -> reason; filled in while reading the sites
REJECTED = {
    ("app/views/admin/settings/forms/_authentication.html.erb", 22, "Email"):
        "constant matched inside a UI title string",
    ("app/services/notifications/welcome_notification/send.rb", 2, "WelcomeNotification"):
        "namespace declaration matched as a reference to an unrelated constant",
    ("app/views/admin/response_templates/_form.html.erb", 3, "Email"):
        "constant matched inside a UI option label",
    ("app/workers/notifications/mention_worker.rb", 1, "Notifications"):
        "namespace declaration, not a reference",
    ("app/views/admin/privileged_reactions/index.html.erb", 2, "User"):
        "constant matched inside a UI placeholder string",
    ("app/services/spam/reaction_ring_detector.rb", 178, "User"):
        "constant matched inside a prose string",
    ("app/views/admin/welcome/index.html.erb", 2, "Welcome"):
        "constant matched inside a link label",
}

pairs = defaultdict(list)
for row in open("data/raw/forem/ref-sites.tsv"):
    f = row.rstrip("\n").split("\t")
    if len(f) >= 6:
        pairs[(f[0], f[1])].append(f)
keys = sorted(pairs)
weights = [len(pairs[k]) for k in keys]


def stream(seed):
    rng = random.Random(seed)
    while True:
        k = rng.choices(keys, weights=weights, k=1)[0]
        yield rng.choice(pairs[k])


def sid(s):
    return (s[2], int(s[3]), s[4])


original = set()
for s in stream(42):  # the frozen sample: first 20 unique sites of seed 42
    original.add(sid(s))
    if len(original) == 20:
        break
assert ("app/mailers/devise_mailer.rb", 140, "Settings::General") in original

seen, drawn, rejected = set(original), [], []
for s in stream(SEED):
    if sid(s) in seen:
        continue
    seen.add(sid(s))
    rec = {"pair": f"{s[0]}->{s[1]}", "file": s[2], "tsv_line": int(s[3]),
           "const": s[4], "text": s[5]}
    if sid(s) in REJECTED:
        rejected.append({**rec, "reason": REJECTED[sid(s)]})
        continue
    drawn.append(rec)
    if len(drawn) == N:
        break
assert len(drawn) == N and not any(sid_ in original for sid_ in
                                   [(d["file"], d["tsv_line"], d["const"]) for d in drawn])
json.dump({"seed": SEED, "drawn": drawn, "rejected": rejected},
          open("data/raw/forem/isi-ext-drawn.json", "w"), indent=1)
print(f"drawn {len(drawn)}, rejected {len(rejected)}")
