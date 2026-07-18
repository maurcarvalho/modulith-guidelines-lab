#!/usr/bin/env python3
"""Builds data/raw/koel/cci-map.json for koel/koel
(SHA 81a3ca88d727bbe51ccb4054b2a2ff3a796e19a4, cloned 2026-07-17 from
https://github.com/koel/koel.git).

CCI variant of the frozen map (data/module-maps/koel.json): module-owned test
files mirrored into each module (test co-change rule, protocol §7); residual
core additionally owns the remaining backend tests (tests/**/*.php, last
precedence). Run from the lab root: python3 data/raw/koel/build_cci_map.py
"""
import json

m = json.load(open('data/module-maps/koel.json'))
cm = {k: m[k] for k in ('repo', 'url', 'sha', 'clone_date')}
tmirror = {
    'subsonic': ['tests/**/Subsonic/**'],
    'integrations': ['tests/**/Integrations/**'],
    'playlist': ['tests/**/Playlist/**', 'tests/**/SmartPlaylist/**'],
    'auth': ['tests/**/Auth/**'],
    'scanning': ['tests/**/Scanners/**', 'tests/**/Scanning/**'],
    'song-storage': ['tests/**/SongStorages/**'],
    'streamer': ['tests/**/Streamer/**'],
    'podcast': ['tests/**/Podcast/**'],
    'core': ['tests/**/*.php'],
}
cm['modules'] = {name: m['modules'][name] + tmirror.get(name, [])
                 for name in m['module_precedence']}
cm['residual'] = 'core'
cm['module_precedence'] = m['module_precedence']
cm['exclude'] = [g for g in m['exclude'] if g != 'tests/**']
cm['notes'] = ('CCI variant of the frozen map: module-owned test files mirrored '
               'into each module (test co-change rule, protocol section 7); '
               'residual core additionally owns the remaining backend tests via '
               'tests/**/*.php (last precedence). Fixture data (tests/songs, '
               'non-php fixtures) unmatched. Frontend resources/** remains '
               'unmapped: commits touching only the SPA are skipped from CCI '
               'windows (logged map decision). app/Helpers.php does not match '
               'app/**/*.php under plain fnmatch in git_cci.py; a commit '
               'touching only that single file is skipped (negligible, logged).')
json.dump(cm, open('data/raw/koel/cci-map.json', 'w'), indent=1)
print('wrote data/raw/koel/cci-map.json')
