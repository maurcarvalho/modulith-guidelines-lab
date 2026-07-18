#!/usr/bin/env python3
"""koel/koel actual-graph extractor (Phase 3 evaluation).

Repo: https://github.com/koel/koel.git
Pinned SHA: 81a3ca88d727bbe51ccb4054b2a2ff3a796e19a4  (clone date 2026-07-17)

Method: PSR-4 use-statement scan (playbook §4, PHP: composer autoload scan).
composer.json declares a single PSR-4 root App\\ -> app/. Every reference to an
App\\ class is extracted from:
  - `use App\\...;` statements (incl. group-use `use App\\X\\{A, B as C};`,
    `use function`, `use const`)
  - inline fully-qualified `\\App\\X\\Y` references in code
FQCNs resolve to files via PSR-4 (App\\X\\Y -> app/X/Y.php); unresolvable names
(helper functions, dynamically built names) are counted and dropped. Files map
to modules via the frozen map JSON (first-match precedence). String-based
channels (config arrays, container bindings) are NOT graph edges; they are
counted separately by the channel census in commands.sh.

Outputs graph.json: module edges (unweighted + site-weighted), file-level
undirected edge list (newman_q input), per-module symbol surface
(class/interface/trait/enum declarations, the path-derived proxy), and every
cross-module reference site (file, line, target) as the ISI sampling frame.

Usage: python3 scripts/koel_graph.py --repo workdir/koel \
           --map data/module-maps/koel.json --out data/raw/koel/graph.json
"""
import argparse
import fnmatch
import json
import os
import re
from collections import defaultdict

USE_RE = re.compile(r'^\s*use\s+(function\s+|const\s+)?(App\\[^;]+);', re.M)
GROUP_RE = re.compile(r'^(App\\(?:\w+\\)*)\{([^}]+)\}$')
INLINE_RE = re.compile(r'(?<![\w\\$])\\(App\\[A-Za-z_][\w\\]*)')
DECL_RE = re.compile(r'^\s*(?:final\s+|abstract\s+|readonly\s+)*(class|interface|trait|enum)\s+(\w+)', re.M)


def match_module(relpath, precedence, modules):
    for name in precedence:
        for g in modules[name]:
            if fnmatch.fnmatch(relpath, g):
                return name
            # zero-directory `**` semantics (app/**/*.php matches app/Helpers.php),
            # matching the screening census that put app/Helpers.php in core
            if '**/' in g and fnmatch.fnmatch(relpath, g.replace('**/', '')):
                return name
    return None


def fqcn_to_path(fqcn):
    # PSR-4: App\X\Y -> app/X/Y.php
    return 'app/' + fqcn[len('App\\'):].replace('\\', '/') + '.php'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', required=True)
    ap.add_argument('--map', required=True)
    ap.add_argument('--out', required=True)
    args = ap.parse_args()

    mapj = json.load(open(args.map))
    modules = mapj['modules']
    precedence = mapj['module_precedence']

    # enumerate app/**/*.php
    files = []
    for root, _, names in os.walk(os.path.join(args.repo, 'app')):
        for n in names:
            if n.endswith('.php'):
                rel = os.path.relpath(os.path.join(root, n), args.repo)
                files.append(rel)
    files.sort()
    file_mod = {f: match_module(f, precedence, modules) for f in files}
    existing = set(files)

    file_edges = set()          # directed (src_file, dst_file), deduped
    module_sites = defaultdict(int)   # (src_mod, dst_mod) -> reference sites
    cross_sites = []            # ISI frame: cross-module, non-self sites
    unresolved = 0
    surface = defaultdict(int)  # module -> declared symbols

    for f in files:
        src_mod = file_mod[f]
        text = open(os.path.join(args.repo, f), encoding='utf-8', errors='replace').read()
        for kind, _ in DECL_RE.findall(text):
            surface[src_mod] += 1
        refs = []  # (fqcn, line_no)
        for m in USE_RE.finditer(text):
            body = m.group(2).strip()
            line = text.count('\n', 0, m.start()) + 1
            gm = GROUP_RE.match(body.replace(' ', ''))
            if gm:
                prefix = gm.group(1)
                for part in gm.group(2).split(','):
                    part = part.strip()
                    if not part:
                        continue
                    name = part.split(' as ')[0].split('as')[0].strip() \
                        if ' as ' in part else re.split(r'\s+as\s+', part)[0]
                    refs.append((prefix + name, line))
            else:
                name = re.split(r'\s+as\s+', body)[0].strip()
                refs.append((name, line))
        for m in INLINE_RE.finditer(text):
            line = text.count('\n', 0, m.start()) + 1
            refs.append((m.group(1), line))

        for fqcn, line in refs:
            path = fqcn_to_path(fqcn)
            if path not in existing:
                # try trimming trailing segment (imported sub-namespace or
                # class constant misparse); PSR-4 classes are files, so a miss
                # is a function/const import or dynamic name
                unresolved += 1
                continue
            if path == f:
                continue
            dst_mod = file_mod[path]
            file_edges.add((f, path))
            module_sites[(src_mod, dst_mod)] += 1
            if src_mod != dst_mod:
                cross_sites.append({'src_file': f, 'line': line,
                                    'src_module': src_mod,
                                    'dst_module': dst_mod, 'target': fqcn})

    mod_edges = sorted({(a, b) for (a, b) in module_sites if a != b})
    out = {
        'repo': 'koel/koel',
        'sha': '81a3ca88d727bbe51ccb4054b2a2ff3a796e19a4',
        'method': 'psr4-use-scan (use statements + inline FQCN, resolved against existing files)',
        'files_scanned': len(files),
        'files_by_module': {m: sum(1 for f in files if file_mod[f] == m) for m in precedence},
        'unresolved_refs': unresolved,
        'module_edges': [list(e) for e in mod_edges],
        'module_edge_sites': {f'{a}->{b}': c for (a, b), c in sorted(module_sites.items()) if a != b},
        'intra_module_sites': {a: c for (a, b), c in sorted(module_sites.items()) if a == b},
        'file_edges_directed': sorted(list(e) for e in file_edges),
        'symbol_surface': dict(sorted(surface.items())),
        'cross_module_sites': cross_sites,
    }
    with open(args.out, 'w') as fh:
        json.dump(out, fh, indent=1)
    print(f'files={len(files)} module_edges={len(mod_edges)} '
          f'file_edges={len(file_edges)} cross_sites={len(cross_sites)} '
          f'unresolved={unresolved}')


if __name__ == '__main__':
    main()
