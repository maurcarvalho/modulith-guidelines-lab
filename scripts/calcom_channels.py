#!/usr/bin/env python3.13
"""calcom/cal.com: counts of runtime-coupling channels the import graph cannot see.

Repo: https://github.com/calcom/cal.com.git
Pinned SHA: f00434927386c9ecdcbd7e6c5f82d22044a245bc
Clone date: 2026-07-17

Counted, never merged into graph edges. Text patterns over the in-scope source
files of the frozen map (same scope as scripts/calcom_graph.py), except the
app-store generated registry files, which the map excludes as generated and
which are counted here directly from their syntax tree.

Usage (from the lab root): python3.13 scripts/calcom_channels.py > data/raw/calcom/channels.json
"""
import fnmatch
import json
import os
import re
import subprocess
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ast_crosscheck_tsjs import GRAMMAR, tree_specs  # noqa: E402

REPO = "workdir/calcom"
MM = json.load(open("data/module-maps/calcom.json"))
tracked = [f for f in subprocess.run(["git", "ls-files"], cwd=REPO, capture_output=True,
                                     text=True, check=True).stdout.split("\n") if f]
in_map = lambda f: any(fnmatch.fnmatch(f, g) for gs in MM["modules"].values() for g in gs)
excluded = lambda f: any(fnmatch.fnmatch(f, g) for g in MM["exclude"])
src = [f for f in tracked if os.path.splitext(f)[1] in GRAMMAR and in_map(f) and not excluded(f)]

PATTERNS = {
    # tRPC: procedures are addressed by router-key strings, not imports
    "trpc_router_definitions": (r"\brouter\(\{", "packages/trpc/"),
    "trpc_procedure_definitions": (r":\s*\w*[Pp]rocedure\b", "packages/trpc/server/routers/"),
    "trpc_client_key_path_sites": (r"\b(?:trpc|utils)\.viewer\.\w+", ""),
    # app store: lookup of an app implementation by slug / dirName string
    "app_store_slug_lookup_sites": (
        r"\b(?:appStore|apiHandlers|appStoreMetadata|appDataSchemas|appKeysSchemas|"
        r"CalendarServiceMap|VideoApiAdapterMap|PaymentServiceMap|CrmServiceMap|"
        r"AnalyticsServiceMap|EventTypeAddonMap|InstallAppButtonMap|AppSettingsComponentsMap|"
        r"EventTypeSettingsMap)\s*\[", ""),
    # dependency injection
    "nest_injectable_providers": (r"^\s*@Injectable\(", "apps/api/v2/"),
    "nest_module_declarations": (r"^\s*@Module\(", "apps/api/v2/"),
    "nest_controllers": (r"^\s*@Controller\(", "apps/api/v2/"),
    "ioc_container_token_definitions": (r"\bSymbol\(\s*[\"']", "packages/features/di/"),
    "ioc_container_bind_sites": (r"\.bind\(\s*\w*(?:DI_TOKENS|TOKENS|Token)", ""),
    "ioc_container_get_sites": (r"\bcontainer\.get(?:<[^>]*>)?\(", ""),
    # event / task names as strings or enum members
    "webhook_trigger_event_refs": (r"\bWebhookTriggerEvents\.[A-Z_]+", ""),
    "tasker_string_task_sites": (r"\btasker\.create\(\s*[\"']", ""),
}
counts = Counter({k: 0 for k in PATTERNS})
for f in src:
    text = open(os.path.join(REPO, f), encoding="utf-8", errors="replace").read()
    for k, (rx, prefix) in PATTERNS.items():
        if f.startswith(prefix):
            counts[k] += len(re.findall(rx, text, flags=re.M))

gen = [f for f in tracked if re.match(r"packages/app-store/[^/]+\.generated\.tsx?$", f)]
reg = 0
for f in gen:
    specs, _ = tree_specs(open(os.path.join(REPO, f), "rb").read(), os.path.splitext(f)[1])
    reg += sum(1 for s, _l, _k in specs if s.startswith("."))
counts["app_store_generated_registry_files"] = len(gen)
counts["app_store_generated_registry_entries"] = reg
schema = open(os.path.join(REPO, "packages/prisma/schema.prisma")).read()
counts["shared_prisma_schema_models"] = len(re.findall(r"^model\s+\w+", schema, flags=re.M))
counts["nextjs_route_convention_files"] = sum(
    1 for f in tracked if re.match(r"apps/web/(app|pages)/.*(?:^|/)(page|route|layout)\.tsx?$", f))
counts["computed_dynamic_import_sites"] = json.load(
    open("data/raw/calcom/graph.json"))["computed_dynamic_specifier_sites"]
print(json.dumps({"repo": "calcom/cal.com", "url": "https://github.com/calcom/cal.com.git",
                  "sha": "f00434927386c9ecdcbd7e6c5f82d22044a245bc", "clone_date": "2026-07-17",
                  "scope_source_files": len(src), "channels": dict(counts)}, indent=1))
