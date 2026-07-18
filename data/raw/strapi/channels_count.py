#!/usr/bin/env python3
"""strapi/strapi -- runtime string-reference channel counter (Study B step 19).

URL: https://github.com/strapi/strapi.git
SHA: 878314aff3a80bfd0671ab10875193bf4def82ca
Clone date: 2026-07-17

Counts wiring sites of the plugin-registry runtime plane that the static import
graph cannot see. Counts only; NEVER merged into graph edges. Same exclusion
dirs as the frozen module map. Run from the lab root:
  python3 data/raw/strapi/channels_count.py
"""
import json
import os
import re

pats = {
    "uid_plugin": re.compile(r"['\"]plugin::"),
    "uid_api": re.compile(r"['\"]api::"),
    "uid_admin": re.compile(r"['\"]admin::"),
    "uid_global": re.compile(r"['\"]global::"),
    "registry_service": re.compile(r"strapi\.service\("),
    "registry_plugin": re.compile(r"strapi\.plugin\("),
    "registry_controller": re.compile(r"strapi\.controller\("),
    "registry_getService": re.compile(r"\bgetService\("),
    "eventhub_emit": re.compile(r"eventHub\.(emit|publish)\b"),
    "eventhub_listen": re.compile(r"eventHub\.(on|subscribe|addSubscriber)\b"),
    "hooks_register": re.compile(r"strapi\.hook\("),
    "admin_inject": re.compile(r"\.inject(Component|ContentManagerComponent)\("),
    "admin_getplugin": re.compile(r"\bgetPlugin\("),
}
skip_dirs = {"node_modules", "dist", "build", "coverage", "__tests__",
             "__mocks__", "tests", "test", "e2e", "fixtures", "templates",
             "resources"}
skip_pkg = ("packages/admin-test-utils", "packages/utils/api-tests",
            "packages/utils/eslint-config-custom", "packages/utils/tsconfig",
            "packages/utils/vitest-config")

os.chdir("workdir/strapi")
counts = {k: 0 for k in pats}
files = 0
for root, dirs, fnames in os.walk("packages"):
    dirs[:] = [d for d in dirs if d not in skip_dirs]
    if root.startswith(skip_pkg):
        dirs[:] = []
        continue
    for fn in fnames:
        if not fn.endswith((".ts", ".tsx", ".js", ".jsx", ".mjs")):
            continue
        if ".test." in fn or ".spec." in fn or fn.endswith(".d.ts"):
            continue
        files += 1
        try:
            txt = open(os.path.join(root, fn), encoding="utf-8",
                       errors="replace").read()
        except OSError:
            continue
        for k, rx in pats.items():
            counts[k] += len(rx.findall(txt))
print(json.dumps({"files_scanned": files, "counts": counts}, indent=1))
