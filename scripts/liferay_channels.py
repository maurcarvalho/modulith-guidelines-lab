#!/usr/bin/env python3
"""Liferay Portal: count runtime-coupling channel wiring sites (never merged into edges).

Clone URL: https://github.com/liferay/liferay-portal.git
Pinned SHA: 95cae24eab26962f806ee68250fc9379e76b2a3e
Clone date: 2026-07-17

Scope: tracked Java sources inside named bundles of the frozen module map,
canonical exclude globs applied (same scope as scripts/liferay_graph.py).
Usage: python3.13 scripts/liferay_channels.py > data/raw/liferay/channels.json
"""
import fnmatch
import json
import os
import re
import subprocess

REPO = "workdir/liferay"
mm = json.load(open("data/module-maps/liferay.json"))
dirs = {g[0][:-3] for m, g in mm["modules"].items() if m != mm["residual"]}
EXCL = re.compile("|".join("(?:%s)" % fnmatch.translate(g) for g in mm["exclude"]))


def in_named(rel):
    d = os.path.dirname(rel)
    while d:
        if d in dirs:
            return True
        d = os.path.dirname(d)
    return False


PATS = {
    "ds_component_annotations": r"^\s*@Component\b",
    "ds_reference_annotations": r"^\s*@Reference\b",
    "service_tracker_sites": r"\bnew ServiceTracker\s*<|\bServiceTrackerMapFactory\.open\w*\(|\bServiceTrackerListFactory\.open\w*\(",
    "bundle_context_service_lookups": r"\.getServiceReferences?\(|\.registerService\(",
    "message_bus_send_sites": r"\b(?:MessageBusUtil|[_a-z]\w*[mM]essageBus)\.sendMessage\(|\.sendSynchronousMessage\(",
    "message_bus_destination_properties": r"\"destination\.name=",
    "event_admin_sites": r"\bEventAdmin\b.*\.(?:postEvent|sendEvent)\(|\b_?eventAdmin\.(?:postEvent|sendEvent)\(",
    "class_forname": r"\bClass\.forName\(",
    "serviceloader_load": r"\bServiceLoader\.load\(",
    "service_util_static_locators": r"\b\w+(?:Local)?ServiceUtil\.\w+\(",
}
RX = {k: re.compile(v, re.M) for k, v in PATS.items()}
out = {k: 0 for k in PATS}
out["meta_inf_services_files"] = 0
tracked = subprocess.run(["git", "-C", REPO, "ls-files"], capture_output=True,
                         text=True, check=True).stdout.splitlines()
n = 0
for rel in tracked:
    if EXCL.match(rel) or not in_named(rel):
        continue
    if "/META-INF/services/" in rel:
        out["meta_inf_services_files"] += 1
    if not rel.endswith(".java"):
        continue
    n += 1
    text = open(os.path.join(REPO, rel), encoding="utf-8", errors="replace").read()
    for k, rx in RX.items():
        out[k] += len(rx.findall(text))
out["java_files_scanned"] = n
print(json.dumps(out, indent=1))
