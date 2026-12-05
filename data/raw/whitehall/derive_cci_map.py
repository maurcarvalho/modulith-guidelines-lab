#!/usr/bin/env python3.13
"""Derive the CCI-stage map for alphagov/whitehall
(SHA de262c088dd6114f67b3e62065e07ccb1657235f, cloned 2026-07-17 from
https://github.com/alphagov/whitehall.git).

Derivation only; the frozen map data/module-maps/whitehall.json is not revised.
Two mechanical steps: (1) scripts/git_cci.py matches with fnmatch, where `/**/`
needs at least one directory, so every frozen glob also gets its zero-directory
form (`a/**/*.rb` -> `a/*.rb`), reproducing the glob(recursive=True) census used at
screening; (2) the test co-change rule logged in data/module-maps/whitehall.md:
test/ and spec/ paths with a segment starting with a module namespace stem belong
to that module, every other test/spec file to the residual.
Run from the lab root: python3.13 data/raw/whitehall/derive_cci_map.py
"""
import json

mm = json.load(open("data/module-maps/whitehall.json"))
stems = {
    "publishing-api-integration": ["publishing_api", "present_page_to_publishing_api",
                                   "patch_links_publishing_api", "publishes_to_publishing_api"],
    "asset-manager-integration": ["asset_manager", "publish_attachment_asset_job", "delete_attachment_asset_job"],
    "authority": ["authority"],
    "taxonomy": ["taxonomy"],
    "configurable-documents": ["configurable_content_blocks", "configurable_document_type", "standard_edition"],
    "whitehall-core": [],
}
modules = {}
for name, globs in mm["modules"].items():
    out = []
    for g in globs:
        out.append(g)
        if "/**/" in g:
            out.append(g.replace("/**/", "/"))
    out += [f"{root}/*/{s}*" for s in stems[name] for root in ("test", "spec")]
    modules[name] = out
modules[mm["residual"]] += ["test/*", "spec/*"]
json.dump({"_derivation": "frozen map + zero-directory glob forms + test/spec mirrors (see "
                          "data/raw/whitehall/derive_cci_map.py); derived, not a revision",
           "repo": mm["repo"], "url": mm["url"], "sha": mm["sha"], "clone_date": mm["clone_date"],
           "modules": modules, "residual": mm["residual"]},
          open("data/raw/whitehall/cci-map.json", "w"), indent=1)
print("wrote data/raw/whitehall/cci-map.json")
