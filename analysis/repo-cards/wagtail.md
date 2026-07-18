# wagtail/wagtail

- Group B | python | 107228 application LOC | 22 modules (explicit-config) | rebase
- Pinned SHA: `af68909d2ee1408c1035ac028e7d552d51a605fd`

## Metrics

| Metric | Value |
|---|---|
| complexity_concentration | {"value": 8.7063, "proxy": "top-level public defined-symbol surface per module (adapter delta: Django has no export convention); largest = admin (818 symbols) vs named-module mean 93.97", "detail": "public_surface_proxy in data/raw/wagtail/graph.json"} |
| api_boundary_ratio | n/c (no-public-surface-convention) |
| contract_stability | {"value": 1.0, "tags": ["v7.3", "v7.4"], "prev_symbols": 2017, "cur_symbols": 2035, "retained": 2017, "proxy": "public defined-symbol surface diff (same adapter delta as complexity_concentration)", "detail": "data/raw/wagtail/contract_stability.json"} |
| module_map_coverage | 0.9752 |
| cci n50 | 0.2 |
| cci n200 | 0.23 |
| cci months12 | 0.2884 |
| cci per_pr | n/c (no-pr-linkage) |
| isi | 0.2 (n=20, verified 0) |

## Adoption (Study A)

- boundary_decl: {"value": "none", "note": "Django AppConfig manifests declare module IDENTITY (22 app packages: wagtail/apps.py, wagtail/*/apps.py, wagtail/contrib/*/apps.py) but no dependency edges and no boundary tool (no .importlinter, no import-linter in pyproject.toml/tox.ini/ruff.toml/Makefile, no ArchUnit-equivalent)", "evidence": "find wagtail -name apps.py; grep -i import.linter pyproject.toml tox.ini ruff.toml Makefile -> none (commands.sh, screening section)"}
- boundary_ci_blocking: {"value": false, "evidence": ".github/workflows/ = test.yml, codeql-analysis.yml, latest-deps.yml, zizmor.yml; no boundary-checking job; pre-commit hooks are ruff/ty/prettier/eslint/stylelint/curlylint/djhtml/semgrep (semgrep = .semgrep.yml translation-string rules only)"}
- ci_scope: {"value": "whole-repo", "evidence": ".github/workflows/test.yml runs the full backend matrix on every push/PR; the only path filter is paths-ignore: docs/** (no affected-module selection)"}
- observability: {"value": "none", "module_attributed": false, "evidence": "no opentelemetry/prometheus/statsd/sentry/datadog in pyproject.toml dependencies or optional-dependencies (wagtail is a pip-installed platform; observability is delegated to the host project)"}
- schema_separation: {"value": true, "note": "Django-native per-app migration ownership: 11 app packages ship their own migrations/ dirs (core, documents, embeds, images, locales, search, sites, users, contrib/forms, contrib/redirects, contrib/search_promotions). Present by construction for Django apps; the discriminating signal is cross-app FKs, which wagtail wires through CONCRETE imported model classes (string-FK count = 0; see string_reference_channels), so schema coupling is visible in the import graph rather than hidden in strings", "evidence": "ls -d wagtail/*/migrations wagtail/contrib/*/migrations -> 11; rg string-FK pattern -> 0 (commands.sh)"}
- versioned_contracts: {"value": true, "note": "wagtail/api ships side-by-side versioned API surfaces: wagtail/api/v2/ and wagtail/api/v3/, each with its own AppConfig; DRF serializers/routers per version; consumed in-repo by documents/api/v2 and images' API endpoints", "evidence": "ls wagtail/api -> conf.py v2 v3; wagtail/api/v2/apps.py + wagtail/api/v3/apps.py"}
- compensation_logic: {"value": false, "evidence": "rg -i 'saga|outbox|compensat' over non-test wagtail/ -> no application hits (matches only in test text)"}

## Invisible channels (counted sites)

- hooks_registry_register_sites: 95
- hooks_registry_get_hooks_sites: 58
- signal_definitions: 19
- signal_connect_sites: 30
- signal_receiver_decorators: 6
- string_fk: 0
- apps_get_model_sites: 19
- resolve_model_string_sites: 17
- swappable_model_settings_refs: 14
- swappable_model_getter_sites: 72
- import_string_sites: 14
- telepath_register_sites: 23

*Evidence: data/raw/wagtail/ ; map: data/module-maps/*
