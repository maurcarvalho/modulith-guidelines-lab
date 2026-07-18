#!/usr/bin/env python3
"""Derive the CCI map for mastodon/mastodon (SHA 9edbe4706a94daa2ad63ee3ec6f1241cc4dd0456,
cloned 2026-07-17 from https://github.com/mastodon/mastodon.git).

Extends the frozen module map (data/module-maps/mastodon.json) with mirrored
spec/ globs per module, implementing the protocol's test-co-change rule
(module-owned test files count as module files for CCI). Derivation only; the
frozen map is not revised. Run from the lab root:
    python3.13 data/raw/mastodon/derive_cci_map.py
"""
import json

mm = json.load(open("data/module-maps/mastodon.json"))
spec_mirror = {
    "activitypub": ["spec/**/activitypub/**"],
    "fasp": ["spec/**/fasp/**"],
    "trends": ["spec/**/trends/**"],
    "webhooks": ["spec/**/webhooks/**", "spec/models/webhook_spec.rb"],
    "annual_report": ["spec/**/annual_report/**", "spec/lib/annual_report_spec.rb"],
    "account_suggestions": ["spec/models/account_suggestions/**",
                            "spec/models/account_suggestions_spec.rb"],
    "admin": ["spec/**/admin/**"],
    "core": ["spec/**/*.rb"],
}
out = {
    "_derivation": "frozen map data/module-maps/mastodon.json + mirrored spec globs "
                   "per module (protocol test-co-change rule; module-owned test files "
                   "count as module files for CCI). Derived, not a revision of the "
                   "frozen map.",
    "modules": {k: v + spec_mirror.get(k, []) for k, v in mm["modules"].items()},
    "residual": mm["residual"],
}
json.dump(out, open("data/raw/mastodon/cci-map.json", "w"), indent=1)
print("wrote data/raw/mastodon/cci-map.json")
