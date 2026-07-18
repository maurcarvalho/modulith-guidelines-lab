# home-assistant/core — module map, INDEPENDENT SECOND PASS (reliability check)

Repo: https://github.com/home-assistant/core | SHA: 57c3b9fc31a609ae1d4028f412b127fd492d6e49 | Derived: 2026-07-18 | Evaluator: python-evaluator (second pass, first-pass artifacts NOT consulted)

Method: explicit boundary config (playbook §2 priority 1). Each integration under `homeassistant/components/<name>/` carries a `manifest.json` (hassfest-validated); the manifest is the declared module-identity artifact, so modules were enumerated mechanically from the 1480 manifests at HEAD.

Decision 1: the 125 manifests with `integration_type: virtual` are excluded (brand aliases: at most a stub `__init__.py` plus manifest, zero `.py` logic, zero test dirs), leaving 1355 named modules.

Decision 2: each module owns `homeassistant/components/<name>/**` plus `tests/components/<name>/**` (module-owned tests count for CCI; excluded from cross-module edges per tests policy).

Decision 3: residual `core` = non-component runtime (`homeassistant/*.py`, `auth/`, `backports/`, `helpers/`, `scripts/`, `util/`) plus their tests and the stray `tests/components/api_streams/`; marked `residual`, not counted toward the 3-named minimum.

Exclusions: generated registries (`homeassistant/generated/`), brand metadata (`homeassistant/brands/`), per-integration `translations/` i18n data, dev tooling (`script/`, `pylint/`, `mypy_plugins/`, `machine/`, `rootfs/`) and its tests (`tests/hassfest/`, `tests/pylint/`, `tests/script/`), test data assets (`tests/fixtures|resources|snapshots|testing_config/`), and the 125 virtual integration dirs (enumerated in the JSON exclude list).

Machine-readable map: data/map-reliability/home-assistant-secondpass.json
