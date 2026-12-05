#!/usr/bin/env python3
"""ISI sample-size sensitivity draw for magento2 (analysis/EXTENSION-PLAN.md, E3).

Same frame and two-stage design as scripts/magento2_isi_sample.py: frame =
module pairs in data/raw/magento2/sites.json with at least one endpoint in the
frozen 20-module giant-repo sample (data/raw/magento2/sample.json); stage 1
draws pairs without replacement with probability proportional to the pair's
reference-site count, stage 2 draws one uniform non-test site within the pair.
New seed 20261118. The 20 sites of the frozen sample are excluded as sites;
their pairs stay in the frame. Pair and site are drawn in the same loop
iteration, so the accepted prefix never changes when a rejection is added.

Scan artifacts found while reading the source go in REJECTED; the loop keeps
drawing from the same stream until 60 sites are accepted.

Run from the lab root: python3 scripts/isi_ext_draw_magento2.py
Writes data/raw/magento2/isi-ext-drawn.json.
"""
import json
import random

SEED = 20261118
N_NEW = 60
# (file, imported) -> reason; see data/raw/magento2/isi-sample-ext.md
REJECTED = {
    ('app/code/Magento/Theme/Block/Html/Topmenu.php',
     'Magento\\Backend\\Model\\Menu'):
        'docblock-only mention with a stale type: the arguments are '
        'Framework Tree nodes, no code path receives the Backend menu',
    ('app/code/Magento/Catalog/Block/Adminhtml/Product/Edit/Tabs.php',
     'Magento\\Backend\\Block\\Widget\\Accordion'):
        'dead import: the symbol is never referenced in the file',
}

sites = json.load(open('data/raw/magento2/sites.json'))
sites.pop('_meta', None)
frozen = json.load(open('data/raw/magento2/sample.json'))
modules = set(frozen['central_modules'] + frozen['random_modules'])
original = {(s['file'], s['imported']) for s in frozen['isi_sites']}
assert len(original) == 20

pool = sorted((p, len(lst)) for p, lst in sites.items()
              if any(m in modules for m in p.split('->')))
assert len(pool) == frozen['isi_frame_pairs']

rng = random.Random(SEED)
drawn, accepted = [], 0
while accepted < N_NEW:
    r = rng.uniform(0, sum(w for _, w in pool))
    acc = 0
    for i, (pair, w) in enumerate(pool):
        acc += w
        if r <= acc:
            break
    pool.pop(i)
    eligible = sorted({(f, 'Magento\\' + c) for f, c in sites[pair]
                       if '/Test/' not in f} - original)
    if not eligible:  # every non-test site of the pair is in the frozen sample
        continue
    f, imported = rng.choice(eligible)
    reason = REJECTED.get((f, imported))
    accepted += reason is None
    drawn.append({'draw': len(drawn) + 1, 'pair': pair, 'file': f,
                  'imported': imported, 'rejected': reason})

ok = [s for s in drawn if s['rejected'] is None]
assert len(ok) == N_NEW and not {(s['file'], s['imported']) for s in drawn} & original
assert len({s['pair'] for s in drawn}) == len(drawn)
assert len(drawn) - len(ok) == len(REJECTED), 'stale REJECTED entry'
json.dump(drawn, open('data/raw/magento2/isi-ext-drawn.json', 'w'), indent=1)
for s in drawn:
    print(f"{s['draw']:2d}. [{s['pair']}] {s['file']}  {s['imported']}"
          + (f"  REJECTED: {s['rejected']}" if s['rejected'] else ''))
