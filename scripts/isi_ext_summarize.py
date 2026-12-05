#!/usr/bin/env python3
"""Summarize an ISI sample-size sensitivity sample (EXTENSION-PLAN.md, E3).

Parses the site table of data/raw/<repo>/isi-sample-ext.md (label = 7th cell)
and writes data/derived/isi_ext_<repo>.json. The frozen 20-site block is read
from data/raw/<repo>/metrics.json and never written.

Run from the lab root: python3 scripts/isi_ext_summarize.py <repo> [<repo> ...]
"""
import json
import re
import sys

LEVELS = ['contract', 'model', 'functional', 'intrusive']
for repo in sys.argv[1:]:
    md = open(f'data/raw/{repo}/isi-sample-ext.md').read()
    levels = dict.fromkeys(LEVELS, 0)
    for line in md.split('\n'):
        cells = [c.strip() for c in re.split(r'(?<!\\)\|', line)[1:-1]]
        if len(cells) == 9 and cells[0].isdigit():
            levels[cells[6]] += 1
    n = sum(levels.values())
    drawn = json.load(open(f'data/raw/{repo}/isi-ext-drawn.json'))
    rejected = [s for s in drawn if s['rejected']]
    assert n == len(drawn) - len(rejected) == 60, (repo, n)
    frozen = json.load(open(f'data/raw/{repo}/metrics.json'))['isi']
    isi_new = round(levels['contract'] / n, 4)
    out = {
        'repo': repo, 'seed': 20261118, 'n_new': n, 'levels_new': levels,
        'isi_new': isi_new, 'isi_frozen_20': frozen['value'],
        'isi_combined_80': round((levels['contract'] + frozen['levels']['contract'])
                                 / (n + frozen['sample_size']), 4),
        'abs_diff_new_vs_frozen': round(abs(isi_new - frozen['value']), 4),
        'rejected_draws': rejected,
    }
    json.dump(out, open(f'data/derived/isi_ext_{repo}.json', 'w'), indent=1)
    print(json.dumps({k: v for k, v in out.items() if k != 'rejected_draws'}))
